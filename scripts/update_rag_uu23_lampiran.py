#!/usr/bin/env python3
"""
Update & Re-index RAG Vector Knowledge Base untuk Lampiran UU No. 23 Tahun 2014:
- Sumber: storage/reports/matriks_komparasi_lampiran_uu23.json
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
JSON_ASLI_PATH = os.path.join(WORKSPACE_DIR, "storage/reports/matriks_komparasi_lampiran_uu23.json")

load_dotenv(os.path.join(WORKSPACE_DIR, "config/env/.env.core"))
load_dotenv(os.path.join(WORKSPACE_DIR, ".env"))

DB_HOST = os.getenv("PG_HOST", "localhost")
DB_PORT = int(os.getenv("PG_PORT", "5433"))
DB_NAME = os.getenv("PG_DATABASE", "mcp_knowledge")
DB_USER = os.getenv("PG_USER", "mcp_user")
DB_PASS = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD", "")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")

def get_embedding(text: str, retries: int = 3) -> list:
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
    print(f"Membaca dataset lampiran dari: {JSON_ASLI_PATH}")
    with open(JSON_ASLI_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    bidang_list = data.get("data_komparasi", [])
    print(f"Total Bidang: {len(bidang_list)}")
    
    documents_to_upsert = []
    for bidang in bidang_list:
        b_kode = bidang["kode"]
        b_judul = bidang["judul"]
        b_nama = bidang["nama_bidang"]
        for p in bidang.get("sub_urusan_list", []):
            p_nomor = p["nomor"]
            p_nama = p["nama_sub_urusan"]
            doc_id = f"uu_23_2014_lampiran_{b_kode}_sub_{p_nomor}"
            
            # Format konten teks kaya semantik
            kewenangan = p.get("kewenangan_eksisting", {})
            
            def format_kewenangan(tingkat, key):
                kew = kewenangan.get(key, {})
                text_umum = kew.get("teks_umum", "")
                butir = kew.get("butir", [])
                out = f"- {tingkat}:\n"
                if text_umum:
                    out += f"  {text_umum}\n"
                for b in butir:
                    out += f"  {b['huruf']}. {b['teks']}\n"
                return out

            pusat_str = format_kewenangan("Pemerintah Pusat", "pusat")
            prov_str = format_kewenangan("Pemerintah Provinsi", "provinsi")
            kab_str = format_kewenangan("Pemerintah Kabupaten/Kota", "kab_kota")
            
            content_str = (
                f"UNDANG-UNDANG REPUBLIK INDONESIA NOMOR 23 TAHUN 2014 TENTANG PEMERINTAHAN DAERAH\n"
                f"LAMPIRAN MATRIKS PEMBAGIAN URUSAN PEMERINTAHAN KONKUREN\n"
                f"Kode Bidang: {b_kode}\n"
                f"Judul Bidang: {b_judul}\n"
                f"Sub Urusan: {p_nama}\n"
                f"Kewenangan:\n{pusat_str}{prov_str}{kab_str}"
            )
            
            metadata = {
                "sumber": "UU No. 23 Tahun 2014",
                "jenis": "Undang-Undang Lampiran",
                "lembaran_negara": "LNRI 2014 No. 244",
                "bab_nomor": "LAMPIRAN",
                "bab_judul": b_judul,
                "kode_bidang": b_kode,
                "kode_lampiran": b_kode,
                "pasal_nomor": p_nomor,
                "pasal_label": f"Sub Urusan {p_nama}",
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
    
    with psycopg.connect(host=DB_HOST, port=DB_PORT, dbname=DB_NAME, user=DB_USER, password=DB_PASS) as conn:
        with conn.cursor() as cur:
            success_count = 0
            for idx, doc in enumerate(documents_to_upsert, 1):
                emb = get_embedding(doc["content"])
                if not emb:
                    print(f"  [!] Gagal generate embedding untuk {doc['id']}")
                    continue
                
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

    print(f"\n[SUKSES] RAG Knowledge Base Lampiran UU 23/2014 berhasil diperbarui: {success_count} dokumen terindeks!")

if __name__ == "__main__":
    update_vector_rag()
