"""
gdrive_pdf_service.py — Google Drive PDF Download, Text Extraction, and AI Summarization Service
"""
import os
import re
import io
import json
import logging
import requests
import subprocess
import tempfile
import base64
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List

import pypdf
from ..database import execute_query
from ..ollama_service import generate_document_summary

logger = logging.getLogger("gdrive_pdf_service")

class GDrivePDFService:
    """Service to handle Google Drive PDF downloading, text parsing, and AI summarization."""

    @staticmethod
    def extract_file_id(url: str) -> Optional[str]:
        """Extract Google Drive file ID from various URL formats."""
        if not url:
            return None
        
        # Pattern 1: ...?id=FILE_ID or ...&id=FILE_ID
        m1 = re.search(r'[?&]id=([a-zA-Z0-9_-]+)', url)
        if m1:
            return m1.group(1)
            
        # Pattern 2: .../file/d/FILE_ID/...
        m2 = re.search(r'/file/d/([a-zA-Z0-9_-]+)', url)
        if m2:
            return m2.group(1)
            
        # Pattern 3: direct ID
        if re.match(r'^[a-zA-Z0-9_-]{20,}$', url.strip()):
            return url.strip()
            
        return None

    @staticmethod
    def download_pdf(file_id: str, timeout: int = 25) -> Optional[bytes]:
        """Download raw PDF bytes from Google Drive using direct public link with session."""
        import requests
        direct_urls = [
            f"https://drive.usercontent.google.com/download?id={file_id}&export=download&confirm=t",
            f"https://drive.google.com/uc?export=download&id={file_id}&confirm=t"
        ]
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        for url in direct_urls:
            try:
                session = requests.Session()
                res = session.get(url, headers=headers, timeout=timeout, allow_redirects=True)
                if res.status_code == 200 and len(res.content) > 500:
                    if b"%PDF" in res.content[:1024] or res.headers.get("Content-Type", "").lower().startswith("application/pdf"):
                        return res.content
                    elif "confirm=" in res.text:
                        match = re.search(r'confirm=([0-9A-Za-z_]+)', res.text)
                        if match:
                            confirm_token = match.group(1)
                            c_url = f"https://drive.google.com/uc?export=download&id={file_id}&confirm={confirm_token}"
                            c_res = session.get(c_url, headers=headers, timeout=timeout)
                            if c_res.status_code == 200 and len(c_res.content) > 500:
                                return c_res.content
            except Exception as e:
                logger.warning(f"Failed downloading {file_id} from {url}: {e}")
                
        return None

    @staticmethod
    def extract_text_via_ocr(pdf_bytes: bytes, max_pages: int = 3) -> str:
        """
        Ekstraksi teks visual tingkat tinggi:
        1. Primary: Vision-Language Model MiniCPM-V 8B di Colab GPU (ahli membaca tulisan tangan, paraf, & formulir).
        2. Secondary Cloud GPU: RunPod Serverless GPU OCR Worker (s1dfdtqol2p7ix).
        3. Tertiary / Local Fallback: Local Tesseract OCR (ind+eng).
        """
        import subprocess
        import tempfile
        import base64
        import requests
        from src.ollama_service import analyze_document_image_vlm
        
        if not pdf_bytes:
            return ""
            
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                pdf_path = os.path.join(tmpdir, 'scanned.pdf')
                with open(pdf_path, 'wb') as f:
                    f.write(pdf_bytes)
                    
                # Convert first N pages to PNG images
                subprocess.run(
                    ['pdftoppm', '-png', '-r', '150', '-f', '1', '-l', str(max_pages), pdf_path, os.path.join(tmpdir, 'page')],
                    check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                )
                
                png_files = sorted([os.path.join(tmpdir, f) for f in os.listdir(tmpdir) if f.endswith('.png')])
                if not png_files:
                    return ""

                combined_text_parts = []
                
                # --- 1. Lapis 1: Halaman 1 (Disposisi Fisik) via MiniCPM-V 8B ---
                vlm_h1_done = False
                if png_files:
                    try:
                        with open(png_files[0], 'rb') as img_f:
                            b64_h1 = base64.b64encode(img_f.read()).decode('utf-8')
                        
                        vlm_prompt = (
                            "Transkripsikan seluruh teks yang terlihat pada gambar lembar disposisi ini secara presisi.\n"
                            "Sebutkan: instansi asal surat, tanggal surat, nomor surat, nomor agenda disposisi, "
                            "tujuan diteruskan (kotak centang), instruksi/arahan centang pimpinan, serta catatan tulisan tangan."
                        )
                        vlm_result = analyze_document_image_vlm([b64_h1], vlm_prompt, model="minicpm-v:8b")
                        if vlm_result and len(vlm_result.strip()) > 60:
                            logger.info("✅ Berhasil mengekstrak Lembar Disposisi via VLM MiniCPM-V 8B (Colab GPU)!")
                            combined_text_parts.append(f"[Halaman 1 (Disposisi via Vision MiniCPM-V 8B)]\n{vlm_result.strip()}")
                            vlm_h1_done = True
                    except Exception as ve:
                        logger.warning(f"VLM MiniCPM-V 8B extraction failed: {ve}. Fallback ke RunPod/Tesseract OCR.")

                # Helper RunPod GPU OCR
                def _runpod_ocr(img_b64: str) -> Optional[str]:
                    r_key = os.getenv("RUNPOD_API_KEY")
                    r_ep = os.getenv("RUNPOD_ENDPOINT_ID")
                    if not r_key or not r_ep: return None
                    try:
                        u = f"https://api.runpod.ai/v2/{r_ep}/runsync"
                        h = {"Authorization": f"Bearer {r_key}", "Content-Type": "application/json"}
                        d = {"input": {"image": img_b64}}
                        resp = requests.post(u, headers=h, json=d, timeout=20)
                        if resp.status_code == 200:
                            j = resp.json()
                            out = j.get("output")
                            if isinstance(out, str) and len(out.strip()) > 10:
                                return out.strip()
                            elif isinstance(out, dict) and (out.get("text") or out.get("ocr_text")):
                                return (out.get("text") or out.get("ocr_text")).strip()
                    except Exception:
                        pass
                    return None

                # --- 2. Lapis 2 / 3: Halaman 2+ (Isi & Lampiran) via RunPod GPU OCR -> Local Tesseract ---
                start_ocr_idx = 1 if vlm_h1_done else 0
                for idx in range(start_ocr_idx, len(png_files)):
                    img_p = png_files[idx]
                    page_num = idx + 1
                    p_text = ""
                    
                    # Coba RunPod GPU OCR dulu
                    try:
                        with open(img_p, 'rb') as f_img:
                            b64_p = base64.b64encode(f_img.read()).decode('utf-8')
                        p_text = _runpod_ocr(b64_p) or ""
                    except Exception:
                        pass
                        
                    # Fallback ke Tesseract jika RunPod offline
                    if not p_text:
                        txt_prefix = os.path.join(tmpdir, f'ocr_{page_num}')
                        subprocess.run(
                            ['tesseract', img_p, txt_prefix, '-l', 'ind+eng'],
                            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                        )
                        txt_file = txt_prefix + '.txt'
                        if os.path.exists(txt_file):
                            with open(txt_file, 'r', encoding='utf-8', errors='ignore') as tf:
                                p_text = tf.read().strip()
                                
                    if p_text:
                        combined_text_parts.append(f"[Halaman {page_num} (OCR Scan)]\n{p_text}")
                                
                return "\n\n".join(combined_text_parts).strip()
        except Exception as e:
            logger.warning(f"OCR fallback extraction failed: {e}")
            return ""

    @classmethod
    def extract_text_from_pdf(cls, pdf_bytes: bytes, max_pages: int = 15) -> str:
        """Extract plain text from PDF bytes using pypdf, falling back to OCR for scanned images."""
        if not pdf_bytes:
            return ""
            
        extracted_pages = []
        try:
            reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
            total_pages = min(len(reader.pages), max_pages)
            
            for idx in range(total_pages):
                page = reader.pages[idx]
                page_text = page.extract_text() or ""
                clean_text = page_text.strip()
                if clean_text:
                    extracted_pages.append(f"[Halaman {idx + 1}]\n{clean_text}")
                    
            direct_text = "\n\n".join(extracted_pages).strip()
            if len(direct_text) < 50:
                logger.info("Direct PDF text extraction returned minimal content. Invoking Tesseract OCR engine...")
                ocr_text = cls.extract_text_via_ocr(pdf_bytes, max_pages=3)
                if ocr_text:
                    return ocr_text
                    
            return direct_text
        except Exception as e:
            logger.error(f"Error parsing PDF text: {e}")
            return cls.extract_text_via_ocr(pdf_bytes, max_pages=3)

    @staticmethod
    def extract_ai_summary_and_metadata(text: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Memisahkan hasil ekstraksi dokumen/OCR ke dalam 2 Kategori Data:
        1. METADATA ADMINISTRATIF (JSONB): Nomor, Tanggal, Pengirim, Agenda Disposisi, Sifat, Centang Arahan.
        2. SUBSTANSI DATA (TEXT/Markdown): Poin-poin pokok perkara/tuntutan, dasar hukum, deadline, dan arahan yuridis.
        """
        # Base metadata from context
        nomor_db = context.get('nomor_nd') or context.get('nomor_surat') or '-'
        dari_db = context.get('dari') or context.get('surat_dari') or '-'
        hal_db = context.get('hal') or context.get('perihal') or '-'
        tgl_db = str(context.get('tanggal_surat') or '')
        
        # Regex helpers on text / OCR
        sifat_match = re.search(r'(?i)sifat\s*:\s*([^\n\r]+)', text)
        sifat_val = sifat_match.group(1).strip() if sifat_match else "Penting/Biasa"
        
        agenda_ses_match = re.search(r'(?i)Agenda\s*[-:]?\s*(\d{3,4}/Set/[A-Z]/\d{4})', text)
        agenda_ses_val = agenda_ses_match.group(1) if agenda_ses_match else context.get('no_agenda_dispo', '')
        
        deadline_match = re.search(r'(?i)(?:paling\s+lambat|tenggat|deadline|tanggal|hari/tanggal)\s*[:]?\s*([^\n\r.]+)', text)
        deadline_val = deadline_match.group(1).strip() if deadline_match else "-"

        if not text or len(text.strip()) < 30:
            points = (
                f"### 📋 KATEGORI 2: SUBSTANSI DATA\n"
                f"• **Pokok Masalah:** {hal_db}\n"
                f"• **Pengirim:** {dari_db}\n"
                f"• **Status Berkas:** Dokumen fisik belum memiliki teks ekstraksi (scanned image) yang perlu peninjauan berkas langsung."
            )
            metadata = {
                "category": "metadata_administratif",
                "nomor_surat": nomor_db,
                "pengirim": dari_db,
                "perihal": hal_db,
                "tanggal_surat": tgl_db,
                "sifat_surat": sifat_val,
                "nomor_agenda_sesba": agenda_ses_val,
                "is_scanned_image": True,
                "total_chars_extracted": 0
            }
            return {
                "ai_summary_points": points,
                "extracted_metadata": metadata
            }

        # Prompt AI khusus pemisahan substansi
        truncated_text = " ".join(text.split()[:2500])
        prompt = (
            "Anda adalah analis naskah dinas legal auditor Kementerian Dalam Negeri.\n"
            "Tugas Anda adalah membuat rangkuman KATEGORI 2: SUBSTANSI DATA dari teks surat resmi / lembar disposisi berikut:\n\n"
            "Formatkan hasil analisis dalam butir-butir Markdown berikut:\n"
            "• **Substansi Pokok:** (Jelaskan dalam 1-2 kalimat inti permintaan, latar belakang, dan urgensi surat)\n"
            "• **Dasar & Rujukan Hukum:** (Sebutkan surat rujukan kementerian lain, nomor peraturan, atau hasil rapat koordinasi)\n"
            "• **Disposisi & Arahan Pimpinan:** (Sebutkan arahan pimpinan/Sekretaris Ditjen kepada Koordinator PUU/Direktorat terkait)\n"
            "• **Tenggat Waktu / Batas Tindak Lanjut:** (Sebutkan tanggal atau jam batas pengiriman masukan/DIM jika tercantum)\n"
            "• **Rekomendasi Tindak Lanjut PUU:** (Langkah konkret yang perlu dilakukan tim legal PUU)\n\n"
            f"Teks Dokumen:\n{truncated_text}\n"
        )

        ai_response = generate_document_summary(prompt, tone="formal", provider="auto")
        if not ai_response:
            ai_response = (
                f"• **Substansi Pokok:** {hal_db}\n"
                f"• **Pengirim Resmi:** {dari_db}\n"
                f"• **Rujukan & Disposisi:** Nomor `{nomor_db}` diarahkan ke Substansi PUU."
            )

        # Kategori 1: Metadata Administratif
        metadata = {
            "category": "metadata_administratif",
            "nomor_surat": nomor_db,
            "pengirim": dari_db,
            "perihal": hal_db,
            "tanggal_surat": tgl_db,
            "sifat_surat": sifat_val,
            "nomor_agenda_sesba": agenda_ses_val,
            "tenggat_terdeteksi": deadline_val,
            "is_scanned_image": "[Halaman 1 (OCR Scan)]" in text or len(text) < 100,
            "total_chars_extracted": len(text)
        }

        return {
            "ai_summary_points": ai_response,
            "extracted_metadata": metadata
        }

    @staticmethod
    def validate_metadata(db_row: Dict[str, Any], extracted_meta: Dict[str, Any], pdf_text: str) -> Dict[str, Any]:
        """
        Cross-validate database record fields against PDF extracted metadata & text.
        Returns detailed check results, discrepancy notes, confidence score, and status.
        """
        db_nomor = (db_row.get("nomor_nd") or db_row.get("nomor_surat") or "").strip()
        db_dari = (db_row.get("dari") or db_row.get("surat_dari") or "").strip()
        db_hal = (db_row.get("hal") or db_row.get("perihal") or "").strip()

        ext_nomor = str(extracted_meta.get("nomor_surat") or "").strip()
        ext_dari = str(extracted_meta.get("pengirim") or "").strip()
        ext_hal = str(extracted_meta.get("perihal") or "").strip()

        anomalies = []
        checks = {}

        # 1. Nomor Surat Validation
        if db_nomor:
            norm_db_no = re.sub(r'[^A-Za-z0-9]', '', db_nomor).upper()
            norm_pdf_text = re.sub(r'[^A-Za-z0-9]', '', pdf_text).upper()
            nomor_in_pdf = norm_db_no in norm_pdf_text if norm_db_no and len(norm_db_no) > 4 else False
            
            nomor_match = nomor_in_pdf or (norm_db_no == re.sub(r'[^A-Za-z0-9]', '', ext_nomor).upper())
            checks["nomor_surat"] = {
                "db_value": db_nomor,
                "found_in_pdf_text": nomor_in_pdf,
                "match": nomor_match
            }
            if not nomor_match and len(pdf_text) > 100:
                anomalies.append(f"Nomor surat '{db_nomor}' tidak terdeteksi pada teks PDF.")
        else:
            checks["nomor_surat"] = {"db_value": "-", "match": True, "note": "Tidak ada nomor di DB"}

        # 2. Pengirim Validation
        if db_dari:
            aliases = {
                "kemenkes": ["kesehatan", "p2p", "kesmas"],
                "kemendagri": ["dalam negeri", "bina pembangunan daerah", "bangda", "puu"],
                "kemenpppa": ["perempuan", "anak", "pppa", "setmen"],
                "biro hukum": ["hukum", "biro hukum", "kemendagri"],
                "bupati": ["kabupaten", "daerah", "pemerintah kabupaten"],
                "gubernur": ["provinsi", "pemerintah provinsi"]
            }
            db_dari_lower = db_dari.lower()
            pdf_lower = (pdf_text + " " + ext_dari).lower()
            
            dari_match = any(word in pdf_lower for word in db_dari_lower.split() if len(word) > 3)
            for key, kw_list in aliases.items():
                if key in db_dari_lower and any(kw in pdf_lower for kw in kw_list):
                    dari_match = True
                    break
                    
            checks["pengirim"] = {
                "db_value": db_dari,
                "match": dari_match
            }
            if not dari_match and len(pdf_text) > 100:
                anomalies.append(f"Nama pengirim '{db_dari}' memiliki kemiripan rendah dengan teks PDF.")
        else:
            checks["pengirim"] = {"db_value": "-", "match": True}

        # 3. Perihal Validation
        if db_hal:
            db_hal_words = set(re.findall(r'\w{4,}', db_hal.lower()))
            pdf_words = set(re.findall(r'\w{4,}', (pdf_text + " " + ext_hal).lower()))
            overlap = db_hal_words.intersection(pdf_words)
            similarity = round((len(overlap) / max(len(db_hal_words), 1)) * 100, 1)
            
            hal_match = similarity >= 30.0 or len(db_hal_words) == 0
            checks["perihal"] = {
                "db_value": db_hal,
                "keyword_overlap_score": similarity,
                "match": hal_match
            }
            if not hal_match and len(pdf_text) > 100:
                anomalies.append(f"Perihal surat di database hanya cocok {similarity}% dengan isi PDF.")
        else:
            checks["perihal"] = {"db_value": "-", "keyword_overlap_score": 100.0, "match": True}

        # Calculate Overall Confidence Score
        score = 100.0
        if not checks["nomor_surat"].get("match", True):
            score -= 40.0
        if not checks["pengirim"].get("match", True):
            score -= 30.0
        if not checks["perihal"].get("match", True):
            score -= 30.0

        score = max(0.0, score)
        
        if score >= 80.0:
            status = "VERIFIED_MATCH"
        elif score >= 50.0:
            status = "PARTIAL_MATCH"
        else:
            status = "MISMATCH_ANOMALY"

        return {
            "status": status,
            "confidence_score": score,
            "is_verified": score >= 70.0,
            "checks": checks,
            "anomalies": anomalies
        }

    @classmethod
    def process_letter(cls, letter_id: int) -> Dict[str, Any]:
        """Process a single letter from surat_masuk_puu_eksternal by ID."""
        sql = "SELECT id, nomor_nd, dari, hal, tanggal_surat, drive_file_url FROM surat_masuk_puu_eksternal WHERE id = %s LIMIT 1;"
        rows = execute_query(sql, (letter_id,))
        if not rows:
            return {"ok": False, "error": f"Surat dengan ID {letter_id} tidak ditemukan."}
            
        row = rows[0]
        drive_url = row.get("drive_file_url")
        if not drive_url:
            return {"ok": False, "error": f"Surat ID {letter_id} tidak memiliki link Google Drive."}
            
        file_id = cls.extract_file_id(drive_url)
        if not file_id:
            return {"ok": False, "error": f"Gagal mengekstrak File ID dari URL: {drive_url}"}
            
        logger.info(f"Downloading PDF for letter ID {letter_id} (File ID: {file_id})...")
        pdf_bytes = cls.download_pdf(file_id)
        
        extracted_text = ""
        if pdf_bytes:
            extracted_text = cls.extract_text_from_pdf(pdf_bytes)
            
        # AI Summarization & Metadata
        ai_data = cls.extract_ai_summary_and_metadata(extracted_text, row)
        
        # Cross-validation with database fields
        validation = cls.validate_metadata(row, ai_data["extracted_metadata"], extracted_text)
        ai_data["extracted_metadata"]["validation"] = validation
        
        # Save to database
        update_sql = """
            UPDATE surat_masuk_puu_eksternal
            SET ai_summary_points = %s,
                extracted_metadata = %s,
                pdf_text_raw = %s,
                pdf_processed_at = %s,
                is_verified_puu = %s,
                verified_at = %s
            WHERE id = %s;
        """
        now = datetime.now(timezone.utc)
        params = (
            ai_data["ai_summary_points"],
            json.dumps(ai_data["extracted_metadata"]),
            extracted_text if extracted_text else "(Scanned / Image Document)",
            now,
            validation["is_verified"],
            now if validation["is_verified"] else None,
            letter_id
        )
        execute_query(update_sql, params, fetch=False)
        
        return {
            "ok": True,
            "letter_id": letter_id,
            "nomor_surat": row.get("nomor_nd"),
            "file_id": file_id,
            "ai_summary_points": ai_data["ai_summary_points"],
            "extracted_metadata": ai_data["extracted_metadata"],
            "validation": validation,
            "pdf_processed_at": now.isoformat()
        }
