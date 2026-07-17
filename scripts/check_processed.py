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

cur.execute("SELECT file_name, gdrive_url FROM public.vision_results WHERE gdrive_url LIKE '%1d_wMAZfWiMwCLOVoWM7n3tMtU7OMgb31%'")
rows = cur.fetchall()

if rows:
    print(f"ID 1d_wMAZfWiMwCLOVoWM7n3tMtU7OMgb31 SUDAH ada di vision_results!")
    for r in rows:
        print(r)
else:
    print("ID belum diproses.")

cur.close()
conn.close()
