#!/usr/bin/env python3
"""
Update & Re-index RAG Vector Knowledge Base untuk UU No. 23 Tahun 2014:
- Sumber: storage/reports/uu23_2014_naskah_asli.json (411 Pasal Otentik + Penjelasan)
- Model Embedding: nomic-embed-text (768 dimensi via Ollama)
- Target: PostgreSQL table `knowledge_documents` (namespace: legal_regulations)
"""

import os
import json
import psycopg
import urllib.request
import time
from datetime import datetime
from dotenv import load_dotenv

WORKSPACE_DIR = "/home/aseps/MCP"
JSON_ASLI_PATH = os.path.join(WORKSPACE_DIR, "storage/reports/uu23_2014_naskah_asli.json")

load_dotenv(os.path.join(WORKSPACE_DIR, "config/env/.env.core"))
load_dotenv(os.path.join(WORKSPACE_DIR, ".env"))

DB_HOST = os.getenv("PG_HOST", "localhost")
DB_PORT = int(os.getenv("PG_PORT", "5433"))
DB_NAME = os.getenv("PG_DATABASE", "mcp_knowledge")
DB_USER = os.getenv("PG_USER", "mcp_user")
DB_PASS = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD", "")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")

def get_embedding(text: str, retries: int = 3) -> list:
    """Ambil embedding 768-dim dari Ollama nomic-embed-text."""
    # Potong teks jika terlalu panjang
    sanitized_text = " ".join(text.split())[:1800]
    payload = json.dumps({"model": "nomic-embed-text", "prompt": sanitized_text}).encode("utf-8")
    
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                f"{OLLAMA_URL}/api/embeddings",
                data=payload,
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data.get("embedding", [])
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(1)
            else:
                print(f"Error get_embedding: {e}")
                return None

def update_vector_rag():
    print(f"Membaca dataset otentik dari: {JSON_ASLI_PATH}")
    with open(JSON_ASLI_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    bab_list = data.get("bab_list", [])
    print(f"Total BAB: {len(bab_list)}")
    
    # Siapkan dokumen untuk RAG
    documents_to_upsert = []
    for bab in bab_list:
        b_nomor = bab["nomor"]
        b_judul = bab["judul"]
        for p in bab.get("pasal_list", []):
            p_nomor = p["nomor"]
            doc_id = f"uu_23_2014_pasal_{p_nomor}"
            
            # Format konten teks kaya semantik
            penjelasan_teks = p.get("penjelasan", "Cukup jelas.")
            content_str = (
                f"UNDANG-UNDANG REPUBLIK INDONESIA NOMOR 23 TAHUN 2014 TENTANG PEMERINTAHAN DAERAH\n"
                f"{b_nomor}: {b_judul}\n"
                f"Pasal {p_nomor}\n"
                f"Isi Ketentuan:\n{p['teks_lengkap']}\n\n"
                f"Penjelasan Resmi:\n{penjelasan_teks}"
            )
            
            metadata = {
                "sumber": "UU No. 23 Tahun 2014",
                "jenis": "Undang-Undang",
                "lembaran_negara": "LNRI 2014 No. 244",
                "bab_nomor": b_nomor,
                "bab_judul": b_judul,
                "pasal_nomor": p_nomor,
                "pasal_label": f"Pasal {p_nomor}",
                "otentik_bpk": True,
                "updated_at": datetime.now().isoformat()
            }
            
            documents_to_upsert.append({
                "id": doc_id,
                "content": content_str,
                "metadata": metadata,
                "namespace": "legal_regulations"
            })
            
    print(f"Total dokumen yang akan diindeks ke RAG: {len(documents_to_upsert)}")
    
    # Hubungkan ke DB dan lakukan upsert vektor
    with psycopg.connect(host=DB_HOST, port=DB_PORT, dbname=DB_NAME, user=DB_USER, password=DB_PASS) as conn:
        with conn.cursor() as cur:
            success_count = 0
            for idx, doc in enumerate(documents_to_upsert, 1):
                emb = get_embedding(doc["content"])
                if not emb:
                    print(f"  [!] Gagal generate embedding untuk {doc['id']}")
                    continue
                
                # Format pgvector string: '[0.1, 0.2, ...]'
                emb_str = "[" + ",".join(str(x) for x in emb) + "]"
                
                cur.execute("""
                    INSERT INTO knowledge_documents (id, content, embedding, metadata, namespace, created_at)
                    VALUES (%s, %s, %s::vector, %s::jsonb, %s, NOW())
                    ON CONFLICT (id) DO UPDATE SET
                        content = EXCLUDED.content,
                        embedding = EXCLUDED.embedding,
                        metadata = EXCLUDED.metadata,
                        namespace = EXCLUDED.namespace,
                        created_at = NOW();
                """, (
                    doc["id"],
                    doc["content"],
                    emb_str,
                    json.dumps(doc["metadata"]),
                    doc["namespace"]
                ))
                success_count += 1
                if idx % 50 == 0 or idx == len(documents_to_upsert):
                    conn.commit()
                    print(f"  * Progres indeks: {idx}/{len(documents_to_upsert)} dokumen selesai.")

    print(f"\n[SUKSES] RAG Knowledge Base UU 23/2014 berhasil diperbarui: {success_count} dokumen terindeks!")

if __name__ == "__main__":
    update_vector_rag()
