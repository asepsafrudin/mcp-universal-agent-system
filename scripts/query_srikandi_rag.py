#!/usr/bin/env python3
"""
scripts/query_srikandi_rag.py — Semantic Search & RAG Query Assistant untuk Dokumen SRIKANDI
"""

import sys
import os
import json
import sqlite3
import urllib.request
from pathlib import Path
from typing import List, Dict, Any

DB_PATH = Path('/home/aseps/MCP/storage/admin_data/srikandi_korespondensi.db')
OLLAMA_URL = os.getenv('OLLAMA_URL', 'http://localhost:11434')
EMBEDDING_MODEL = 'nomic-embed-text'
NAMESPACE = 'srikandi_korespondensi'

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

def cosine_similarity(v1: List[float], v2: List[float]) -> float:
    dot = sum(a * b for a, b in zip(v1, v2))
    norm1 = sum(a * a for a in v1) ** 0.5
    norm2 = sum(b * b for b in v2) ** 0.5
    if norm1 == 0 or norm2 == 0:
        return 0.0
    return dot / (norm1 * norm2)

def search(query: str, top_k: int = 5):
    if not DB_PATH.exists():
        print(f"❌ Database {DB_PATH} tidak ditemukan.")
        return

    print(f"\n🔍 Menjalankan Pencarian Semantik: \"{query}\"")
    print(f"📌 Model: {EMBEDDING_MODEL} (768 Dimensi) | Top-K: {top_k}\n")

    q_emb = get_embedding(query)
    if not q_emb:
        print("❌ Gagal menghasilkan embedding untuk query.")
        return

    conn = sqlite3.connect(str(DB_PATH))
    cur = conn.cursor()
    
    cur.execute('''
        SELECT id, nomor_naskah, perihal, tanggal_naskah, pengirim, filename, local_path, chunk_text, embedding_json
        FROM srikandi_vector_index
        WHERE namespace = ?
    ''', (NAMESPACE,))
    
    rows = cur.fetchall()
    scored = []
    
    for r in rows:
        chunk_id, nomor, perihal, tgl, pengirim, fname, lpath, ctext, emb_json = r
        try:
            emb = json.loads(emb_json)
            sim = cosine_similarity(q_emb, emb)
            scored.append((sim, {
                "id": chunk_id,
                "nomor": nomor,
                "perihal": perihal,
                "tanggal": tgl,
                "pengirim": pengirim,
                "filename": fname,
                "local_path": lpath,
                "text": ctext
            }))
        except Exception:
            pass

    scored.sort(key=lambda x: x[0], reverse=True)
    conn.close()

    print("=" * 75)
    print(f"🎯 HASIL TEMUAN RELEVAN (Ditemukan {len(scored)} Total Chunks Terindeks):")
    print("=" * 75)

    for rank, (score, doc) in enumerate(scored[:top_k], 1):
        stars = "⭐⭐⭐⭐⭐" if score > 0.75 else "⭐⭐⭐⭐" if score > 0.65 else "⭐⭐⭐"
        print(f"\n[{rank}] Skor Kemiripan: {score:.4f} {stars}")
        print(f"    📄 Nomor Naskah : {doc['nomor']}")
        print(f"    📋 Perihal      : {doc['perihal']}")
        print(f"    📅 Tanggal      : {doc['tanggal']}")
        print(f"    👤 Asal/Pengirim: {doc['pengirim']}")
        print(f"    📂 Sumber Berkas: {doc['filename']}")
        
        # Cuplikan isi teks
        lines = [l.strip() for l in doc['text'].split('\n') if l.strip() and not l.startswith('[') and not l.startswith('Nomor') and not l.startswith('Perihal') and not l.startswith('Tanggal') and not l.startswith('Pengirim') and not l.startswith('Isi Ringkas') and not l.startswith('Lampiran File') and not l.startswith('Bagian Chunk') and not l.startswith('Nama Berkas') and not l.startswith('Isi Teks') and not l.startswith('Isi Dokumen')]
        snippet = " ".join(lines)[:250]
        if snippet:
            print(f"    📝 Cuplikan Isi : \"{snippet}...\"")
        print("-" * 75)

if __name__ == "__main__":
    if len(sys.argv) > 1:
        query_input = " ".join(sys.argv[1:])
    else:
        query_input = "Percepatan penyusunan peraturan perundang-undangan dan regulasi daerah"
    search(query_input)
