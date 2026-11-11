"""
Sinkronisasi Terpadu Saran & Masukan (DIM) Pemda dan K/L ke PostgreSQL
Target Tabel: dim_uu23_konsolidasi di database mcp_knowledge.
Sumber Data:
- storage/reports/master_dim_pemda_uu23.json (201 Butir Pemda)
- storage/reports/master_dim_24_kl_uu23.json (109 Butir K/L)
Operasi: Idempotent UPSERT (ON CONFLICT id_dim DO UPDATE)
"""

import os
import sys
import json
import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv

# Load env konfigurasi database: dahulukan .env.core yang memuat password otoritatif
load_dotenv("/home/aseps/MCP/config/env/.env.core", override=True)
load_dotenv("/home/aseps/MCP/workspace/korespondensi-server/.env")
load_dotenv("/home/aseps/MCP/config/env/.env.core", override=True)

PG_HOST = os.getenv("POSTGRES_HOST") or os.getenv("PG_HOST", "localhost")
PG_PORT = int(os.getenv("POSTGRES_PORT") or os.getenv("PG_PORT", "5433"))
PG_DATABASE = os.getenv("POSTGRES_DB") or os.getenv("PG_DATABASE", "mcp_knowledge")
PG_USER = os.getenv("POSTGRES_USER") or os.getenv("PG_USER", "mcp_user")
PG_PASSWORD = os.getenv("POSTGRES_PASSWORD") or os.getenv("PG_PASSWORD")

STORAGE_REPORTS = "/home/aseps/MCP/storage/reports"
PEMDA_JSON = os.path.join(STORAGE_REPORTS, "master_dim_pemda_uu23.json")
KL_JSON = os.path.join(STORAGE_REPORTS, "master_dim_24_kl_uu23.json")


def connect_db():
    return psycopg.connect(
        host=PG_HOST,
        port=PG_PORT,
        dbname=PG_DATABASE,
        user=PG_USER,
        password=PG_PASSWORD,
        row_factory=dict_row
    )


