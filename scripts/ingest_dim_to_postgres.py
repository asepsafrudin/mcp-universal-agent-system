import os
import json
import psycopg2
from psycopg2.extras import execute_values
from dotenv import load_dotenv

# Load env (TASK-154: config/env is the single source; the root .env was retired
# to .env.deprecated.20260929). .env.core holds the POSTGRES_* credentials.
for env_f in ['/home/aseps/MCP/config/env/.env.core', '/home/aseps/MCP/config/env/.env.workspace']:
    if os.path.exists(env_f):
        load_dotenv(env_f)

pg_host = os.getenv('POSTGRES_HOST', 'localhost')
pg_port = os.getenv('POSTGRES_PORT', '5433')
pg_db = os.getenv('POSTGRES_DB', 'mcp_knowledge')
pg_user = os.getenv('POSTGRES_USER', 'postgres')
pg_pass = os.getenv('POSTGRES_PASSWORD')
if not pg_pass:
    raise SystemExit(
        "POSTGRES_PASSWORD kosong. Muat dari config/env/.env.core (lihat docs/00-meta) "
        "sebelum menjalankan skrip ini — tidak ada fallback literal demi higiene secret (TASK-340)."
    )

master_path = '/home/aseps/MCP/storage/reports/master_dim_24_kl_uu23.json'
with open(master_path, 'r', encoding='utf-8') as f:
    master_data = json.load(f)

items = master_data.get('items', [])
print(f"Read {len(items)} items from master DIM json.")

conn = psycopg2.connect(host=pg_host, port=pg_port, dbname=pg_db, user=pg_user, password=pg_pass)
cur = conn.cursor()

# 1. Create / Replace dedicated table: dim_uu23_konsolidasi
create_table_sql = """
CREATE TABLE IF NOT EXISTS dim_uu23_konsolidasi (
    id SERIAL PRIMARY KEY,
    id_dim VARCHAR(64) UNIQUE NOT NULL,
    instansi VARCHAR(255) NOT NULL,
    nomor_surat VARCHAR(128),
    tanggal_surat VARCHAR(64),
    penandatangan VARCHAR(255),
    pasal_terkait TEXT,
    pokok_substansi TEXT,
    permasalahan TEXT,
    usulan_perubahan TEXT,
    pilar_dim VARCHAR(128),
    kategori_aksi VARCHAR(128),
    status_inventarisasi VARCHAR(128),
    gdrive_url TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_dim_instansi ON dim_uu23_konsolidasi(instansi);
CREATE INDEX IF NOT EXISTS idx_dim_pilar ON dim_uu23_konsolidasi(pilar_dim);
CREATE INDEX IF NOT EXISTS idx_dim_status ON dim_uu23_konsolidasi(status_inventarisasi);
"""
cur.execute(create_table_sql)

# 2. Upsert items
upsert_sql = """
INSERT INTO dim_uu23_konsolidasi (
    id_dim, instansi, nomor_surat, tanggal_surat, penandatangan,
    pasal_terkait, pokok_substansi, permasalahan, usulan_perubahan,
    pilar_dim, kategori_aksi, status_inventarisasi, gdrive_url
) VALUES %s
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
    gdrive_url = EXCLUDED.gdrive_url;
"""

records = [
    (
        it['id_dim'], it['instansi'], it['nomor_surat'], it['tanggal_surat'], it['penandatangan'],
        it['pasal_terkait'], it['pokok_substansi'], it['permasalahan'], it['usulan_perubahan'],
        it['pilar_dim'], it['kategori_aksi'], it['status_inventarisasi'], it['gdrive_url']
    )
    for it in items
]

execute_values(cur, upsert_sql, records)
conn.commit()

# Verify count
cur.execute("SELECT count(*) FROM dim_uu23_konsolidasi;")
total_rows = cur.fetchone()[0]
print(f"✅ Ingestion Successful: Table 'dim_uu23_konsolidasi' contains {total_rows} rows.")

# Group by pilar
cur.execute("SELECT pilar_dim, count(*) FROM dim_uu23_konsolidasi GROUP BY pilar_dim ORDER BY count(*) DESC;")
print("\n--- DISTRIBUSI PILAR DI DATABASE ---")
for r in cur.fetchall():
    print(f"  {r[0]}: {r[1]} rows")

conn.close()
