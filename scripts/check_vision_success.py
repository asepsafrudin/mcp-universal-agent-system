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

cur.execute("SELECT COUNT(*) FROM public.vision_results WHERE status = 'success'")
print(f"Total SUCCESS di vision_results: {cur.fetchone()[0]}")

cur.close()
conn.close()