def sync_dim():
    print("=" * 70)
    print("SINKRONISASI SARAN & MASUKAN (DIM) KE POSTGRESQL `dim_uu23_konsolidasi`")
    print(f"Host: {PG_HOST}:{PG_PORT} | DB: {PG_DATABASE} | User: {PG_USER}")
    print("=" * 70)

    # 1. Validasi Keberadaan Berkas
    if not os.path.exists(PEMDA_JSON):
        raise FileNotFoundError(f"Berkas tidak ditemukan: {PEMDA_JSON}")
    if not os.path.exists(KL_JSON):
        raise FileNotFoundError(f"Berkas tidak ditemukan: {KL_JSON}")

    with open(PEMDA_JSON, "r", encoding="utf-8") as f:
        pemda_data = json.load(f)
    with open(KL_JSON, "r", encoding="utf-8") as f:
        kl_data = json.load(f)

    pemda_items = pemda_data.get("items", [])
    kl_items = kl_data.get("items", [])

    print(f"📦 Ditemukan {len(pemda_items)} butir DIM Pemda (16 Daerah).")
    print(f"📦 Ditemukan {len(kl_items)} butir DIM K/L (24 Instansi).")
    print(f"📊 Total butir target: {len(pemda_items) + len(kl_items)} butir.")

    upsert_sql = """
        INSERT INTO dim_uu23_konsolidasi (
            id_dim,
            instansi,
            nomor_surat,
            tanggal_surat,
            penandatangan,
            pasal_terkait,
            pokok_substansi,
            permasalahan,
            usulan_perubahan,
            pilar_dim,
            kategori_aksi,
            status_inventarisasi,
            gdrive_url,
            sumber_kutipan
        ) VALUES (
            %(id_dim)s,
            %(instansi)s,
            %(nomor_surat)s,
            %(tanggal_surat)s,
            %(penandatangan)s,
            %(pasal_terkait)s,
            %(pokok_substansi)s,
            %(permasalahan)s,
            %(usulan_perubahan)s,
            %(pilar_dim)s,
            %(kategori_aksi)s,
            %(status_inventarisasi)s,
            %(gdrive_url)s,
            %(sumber_kutipan)s
        )
        ON CONFLICT (id_dim) DO UPDATE SET
            instansi = EXCLUDED.instansi,
            nomor_surat = EXCLUDED.nomor_surat,
            tanggal_surat = EXCLUDED.tanggal_surat,
            penandatangan = EXCLUDED.penandatangan,
            pasal_terkait = EXCLUDED.pasal_terkait,
            pokok_substansi = EXCLUDED.pokok_substansi,
            permasalahan = EXCLUDED.permasalahan,
            usulan_perubahan = EXCLUDED.usulan_perubahan,
            pilar_dim = EXCLUDED.pilar_dim,
            kategori_aksi = EXCLUDED.kategori_aksi,
            status_inventarisasi = EXCLUDED.status_inventarisasi,
            gdrive_url = EXCLUDED.gdrive_url,
            sumber_kutipan = EXCLUDED.sumber_kutipan;
    """

    with connect_db() as conn:
        with conn.cursor() as cur:
            # Hitung baseline sebelum sinkronisasi
            cur.execute("SELECT count(*) as cnt FROM dim_uu23_konsolidasi;")
            baseline_count = cur.fetchone()["cnt"]
            print(f"\n🔍 Baseline jumlah baris saat ini: {baseline_count}")

            # Proses Masukan K/L
            print("\n🚀 Memproses butir masukan K/L...")
            for it in kl_items:
                params = {
                    "id_dim": it.get("id_dim"),
                    "instansi": it.get("instansi") or "Kementerian / Lembaga",
                    "nomor_surat": it.get("nomor_surat"),
                    "tanggal_surat": it.get("tanggal_surat"),
                    "penandatangan": it.get("penandatangan"),
                    "pasal_terkait": it.get("pasal_terkait"),
                    "pokok_substansi": it.get("pokok_substansi"),
                    "permasalahan": it.get("permasalahan"),
                    "usulan_perubahan": it.get("usulan_perubahan"),
                    "pilar_dim": it.get("pilar_dim"),
                    "kategori_aksi": it.get("kategori_aksi"),
                    "status_inventarisasi": it.get("status_inventarisasi"),
                    "gdrive_url": it.get("gdrive_url"),
                    "sumber_kutipan": json.dumps(it.get("sumber_kutipan", []), ensure_ascii=False)
                }
                cur.execute(upsert_sql, params)

            # Proses Masukan Pemda
            print("🚀 Memproses butir masukan Pemda...")
            for it in pemda_items:
                pemda_kutipan = {
                    "disposisi_kode": it.get("disposisi_kode", "APPROVED"),
                    "status_rekomendasi": it.get("status_rekomendasi", "✅ Disetujui (Approved)"),
                    "bidang_urusan": it.get("bidang_urusan", ""),
                    "sub_urusan": it.get("sub_urusan", ""),
                    "tingkat_wilayah": it.get("tingkat_wilayah", ""),
                    "provinsi": it.get("provinsi", ""),
                    "filename": it.get("filename", ""),
                    "raw_kutipan": it.get("sumber_kutipan", [])
                }
                params = {
                    "id_dim": it.get("id_dim"),
                    "instansi": it.get("daerah") or it.get("instansi_pengusul") or "Pemerintah Daerah",
                    "nomor_surat": it.get("nomor_surat"),
                    "tanggal_surat": it.get("tanggal_surat"),
                    "penandatangan": it.get("penandatangan"),
                    "pasal_terkait": it.get("pasal_terkait"),
                    "pokok_substansi": it.get("pokok_substansi"),
                    "permasalahan": it.get("permasalahan"),
                    "usulan_perubahan": it.get("usulan_perubahan"),
                    "pilar_dim": it.get("pilar_dim"),
                    "kategori_aksi": it.get("kategori_aksi"),
                    "status_inventarisasi": it.get("status_inventarisasi") or it.get("status_rekomendasi"),
                    "gdrive_url": it.get("gdrive_url"),
                    "sumber_kutipan": json.dumps(pemda_kutipan, ensure_ascii=False)
                }
                cur.execute(upsert_sql, params)

            conn.commit()

            # Verifikasi akhir
            cur.execute("SELECT count(*) as cnt FROM dim_uu23_konsolidasi;")
            final_count = cur.fetchone()["cnt"]

            cur.execute("""
                SELECT 
                    CASE 
                        WHEN id_dim LIKE 'DIM-UU23-KAB-%' OR id_dim LIKE 'DIM-UU23-KOTA-%' OR id_dim LIKE 'DIM-UU23-PROV-%' THEN 'PEMDA'
                        ELSE 'KEMENTERIAN_LEMBAGA'
                    END as asal_kategori,
                    count(*) as jml
                FROM dim_uu23_konsolidasi
                GROUP BY asal_kategori;
            """)
            breakdown = cur.fetchall()

    print("\n" + "=" * 70)
    print("✅ SINKRONISASI RELASIONAL BERHASIL!")
    print(f"📊 Baseline Baris: {baseline_count} -> Baris Akhir: {final_count}")
    for b in breakdown:
        print(f"   - {b['asal_kategori']}: {b['jml']} butir")
    print("=" * 70)


if __name__ == "__main__":
    sync_dim()
