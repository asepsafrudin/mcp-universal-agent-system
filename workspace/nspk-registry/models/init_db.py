"""
workspace/nspk-registry/models/init_db.py
Inisialisasi Skema Database NSPK Living Registry di PostgreSQL (mcp_knowledge).
"""

import os
import sys
from pathlib import Path
import psycopg
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[3]
CORE_ENV = REPO_ROOT / "config" / "env" / ".env.core"
if CORE_ENV.exists():
    load_dotenv(CORE_ENV)
load_dotenv(REPO_ROOT / ".env")

DB_HOST = os.getenv("PG_HOST", "localhost")
DB_PORT = int(os.getenv("PG_PORT", "5433"))
DB_NAME = os.getenv("PG_DATABASE", "mcp_knowledge")
DB_USER = os.getenv("PG_USER", "mcp_user")
DB_PASS = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")

if not DB_PASS:
    raise RuntimeError("DB credential missing: set PG_PASSWORD or POSTGRES_PASSWORD in config/env/.env.core")


DDL_SCHEMA = """
-- 1. Master Regulasi NSPK
CREATE TABLE IF NOT EXISTS nspk_regulasi_master (
    id SERIAL PRIMARY KEY,
    bidang_kode VARCHAR(10) REFERENCES static.uu23_lampiran_bidang(kode),
    bidang_id INT REFERENCES static.uu23_lampiran_bidang(id),
    jenis_regulasi VARCHAR(50) NOT NULL, -- UNDANG_UNDANG, PERATURAN_PEMERINTAH, PERPRES, PERMEN, KEPMEN, SE
    nomor VARCHAR(100) NOT NULL,
    tahun INT NOT NULL,
    judul TEXT NOT NULL,
    instansi_pemrakarsa VARCHAR(255),
    tanggal_pengundangan DATE,
    status_keberlakuan VARCHAR(50) DEFAULT 'BERLAKU', -- BERLAKU, DICABUT, DIUBAH, MENGUBAH
    regulasi_pengganti TEXT,
    url_sumber TEXT,
    url_pdf TEXT,
    sha256_dokumen VARCHAR(64),
    ringkasan_nspk TEXT,
    konsiderans_uu23 TEXT,
    pasal_kewenangan_terkait TEXT,
    sumber_data VARCHAR(100) DEFAULT 'LIGHTPANDA_HARVEST',
    tsv_search TSVECTOR,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_nspk_regulasi UNIQUE (jenis_regulasi, nomor, tahun)
);

-- Index Pencarian & Filter
CREATE INDEX IF NOT EXISTS idx_nspk_bidang_kode ON nspk_regulasi_master(bidang_kode);
CREATE INDEX IF NOT EXISTS idx_nspk_jenis ON nspk_regulasi_master(jenis_regulasi);
CREATE INDEX IF NOT EXISTS idx_nspk_tahun ON nspk_regulasi_master(tahun);
CREATE INDEX IF NOT EXISTS idx_nspk_status ON nspk_regulasi_master(status_keberlakuan);
CREATE INDEX IF NOT EXISTS idx_nspk_tsv ON nspk_regulasi_master USING GIN(tsv_search);

-- Trigger FTS TSVECTOR otomatis
CREATE OR REPLACE FUNCTION nspk_update_tsvector() RETURNS trigger AS $$
BEGIN
    NEW.tsv_search := setweight(to_tsvector('indonesian', coalesce(NEW.judul, '')), 'A') ||
                      setweight(to_tsvector('indonesian', coalesce(NEW.ringkasan_nspk, '')), 'B') ||
                      setweight(to_tsvector('simple', coalesce(NEW.nomor, '') || ' ' || coalesce(NEW.tahun::text, '')), 'A') ||
                      setweight(to_tsvector('indonesian', coalesce(NEW.konsiderans_uu23, '')), 'C');
    NEW.updated_at := CURRENT_TIMESTAMP;
    RETURN NEW;
END
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_nspk_tsvector ON nspk_regulasi_master;
CREATE TRIGGER trg_nspk_tsvector
BEFORE INSERT OR UPDATE ON nspk_regulasi_master
FOR EACH ROW EXECUTE FUNCTION nspk_update_tsvector();


-- 2. Amanat Pendelegasian UU 23/2014
CREATE TABLE IF NOT EXISTS nspk_amanat_delegasi (
    id SERIAL PRIMARY KEY,
    pasal_uu23_nomor INT NOT NULL,
    ayat_uu23_nomor INT,
    bunyi_amanat TEXT NOT NULL,
    bentuk_delegasi VARCHAR(50), -- PP, PERPRES, PERMEN
    regulasi_id INT REFERENCES nspk_regulasi_master(id) ON DELETE SET NULL,
    status_pemenuhan VARCHAR(50) DEFAULT 'BELUM_TERBIT', -- TERPENUHI, BELUM_TERBIT, KEDALUWARSA
    keterangan TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_amanat_pasal ON nspk_amanat_delegasi(pasal_uu23_nomor);
CREATE INDEX IF NOT EXISTS idx_amanat_status ON nspk_amanat_delegasi(status_pemenuhan);


-- 3. Riwayat & Lineage Perubahan Regulasi
CREATE TABLE IF NOT EXISTS nspk_riwayat_perubahan (
    id SERIAL PRIMARY KEY,
    regulasi_id INT REFERENCES nspk_regulasi_master(id) ON DELETE CASCADE,
    tipe_peristiwa VARCHAR(50) NOT NULL, -- DICABUT_OLEH, MENGUBAH, DIUBAH_OLEH
    regulasi_relasi_nomor TEXT NOT NULL,
    keterangan TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_riwayat_regulasi_id ON nspk_riwayat_perubahan(regulasi_id);
"""

def init_database():
    print(f"Menghubungkan ke PostgreSQL: {DB_HOST}:{DB_PORT}/{DB_NAME} sebagai {DB_USER}...")
    with psycopg.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASS
    ) as conn:
        with conn.cursor() as cur:
            print("Mengeksekusi skema DDL nspk-registry...")
            cur.execute(DDL_SCHEMA)
            conn.commit()
            print("✅ Skema database nspk_regulasi_master, nspk_amanat_delegasi, dan nspk_riwayat_perubahan berhasil diinisialisasi!")

if __name__ == "__main__":
    init_database()
