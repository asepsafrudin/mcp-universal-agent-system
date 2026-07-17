import psycopg
import os
from dotenv import load_dotenv
from scripts.load_env import load_env

load_env()
conn = psycopg.connect(
    host=os.getenv("PG_HOST", "localhost"), port=int(os.getenv("PG_PORT", "5433")),
    dbname=os.getenv("PG_DATABASE", "mcp_knowledge"), user=os.getenv("PG_USER", "mcp_user"), password=os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")
)
cur = conn.cursor()
cur.execute("SELECT file_name, extracted_text FROM public.vision_results WHERE id = '468b7edb-0fed-436e-88be-741341435707'")
row = cur.fetchone()

if row:
    print(f"==================================================")
    print(f"FILE: {row[0]}")
    print(f"==================================================")
    print(f"HASIL OCR (500 Karakter Pertama):")
    print(f"{str(row[1])[:500]}...")
    print(f"==================================================")

cur.close()
conn.close()
