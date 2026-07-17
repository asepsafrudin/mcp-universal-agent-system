#!/usr/bin/env python3
"""
extract_arsip_puu.py

Hybrid Extraction Pipeline untuk Arsip PUU:
1. Doctr (Lokal) -> Ambil Teks & Bounding Box
2. OpenCV (Lokal) -> Ambil Visual Marks (Tanda Tangan, Stempel)
3. Llama3.2 3b (Lokal) -> Summary Text & Klasifikasi Kategori
4. Google Cloud Vision (Opsional) -> Fallback untuk dokumen super buram, dilindungi Cost Control Rp 10.000
"""

import os
import sys
import json
import asyncio
import psycopg
import requests
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = "/home/aseps/MCP"
sys.path.insert(0, os.path.join(PROJECT_ROOT, "core/mcp-unified"))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "korespondensi-server"))
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

from src.ollama_service import generate_document_summary
from skills.ocr.processor import OCRProcessor

DB_HOST = os.getenv("PG_HOST", "localhost")
DB_PORT = os.getenv("PG_PORT", "5433")
DB_NAME = os.getenv("PG_DATABASE", "mcp_knowledge")
DB_USER = os.getenv("PG_USER", "mcp_user")
DB_PASSWORD = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")

# Konfigurasi Cost Control (Batas Penggunaan Vision API: 1400 halaman max bulan ini)
MAX_VISION_CALLS_PER_MONTH = 1400

def get_embedding(text):
    url = "http://localhost:11434/api/embeddings"
    payload = {
        "model": "nomic-embed-text:latest",
        "prompt": text
    }
    try:
        res = requests.post(url, json=payload, timeout=10)
        if res.status_code == 200:
            return res.json().get("embedding")
    except Exception as e:
        print(f"⚠️ Gagal mendapatkan embedding: {e}")
    return None

def retrieve_standard_format(conn, ocr_number):
    emb = get_embedding(ocr_number)
    if not emb:
        return []
    cur = conn.cursor()
    try:
        cur.execute("""
            SELECT content 
            FROM public.knowledge_documents 
            WHERE namespace = 'mcp-format-standard'
            ORDER BY embedding <-> %s::vector 
            LIMIT 3
    ***REMOVED***, (emb,))
        return [row[0] for row in cur.fetchall()]
    except Exception as e:
        print(f"⚠️ Gagal mencari format di pgvector: {e}")
        return []

def seed_formatting_rules(conn):
    rules = [
        "Standard Format Nomor Surat Sekretariat Ditjen Bina Pembangunan Daerah: [Klasifikasi]/[Agenda]/Sek/Bangda (Misal: 100.4.3/0391/Sek/Bangda)",
        "Standard Format Nomor Surat Sekretariat Ditjen Bina Pembangunan Daerah: [Klasifikasi]/[Agenda]/SET/BANGDA",
        "Standard Format Nomor Surat Dit.PEIPD: [Klasifikasi]/[Agenda]/Dit.PEIPD (Misal: 050/1234/Dit.PEIPD)",
        "Standard Format Nomor Surat Dinas PEIPD: [Klasifikasi]/[Agenda]/PEIPD/Bangda",
        "Standard Kode Klasifikasi Pemerintahan Otonomi Daerah: 100.4.3",
        "Standard Kode Klasifikasi Kepegawaian Kontrak Non-PNS: 800.1.3.1",
        "Standard Kode Klasifikasi Kepegawaian dan Staf Umum: 800.1.14"
    ]
    cur = conn.cursor()
    # Pastikan pgvector extension aktif
    cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    conn.commit()
    
    cur.execute("SELECT COUNT(*) FROM public.knowledge_documents WHERE namespace = 'mcp-format-standard'")
    if cur.fetchone()[0] > 0:
        return
        
    print("🌱 Menyemai aturan format penomoran ke pgvector (public.knowledge_documents)...")
    import uuid
    for rule in rules:
        emb = get_embedding(rule)
        if emb:
            doc_id = str(uuid.uuid4())
            cur.execute("""
                INSERT INTO public.knowledge_documents (id, content, embedding, metadata, namespace)
                VALUES (%s, %s, %s::vector, %s, 'mcp-format-standard')
        ***REMOVED***, (doc_id, rule, emb, json.dumps({"source": "system_standard"})))
    conn.commit()

