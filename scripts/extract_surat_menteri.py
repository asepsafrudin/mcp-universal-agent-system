#!/usr/bin/env python3
"""Pipeline Ekstraksi Berkas Surat Menteri ke Database PostgreSQL & SQLite.

Hierarki Ekstraksi:
1. Tier 1: PyMuPDF (fitz) - Ekstraksi teks digital native PDF (0-cost & cepat).
2. Tier 2: Model Visi Utama (Google Cloud Vision / OpenAI Vision / EasyOCR) bila pindaian/scan.
3. Tier 3: RunPod OCR - Alternatif terakhir (last resort fallback) jika visi lainnya gagal.
4. Tier 4: LLM Semantic Parsing (OpenAI gpt-4o-mini) -> Ekstraksi Entitas & Intisari.
5. Injeksi & Upsert ke PostgreSQL (tabel: surat_menteri_documents) + Ekspor Mirror SQLite.

Penggunaan:
    python3 scripts/extract_surat_menteri.py --year 2020 --limit 3    # Uji coba 3 berkas 2020
    python3 scripts/extract_surat_menteri.py --year 2020              # Batch tahun 2020
    python3 scripts/extract_surat_menteri.py                          # Seluruh tahun (2020-2026)
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import io
import json
import os
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import fitz  # PyMuPDF
import psycopg2
from dotenv import dotenv_values
from google.cloud import vision
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from openai import OpenAI

# Konstanta Path
MCP_ROOT = Path(__file__).resolve().parents[1]
STORAGE = Path(os.getenv("MCP_STORAGE_DIR", MCP_ROOT / "storage"))
CACHE_DIR = STORAGE / "admin_data" / "surat_menteri"
PDF_DIR = CACHE_DIR / "files"
SQLITE_DB_PATH = STORAGE / "admin_data" / "surat_menteri.db"

CREDENTIALS_SA = MCP_ROOT / "config/credentials/google/asepsafrudin/sa-new-mcp-unified.json"
INVENTORY_FILE = STORAGE / "admin_data" / "surat_menteri_inventory.json"
SURAT_MENTERI_FOLDER_ID = "1f6L6jxw3MZGhhlCLc5VouX6Rj-AWraDH"


def log(msg: str) -> None:
    timestamp = dt.datetime.now().strftime("%H:%M:%S")
    print(f"[{timestamp}] {msg}", flush=True)


def load_env_configs() -> Dict[str, str]:
    configs = {}
    for fname in [".env.core", ".env.ai", ".env.cloud", ".env.workspace"]:
        fpath = MCP_ROOT / "config" / "env" / fname
        if fpath.exists():
            configs.update(dotenv_values(str(fpath)))
    return configs


def get_pg_connection(env_cfg: Dict[str, str]):
    return psycopg2.connect(
        host=env_cfg.get("POSTGRES_HOST", "localhost"),
        port=int(env_cfg.get("POSTGRES_PORT", 5433)),
        dbname=env_cfg.get("POSTGRES_DB", "mcp_knowledge"),
        user=env_cfg.get("POSTGRES_USER", "mcp_user"),
        password=env_cfg.get("POSTGRES_PASSWORD"),
    )


def get_gdrive_service():
    creds = Credentials.from_service_account_file(
        str(CREDENTIALS_SA),
        scopes=["https://www.googleapis.com/auth/drive.readonly"],
    )
    return build("drive", "v3", credentials=creds)


def ensure_pdf(service, file_id: str, dest_path: Path) -> Tuple[int, str]:
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    if not dest_path.exists() or dest_path.stat().st_size == 0:
        log(f"  Mengunduh dari Google Drive (ID: {file_id})...")
        data = service.files().get_media(fileId=file_id).execute()
        dest_path.write_bytes(data)
    
    file_bytes = dest_path.read_bytes()
    file_size = len(file_bytes)
    file_hash = hashlib.sha256(file_bytes).hexdigest()
    return file_size, file_hash


def extract_native_text(pdf_path: Path, max_pages: int = 5) -> Tuple[str, int]:
    doc = fitz.open(pdf_path)
    page_count = doc.page_count
    extracted_text = []
    for i in range(min(page_count, max_pages)):
        page_text = doc[i].get_text()
        if page_text:
            extracted_text.append(page_text.strip())
    doc.close()
    full_text = "\n\n".join(extracted_text).strip()
    return full_text, page_count


def ocr_google_vision(pdf_path: Path, max_pages: int = 3) -> str:
    log("  [Tier 2A] Menjalankan OCR Google Cloud Vision...")
    client = vision.ImageAnnotatorClient.from_service_account_json(str(CREDENTIALS_SA))
    doc = fitz.open(pdf_path)
    texts = []
    try:
        for i in range(min(doc.page_count, max_pages)):
            page = doc[i]
            pix = page.get_pixmap(dpi=150)
            img_bytes = pix.tobytes("png")
            image = vision.Image(content=img_bytes)
            response = client.document_text_detection(image=image)
            if response.full_text_annotation and response.full_text_annotation.text:
                texts.append(response.full_text_annotation.text.strip())
    finally:
        doc.close()
    return "\n\n".join(texts).strip()


def get_llm_client(env_cfg: Dict[str, str]) -> Tuple[OpenAI, str]:
    """Mengembalikan LLM client prioritas (Groq Tier 1 -> OpenRouter -> OpenAI)."""
    groq_key = env_cfg.get("GROQ_API_KEY")
    if groq_key:
        model = env_cfg.get("GROQ_MODEL", "openai/gpt-oss-120b")
        client = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=groq_key)
        return client, model

    openrouter_key = env_cfg.get("OPENROUTER_API_KEY")
    if openrouter_key:
        model = env_cfg.get("OPENROUTER_DEFAULT_MODEL", "openai/gpt-4o-mini")
        client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=openrouter_key)
        return client, model

    openai_key = env_cfg.get("OPENAI_API_KEY")
    client = OpenAI(api_key=openai_key)
    return client, "gpt-4o-mini"
    log("  [Tier 2B] Menjalankan OCR OpenAI Vision...")
    doc = fitz.open(pdf_path)
    texts = []
    try:
        for i in range(min(doc.page_count, max_pages)):
            pix = doc[i].get_pixmap(dpi=150)
            b64_img = base64.b64encode(pix.tobytes("png")).decode("utf-8")
            resp = openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": "Salin verbatim seluruh teks dalam dokumen resmi ini secara lengkap tanpa rangkuman:"},
                            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64_img}"}},
                        ],
                    }
                ],
                temperature=0.1,
            )
            content = resp.choices[0].message.content or ""
            if content:
                texts.append(content.strip())
    finally:
        doc.close()
    return "\n\n".join(texts).strip()


def ocr_runpod_fallback(pdf_path: Path, env_cfg: Dict[str, str]) -> str:
    log("  [Tier 3] Panggilan RunPod OCR (Last Resort Fallback)...")
    endpoint_id = env_cfg.get("RUNPOD_OCR_ENDPOINT_ID") or env_cfg.get("RUNPOD_ENDPOINT_ID")
    api_key = env_cfg.get("RUNPOD_API_KEY")
    if not endpoint_id or not api_key:
        log("  RunPod endpoint/API key tidak terdefinisi, lewati fallback RunPod.")
        return ""
    try:
        import httpx
        doc = fitz.open(pdf_path)
        pix = doc[0].get_pixmap(dpi=150)
        b64_img = base64.b64encode(pix.tobytes("png")).decode("utf-8")
        doc.close()
        
        url = f"https://api.runpod.ai/v2/{endpoint_id}/runsync"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        payload = {"input": {"image": b64_img}}
        
        res = httpx.post(url, headers=headers, json=payload, timeout=60.0)
        data = res.json()
        output = data.get("output", {})
        if isinstance(output, dict):
            return output.get("text", "") or output.get("ocr_text", "")
        elif isinstance(output, str):
            return output
    except Exception as e:
        log(f"  Error pada RunPod OCR fallback: {e}")
    return ""


def extract_document_text(pdf_path: Path, openai_client: OpenAI, env_cfg: Dict[str, str]) -> Tuple[str, str, int]:
    # 1. Tier 1: Digital Native via PyMuPDF
    raw_text, page_count = extract_native_text(pdf_path)
    words = re.findall(r"\w+", raw_text)
    if len(words) >= 60:
        return raw_text, "native_pymupdf", page_count
    
    log(f"  Teks digital minim ({len(words)} kata). Mengaktifkan hierarki Vision...")
    
    # 2. Tier 2A: Google Cloud Vision
    try:
        gvision_text = ocr_google_vision(pdf_path)
        if len(re.findall(r"\w+", gvision_text)) >= 40:
            return gvision_text, "google_cloud_vision", page_count
    except Exception as e:
        log(f"  Google Cloud Vision gagal/terkendala: {e}")
        
    # 3. Tier 2B: OpenAI Vision
    try:
        openai_text = ocr_openai_vision(openai_client, pdf_path)
        if len(re.findall(r"\w+", openai_text)) >= 40:
            return openai_text, "openai_vision", page_count
    except Exception as e:
        log(f"  OpenAI Vision gagal/terkendala: {e}")
        
    # 4. Tier 3: RunPod OCR (Last Resort)
    try:
        runpod_text = ocr_runpod_fallback(pdf_path, env_cfg)
        if len(re.findall(r"\w+", runpod_text)) >= 20:
            return runpod_text, "runpod_ocr", page_count
    except Exception as e:
        log(f"  RunPod OCR fallback gagal: {e}")
        
    return raw_text, "fallback_unextracted", page_count


def parse_semantic_metadata(llm_client: OpenAI, llm_model: str, file_name: str, raw_text: str, subfolder_tahun: int) -> Dict[str, Any]:
    prompt = f"""Anda adalah AI Legal Analyst dan Ahli Tata Persuratan Kementerian Dalam Negeri RI.
