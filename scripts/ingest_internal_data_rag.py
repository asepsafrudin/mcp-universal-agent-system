import json
import os
import psycopg2
import requests
from typing import List, Dict

OLLAMA_URL = "http://localhost:11434/api/embed"
EMBEDDING_MODEL = "nomic-embed-text"
PG_HOST = os.getenv("PG_HOST", "localhost")
PG_PORT = os.getenv("PG_PORT", "5433")
PG_USER = "mcp_user"
PG_PASS = os.getenv("POSTGRES_PASSWORD", "")
PG_DB = "mcp_knowledge"

def get_embedding(text: str) -> List[float]:
    payload = {"model": EMBEDDING_MODEL, "input": text}
    response = requests.post(OLLAMA_URL, json=payload)
    if response.status_code == 200:
        return response.json().get('embeddings', [[]])[0]
    else:
        print(f"Error OLLAMA: {response.text}")
        return []

def ingest_tim_kerja(cur):
    path = "/home/aseps/MCP/storage/admin_data/master_tim_kerja_bangda_2026.json"
    if not os.path.exists(path):
        print(f"Skip tim_kerja: {path} tidak ditemukan")
        return
        
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    print(f"Mengurai {len(data)} data Tim Kerja...")
    for idx, row in enumerate(data):
        # Format string agar menjadi kalimat semantik yang mudah dicari LLM
        chunk = (f"Personel Tim Kerja Bangda 2026: {row.get('nama_pegawai', '-')} "
                 f"dengan NIP {row.get('nip', '-')} dan pangkat/golongan {row.get('pangkat_golongan', '-')}. "
                 f"Beliau menjabat sebagai {row.get('jabatan', '-')} dan memiliki peran sebagai {row.get('peran', '-')} "
                 f"dalam {row.get('tim_kerja', '-')} di unit {row.get('unit_kerja', '-')} - {row.get('sub_unit', '-')}. "
                 f"Status ASN: {row.get('status_asn', '-')}. Referensi SK: {row.get('sk_nomor', '-')} ({row.get('sk_tanggal', '-')}).")
        
        doc_id = f"tim_kerja_2026_{row.get('nip', idx)}"
        embedding = get_embedding(chunk)
        
        if embedding:
            cur.execute("""
                INSERT INTO knowledge_documents (id, namespace, content, metadata, embedding)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET content = EXCLUDED.content, embedding = EXCLUDED.embedding
            """, (doc_id, "organisasi_bangda", chunk, json.dumps(row), embedding))

def ingest_permendagri(cur):
    path = "/home/aseps/MCP/storage/reports/recent_permendagri_uploads.json"
    if not os.path.exists(path):
        print(f"Skip permendagri: {path} tidak ditemukan")
        return
        
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    print(f"Mengurai {len(data)} metadata Permendagri...")
    for idx, row in enumerate(data):
        name = row.get('name', 'Dokumen Tanpa Nama')
        url = row.get('webViewLink', '')
        size = int(row.get('size', 0)) / 1024 / 1024 if str(row.get('size', '0')).isdigit() else 0
        
        chunk = (f"Dokumen Regulasi / Arsip Digital: {name}. "
                 f"Dokumen ini berukuran {size:.2f} MB dan dapat diakses/diunduh melalui tautan Google Drive berikut: {url}")
        
        doc_id = f"gdrive_doc_{row.get('id', idx)}"
        embedding = get_embedding(chunk)
        
        if embedding:
            cur.execute("""
                INSERT INTO knowledge_documents (id, namespace, content, metadata, embedding)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET content = EXCLUDED.content, embedding = EXCLUDED.embedding
            """, (doc_id, "arsip_regulasi", chunk, json.dumps(row), embedding))

if __name__ == "__main__":
    from scripts.load_env import load_env
    load_env()
    
    # Reload passwords if loaded from load_env
    PG_PASS = os.getenv("POSTGRES_PASSWORD", PG_PASS)
    PG_HOST = os.getenv("PG_HOST", PG_HOST)
    PG_PORT = os.getenv("PG_PORT", PG_PORT)
    
    conn = psycopg2.connect(host=PG_HOST, port=PG_PORT, dbname=PG_DB, user=PG_USER, password=PG_PASS)
    conn.autocommit = True
    with conn.cursor() as cur:
        ingest_tim_kerja(cur)
        print("✅ Ingestasi Tim Kerja Selesai.")
        ingest_permendagri(cur)
        print("✅ Ingestasi Metadata Permendagri Selesai.")
    conn.close()
    print("✨ Semua proses RAG berhasil dimasukkan ke PostgreSQL!")
