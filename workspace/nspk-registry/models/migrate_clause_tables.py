"""
workspace/nspk-registry/models/migrate_clause_tables.py
Migrasi skema database untuk nspk_klausul_pasal dan nspk_lampiran_tabel di PostgreSQL (mcp_knowledge).
"""

import os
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

DDL_CLAUSES = """
-- 1. Tabel Klausul Pasal NSPK
CREATE TABLE IF NOT EXISTS nspk_klausul_pasal (
    id SERIAL PRIMARY KEY,
    regulasi_id INT NOT NULL REFERENCES nspk_regulasi_master(id) ON DELETE CASCADE,
    bagian_tipe VARCHAR(50) NOT NULL, -- KONSIDERANS_MENIMBANG, KONSIDERANS_MENGINGAT, BATANG_TUBUH, KETENTUAN_PENUTUP, LAMPIRAN
    nomor_bab VARCHAR(50),
    judul_bab TEXT,
    nomor_pasal INT,
    nomor_ayat INT,
    teks_klausul TEXT NOT NULL,
    klasifikasi_nspk VARCHAR(50) DEFAULT 'NORMA', -- NORMA, STANDAR, PROSEDUR, KRITERIA, KEWENANGAN
    entitas_kewenangan VARCHAR(50) DEFAULT 'GENERAL', -- PUSAT, PROVINSI, KABUPATEN_KOTA, BERSAMA, GENERAL
    tsv_search TSVECTOR,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_klausul_regulasi_id ON nspk_klausul_pasal(regulasi_id);
CREATE INDEX IF NOT EXISTS idx_klausul_bagian_tipe ON nspk_klausul_pasal(bagian_tipe);
CREATE INDEX IF NOT EXISTS idx_klausul_pasal_no ON nspk_klausul_pasal(nomor_pasal);
CREATE INDEX IF NOT EXISTS idx_klausul_kewenangan ON nspk_klausul_pasal(entitas_kewenangan);
CREATE INDEX IF NOT EXISTS idx_klausul_tsv ON nspk_klausul_pasal USING GIN(tsv_search);

-- Trigger TSVECTOR untuk klausul pasal
CREATE OR REPLACE FUNCTION nspk_clause_update_tsvector() RETURNS trigger AS $$
BEGIN
    NEW.tsv_search := setweight(to_tsvector('indonesian', coalesce(NEW.teks_klausul, '')), 'A') ||
                      setweight(to_tsvector('simple', coalesce(NEW.klasifikasi_nspk, '') || ' ' || coalesce(NEW.entitas_kewenangan, '')), 'B');
    RETURN NEW;
END
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_nspk_clause_tsvector ON nspk_klausul_pasal;
CREATE TRIGGER trg_nspk_clause_tsvector
BEFORE INSERT OR UPDATE ON nspk_klausul_pasal
FOR EACH ROW EXECUTE FUNCTION nspk_clause_update_tsvector();


-- 2. Tabel Matriks Lampiran Teknis (SPM & Standar Pelayanan)
CREATE TABLE IF NOT EXISTS nspk_lampiran_tabel (
    id SERIAL PRIMARY KEY,
    regulasi_id INT NOT NULL REFERENCES nspk_regulasi_master(id) ON DELETE CASCADE,
    nomor_lampiran VARCHAR(50),
    judul_lampiran TEXT,
    halaman_mulai INT,
    total_baris INT DEFAULT 0,
    data_tabel_json JSONB,
    teks_ringkasan TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_lampiran_regulasi_id ON nspk_lampiran_tabel(regulasi_id);
"""

def migrate():
    print(f"Menghubungkan ke PostgreSQL: {DB_HOST}:{DB_PORT}/{DB_NAME}...")
    with psycopg.connect(
        host=DB_HOST, port=DB_PORT, dbname=DB_NAME, user=DB_USER, password=DB_PASS
    ) as conn:
        with conn.cursor() as cur:
            print("Mengeksekusi DDL nspk_klausul_pasal dan nspk_lampiran_tabel...")
            cur.execute(DDL_CLAUSES)
            conn.commit()
            print("✅ Skema nspk_klausul_pasal dan nspk_lampiran_tabel berhasil diterapkan!")

if __name__ == "__main__":
    migrate()