Tugas Anda adalah mengekstrak atribut naskah dinas resmi secara akurat dari teks berkas berikut.

NAMA FILE: {file_name}
TAHUN SUBFOLDER: {subfolder_tahun}
TEKS DOKUMEN:
\"\"\"
{raw_text[:4000]}
\"\"\"

Kembalikan output murni format JSON (tanpa markdown blok atau pembungkus lain) dengan skema berikut:
{{
  "nomor_surat": "string nomor resmi surat/SE (misal: 440/2973/SJ) atau null jika tidak ada",
  "tanggal_surat": "YYYY-MM-DD atau null jika tidak terdeteksi",
  "sifat": "Biasa / Penting / Segera / Amat Segera / Rahasia",
  "lampiran": "Keterangan lampiran atau '-'",
  "hal": "Perihal surat yang jelas dan formal (bahasa Indonesia baku)",
  "pengirim": "Nama instansi/pejabat pengirim (misal: Menteri Dalam Negeri, Direktur Jenderal Bina Pembangunan Daerah)",
  "jabatan_penandatangan": "Jabatan penandatangan (misal: Menteri Dalam Negeri, Direktur Jenderal, Sekretaris Ditjen)",
  "penerima": "Pihak yang dituju (misal: Para Gubernur, Para Bupati/Wali Kota, Kepala OPD)",
  "tembusan": ["daftar tembusan sebagai array string"],
  "target_wilayah": ["daftar nama provinsi/kabupaten/kota terkait jika spesifik daerah tertentu, atau array kosong jika nasional"],
  "kategori_naskah": "Surat Dinas / Surat Edaran / Rekomendasi / Tanggapan / Ralat / Nota Dinas",
  "urusan_sektoral": "Kategori urusan: Tata Ruang / Kependudukan & GDPK / Stunting & Kesehatan / Kemiskinan Ekstrem & Bansos / Ketenagakerjaan / Transmigrasi / SPBE & SIPD / Kebencanaan & Banjir / Koperasi & UMKM / Umum",
  "intisari_kebijakan": "Ringkasan eksekutif 1-2 paragraf padat tentang isi pokok surat, arahan, dan tindak lanjut yang diminta kepada daerah",
  "poin_instruksi": ["Poin arahan konkret 1", "Poin arahan konkret 2", "dst"],
  "confidence_score": 0.95
}}
"""
    try:
        resp = llm_client.chat.completions.create(
            model=llm_model,
            messages=[
                {"role": "system", "content": "Kembalikan output JSON murni tanpa markdown triple-backticks."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            response_format={"type": "json_object"},
        )
        content = resp.choices[0].message.content or "{}"
        data = json.loads(content)
        if isinstance(data, list):
            data = data[0] if data and isinstance(data[0], dict) else {}
        if not isinstance(data, dict):
            data = {}
        return data
    except Exception as e:
        log(f"  Error pada LLM Semantic Parsing: {e}")
        # Fallback heuristic
        clean_hal = re.sub(r"\.pdf$", "", file_name, flags=re.IGNORECASE)
        return {
            "nomor_surat": None,
            "tanggal_surat": None,
            "sifat": "Biasa",
            "lampiran": "-",
            "hal": clean_hal,
            "pengirim": "Kementerian Dalam Negeri RI",
            "jabatan_penandatangan": "Menteri Dalam Negeri / Pejabat Terkait",
            "penerima": "Pemerintah Daerah",
            "tembusan": [],
            "target_wilayah": [],
            "kategori_naskah": "Surat Dinas",
            "urusan_sektoral": "Umum",
            "intisari_kebijakan": f"Dokumen surat kebijakan {clean_hal}.",
            "poin_instruksi": [],
            "confidence_score": 0.5,
        }


def clean_nomor(nomor: Optional[str]) -> Optional[str]:
    if not nomor:
        return None
    val = re.sub(r"\s+", " ", str(nomor)).strip().rstrip(".")
    val = re.sub(r"^NOMOR\s+", "", val, flags=re.IGNORECASE)
    return val


def upsert_postgresql(conn, doc_data: Dict[str, Any]) -> None:
    query = """
    INSERT INTO surat_menteri_documents (
        gdrive_id, file_name, file_hash, file_size_bytes, gdrive_link, subfolder_tahun,
        nomor_surat, nomor_surat_clean, tanggal_surat, sifat, lampiran, hal,
        pengirim, jabatan_penandatangan, penerima, tembusan, target_wilayah,
        kategori_naskah, urusan_sektoral, intisari_kebijakan, poin_instruksi,
        raw_text, jumlah_halaman, extraction_method, confidence_score, status_verifikasi,
        updated_at
    ) VALUES (
        %(gdrive_id)s, %(file_name)s, %(file_hash)s, %(file_size_bytes)s, %(gdrive_link)s, %(subfolder_tahun)s,
        %(nomor_surat)s, %(nomor_surat_clean)s, %(tanggal_surat)s, %(sifat)s, %(lampiran)s, %(hal)s,
        %(pengirim)s, %(jabatan_penandatangan)s, %(penerima)s, %(tembusan)s, %(target_wilayah)s,
        %(kategori_naskah)s, %(urusan_sektoral)s, %(intisari_kebijakan)s, %(poin_instruksi)s,
        %(raw_text)s, %(jumlah_halaman)s, %(extraction_method)s, %(confidence_score)s, %(status_verifikasi)s,
        NOW()
    )
    ON CONFLICT (gdrive_id) DO UPDATE SET
        file_name = EXCLUDED.file_name,
        file_hash = EXCLUDED.file_hash,
        file_size_bytes = EXCLUDED.file_size_bytes,
        nomor_surat = EXCLUDED.nomor_surat,
        nomor_surat_clean = EXCLUDED.nomor_surat_clean,
        tanggal_surat = EXCLUDED.tanggal_surat,
        sifat = EXCLUDED.sifat,
        lampiran = EXCLUDED.lampiran,
        hal = EXCLUDED.hal,
        pengirim = EXCLUDED.pengirim,
        jabatan_penandatangan = EXCLUDED.jabatan_penandatangan,
        penerima = EXCLUDED.penerima,
        tembusan = EXCLUDED.tembusan,
        target_wilayah = EXCLUDED.target_wilayah,
        kategori_naskah = EXCLUDED.kategori_naskah,
        urusan_sektoral = EXCLUDED.urusan_sektoral,
        intisari_kebijakan = EXCLUDED.intisari_kebijakan,
        poin_instruksi = EXCLUDED.poin_instruksi,
        raw_text = EXCLUDED.raw_text,
        jumlah_halaman = EXCLUDED.jumlah_halaman,
        extraction_method = EXCLUDED.extraction_method,
        confidence_score = EXCLUDED.confidence_score,
        updated_at = NOW();
    """
    cur = conn.cursor()
    cur.execute(query, doc_data)
    conn.commit()
    cur.close()


def sync_to_sqlite(pg_conn, sqlite_path: Path) -> int:
    sqlite_path.parent.mkdir(parents=True, exist_ok=True)
    s_conn = sqlite3.connect(str(sqlite_path))
    s_cur = s_conn.cursor()

    s_cur.execute("""
    CREATE TABLE IF NOT EXISTS surat_menteri_documents (
        id TEXT PRIMARY KEY,
        gdrive_id TEXT UNIQUE NOT NULL,
        file_name TEXT NOT NULL,
        file_hash TEXT NOT NULL,
        file_size_bytes INTEGER,
        gdrive_link TEXT NOT NULL,
        subfolder_tahun INTEGER NOT NULL,
        nomor_surat TEXT,
        nomor_surat_clean TEXT,
        tanggal_surat TEXT,
        sifat TEXT,
        lampiran TEXT,
        hal TEXT NOT NULL,
        pengirim TEXT,
        jabatan_penandatangan TEXT,
        penerima TEXT,
        tembusan TEXT,
        target_wilayah TEXT,
        kategori_naskah TEXT,
        urusan_sektoral TEXT,
        intisari_kebijakan TEXT NOT NULL,
        poin_instruksi TEXT,
        raw_text TEXT,
        jumlah_halaman INTEGER,
        extraction_method TEXT,
        confidence_score REAL,
        status_verifikasi TEXT,
        updated_at TEXT
    );
    """)

    pg_cur = pg_conn.cursor()
    pg_cur.execute("""
        SELECT id::text, gdrive_id, file_name, file_hash, file_size_bytes, gdrive_link, subfolder_tahun,
               nomor_surat, nomor_surat_clean, tanggal_surat::text, sifat, lampiran, hal,
               pengirim, jabatan_penandatangan, penerima, tembusan, target_wilayah,
               kategori_naskah, urusan_sektoral, intisari_kebijakan, poin_instruksi::text,
               raw_text, jumlah_halaman, extraction_method, confidence_score, status_verifikasi,
               updated_at::text
        FROM surat_menteri_documents;
    """)
    rows = pg_cur.fetchall()
    pg_cur.close()

    for r in rows:
        row_list = list(r)
        # Convert arrays to json string for sqlite
        row_list[16] = json.dumps(row_list[16], ensure_ascii=False) if row_list[16] else "[]"
        row_list[17] = json.dumps(row_list[17], ensure_ascii=False) if row_list[17] else "[]"
        
        s_cur.execute("""
            INSERT OR REPLACE INTO surat_menteri_documents (
                id, gdrive_id, file_name, file_hash, file_size_bytes, gdrive_link, subfolder_tahun,
                nomor_surat, nomor_surat_clean, tanggal_surat, sifat, lampiran, hal,
                pengirim, jabatan_penandatangan, penerima, tembusan, target_wilayah,
                kategori_naskah, urusan_sektoral, intisari_kebijakan, poin_instruksi,
                raw_text, jumlah_halaman, extraction_method, confidence_score, status_verifikasi,
                updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, row_list)

    s_conn.commit()
    count = s_cur.execute("SELECT count(*) FROM surat_menteri_documents").fetchone()[0]
    s_conn.close()
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description="Ekstraksi Berkas Surat Menteri ke SQL.")
    parser.add_argument("--year", type=int, default=None, help="Tahun subfolder yang diproses (2020, 2021, 2022, 2025, 2026).")
    parser.add_argument("--limit", type=int, default=None, help="Batas jumlah berkas yang diproses.")
    parser.add_argument("--file-id", type=str, default=None, help="ID berkas Google Drive spesifik.")
    parser.add_argument("--force", action="store_true", help="Paksa ekstraksi ulang meskipun sudah ada di DB.")
    args = parser.parse_args()

    env_cfg = load_env_configs()
    llm_client, llm_model = get_llm_client(env_cfg)
    log(f"Menggunakan LLM Provider: {llm_model}")
    openai_client = OpenAI(api_key=env_cfg.get("OPENAI_API_KEY"))
    gdrive_service = get_gdrive_service()
    pg_conn = get_pg_connection(env_cfg)

    # Muat inventaris berkas
    if not INVENTORY_FILE.exists():
        log(f"File inventaris {INVENTORY_FILE} tidak ditemukan!")
        return 1

    inv = json.loads(INVENTORY_FILE.read_text(encoding="utf-8"))
    subfolders = inv.get("subfolders", {})

    target_files = []
    for sf_year, sf_data in subfolders.items():
        year_int = int(sf_year)
        if args.year and year_int != args.year:
            continue
        for f in sf_data.get("files", []):
            if args.file_id and f.get("id") != args.file_id:
                continue
            target_files.append((year_int, f))

    if args.limit:
        target_files = target_files[: args.limit]

    log(f"Memulai proses ekstraksi untuk {len(target_files)} berkas...")

    # Cek berkas yang sudah ada di PostgreSQL
    cur = pg_conn.cursor()
    cur.execute("SELECT gdrive_id FROM surat_menteri_documents;")
    existing_ids = {row[0] for row in cur.fetchall()}
    cur.close()

    success_count = 0
    for idx, (year_int, f_info) in enumerate(target_files, 1):
        fid = f_info["id"]
        fname = f_info["name"]
        glink = f_info.get("webViewLink") or f"https://drive.google.com/file/d/{fid}/view?usp=drivesdk"

        log(f"\n[{idx}/{len(target_files)}] Memproses: {fname} (Tahun: {year_int})")
        if fid in existing_ids and not args.force:
            log("  Sudah ada di database PostgreSQL. Lewati (--force untuk ulang).")
            success_count += 1
            continue

        try:
            # 1. Download & Metadata Berkas
            pdf_path = PDF_DIR / f"{fid}_{fname}"
            fsize, fhash = ensure_pdf(gdrive_service, fid, pdf_path)

            # 2. Ekstraksi Teks (PyMuPDF -> Vision -> RunPod Last Resort)
            raw_text, method, page_count = extract_document_text(pdf_path, openai_client, env_cfg)
            log(f"  Metode ekstraksi: {method} | Halaman: {page_count} | Panjang teks: {len(raw_text)} chars")

            # 3. LLM Semantic Parsing
            log(f"  Menjalankan parsing semantik dengan LLM ({llm_model})...")
            semantic = parse_semantic_metadata(llm_client, llm_model, fname, raw_text, year_int)
            log(f"  Nomor Terdeteksi: {semantic.get('nomor_surat')} | Hal: {semantic.get('hal')[:60]}...")

            # 4. Injeksi ke PostgreSQL
            doc_record = {
                "gdrive_id": fid,
                "file_name": fname,
                "file_hash": fhash,
                "file_size_bytes": fsize,
                "gdrive_link": glink,
                "subfolder_tahun": year_int,
                "nomor_surat": semantic.get("nomor_surat"),
                "nomor_surat_clean": clean_nomor(semantic.get("nomor_surat")),
                "tanggal_surat": semantic.get("tanggal_surat") if semantic.get("tanggal_surat") else None,
                "sifat": semantic.get("sifat", "Biasa"),
                "lampiran": semantic.get("lampiran", "-"),
                "hal": semantic.get("hal", fname),
                "pengirim": semantic.get("pengirim"),
                "jabatan_penandatangan": semantic.get("jabatan_penandatangan"),
                "penerima": semantic.get("penerima"),
                "tembusan": semantic.get("tembusan", []),
                "target_wilayah": semantic.get("target_wilayah", []),
                "kategori_naskah": semantic.get("kategori_naskah", "Surat Dinas"),
                "urusan_sektoral": semantic.get("urusan_sektoral", "Umum"),
                "intisari_kebijakan": semantic.get("intisari_kebijakan", ""),
                "poin_instruksi": json.dumps(semantic.get("poin_instruksi", []), ensure_ascii=False),
                "raw_text": raw_text,
                "jumlah_halaman": page_count,
                "extraction_method": method,
                "confidence_score": float(semantic.get("confidence_score", 0.8)),
                "status_verifikasi": "auto",
            }
            upsert_postgresql(pg_conn, doc_record)
            log("  Berhasil disimpan ke PostgreSQL (surat_menteri_documents).")
            success_count += 1

        except Exception as e:
            log(f"  GAGAL memproses berkas {fname}: {e}")

    # Ekspor Mirror ke SQLite
    log("\nMenyinkronkan database mirror SQLite...")
    sqlite_count = sync_to_sqlite(pg_conn, SQLITE_DB_PATH)
    log(f"Selesai! Database SQLite: {SQLITE_DB_PATH} (Total: {sqlite_count} baris)")

    pg_conn.close()
    log(f"\nRingkasan Ekstraksi: {success_count}/{len(target_files)} berkas berhasil diproses.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
