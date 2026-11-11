"""
Ingest Hasil Audit & Ekstraksi Saran Masukan Pemda dan K/L ke Tabel RAG PostgreSQL
Tabel Target: `knowledge_documents` (PostgreSQL `mcp_knowledge`, port 5433)
Namespace Resmi:
- `puu:regulasi:sarmak_daerah` (Masukan 16 Pemda)
- `puu:regulasi:sarmak_kl` (Masukan 24 Kementerian / Lembaga)
Model Vektor: `nomic-embed-text` (768-dim) via Ollama (graceful fallback jika offline)
"""

import os
import sys
import json
import requests
import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv

# Load env konfigurasi database otoritatif
load_dotenv("/home/aseps/MCP/config/env/.env.core", override=True)
load_dotenv("/home/aseps/MCP/workspace/korespondensi-server/.env")
load_dotenv("/home/aseps/MCP/config/env/.env.core", override=True)

PG_HOST = os.getenv("POSTGRES_HOST") or os.getenv("PG_HOST", "localhost")
PG_PORT = int(os.getenv("POSTGRES_PORT") or os.getenv("PG_PORT", "5433"))
PG_DATABASE = os.getenv("POSTGRES_DB") or os.getenv("PG_DATABASE", "mcp_knowledge")
PG_USER = os.getenv("POSTGRES_USER") or os.getenv("PG_USER", "mcp_user")
PG_PASSWORD = os.getenv("POSTGRES_PASSWORD") or os.getenv("PG_PASSWORD")

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
EMBEDDING_MODEL = "nomic-embed-text"

STORAGE_REPORTS = "/home/aseps/MCP/storage/reports"
PEMDA_JSON = os.path.join(STORAGE_REPORTS, "master_dim_pemda_uu23.json")
KL_JSON = os.path.join(STORAGE_REPORTS, "master_dim_24_kl_uu23.json")

NS_DAERAH = "puu:regulasi:sarmak_daerah"
NS_KL = "puu:regulasi:sarmak_kl"


OLLAMA_ONLINE = False
try:
    _chk = requests.get(f"{OLLAMA_URL}/api/tags", timeout=1.0)
    if _chk.status_code == 200:
        OLLAMA_ONLINE = True
except Exception:
    OLLAMA_ONLINE = False


def get_embedding(text: str):
    """Ambil vektor embedding 768-dim jika Ollama tersedia, fallback None jika offline."""
    if not OLLAMA_ONLINE:
        return None
    try:
        clean_text = text.strip()[:2000]
        resp = requests.post(
            f"{OLLAMA_URL}/api/embeddings",
            json={"model": EMBEDDING_MODEL, "prompt": clean_text},
            timeout=2.0
        )
        if resp.status_code == 200:
            return resp.json().get("embedding")
    except Exception:
        pass
    return None


