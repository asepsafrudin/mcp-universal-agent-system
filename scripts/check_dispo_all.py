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

cur.execute("SELECT count(*) FROM arsip.dispo_tupim")
count_tupim = cur.fetchone()[0]

cur.execute("SELECT count(*) FROM arsip.dispo_ses")
count_ses = cur.fetchone()[0]

cur.execute("SELECT kode_surat, tujuan_catatan FROM arsip.dispo_tupim WHERE tujuan_catatan LIKE '%[Link:%'")
tupim_links = cur.fetchall()

cur.execute("SELECT kode_surat, tujuan_catatan FROM arsip.dispo_ses WHERE tujuan_catatan LIKE '%[Link:%'")
ses_links = cur.fetchall()

print(f"Total baris di dispo_tupim: {count_tupim}")
print(f"Total baris di dispo_ses: {count_ses}")

print(f"\nAda {len(tupim_links)} data di dispo_tupim yang memiliki link. Contoh:")
for r in tupim_links[:3]:
    print(" -", r)

print(f"\nAda {len(ses_links)} data di dispo_ses yang memiliki link. Contoh:")
for r in ses_links[:3]:
    print(" -", r)

cur.close()
conn.close()
