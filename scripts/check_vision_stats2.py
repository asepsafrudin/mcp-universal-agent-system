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

cur.execute("SELECT count(*) FROM public.vision_results WHERE status = 'success'")
cnt_success = cur.fetchone()[0]

cur.execute("SELECT count(*) FROM public.vision_results")
cnt_total = cur.fetchone()[0]

print(f"Total di tabel vision_results: {cnt_total}")
print(f"Total sukses: {cnt_success}")

cur.close()
conn.close()
