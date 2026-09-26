#!/usr/bin/env python3
"""
scripts/batch_vectorize_srikandi.py — Batch Vektorisasi Penuh 265 Naskah & 395 Lampiran SRIKANDI
"""

import sys
import os
import json
import sqlite3
import hashlib
import urllib.request
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any

# Line buffering
sys.stdout.reconfigure(line_buffering=True)
sys.stderr.reconfigure(line_buffering=True)

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

try:
    import docx
except ImportError:
    docx = None

DB_PATH = Path('/home/aseps/MCP/storage/admin_data/srikandi_korespondensi.db')
LOG_FILE = Path('/home/aseps/MCP/storage/admin_data/batch_vectorize.log')
OLLAMA_URL = os.getenv('OLLAMA_URL', 'http://localhost:11434')
EMBEDDING_MODEL = 'nomic-embed-text'
NAMESPACE = 'srikandi_korespondensi'

def log(msg: str):
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as lf:
            lf.write(line + "\n")
    except Exception:
        pass

def extract_text_from_file(file_path: str) -> str:
    p = Path(file_path)
    if not p.exists():
        return ""
    
    text = ""
    ext = p.suffix.lower()
    
    if ext == '.pdf' and fitz:
        try:
            doc = fitz.open(str(p))
            for page in doc:
                text += page.get_text("text") + "\n"
        except Exception as e:
            text = f"[Error reading PDF: {e}]"
            
    elif ext in ['.docx', '.doc'] and docx:
        try:
            doc = docx.Document(str(p))
            for para in doc.paragraphs:
                if para.text.strip():
                    text += para.text + "\n"
            for tbl in doc.tables:
                for row in tbl.rows:
                    row_txt = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                    if row_txt:
                        text += row_txt + "\n"
        except Exception as e:
            text = f"[Error reading DOCX: {e}]"
            
    return text.strip()

def get_embedding(text: str) -> List[float]:
    clean_text = " ".join(text.split())[:2000]
    payload = json.dumps({
        "model": EMBEDDING_MODEL,
        "prompt": clean_text
    }).encode("utf-8")
    
    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/embeddings",
        data=payload,
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        res = json.loads(resp.read().decode("utf-8"))
        return res.get("embedding", [])

