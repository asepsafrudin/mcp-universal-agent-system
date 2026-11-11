#!/usr/bin/env python3
"""
scripts/vectorize_incremental_srikandi.py — Vektorisasi Inkremental Naskah Sah Srikandi

Mengambil naskah-naskah definitif yang sah (bukan draf bermarka 'XXX' atau tanpa nomor),
mengekstrak representasi semantik lengkap (metadata, verifikator, linimasa),
mengenerate embedding 768 dimensi via Ollama (nomic-embed-text),
dan menyimpannya ke srikandi_vector_index tanpa menimpa data indeks yang sudah ada.
"""

import sys
import os
import json
import sqlite3
import urllib.request
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any

REPO_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = REPO_ROOT / "storage" / "admin_data" / "srikandi_korespondensi.db"
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
EMBEDDING_MODEL = "nomic-embed-text"
NAMESPACE = "srikandi_korespondensi"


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


def run_incremental_vectorization():
    print("=" * 70)
    print("🚀 MEMULAI VEKTORISASI INKREMENTAL NASKAH SAH SRIKANDI")
    print(f"📌 Model Embedding  : {EMBEDDING_MODEL} (768 Dimensi)")
    print(f"🏷️ Namespace         : {NAMESPACE}")
    print(f"📁 Database Target   : {DB_PATH}")
    print("=" * 70)

    conn = sqlite3.connect(str(DB_PATH))
    cur = conn.cursor()

    # Ambil naskah yang belum terindeks di srikandi_vector_index
    cur.execute('''
        SELECT id, nomor_naskah, perihal, pengirim, penerima, tanggal_naskah, 
               status_disposisi, isi_ringkas, verifikator_json, linimasa_json,
               detail_metadata, local_file_path
        FROM srikandi_surat 
        WHERE nomor_naskah IS NOT NULL AND nomor_naskah != ''
          AND nomor_naskah NOT IN (SELECT DISTINCT nomor_naskah FROM srikandi_vector_index WHERE namespace = ?)
    ''', (NAMESPACE,))
    candidates = cur.fetchall()

    print(f"🔍 Ditemukan {len(candidates)} naskah yang belum terindeks vektor.")

    # Filter naskah sah (tidak mengandung XXX, XX, draft)
    legitimate_docs = []
    skipped_drafts = []

    for c in candidates:
        nomor = (c[1] or "").strip()
        perihal = (c[2] or "").strip()
        status = (c[6] or "").strip().lower()

        # Deteksi naskah draft/belum sah
        is_draft = (
            "xxx" in nomor.lower() or 
            "/xx/" in nomor.lower() or
            nomor.startswith("XX") or
            "draft" in status
        )

        if is_draft:
            skipped_drafts.append((nomor, perihal))
        else:
            legitimate_docs.append(c)

    print(f"\n⚠️  Naskah Berstatus Draf (Dilewati, belum bernomor definitif/sah): {len(skipped_drafts)} naskah")
    for s_no, s_per in skipped_drafts:
        print(f"   ❌ [DRAFT SKIP] {s_no} — {s_per[:50]}...")

    print(f"\n✅ Naskah Sah & Definitif yang akan divektorisasi: {len(legitimate_docs)} naskah")

    if not legitimate_docs:
        print("Semua naskah sah sudah terindeks.")
        conn.close()
        return

    saved_count = 0
    for idx, doc in enumerate(legitimate_docs, 1):
        s_id, nomor, perihal, pengirim, penerima, tgl, status, ringkasan, verif_json, lini_json, detail_meta_raw, local_path = doc
        
        # Ekstrak data verifikator & linimasa jika ada di detail_metadata
        verif_text = ""
        history_text = ""
        if detail_meta_raw:
            try:
                d_meta = json.loads(detail_meta_raw)
                v_list = d_meta.get("verifikator_list", [])
                if v_list:
                    verif_text = "; ".join([str(v) for v in v_list if v])
                h_list = d_meta.get("history_logs", [])
                if h_list:
                    history_text = " -> ".join([str(h) for h in h_list if h])
            except Exception:
                pass

        if not verif_text and verif_json:
            try:
                v_parsed = json.loads(verif_json)
                verif_text = ", ".join([" - ".join(v) for v in v_parsed if v])
            except Exception:
                pass

        doc_summary = f"""[METADATA NASKAH SAH SRIKANDI]
Nomor Naskah: {nomor}
Perihal: {perihal}
Tanggal Naskah: {tgl}
Pengirim / Asal: {pengirim or 'Ditjen Bina Pembangunan Daerah'}
Tujuan / Penerima: {penerima or 'Instansi Terkait'}
Status Otentikasi: SAH / DEFINITIF
Status Disposisi: {status or 'Selesai/Terverifikasi'}
Daftar Verifikator: {verif_text or '-'}
Riwayat Linimasa: {history_text or '-'}
Ringkasan: {ringkasan or perihal}
"""
        emb = get_embedding(doc_summary)
        cur.execute('''
            INSERT INTO srikandi_vector_index 
            (nomor_naskah, perihal, tanggal_naskah, pengirim, filename, local_path, chunk_index, chunk_text, embedding_json, namespace)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (nomor, perihal, tgl, pengirim, 'METADATA_DEFINITIF', local_path or '', 0, doc_summary, json.dumps(emb), NAMESPACE))

        saved_count += 1
        print(f" [{idx:02d}/{len(legitimate_docs):02d}] ⚡ Terindeks Vektor: {nomor}")

    conn.commit()
    conn.close()

    print("\n" + "=" * 70)
    print(f"🎉 SUKSES! Sebanyak {saved_count} naskah sah berhasil divektorisasi ke srikandi_vector_index.")
    print("=" * 70)


if __name__ == "__main__":
    run_incremental_vectorization()