def get_vision_call_count(conn):
***REMOVED***Mendapatkan jumlah halaman yang sudah diproses Vision API bulan ini"""
    cur = conn.cursor()
    # Asumsikan kita menyimpan tracking di tabel yang sama atau kita buat tabel tracking
    cur.execute("""
        CREATE TABLE IF NOT EXISTS api_metrics (
            metric_name VARCHAR(50) PRIMARY KEY,
            call_count INT DEFAULT 0,
            last_reset TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
***REMOVED***)
    conn.commit()
    
    cur.execute("SELECT call_count, last_reset FROM api_metrics WHERE metric_name = 'vision_api_monthly'")
    row = cur.fetchone()
    
    now = datetime.now()
    if not row:
        cur.execute("INSERT INTO api_metrics (metric_name, call_count, last_reset) VALUES ('vision_api_monthly', 0, %s)", (now,))
        conn.commit()
        return 0
    else:
        call_count, last_reset = row
        # Jika beda bulan, reset counter
        if last_reset.month != now.month or last_reset.year != now.year:
            cur.execute("UPDATE api_metrics SET call_count = 0, last_reset = %s WHERE metric_name = 'vision_api_monthly'", (now,))
            conn.commit()
            return 0
        return call_count

def increment_vision_call(conn):
    cur = conn.cursor()
    cur.execute("UPDATE api_metrics SET call_count = call_count + 1 WHERE metric_name = 'vision_api_monthly'")
    conn.commit()

def extract_via_vision_api(file_path):
***REMOVED***
    Fallback ekstraksi teks + bounding box via Google Cloud Vision menggunakan Service Account mcp-gmail-482015.
    Mengembalikan teks utuh dan struktur BBox yang dimapping ke format yang mirip dengan Doctr.
***REMOVED***
    from google.oauth2 import service_account
    from google.auth.transport.requests import Request
    
    SA_PATH = os.path.join(PROJECT_ROOT, "config/credentials/google/mcp-gmail-482015-682b788ee191.json")
    try:
        creds = service_account.Credentials.from_service_account_file(
            SA_PATH, scopes=['https://www.googleapis.com/auth/cloud-platform']
        )
        creds.refresh(Request())
        token = creds.token
        
        # Ekstrak gambar dari PDF (halaman 1) menggunakan PyMuPDF
        import fitz
        doc = fitz.open(file_path)
        page = doc.load_page(0)
        pix = page.get_pixmap()
        image_bytes = pix.tobytes("png")
        doc.close()
        
        import base64
        b64_image = base64.b64encode(image_bytes).decode('utf-8')
        
        payload = {
            'requests': [{
                'image': {'content': b64_image},
                'features': [{'type': 'DOCUMENT_TEXT_DETECTION'}]
            }]
        }
        
        headers = {'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'}
        res = requests.post('https://vision.googleapis.com/v1/images:annotate', json=payload, headers=headers, timeout=20)
        
        if res.status_code == 200:
            data = res.json()
            responses = data.get('requests', [])
            if not responses and 'responses' in data:
                 responses = data['responses']
                 
            if responses and 'fullTextAnnotation' in responses[0]:
                return True, responses[0]
        return False, f"HTTP {res.status_code}: {res.text[:200]}"
    except Exception as e:
         return False, str(e)