def main():
    print("=" * 75)
    print("INGEST SARAN MASUKAN KE KNOWLEDGE BASE RAG (knowledge_documents)")
    print(f"Target DB: {PG_DATABASE} at {PG_HOST}:{PG_PORT} (User: {PG_USER})")
    print(f"Namespace Pemda: {NS_DAERAH} | Namespace K/L: {NS_KL}")
    print("=" * 75)

    if not os.path.exists(PEMDA_JSON) or not os.path.exists(KL_JSON):
        print("❌ Berkas master JSON tidak ditemukan.")
        return

    with open(PEMDA_JSON, "r", encoding="utf-8") as f:
        pemda_items = json.load(f).get("items", [])
    with open(KL_JSON, "r", encoding="utf-8") as f:
        kl_items = json.load(f).get("items", [])

    with psycopg.connect(
        host=PG_HOST,
        port=PG_PORT,
        dbname=PG_DATABASE,
        user=PG_USER,
        password=PG_PASSWORD,
        row_factory=dict_row
    ) as conn:
        with conn.cursor() as cur:
            # 1. Ingest Masukan K/L (109 Butir)
            print(f"\n📂 Memproses {len(kl_items)} butir masukan K/L...")
            kl_count = 0
            for it in kl_items:
                doc_id = f"rag_{it.get('id_dim')}"
                instansi = it.get("instansi", "Kementerian/Lembaga")
                pasal = it.get("pasal_terkait", "Umum")
                
                content = (
                    f"BUTIR SARAN MASUKAN REVISI UU NO. 23 TAHUN 2014 TENTANG PEMERINTAHAN DAERAH\n"
                    f"ID DIM: {it.get('id_dim')}\n"
                    f"Instansi Pengusul: {instansi}\n"
                    f"Surat Resmi: {it.get('nomor_surat', '-')} (Tanggal: {it.get('tanggal_surat', '-')})\n"
                    f"Penandatangan: {it.get('penandatangan', '-')}\n"
                    f"Lokus Regulasi / Pasal: {pasal}\n"
                    f"Pokok Substansi: {it.get('pokok_substansi', '-')}\n"
                    f"Permasalahan Eksisting: {it.get('permasalahan', '-')}\n"
                    f"Usulan Reformulasi Redaksional: {it.get('usulan_perubahan', '-')}\n"
                    f"Taksonomi 7 Pilar: {it.get('pilar_dim', '-')}\n"
                    f"Status Inventarisasi: {it.get('status_inventarisasi', '-')}\n"
                    f"Tautan Dokumen GDrive: {it.get('gdrive_url', '-')}"
                )

                meta = {
                    "id_dim": it.get("id_dim"),
                    "kategori_pengusul": "KEMENTERIAN_LEMBAGA",
                    "instansi": instansi,
                    "nomor_surat": it.get("nomor_surat"),
                    "tanggal_surat": it.get("tanggal_surat"),
                    "pasal_terkait": pasal,
                    "pilar_dim": it.get("pilar_dim"),
                    "status_inventarisasi": it.get("status_inventarisasi"),
                    "gdrive_url": it.get("gdrive_url")
                }

                emb = get_embedding(content)
                if emb:
                    emb_str = "[" + ",".join(str(x) for x in emb) + "]"
                    cur.execute("""
                        INSERT INTO knowledge_documents (id, content, embedding, metadata, namespace)
                        VALUES (%s, %s, %s::vector, %s, %s)
                        ON CONFLICT (id) DO UPDATE SET
                            content = EXCLUDED.content,
                            embedding = EXCLUDED.embedding,
                            metadata = EXCLUDED.metadata,
                            namespace = EXCLUDED.namespace;
                    """, (doc_id, content, emb_str, json.dumps(meta), NS_KL))
                else:
                    cur.execute("""
                        INSERT INTO knowledge_documents (id, content, embedding, metadata, namespace)
                        VALUES (%s, %s, NULL, %s, %s)
                        ON CONFLICT (id) DO UPDATE SET
                            content = EXCLUDED.content,
                            metadata = EXCLUDED.metadata,
                            namespace = EXCLUDED.namespace;
                    """, (doc_id, content, json.dumps(meta), NS_KL))
                kl_count += 1

            # 2. Ingest Masukan Pemda (201 Butir)
            print(f"📂 Memproses {len(pemda_items)} butir masukan Daerah...")
            daerah_count = 0
            for it in pemda_items:
                doc_id = f"rag_{it.get('id_dim')}"
                daerah = it.get("daerah") or it.get("instansi_pengusul", "Pemerintah Daerah")
                pasal = it.get("pasal_terkait", "Umum")
                
                content = (
                    f"BUTIR SARAN MASUKAN REVISI UU NO. 23 TAHUN 2014 DARI PEMERINTAH DAERAH\n"
                    f"ID DIM: {it.get('id_dim')}\n"
                    f"Pemerintah Daerah: {daerah} (Tingkat: {it.get('tingkat_wilayah', '-')})\n"
                    f"Provinsi: {it.get('provinsi', '-')}\n"
                    f"Surat Resmi: {it.get('nomor_surat', '-')} (Tanggal: {it.get('tanggal_surat', '-')})\n"
                    f"Penandatangan: {it.get('penandatangan', '-')}\n"
                    f"Lokus Regulasi / Pasal: {pasal}\n"
                    f"Bidang / Sub-Urusan: {it.get('bidang_urusan', '-')} / {it.get('sub_urusan', '-')}\n"
                    f"Pokok Substansi: {it.get('pokok_substansi', '-')}\n"
                    f"Permasalahan Lapangan: {it.get('permasalahan', '-')}\n"
                    f"Rumusan Usulan Perubahan: {it.get('usulan_perubahan', '-')}\n"
                    f"Disposisi 7 Pilar: {it.get('disposisi_kode', '-')} ({it.get('status_rekomendasi', '-')})\n"
                    f"Taksonomi 7 Pilar: {it.get('pilar_dim', '-')}\n"
                    f"Tautan Dokumen GDrive: {it.get('gdrive_url', '-')}"
                )

                meta = {
                    "id_dim": it.get("id_dim"),
                    "kategori_pengusul": "PEMERINTAH_DAERAH",
                    "daerah": daerah,
                    "tingkat_wilayah": it.get("tingkat_wilayah"),
                    "provinsi": it.get("provinsi"),
                    "nomor_surat": it.get("nomor_surat"),
                    "tanggal_surat": it.get("tanggal_surat"),
                    "pasal_terkait": pasal,
                    "pilar_dim": it.get("pilar_dim"),
                    "disposisi_kode": it.get("disposisi_kode"),
                    "status_rekomendasi": it.get("status_rekomendasi"),
                    "gdrive_url": it.get("gdrive_url")
                }

                emb = get_embedding(content)
                if emb:
                    emb_str = "[" + ",".join(str(x) for x in emb) + "]"
                    cur.execute("""
                        INSERT INTO knowledge_documents (id, content, embedding, metadata, namespace)
                        VALUES (%s, %s, %s::vector, %s, %s)
                        ON CONFLICT (id) DO UPDATE SET
                            content = EXCLUDED.content,
                            embedding = EXCLUDED.embedding,
                            metadata = EXCLUDED.metadata,
                            namespace = EXCLUDED.namespace;
                    """, (doc_id, content, emb_str, json.dumps(meta), NS_DAERAH))
                else:
                    cur.execute("""
                        INSERT INTO knowledge_documents (id, content, embedding, metadata, namespace)
                        VALUES (%s, %s, NULL, %s, %s)
                        ON CONFLICT (id) DO UPDATE SET
                            content = EXCLUDED.content,
                            metadata = EXCLUDED.metadata,
                            namespace = EXCLUDED.namespace;
                    """, (doc_id, content, json.dumps(meta), NS_DAERAH))
                daerah_count += 1

            conn.commit()

            # Verifikasi jumlah dokumen per namespace di knowledge_documents
            cur.execute("""
                SELECT namespace, count(*) as jml 
                FROM knowledge_documents 
                WHERE namespace IN (%s, %s)
                GROUP BY namespace;
            """, (NS_DAERAH, NS_KL))
            stats = cur.fetchall()

    print("\n" + "=" * 75)
    print("✅ INGEST RAG SELESAI!")
    for s in stats:
        print(f"   - Namespace '{s['namespace']}': {s['jml']} dokumen aktif")
    print("=" * 75)


if __name__ == "__main__":
    main()