def init_vector_table(conn: sqlite3.Connection):
    cur = conn.cursor()
    cur.execute('''
        CREATE TABLE IF NOT EXISTS srikandi_vector_index (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nomor_naskah TEXT,
            perihal TEXT,
            tanggal_naskah TEXT,
            pengirim TEXT,
            filename TEXT,
            local_path TEXT,
            chunk_index INTEGER,
            chunk_text TEXT,
            embedding_json TEXT,
            namespace TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()

def run_batch():
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "w", encoding="utf-8") as lf:
        lf.write("=== SRIKANDI BATCH VECTORIZATION STARTED ===\n")
        
    log("=" * 65)
    log("🚀 MEMULAI BATCH VEKTORISASI PENUH NASKAH & LAMPIRAN SRIKANDI")
    log(f"📌 Model Embedding : {EMBEDDING_MODEL} (768 Dimensi)")
    log(f"🏷️ Namespace        : {NAMESPACE}")
    log(f"📁 Database Target  : {DB_PATH}")
    log("=" * 65)

    conn = sqlite3.connect(str(DB_PATH))
    init_vector_table(conn)
    cur = conn.cursor()
    
    # Reset existing index for clean full build
    cur.execute('DELETE FROM srikandi_vector_index WHERE namespace = ?', (NAMESPACE,))
    conn.commit()

    # 1. Ambil seluruh data surat
    cur.execute('SELECT id, nomor_naskah, perihal, pengirim, penerima, tanggal_naskah, status_disposisi, isi_ringkas, verifikator_json, linimasa_json FROM srikandi_surat')
    all_surat = cur.fetchall()
    log(f"📊 Ditemukan {len(all_surat)} Dokumen Surat Induk di SQLite.")

    # 2. Ambil seluruh data lampiran fisik di disk
    doc_base = Path('/home/aseps/MCP/storage/documents/srikandi/default')
    all_files = list(doc_base.glob('**/*.*'))
    all_files = [f for f in all_files if f.suffix.lower() in ['.pdf', '.docx', '.doc', '.xlsx']]
    log(f"📂 Ditemukan {len(all_files)} Berkas Lampiran Fisik di storage.")

    total_chunks_saved = 0
    start_time = datetime.now()

    # A. Vektorisasi Dokumen Induk (Metadata, Isi Ringkas, Verifikator, Linimasa)
    log("\n[FASE 1/2] 📝 Memvektorisasi 265 Metadata Surat & Linimasa Induk...")
    for idx, s in enumerate(all_surat, 1):
        s_id, nomor, perihal, pengirim, penerima, tgl, status, ringkasan, verif_json, lini_json = s
        
        # Parse verifikator list
        verif_text = ""
        try:
            verifs = json.loads(verif_json or "[]")
            verif_text = ", ".join([" - ".join(v) for v in verifs if v])
        except Exception:
            pass

        doc_summary = f"""[METADATA NASKAH SRIKANDI]
Nomor Naskah: {nomor}
Perihal: {perihal}
Tanggal: {tgl}
Pengirim/Asal: {pengirim}
Tujuan/Penerima: {penerima}
Status Disposisi: {status}
Verifikator/Pemeriksa: {verif_text}
Isi Ringkas: {ringkasan}
"""
        emb = get_embedding(doc_summary)
        cur.execute('''
            INSERT INTO srikandi_vector_index 
            (nomor_naskah, perihal, tanggal_naskah, pengirim, filename, local_path, chunk_index, chunk_text, embedding_json, namespace)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (nomor, perihal, tgl, pengirim, 'METADATA_INDUK', '', 0, doc_summary, json.dumps(emb), NAMESPACE))
        
        total_chunks_saved += 1
        if idx % 50 == 0 or idx == len(all_surat):
            log(f"   ⚡ Selesai memvektorisasi {idx}/{len(all_surat)} Surat Induk.")
            conn.commit()

    conn.commit()

    # B. Vektorisasi Berkas Lampiran Fisik (PDF & DOCX)
    log(f"\n[FASE 2/2] 📑 Mengekstrak & Memvektorisasi {len(all_files)} Berkas Lampiran...")
    for f_idx, fpath in enumerate(all_files, 1):
        folder_name = fpath.parent.name
        
        # Cari metadata terkait
        cur.execute('SELECT nomor_naskah, perihal, tanggal_naskah, pengirim, isi_ringkas FROM srikandi_surat WHERE nomor_naskah LIKE ? OR perihal LIKE ? LIMIT 1', 
                    (f"%{folder_name.split('_')[0]}%", f"%{folder_name.split('_')[0]}%"))
        meta = cur.fetchone()
        
        nomor = meta[0] if meta else folder_name.replace('_', '/')
        perihal = meta[1] if meta else folder_name
        tgl = meta[2] if meta else "-"
        pengirim = meta[3] if meta else "Ditjen Bina Bangda"
        ringkasan = meta[4] if meta else ""

        extracted = extract_text_from_file(str(fpath))
        
        # Split into chunks of ~1500 chars if long
        chunk_size = 1500
        text_chunks = [extracted[i:i+chunk_size] for i in range(0, len(extracted), chunk_size)] if extracted else [""]
        
        for c_idx, c_text in enumerate(text_chunks):
            chunk_content = f"""[BERKAS LAMPIRAN SRIKANDI]
Nomor Naskah: {nomor}
Perihal: {perihal}
Tanggal: {tgl}
Pengirim: {pengirim}
Nama Berkas: {fpath.name}
Bagian Chunk: {c_idx + 1}/{len(text_chunks)}

Isi Teks:
{c_text}
"""
            emb = get_embedding(chunk_content)
            cur.execute('''
                INSERT INTO srikandi_vector_index 
                (nomor_naskah, perihal, tanggal_naskah, pengirim, filename, local_path, chunk_index, chunk_text, embedding_json, namespace)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (nomor, perihal, tgl, pengirim, fpath.name, str(fpath), c_idx, chunk_content, json.dumps(emb), NAMESPACE))
            
            total_chunks_saved += 1

        if f_idx % 50 == 0 or f_idx == len(all_files):
            log(f"   📥 Selesai memproses {f_idx}/{len(all_files)} berkas lampiran ({total_chunks_saved} total vector chunks)...")
            conn.commit()

    conn.commit()
    conn.close()

    elapsed = (datetime.now() - start_time).total_seconds()
    log("\n" + "=" * 65)
    log("🎉 BATCH VEKTORISASI SELESAI DENGAN SUKSES!")
    log(f"⏱️ Waktu Pengerjaan  : {elapsed:.1f} detik ({elapsed/60:.2f} menit)")
    log(f"📊 Total Vektor Chunks: {total_chunks_saved} chunks (768 Dimensi)")
    log(f"🏷️ Namespace           : {NAMESPACE}")
    log(f"💾 Database Vektor     : {DB_PATH}")
    log("=" * 65)

if __name__ == "__main__":
    run_batch()