async def process_document(dok_id, file_path, conn):
    print(f"\\n--- Memproses [ID: {dok_id}] ---")
    print(f"Path: {file_path}")
    
    if not os.path.exists(file_path):
        print(f"❌ File tidak ditemukan lokal!")
        return False
        
    extracted_text = ""
    entitas_spesifik = []
    confidence = 0.8
    source = "doctr"
    
    # 1. Ekstraksi Google Cloud Vision (Utama untuk Halaman 1 / Metadata Teks Tulisan Tangan)
    vision_calls = get_vision_call_count(conn)
    vision_success = False
    vision_text = ""
    vision_res = None
    
    if vision_calls < MAX_VISION_CALLS_PER_MONTH:
        print(f"☁️ Memanggil Google Cloud Vision API untuk Halaman 1 (Terpakai bulan ini: {vision_calls}/{MAX_VISION_CALLS_PER_MONTH})")
        success, vision_res = extract_via_vision_api(file_path)
        if success:
            vision_success = True
            vision_text = vision_res.get('fullTextAnnotation', {}).get('text', '')
            increment_vision_call(conn)
            extracted_text = vision_text
            source = "cloud_vision"
            confidence = 0.95
        else:
            print(f"❌ Cloud Vision gagal: {vision_res}. Mencoba docTR lokal...")
    else:
        print(f"🛑 Budget limit Cloud Vision tercapai ({MAX_VISION_CALLS_PER_MONTH}). Mengandalkan docTR...")

    # 2. Ekstraksi docTR Lokal (Untuk koordinat BBox Kata)
    doctr_success = False
    try:
        with open(file_path, "rb") as f:
            files = {"file": (os.path.basename(file_path), f, "application/pdf")}
            res = requests.post("http://127.0.0.1:8080/extract", files=files, timeout=120)
            
            if res.status_code == 200:
                doctr_success = True
                data = res.json()
                doctr_text = data.get("text", "")
                
                # Jika Vision gagal, gunakan teks docTR
                if not vision_success:
                    extracted_text = doctr_text
                    source = "doctr"
                    confidence = 0.8
                
                # Transformasi RAW Export Doctr -> Custom JSONB Entities
                raw_export = data.get("raw_export", {})
                for p_idx, page in enumerate(raw_export.get('pages', [])):
                    for b_idx, block in enumerate(page.get('blocks', [])):
                        for l_idx, line in enumerate(block.get('lines', [])):
                            for w_idx, word in enumerate(line.get('words', [])):
                                geom = word.get('geometry')
                                if geom and (len(geom) == 2 or len(geom) == 4):
                                    if len(geom) == 2:
                                        xmin, ymin = geom[0]
                                        xmax, ymax = geom[1]
                                    else:
                                        xs = [pt[0] for pt in geom]
                                        ys = [pt[1] for pt in geom]
                                        xmin, ymin = min(xs), min(ys)
                                        xmax, ymax = max(xs), max(ys)
                                    entitas_spesifik.append({
                                        "jenis": "word",
                                        "teks": word.get('value', ''),
                                        "bbox": {
                                            "xmin": xmin, "ymin": ymin,
                                            "xmax": xmax, "ymax": ymax
                                        },
                                        "source": "doctr"
                                    })
            else:
                print(f"⚠️ Doctr gagal (HTTP {res.status_code}).")
    except Exception as e:
        print(f"⚠️ Doctr Exception: {e}")

    # Fallback jika kedua engine gagal mendapat teks
    if not extracted_text.strip():
        print("❌ Gagal mengekstrak teks dari kedua engine!")
        confidence = 0.0
        
    # Jika docTR gagal tetapi Vision berhasil, simpan raw data dari Vision
    if vision_success and not doctr_success:
        entitas_spesifik = [{"jenis": "cloud_vision_raw", "data": vision_res, "source": "cloud_vision"}]
            
    # 2. Visual Detection (OpenCV) via OCRProcessor
    ocr = OCRProcessor()
    try:
        import fitz
        doc = fitz.open(file_path)
        page = doc.load_page(0)
        pix = page.get_pixmap()
        img_bytes = pix.tobytes("png")
        doc.close()
        
        viz_res = ocr.analyze_visuals(img_bytes)
        for bbox in viz_res.get('bboxes', []):
            entitas_spesifik.append({
                "jenis": "visual_mark",
                "label": bbox.get("label"),
                "bbox": bbox.get("box"), # Format: [x, y, w, h] absolute pixel
                "source": bbox.get("source", "opencv")
            })
    except Exception as e:
        print(f"⚠️ Visual analysis gagal: {e}")

    # 3. Klasifikasi Semantik & Summary (Llama3.2)
    kategori = "UNCLASSIFIED"
    summary = "Tidak ada teks untuk dirangkum."
    if len(extracted_text.strip()) > 20:
        print("🧠 Menganalisis dengan Llama3.2...")
        prompt_cat = f"Berdasarkan teks berikut, klasifikasikan dokumen ini ke dalam satu kategori utama saja (misal: NOTA_DINAS, SURAT_KEPUTUSAN, SURAT_UNDANGAN, atau LAINNYA). Jawab HANYA DENGAN NAMA KATEGORI.\\n\\nTeks: {extracted_text[:1000]}"
        prompt_sum = f"Buatlah ringkasan singkat dalam 2-3 kalimat mengenai dokumen berikut.\\n\\nTeks: {extracted_text[:2000]}"
        
