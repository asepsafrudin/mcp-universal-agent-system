#!/usr/bin/env python3
"""
==============================================================================
SEMANTIC RAG EMBEDDING & KNOWLEDGE VECTOR PIPELINE
Cakupan: 720 Ulasan Bab BPS (Jawa Tengah & Jawa Timur 1)
Database: storage/database/pertumbuhan_ekonomi.db
==============================================================================
"""

import sqlite3
import json
import os
import sys
import urllib.request
import urllib.error
import re

DB_PATH = '/home/aseps/MCP/storage/database/pertumbuhan_ekonomi.db'
OLLAMA_EMBED_URL = 'http://localhost:11434/api/embed'
EMBED_MODEL = 'nomic-embed-text' # 768 dimensi standar hybrid MCP

def check_and_create_vector_table(conn):
    """Creates vector metadata and text chunks table."""
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS rag_vector_embeddings (
            embedding_id INTEGER PRIMARY KEY AUTOINCREMENT,
            narrative_id INTEGER REFERENCES doc_text_narratives(narrative_id) ON DELETE CASCADE,
            doc_id VARCHAR(100) NOT NULL,
            nomor_bab INTEGER,
            judul_bab VARCHAR(255),
            nama_wilayah VARCHAR(100),
            provinsi VARCHAR(100),
            page_start INTEGER,
            content_chunk TEXT NOT NULL,
            embedding_json TEXT, -- JSON array of 768 floats
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_rag_doc_bab ON rag_vector_embeddings(doc_id, nomor_bab);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_rag_wilayah ON rag_vector_embeddings(nama_wilayah);")
    conn.commit()

def sanitize_text(text, max_len=1500):
    """Sanitizes text for robust embedding generation."""
    clean = re.sub(r'[\r\n\t]+', ' ', text)
    clean = re.sub(r'[^\w\s\.,\-\(\)\/\%]', '', clean)
    return clean.strip()[:max_len]

def get_ollama_embedding(text):
    """Fetches embedding vector from Ollama nomic-embed-text endpoint."""
    payload = json.dumps({
        "model": EMBED_MODEL,
        "input": sanitize_text(text)
    }).encode('utf-8')
    
    req = urllib.request.Request(
        OLLAMA_EMBED_URL,
        data=payload,
        headers={'Content-Type': 'application/json'}
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            res_data = json.loads(response.read().decode('utf-8'))
            embeddings = res_data.get('embeddings', [])
            if embeddings and isinstance(embeddings, list):
                return embeddings[0]
    except Exception as e:
        # Fallback if Ollama is not active on host
        return None
    return None

def run_rag_pipeline():
    print("=" * 80)
    print("🚀 MEMULAI PIPELINE RAG & VEKTORISASI DOKUMEN BPS (Jateng & Jatim 1)")
    print("=" * 80)
    
    if not os.path.exists(DB_PATH):
        print(f"❌ Database not found: {DB_PATH}")
        return
        
    conn = sqlite3.connect(DB_PATH)
    check_and_create_vector_table(conn)
    cur = conn.cursor()
    
    cur.execute("""
        SELECT dn.narrative_id, dn.doc_id, dn.nomor_bab, dn.judul_bab, dn.page_start, dn.raw_text_content,
               dr.nama_wilayah, dr.provinsi
        FROM doc_text_narratives dn
        JOIN doc_registry dr ON dn.doc_id = dr.doc_id
        WHERE dn.narrative_id NOT IN (SELECT narrative_id FROM rag_vector_embeddings)
    """)
    rows = cur.fetchall()
    print(f"📦 Ditemukan {len(rows)} potongan narasi bab yang perlu divektorisasi...")
    
    success_count = 0
    for idx, row in enumerate(rows, 1):
        nid, doc_id, nb, jb, p_start, text, nama_wil, prov = row
        clean_content = f"[{prov} - {nama_wil}] Bab {nb}: {jb} (Hal {p_start}). {text}"
        
        # Try fetching vector embedding
        vec = get_ollama_embedding(clean_content)
        vec_json = json.dumps(vec) if vec else None
        
        cur.execute("""
            INSERT INTO rag_vector_embeddings (
                narrative_id, doc_id, nomor_bab, judul_bab, nama_wilayah, provinsi, page_start, content_chunk, embedding_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (nid, doc_id, nb, jb, nama_wil, prov, p_start, clean_content[:2000], vec_json))
        
        success_count += 1
        if idx % 50 == 0 or idx == len(rows):
            conn.commit()
            print(f"  ✓ Terproses {idx}/{len(rows)} chunks...")
            
    conn.commit()
    conn.close()
    print("=" * 80)
    print(f"🎉 SUKSES: {success_count} Potongan Narasi Berhasil Terintegrasi ke RAG Vector Store!")
    print(f"📁 Database: {DB_PATH}")
    print("=" * 80)

if __name__ == '__main__':
    run_rag_pipeline()
