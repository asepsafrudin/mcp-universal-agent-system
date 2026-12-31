"""
Mesin Transformasi Fisik-ke-Digital Verbatim & Ekstraktor Sovereign Metadata ULA Ditjen Bina Bangda.

Mengadopsi arsitektur Universal Document Extractor & Evaluasi UU 23/2014 (Bagian I Arketipe I):
1. Fidelitas Verbatim Sumber (100% Verbatim Digital Twin):
   - Mengekstrak blok teks berdasarkan urutan koordinat geometris (y0, x0) dengan PyMuPDF (fitz)
     sehingga tata letak visual (Kop Surat -> Nomor/Perihal -> Tujuan -> Isi Surat -> Penandatangan ->
     Tembusan -> Footer Kantor) terjaga 100% utuh tanpa terbalik oleh urutan objek internal PDF.
   - Menghitung jejak forensik SHA-256 berkas sumber (`source_sha256`) dan rasio retensi leksikal
     (`verbatim_retention_pct`).
2. Triage Raster & Auto-Deskew OSD + Tiered OCR Fallback:
   - Bila PDF adalah hasil scan gambar murni (tanpa layer teks), menjalankan deteksi orientasi
     Tesseract OSD (0/90/180/270 derajat) dan ekstraksi OCR (Tesseract ind+eng -> Google Cloud Vision).
3. Pemisahan Arketipe & Sovereign Metadata (Kop, Batang Tubuh, Penandatangan, Tembusan):
   - Mengenali Arketipe: SURAT_DINAS_MASUK, LEMBAR_DISPOSISI, dan NOTA_DINAS_INTERNAL.
   - Mengisolasi Nama Instansi Pengirim dari baris alamat/email/footer.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import io
import logging
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Any, Dict, List, Optional, Tuple
from servers.paths import REPO_ROOT_STR

logger = logging.getLogger(__name__)

_ULA_ARCHIVE_ROOT = Path(f"{REPO_ROOT_STR}/storage/ula_discovery/attachments")
_OSD_MIN_CONFIDENCE = 12.0


def _compute_sha256(path: Path) -> str:
    """Menghitung hash SHA-256 berkas sumber sebagai sidik jari keaslian dokumen fisik."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _compute_verbatim_retention(raw_native_text: str, verbatim_text: str) -> float:
    """Mengukur persentase kata sumber asli yang terjaga di dalam naskah verbatim."""
    if not raw_native_text or not raw_native_text.strip():
        return 100.0
    src_tokens = [w.lower() for w in re.findall(r"[A-Za-z0-9]{2,}", raw_native_text)]
    if not src_tokens:
        return 100.0
    out_token_set = {w.lower() for w in re.findall(r"[A-Za-z0-9]{2,}", verbatim_text)}
    matched = sum(1 for t in src_tokens if t in out_token_set)
    return round((matched / len(src_tokens)) * 100.0, 2)


def _extract_geometric_verbatim_pages(pdf_path: Path, max_pages: int = 5) -> Tuple[List[str], str]:
    """
    Mengekstrak teks per halaman menggunakan blok koordinat geometris (y0, x0) PyMuPDF.
    Menjamin urutan baca atas-ke-bawah sesuai tampilan visual halaman fisik.
    """
    import fitz

    pages_verbatim: List[str] = []
    raw_stream_parts: List[str] = []

    with fitz.open(str(pdf_path)) as doc:
        limit = min(len(doc), max(1, max_pages))
        for p_idx in range(limit):
            page = doc[p_idx]
            raw_stream_parts.append(page.get_text("text"))

            blocks = page.get_text("blocks")
            # b = (x0, y0, x1, y1, "lines_text", block_no, block_type)
            text_blocks = []
            for b in blocks:
                if b[6] != 0:
                    continue
                txt = b[4].strip()
                # Abaikan derau 1 karakter tunggal di pinggir scan (misal huruf 'a' artefak scanner)
                if not txt or (len(txt) == 1 and not txt.isdigit()):
                    continue
                text_blocks.append(b)

            # Urutkan secara geometris: baris vertikal (toleransi 6pt) lalu kiri-ke-kanan (x0)
            text_blocks.sort(key=lambda b: (round(b[1] / 6.0), round(b[0], 1)))

            cleaned_blocks: List[str] = []
            for b in text_blocks:
                # Pertahankan baris internal blok secara verbatim, rapikan spasi ganda berlebih
                lines_in_block = [
                    re.sub(r"[ \t]{2,}", " ", ln.strip())
                    for ln in b[4].splitlines()
                    if ln.strip()
                ]
                if lines_in_block:
                    cleaned_blocks.append("\n".join(lines_in_block))

            page_text = "\n\n".join(cleaned_blocks).strip()
            if page_text:
                pages_verbatim.append(page_text)

    return pages_verbatim, "\n".join(raw_stream_parts)


