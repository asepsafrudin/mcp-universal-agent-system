import psycopg
import os
from dotenv import load_dotenv
from scripts.load_env import load_env

load_env()
DB_HOST = os.getenv("PG_HOST", "localhost")
DB_PORT = os.getenv("PG_PORT", "5433")
DB_NAME = os.getenv("PG_DATABASE", "mcp_knowledge")
DB_USER = os.getenv("PG_USER", "mcp_user")
DB_PASSWORD = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")

conn = psycopg.connect(
    host=DB_HOST, port=int(DB_PORT),
    dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD
)
cur = conn.cursor()

cur.execute("SELECT kode_surat, file_link, disposisi_awal FROM arsip.surat_masuk WHERE kode_surat = '0036/L'")
row = cur.fetchone()

print(f"Hasil untuk 0036/L: {row}")

cur.execute("SELECT COUNT(*) FROM arsip.surat_masuk WHERE file_link LIKE '%drive.google.com%' OR file_link LIKE '%docs.google.com%'")
cnt = cur.fetchone()[0]
print(f"Total valid links now: {cnt}")

cur.close()
conn.close()