***REMOVED***
            # Gunakan ollama_service (berjalan sinkronus/blocking API)
            kategori_raw = generate_document_summary(prompt_cat, "formal", "ollama")
            if kategori_raw:
                kategori_upper = kategori_raw.upper()
                if "NOTA_DINAS" in kategori_upper or "NOTA DINAS" in kategori_upper:
                    kategori = "NOTA_DINAS"
                elif "SURAT_KEPUTUSAN" in kategori_upper or "SURAT KEPUTUSAN" in kategori_upper or "SK " in kategori_upper or "_SK" in kategori_upper:
                    kategori = "SURAT_KEPUTUSAN"
                elif "SURAT_UNDANGAN" in kategori_upper or "SURAT UNDANGAN" in kategori_upper:
                    kategori = "SURAT_UNDANGAN"
                elif "SURAT_EDARAN" in kategori_upper or "SURAT EDARAN" in kategori_upper or " SE " in kategori_upper or "_SE" in kategori_upper:
                    kategori = "SURAT_EDARAN"
                elif "LAPORAN" in kategori_upper:
                    kategori = "LAPORAN"
                else:
                    import re
                    # Bersihkan spasi dan karakter non-alphanumeric
                    kategori_cleaned = kategori_raw.strip().replace(" ", "_").upper()
                    kategori_cleaned = re.sub(r'[^A-Z0-9_]', '', kategori_cleaned)
                    kategori = kategori_cleaned[:50] # Potong agar muat di VARCHAR(100)
            else:
                kategori = "UNCLASSIFIED"
            
            summary = generate_document_summary(prompt_sum, "formal", "ollama")
            
            # Ekstrak Metadata (Nomor & Tanggal) dan Auto-Koreksi dengan pgvector
            prompt_metadata = f"Ekstrak 'Nomor' surat dan 'Tanggal' surat dari teks berikut. Format jawaban harus murni JSON: {{\"nomor\": \"<nomor>\", \"tanggal\": \"<tanggal>\"}}. Jika tidak ada, isi dengan null.\n\nTeks: {extracted_text[:1500]}"
            metadata_raw = generate_document_summary(prompt_metadata, "formal", "ollama")
    ***REMOVED***
                import json, re
                # Ambil JSON saja
                match = re.search(r'\{.*\}', metadata_raw.replace('\n', ''), re.DOTALL)
                if match:
                    metadata_json = json.loads(match.group(0))
                    raw_nomor = metadata_json.get("nomor")
                    tanggal = metadata_json.get("tanggal")
                    
                    nomor_final = raw_nomor
                    if raw_nomor and str(raw_nomor).strip() and str(raw_nomor).lower() != 'null':
                        # Hubungkan dengan pgvector untuk mencari standar format
                        standard_format = retrieve_standard_format(conn, raw_nomor)
                        if standard_format:
                            prompt_koreksi = f"Berikut adalah nomor surat hasil OCR yang mungkin tidak akurat karena tulisan tangan: '{raw_nomor}'.\n" \
                                             f"Berikut adalah referensi format standar penomoran: '{standard_format}'.\n" \
                                             f"Perbaiki nomor OCR tersebut agar sesuai dengan format standar. Perhatikan huruf besar/kecil dan tanda baca. Jawab HANYA dengan nomor yang sudah diperbaiki tanpa teks tambahan."
                            nomor_final_raw = generate_document_summary(prompt_koreksi, "formal", "ollama")
                            if nomor_final_raw:
                                nomor_final = nomor_final_raw.strip()
                                print(f"✨ Auto-correction Nomor: '{raw_nomor}' -> '{nomor_final}' (Format: {standard_format})")
                    
                    entitas_spesifik.append({
                        "jenis": "metadata_llm",
                        "nomor_raw": raw_nomor,
                        "nomor_koreksi": nomor_final,
                        "tanggal": tanggal,
                        "source": "llama3.2+pgvector"
                    })
            except Exception as meta_e:
                print(f"⚠️ Gagal mengekstrak/koreksi metadata: {meta_e}")
                
        except Exception as e:
            print(f"⚠️ Llama3.2 gagal: {e}")
            
    # 4. Simpan ke Database (JSONB)
    try:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO arsip.data_ekstraksi_puu 
            (dokumentasi_id, kategori_utama, entitas_spesifik, summary_text, confidence_score)
            VALUES (%s, %s, %s, %s, %s)
    ***REMOVED***, (
            dok_id,
            kategori,
            json.dumps(entitas_spesifik),
            summary,
            confidence
        ))
        conn.commit()
        print(f"✅ Berhasil menyimpan [ID: {dok_id}] ke JSONB (Source: {source}, Kategori: {kategori})")
        return True
    except Exception as e:
        print(f"❌ Gagal menyimpan ke DB: {e}")
        conn.rollback()
        return False

