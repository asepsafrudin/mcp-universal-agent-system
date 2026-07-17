import psycopg
import os
import json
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

# Get column names
cur.execute("SELECT column_name FROM information_schema.columns WHERE table_schema = 'arsip' AND table_name = 'surat_masuk'")
cols = [r[0] for r in cur.fetchall()]

def print_row(title, row):
    print(f"\n--- {title} ---")
    for i, col in enumerate(cols):
        val = row[i]
        # truncate long strings for readability
        if isinstance(val, str) and len(val) > 100:
            val = val[:97] + "..."
        print(f"{col.ljust(20)}: {val}")

# 1. Normal Row
cur.execute(f"SELECT {','.join(cols)} FROM arsip.surat_masuk WHERE file_link LIKE '%drive.google.com%' LIMIT 1")
normal = cur.fetchone()
if normal: print_row("Contoh Data Normal (Link Valid)", normal)

# 2. Salah Kolom Row (Disposisi in file_link)
cur.execute(f"SELECT {','.join(cols)} FROM arsip.surat_masuk WHERE file_link NOT LIKE '%drive.google.com%' AND lower(file_link) != 'null' AND file_link != '' LIMIT 1")
salah = cur.fetchone()
if salah: print_row("Contoh Data Tersasar (Catatan Disposisi masuk ke File Link)", salah)

# 3. Null Row
cur.execute(f"SELECT {','.join(cols)} FROM arsip.surat_masuk WHERE lower(file_link) = 'null' LIMIT 1")
null_row = cur.fetchone()
if null_row: print_row("Contoh Data dengan string 'null'", null_row)

cur.close()
conn.close()
