import psycopg
import os
import re
from dotenv import load_dotenv
from scripts.load_env import load_env

load_env()
DB_HOST = os.getenv("PG_HOST", "localhost")
DB_PORT = os.getenv("PG_PORT", "5433")
DB_NAME = os.getenv("PG_DATABASE", "mcp_knowledge")
DB_USER = os.getenv("PG_USER", "mcp_user")
DB_PASSWORD = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")

def extract_drive_id(url):
    if not url: return ""
    m = re.search(r'id=([^&]+)', url)
    if m: return m.group(1)
    m = re.search(r'/d/([^/]+)', url)
    if m: return m.group(1)
    return ""

conn = psycopg.connect(
    host=DB_HOST, port=int(DB_PORT),
    dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD
)
cur = conn.cursor()
cur.execute("SELECT file_link FROM arsip.surat_masuk WHERE file_link IS NOT NULL AND file_link != '' AND lower(file_link) != 'null'")
rows = cur.fetchall()

unmatched = []
for r in rows:
    link = r[0]
    if not extract_drive_id(link):
        unmatched.append(link)

print(f"Total valid links: {len(rows)}")
print(f"Unmatched valid links: {len(unmatched)}")
for i in range(min(10, len(unmatched))):
    print(unmatched[i])