async def main():
    print("🚀 Memulai Pipeline Ekstraksi Hybrid...")
    conn = psycopg.connect(
        host=DB_HOST, port=int(DB_PORT),
        dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD
    )
    
    seed_formatting_rules(conn)
    cur = conn.cursor()
    # Pastikan tabel ekstrak eksis
    cur.execute("""
        CREATE SCHEMA IF NOT EXISTS arsip;
        CREATE TABLE IF NOT EXISTS arsip.data_ekstraksi_puu (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            dokumentasi_id UUID REFERENCES arsip.dokumentasi_bagian_puu(id) ON DELETE CASCADE,
            kategori_utama VARCHAR(100),
            entitas_spesifik JSONB NOT NULL DEFAULT '[]'::jsonb,
            summary_text TEXT,
            confidence_score FLOAT,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_data_ekstraksi_puu_dokid ON arsip.data_ekstraksi_puu(dokumentasi_id);
        CREATE INDEX IF NOT EXISTS idx_data_ekstraksi_puu_jsonb ON arsip.data_ekstraksi_puu USING GIN (entitas_spesifik);
***REMOVED***)
    conn.commit()
    
    # Ambil antrian dari arsip.dokumentasi_bagian_puu yang BUKAN URL gdrive dan belum diekstrak
    cur.execute("""
        SELECT d.id, d.file_path 
        FROM arsip.dokumentasi_bagian_puu d
        LEFT JOIN arsip.data_ekstraksi_puu e ON d.id = e.dokumentasi_id
        WHERE e.id IS NULL 
          AND d.file_path IS NOT NULL 
          AND d.file_path NOT LIKE 'http%'
        ORDER BY d.id DESC
        LIMIT 5  -- Uji coba 5 file dulu
***REMOVED***)
    rows = cur.fetchall()
    
    if not rows:
        print("🎉 Semua file lokal sudah diekstrak!")
        return
        
    print(f"📂 Ditemukan {len(rows)} file untuk diekstrak (Limit testing).")
    
    for row in rows:
        dok_id, file_path = row
        await process_document(dok_id, file_path, conn)

    conn.close()
    print("✨ Selesai.")

if __name__ == "__main__":
    asyncio.run(main())
