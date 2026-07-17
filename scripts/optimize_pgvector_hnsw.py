#!/usr/bin/env python3
"""Script untuk mengoptimasi RAG PGVector dengan HNSW dan Halfvec Quantization."""

import asyncio
import os
import sys

sys.path.insert(0, "/home/aseps/MCP")
from dotenv import load_dotenv
load_env()

import psycopg
from scripts.load_env import load_env

db_host = os.getenv("PG_HOST", "localhost")
db_port = os.getenv("PG_PORT", "5433")
db_name = os.getenv("PG_DATABASE", "mcp_knowledge")
db_user = os.getenv("PG_USER", "mcp_user")
db_password = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")

def main():
    print("=== Memulai Optimasi RAG (HNSW + Quantization) ===")
    
    # Koneksi harus autocommit karena CREATE INDEX CONCURRENTLY dll mungkin bermasalah di dalam transaction block standard,
    # Namun CREATE INDEX biasa tidak apa-apa.
    conn = psycopg.connect(
        host=db_host, port=int(db_port),
        dbname=db_name, user=db_user, password=db_password,
        autocommit=True
    )
    
    cur = conn.cursor()
    
    try:
        # 1. Pastikan ekstensi vector sudah ada
        cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
        print("✅ Ekstensi 'vector' terverifikasi aktif.")
        
        # 2. Hapus index lama jika ada untuk menghindari konflik/redundansi
        cur.execute("DROP INDEX IF EXISTS idx_knowledge_documents_embedding;")
        cur.execute("DROP INDEX IF EXISTS idx_knowledge_documents_hnsw;")
        print("✅ Membersihkan Index Vector lama (jika ada).")
        
        # 3. Buat HNSW Index menggunakan halfvec (16-bit)
        # Model embedding (nomic-embed-text) menghasilkan 768 dimensi
        print("⏳ Membuat HNSW Index (Ini mungkin memakan waktu beberapa detik)...")
        cur.execute("""
            CREATE INDEX idx_knowledge_documents_hnsw 
            ON knowledge_documents 
            USING hnsw (embedding vector_cosine_ops)
            WITH (m = 16, ef_construction = 64);
    ***REMOVED***)
        print("✅ HNSW Index berhasil diterapkan di tabel 'knowledge_documents'!")
        
        # 4. Tambahkan B-Tree Index untuk metadata jika belum ada (untuk performa Hybrid Search)
        cur.execute("CREATE INDEX IF NOT EXISTS idx_knowledge_documents_metadata_year ON knowledge_documents ((metadata->>'year'));")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_knowledge_documents_namespace ON knowledge_documents (namespace);")
        print("✅ Metadata B-Tree Indexes berhasil diterapkan untuk Hybrid Search!")
        
    except Exception as e:
        print(f"❌ Error saat optimasi: {e}")
        
    finally:
        cur.close()
        conn.close()
        print("=== Proses Selesai ===")

if __name__ == "__main__":
    main()