def _detect_orientation_osd(img_bytes: bytes) -> int:
    """Deteksi rotasi halaman scan (0/90/180/270 derajat) via Tesseract OSD (--psm 0) dengan ProcessGuard."""
    import os
    import resource
    import signal
    from servers.security_primitives import _minimal_env

    def _limit_resources() -> None:
        mem_cap = 512 * 1024 * 1024  # 512 MB virtual memory cap
        resource.setrlimit(resource.RLIMIT_AS, (mem_cap, mem_cap))
        resource.setrlimit(resource.RLIMIT_CPU, (10, 10))

    proc = None
    try:
        tesseract_bin = shutil.which("tesseract")
        if tesseract_bin is None:
            logger.debug("Biner Tesseract tidak ditemukan; memakai orientasi 0.")
            return 0
        proc = subprocess.Popen(  # noqa: S603 -- executable resolved by shutil.which; argv is fixed, no shell or caller-controlled arguments.
            [tesseract_bin, "stdin", "stdout", "--psm", "0"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
            env=_minimal_env(),
            preexec_fn=_limit_resources,
        )
        stdout_bytes, _ = proc.communicate(input=img_bytes, timeout=10)
        stdout_text = stdout_bytes[:65536].decode("utf-8", errors="replace")
        angle: Optional[int] = None
        confidence = 0.0
        for line in stdout_text.splitlines():
            if "Rotate:" in line:
                angle = int(line.split("Rotate:")[1].strip())
            elif "Orientation confidence:" in line:
                confidence = float(line.split("Orientation confidence:")[1].strip())
        if angle is not None and confidence >= _OSD_MIN_CONFIDENCE:
            return angle
    except subprocess.TimeoutExpired:
        if proc is not None:
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(proc.pid, sig)
                except ProcessLookupError:
                    break
            proc.wait()
    except Exception as exc:
        logger.debug("Deteksi orientasi OCR tidak tersedia; memakai orientasi 0: %s", exc)
    return 0


def _ocr_pdf_pages(pdf_path: Path, max_pages: int = 3) -> Tuple[List[str], str]:
    """
    Mentranskripsi secara verbatim berkas PDF hasil scan gambar murni (image-only)
    menggunakan Auto-Deskew OSD + Rust `oar-ocr` (PP-OCRv5) sebagai jalur utama lokal,
    dengan fallback Tesseract OCR (ind+eng) dan Google Cloud Vision.
    """
    try:
        import fitz
        from PIL import Image
    except ImportError as exc:
        logger.warning("PyMuPDF/PIL belum tersedia untuk OCR PDF: %s", exc)
        return [], "ocr_unavailable"

    rendered_images: List[bytes] = []
    try:
        with fitz.open(str(pdf_path)) as doc:
            pages_to_process = min(len(doc), max(1, max_pages))
            for page_idx in range(pages_to_process):
                page = doc.load_page(page_idx)
                pix = page.get_pixmap(dpi=200, alpha=False)
                img_bytes = pix.tobytes("png")
                angle = _detect_orientation_osd(img_bytes)
                if angle in (90, 180, 270):
                    page.set_rotation((page.rotation + angle) % 360)
                    pix = page.get_pixmap(dpi=200, alpha=False)
                    img_bytes = pix.tobytes("png")
                rendered_images.append(img_bytes)
    except Exception as exc:
        logger.warning("Gagal merender halaman PDF untuk OCR: %s", exc)
        return [], "ocr_render_error"

    ocr_pages: List[str] = []
    method_used = "ocr_none"

    # Tier 2A: Rust oar-ocr (PP-OCRv5 on-demand, zero idle RAM)
    try:
        from shared import ocr_worker

        if ocr_worker.is_oar_worker_available():
            for png_bytes in rendered_images:
                with tempfile.NamedTemporaryFile(suffix=".png", delete=True) as tmp_img:
                    tmp_img.write(png_bytes)
                    tmp_img.flush()
                    payload = ocr_worker.run_oar_worker_image(tmp_img.name, mode="text")
                page_text = (payload.get("text") or "").strip()
                if page_text:
                    ocr_pages.append(page_text)
            if ocr_pages:
                method_used = "ocr_oar_ppocrv5"
    except Exception as exc:
        logger.warning("Rust oar-ocr lokal gagal, beralih ke fallback Tesseract: %s", exc)
        ocr_pages = []

    # Tier 2B: Fallback Tesseract OCR lokal (ind+eng) bila oar-ocr belum tersedia/kosong
    if not ocr_pages:
        try:
            import pytesseract

            for png_bytes in rendered_images:
                pil_img = Image.open(io.BytesIO(png_bytes))
                page_text = pytesseract.image_to_string(pil_img, lang="ind+eng")
                if page_text and page_text.strip():
                    ocr_pages.append(page_text.strip())
            if ocr_pages:
                method_used = "ocr_tesseract_ind"
        except Exception as exc:
            logger.warning("Tesseract OCR lokal gagal: %s", exc)

    combined = "\n\n".join(ocr_pages).strip()
    heuristics = parse_letter_metadata_from_text(combined)

    # Tier 1B: Fallback ke Google Cloud Vision DOCUMENT_TEXT_DETECTION bila teks minim/ambigu
    needs_vision = (
        len(combined) < 30
        or (not heuristics.get("nomor_surat") and not heuristics.get("perihal"))
    )
    if needs_vision and rendered_images:
        try:
            from servers.bridge.tools import vision

            vision_pages: List[str] = []
            for png_bytes in rendered_images:
                with tempfile.NamedTemporaryFile(suffix=".png", delete=True) as tmp_img:
                    tmp_img.write(png_bytes)
                    tmp_img.flush()
                    res = vision.ocr(tmp_img.name, feature="DOCUMENT_TEXT_DETECTION")
                    if res.get("status") == "ok" and res.get("text"):
                        vision_pages.append(res["text"].strip())
            if vision_pages:
                ocr_pages = vision_pages
                method_used = "ocr_google_vision"
        except Exception as exc:
            logger.debug("Fallback Google Vision OCR dilewati: %s", exc)

    return ocr_pages, method_used


def _is_address_or_contact_line(line: str) -> bool:
    """Mendeteksi apakah suatu baris merupakan alamat jalan, email, telepon, atau catatan kaki kantor."""
    upper = line.upper().strip()
    contact_prefixes = (
        "JL.",
        "JL ",
        "JALAN ",
        "GEDUNG ",
        "LANTAI ",
        "LT.",
        "E-MAIL",
        "EMAIL",
        "TELP",
        "TELEPON",
        "FAX",
        "FAKS",
        "WEBSITE",
        "HTTP://",
        "HTTPS://",
        "WWW.",
        "OFFICE:",
        "KODE POS",
        "KOTAK POS",
    )
    if any(upper.startswith(p) for p in contact_prefixes):
        return True
    if "@" in line and ("GMAIL." in upper or ".GO.ID" in upper or ".OR.ID" in upper or ".COM" in upper):
        return True
    return False


def _normalize_nomor_surat(raw_no: str) -> str:
    """Membersihkan spasi pecah akibat scanner di sekitar garis miring '/' pada nomor surat."""
    cleaned = re.sub(r"\s*/\s*", "/", raw_no.strip())
    # Perbaiki angka Romawi bulan yang terpecah spasi di antara slash, misal '/X I/' -> '/XI/'
    cleaned = re.sub(r"/([XVI])\s+([XVI]+)(?=/|$)", r"/\1\2", cleaned)
    return cleaned


def parse_letter_metadata_from_text(text: str) -> Dict[str, Any]:
    """
    Mengekstrak Sovereign Metadata dari teks verbatim naskah dinas / lembar disposisi
    menggunakan pemisahan Arketipe & Zona Anatomi Surat (Kop, Batang Tubuh, Penandatangan, Tembusan).
    """
    meta: Dict[str, Any] = {
        "arketipe_dokumen": "SURAT_DINAS_MASUK",
        "nomor_surat": None,
        "nomor_agenda_disposisi": None,
        "kode_klasifikasi": None,
        "tanggal_surat": None,
        "tanggal_diterima": None,
        "sifat_surat": None,
        "lampiran_keterangan": None,
        "perihal": None,
        "pengirim_terdeteksi": None,
        "tujuan_surat": None,
        "penandatangan": None,
        "tembusan": [],
        "unit_tujuan_terdeteksi": None,
        "unit_tujuan_list_terdeteksi": [],
    }

    if not text or not text.strip():
        return meta

    clean_text = text.strip()
    upper_all = clean_text.upper()

    # 0. Deteksi Arketipe Dokumen (Lembar Disposisi vs Nota Dinas vs Surat Dinas Masuk)
    if "LEMBAR DISPOSISI" in upper_all or ("SURAT DARI" in upper_all and "NO. AGENDA" in upper_all):
        meta["arketipe_dokumen"] = "LEMBAR_DISPOSISI"
    elif "NOTA DINAS" in upper_all and ("DARI" in upper_all and "YTH" in upper_all):
        meta["arketipe_dokumen"] = "NOTA_DINAS_INTERNAL"

    # 1. Khusus Arketipe LEMBAR_DISPOSISI: ekstrak Surat dari, No. Agenda, No. Surat, Tgl. Surat
    if meta["arketipe_dokumen"] == "LEMBAR_DISPOSISI":
        dari_m = re.search(r"Surat\s+dari\s*[:\-]\s*([^\n\r]+)", clean_text, re.IGNORECASE)
        if dari_m:
            meta["pengirim_terdeteksi"] = dari_m.group(1).strip()

        agenda_m = re.search(r"No\.?\s*Agenda\s*[:\-]\s*([^\n\r]+)", clean_text, re.IGNORECASE)
        if agenda_m:
            meta["nomor_agenda_disposisi"] = agenda_m.group(1).strip()

        nosurat_m = re.search(
            r"No\.?\s*Surat\s*[:\-]\s*\n?\s*([^\n\r]+)",
            clean_text,
            re.IGNORECASE,
        )
        if nosurat_m:
            meta["nomor_surat"] = _normalize_nomor_surat(nosurat_m.group(1))

        diterima_m = re.search(r"Diterima\s+tgl\.?\s*[:\-]\s*([^\n\r]+)", clean_text, re.IGNORECASE)
        if diterima_m:
            meta["tanggal_diterima"] = diterima_m.group(1).strip()

        tglsurat_m = re.search(r"Tgl\.?\s*Surat\s*[:\-]\s*([^\n\r]+)", clean_text, re.IGNORECASE)
        if tglsurat_m:
            meta["tanggal_surat"] = tglsurat_m.group(1).strip()

    # 2. Nomor Surat Umum (mendukung 'Nomor : ...' atau 'No \n : ...' lintas baris)
    if not meta["nomor_surat"]:
        no_match = re.search(
            r"(?:^|\n)\s*(?:Nomor|Nornor|Nom0r|No\.?)\s*\n?\s*[:\-]\s*([^\n\r,]+)",
            clean_text,
            re.IGNORECASE,
        )
        if no_match:
            raw_no = _normalize_nomor_surat(no_match.group(1))
            meta["nomor_surat"] = raw_no

    if meta["nomor_surat"]:
        kode_match = re.search(r"\b([0-9]{3}(?:\.[0-9]+)*)\b", meta["nomor_surat"])
        if kode_match:
            meta["kode_klasifikasi"] = kode_match.group(1)

    # 3. Sifat Surat
    sifat_match = re.search(r"(?:Sifat|Slfat)\s*\n?\s*[:\-]\s*([^\n\r]+)", clean_text, re.IGNORECASE)
    if sifat_match:
        raw_sifat = sifat_match.group(1).strip().upper()
        if "RAHASIA" in raw_sifat:
            meta["sifat_surat"] = "RAHASIA"
        elif "KILAT" in raw_sifat or "SANGAT SEGERA" in raw_sifat:
            meta["sifat_surat"] = "KILAT"
        elif "PENTING" in raw_sifat or "SEGERA" in raw_sifat:
            meta["sifat_surat"] = "PENTING"
        elif "BIASA" in raw_sifat:
            meta["sifat_surat"] = "BIASA"
        else:
            meta["sifat_surat"] = raw_sifat

    # 4. Lampiran
    lamp_match = re.search(
        r"(?:Lampiran|Lampirar|Lamp\.?)\s*\n?\s*[:\-]\s*([^\n\r]+)",
        clean_text,
        re.IGNORECASE,
    )
    if lamp_match:
        meta["lampiran_keterangan"] = lamp_match.group(1).strip()

    # 5. Hal / Perihal (Berhenti ketat sebelum baris kosong ganda atau penanda Tujuan/Isi Surat)
    stop_lookahead = (
        r"(?:\n\s*\n|\n\s*(?:Kepada|Yth\.?|Yang\s+terhormat|Di\s|Dengan\s+hormat|"
        r"Bersama\s+ini|Menindaklanjuti|Sehubungan| Berdasarkan|Diteruskan\s+kepada|"
        r"Nomor|Sifat|Lampiran|Tanggal))"
    )
    hal_match = re.search(
        rf"(?:Hal|HaI|Perihal|PerihaI)\s*\n?\s*[:\-]\s*([^\n\r]+(?:\n(?!{stop_lookahead})[^\n\r]+)*)",
        clean_text,
        re.IGNORECASE,
    )
    if hal_match:
        raw_hal = hal_match.group(1).strip()
        # Potong bila masih ada frasa 'Yang terhormat' atau 'Kepada Yth' yang menempel di baris yang sama
        raw_hal = re.split(
            r"\b(?:Yang\s+terhormat|Kepada\s+Yth|Diteruskan\s+kepada)\b",
            raw_hal,
            maxsplit=1,
            flags=re.IGNORECASE,
        )[0]
        clean_hal = " ".join(raw_hal.split())
        meta["perihal"] = clean_hal[:300]

    # 6. Tanggal Surat (Baku & Singkatan Bulan Indonesia)
    if not meta["tanggal_surat"]:
        bulan_id = (
            "Januari|Februari|Pebruari|Maret|April|Mei|Juni|"
            "Juli|Agustus|September|Sep|Oktober|Okt|November|Nopember|Nov|Desember|Des"
        )
        tgl_match = re.search(
            rf"(?:[A-Za-z\s\.]+,\s*)?([0-9]{{1,2}}\s+(?:{bulan_id})\s+[0-9]{{4}})",
            clean_text,
            re.IGNORECASE,
        )
        if tgl_match:
            meta["tanggal_surat"] = " ".join(tgl_match.group(1).split())

    # 7. Tujuan Surat (Yang terhormat / Kepada Yth.)
    tujuan_m = re.search(
        r"(?:Yang\s+terhormat|Kepada\s+Yth\.?|Yth\.?)\s*\n?([^\n\r]+(?:\n[^\n\r]+){0,2})",
        clean_text,
        re.IGNORECASE,
    )
    if tujuan_m:
        tujuan_lines = [
            ln.strip()
            for ln in tujuan_m.group(1).splitlines()
            if ln.strip() and not re.match(r"^(?:Bersama\s+ini|Dengan\s+hormat|Menindaklanjuti)", ln.strip(), re.I)
        ]
        if tujuan_lines:
            meta["tujuan_surat"] = " / ".join(tujuan_lines[:3])

    # 8. Zona Kop Atas: Deteksi Instansi Pengirim (Bebas dari alamat/email/footer)
    raw_lines = [ln.strip() for ln in clean_text.splitlines() if len(ln.strip()) > 2]
    if not meta["pengirim_terdeteksi"]:
        if meta["arketipe_dokumen"] == "NOTA_DINAS_INTERNAL":
            dari_nd = re.search(r"Dari\s*[:\-]\s*([^\n\r]+)", clean_text, re.IGNORECASE)
            if dari_nd:
                meta["pengirim_terdeteksi"] = dari_nd.group(1).strip()

    if not meta["pengirim_terdeteksi"]:
        # Hanya periksa baris-baris di Zona Kop Atas (sebelum munculnya Nomor/Perihal/Yang terhormat)
        header_candidates: List[str] = []
        for ln in raw_lines[:10]:
            if re.match(r"^(?:No\.?|Nomor|Perihal|Hal|Sifat|Lampiran|Yang\s+terhormat|Kepada)\b", ln, re.I):
                break
            if _is_address_or_contact_line(ln):
                continue
            header_candidates.append(ln)

        instansi_keywords = (
            "PEMERINTAH",
            "KEMENTERIAN",
            "KOMITE",
            "MECHANISM",
            "GUBERNUR",
            "BUPATI",
            "WALI KOTA",
            "WALIKOTA",
            "BAPPEDA",
            "DINAS",
            "SEKRETARIAT",
            "BADAN",
            "DIREKTORAT",
            "DEWAN",
            "INSPEKTORAT",
            "LEMBAGA",
            "KOMISI",
            "MAHKAMAH",
            "KEJAKSAAN",
            "KEPOLISIAN",
            "UNIVERSITAS",
            "INSTITUT",
            "ASOSIASI",
        )
        detected_headers: List[str] = []
        for ln in header_candidates:
            up = ln.upper()
            if any(kw in up for kw in instansi_keywords):
                detected_headers.append(ln)
                if len(detected_headers) >= 2:
                    break
        if detected_headers:
            meta["pengirim_terdeteksi"] = " - ".join(detected_headers)
        elif header_candidates:
            meta["pengirim_terdeteksi"] = header_candidates[0]

    # 9. Zona Kaki Surat: Deteksi Pejabat Penandatangan & Tembusan
    tembusan_m = re.search(
        r"Tembusan\s*[:\-]?\s*\n([\s\S]+?)(?=\n\s*---|\n\s*Dokumen ini telah ditandatangani|\n\s*\n\s*(?:Lampiran|LAMPIRAN)\b|\Z)",
        clean_text,
        re.IGNORECASE,
    )
    if tembusan_m:
        raw_tembusan_lines = [
            re.sub(r"^\s*(?:[0-9]+\.|[-•*])\s*", "", ln.strip())
            for ln in tembusan_m.group(1).splitlines()
            if ln.strip()
        ]
        # Hentikan jika menyentuh blok halaman/footer kosong atau penutup elektronik
        meta["tembusan"] = [
            ln for ln in raw_tembusan_lines
            if ln and not re.match(r"^(?:[0-9]+|---)$", ln)
            and "balai besar sertifikasi" not in ln.lower()
            and "qr code" not in ln.lower()
        ]

    # Cari blok penandatangan di paruh bawah dokumen (sebelum Tembusan / Office:)
    bottom_section = clean_text
    if "Tembusan" in clean_text:
        bottom_section = clean_text.split("Tembusan")[0]
    elif "Office:" in clean_text:
        bottom_section = clean_text.split("Office:")[0]

    bottom_lines = [
        ln.strip()
        for ln in bottom_section.splitlines()
        if ln.strip() and not _is_address_or_contact_line(ln.strip())
    ]
    if len(bottom_lines) >= 2:
        tail = bottom_lines[-4:]
        # Filter kalimat penutup surat ("Atas perhatian...", "Demikian...")
        sig_lines = [
            ln for ln in tail
            if not any(
                w in ln.lower()
                for w in ("atas perhatian", "terima kasih", "demikian", "hormat kami", "mohon kiranya")
            )
            and len(ln) < 90
        ]
        if sig_lines:
            meta["penandatangan"] = " — ".join(sig_lines[-2:])

    # 10. Deteksi Unit Tujuan di Ditjen Bina Bangda (dukung multi-unit tanpa bias urutan if/elif)
    unit_patterns = [
        (
            "SETDITJEN",
            r"(?:\bSEKRETARIS\s+DIREKTORAT\s+JENDERAL\s+BINA\s+PEMBANGUNAN\s+DAERAH\b|\bSEKRETARIAT\s+(?:DITJEN|DIREKTORAT\s+JENDERAL)\s+BINA\s+PEMBANGUNAN\s+DAERAH\b|\bSETDITJEN\b)",
        ),
        (
            "DIT_PEIPD",
            r"(?:\bPEIPD\b|PERENCANAAN,\s*EVALUASI\s+DAN\s+INFORMASI\s+PEMBANGUNAN\s+DAERAH)",
        ),
        (
            "DIT_SUPD_I",
            r"(?:\bSUPD\s+I\b|URUSAN\s+PEMERINTAHAN\s+DAERAH\s+I\b)",
        ),
        (
            "DIT_SUPD_II",
            r"(?:\bSUPD\s+II\b|URUSAN\s+PEMERINTAHAN\s+DAERAH\s+II\b)",
        ),
        (
            "DIT_SUPD_III",
            r"(?:\bSUPD\s+III\b|URUSAN\s+PEMERINTAHAN\s+DAERAH\s+III\b)",
        ),
        (
            "DIT_SUPD_IV",
            r"(?:\bSUPD\s+IV\b|URUSAN\s+PEMERINTAHAN\s+DAERAH\s+IV\b)",
        ),
    ]
    detected_units: List[str] = [
        code for code, pattern in unit_patterns if re.search(pattern, upper_all)
    ]
    meta["unit_tujuan_list_terdeteksi"] = detected_units
    if len(detected_units) == 1:
        meta["unit_tujuan_terdeteksi"] = detected_units[0]
    elif len(detected_units) > 1:
        # Untuk surat lintas-direktorat di Bangda, koordinator default adalah SETDITJEN
        meta["unit_tujuan_terdeteksi"] = "SETDITJEN"

    return meta


def extract_pdf_and_parse_metadata(
    pdf_path: str | Path,
    max_pages: int = 5,
) -> Dict[str, Any]:
    """
    Transformasi Fisik-ke-Digital Verbatim & Ekstraksi Sovereign Metadata:
    1. Mengekstrak teks verbatim menggunakan urutan koordinat geometris (y0, x0) PyMuPDF.
    2. Bila PDF adalah scan gambar murni (tanpa layer teks), menjalankan Auto-Deskew OSD + OCR.
    3. Menghitung SHA-256 sumber dan skor retensi verbatim.
    4. Mem-parse metadata surat secara presisi dari naskah verbatim.
    """
    path_obj = Path(pdf_path)
    if not path_obj.is_file():
        return {
            "success": False,
            "error": f"Berkas tidak ditemukan: {pdf_path}",
        }

    import fitz

    source_sha256 = _compute_sha256(path_obj)
    file_size_bytes = path_obj.stat().st_size

    try:
        with fitz.open(str(path_obj)) as doc:
            num_pages = len(doc)
            pdf_meta = dict(doc.metadata or {})
    except Exception as exc:
        return {
            "success": False,
            "error": f"Gagal membuka berkas PDF: {exc}",
        }

    # Tier 0: Ekstraksi Verbatim Geometris (y0, x0) dengan PyMuPDF
    verbatim_pages, raw_native_stream = _extract_geometric_verbatim_pages(path_obj, max_pages=max_pages)
    verbatim_text = "\n\n---\n\n".join(verbatim_pages).strip()
    method = "pymupdf_geometric_verbatim"

    word_count = len(verbatim_text.split())
    is_scanned_pdf = word_count < 15

    # Tier 1: Bila PDF adalah scan gambar murni (raster tanpa font/teks), jalankan OCR Verbatim
    if is_scanned_pdf:
        logger.info(
            "Berkas '%s' terdeteksi sebagai PDF scan raster (%d kata). Menjalankan Auto-Deskew + OCR Verbatim...",
            path_obj.name,
            word_count,
        )
        ocr_pages, ocr_method = _ocr_pdf_pages(path_obj, max_pages=min(max_pages, 3))
        if ocr_pages:
            verbatim_pages = ocr_pages
            verbatim_text = "\n\n---\n\n".join(ocr_pages).strip()
            method = ocr_method

    retention_pct = _compute_verbatim_retention(raw_native_stream, verbatim_text) if not is_scanned_pdf else 100.0
    metadata_heuristics = parse_letter_metadata_from_text(verbatim_text)

    # Susun dokumen Digital Twin Markdown ber-frontmatter standar UU 23/2014
    verbatim_markdown = (
        f"---\n"
        f"standar_transformasi: ULA Verbatim Digital Twin v2.0\n"
        f"source_sha256: {source_sha256}\n"
        f"verbatim_retention_pct: {retention_pct}%\n"
        f"metode_ekstraksi: {method}\n"
        f"arketipe_dokumen: {metadata_heuristics.get('arketipe_dokumen')}\n"
        f"nomor_surat: {metadata_heuristics.get('nomor_surat') or '-'}\n"
        f"tanggal_surat: {metadata_heuristics.get('tanggal_surat') or '-'}\n"
        f"pengirim: {metadata_heuristics.get('pengirim_terdeteksi') or '-'}\n"
        f"perihal: {metadata_heuristics.get('perihal') or '-'}\n"
        f"penandatangan: {metadata_heuristics.get('penandatangan') or '-'}\n"
        f"---\n\n"
        f"{verbatim_text}\n"
    )

    return {
        "success": True,
        "file_path": str(path_obj),
        "file_size_bytes": file_size_bytes,
        "source_sha256": source_sha256,
        "verbatim_retention_pct": retention_pct,
        "total_pages": num_pages,
        "is_scanned_pdf": is_scanned_pdf,
        "method": method,
        "pdf_info": pdf_meta,
        "metadata_heuristics": metadata_heuristics,
        "verbatim_full_text": verbatim_text,
        "verbatim_markdown": verbatim_markdown,
        "text_preview": verbatim_text[:1200] if verbatim_text else "",
    }


def archive_and_compress_ula_pdf(
    source_pdf_path: str | Path,
    intake_id: str,
    max_size_mb: float = 2.0,
    verbatim_markdown: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Menyalin berkas PDF dari folder unggahan sementara ke repositori arsip permanen ULA,
    menyimpan salinan Digital Twin Verbatim (`.verbatim.md`), dan mengompres PDF bila > 2 MB.
    """
    src = Path(source_pdf_path)
    if not src.is_file():
        return {"success": False, "error": f"File sumber tidak ditemukan: {source_pdf_path}"}

    now_year = str(datetime.now(timezone.utc).year)
    target_dir = _ULA_ARCHIVE_ROOT / now_year
    target_dir.mkdir(parents=True, exist_ok=True)

    safe_id = re.sub(r"[^A-Za-z0-9_\-]", "_", intake_id)
    archived_path = target_dir / f"{safe_id}.pdf"
    verbatim_md_path = target_dir / f"{safe_id}.verbatim.md"

    orig_bytes = src.stat().st_size
    compressed = False

    if orig_bytes > int(max_size_mb * 1024 * 1024):
        try:
            from shared.office.pdf_handler import compress_pdf

            comp_res = compress_pdf(
                file_path=str(src),
                output_path=str(archived_path),
                target_size_mb=max_size_mb,
            )
            if comp_res.get("success") and archived_path.is_file():
                compressed = True
            else:
                shutil.copy2(src, archived_path)
        except Exception as exc:
            logger.warning("Kompresi PDF ULA gagal, menyalin berkas asli: %s", exc)
            shutil.copy2(src, archived_path)
    else:
        if src.resolve() != archived_path.resolve():
            shutil.copy2(src, archived_path)

    if verbatim_markdown:
        try:
            verbatim_md_path.write_text(verbatim_markdown, encoding="utf-8")
        except Exception as exc:
            logger.warning("Gagal menyimpan berkas pendamping verbatim markdown: %s", exc)

    final_bytes = archived_path.stat().st_size if archived_path.is_file() else orig_bytes
    return {
        "success": True,
        "archived_path": str(archived_path),
        "verbatim_md_path": str(verbatim_md_path) if verbatim_md_path.is_file() else None,
        "original_bytes": orig_bytes,
        "archived_bytes": final_bytes,
        "compressed": compressed,
    }
