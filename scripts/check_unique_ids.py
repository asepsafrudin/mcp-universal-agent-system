import psycopg
import os
import re
from dotenv import load_dotenv
from scripts.load_env import load_env

load_env()
conn = psycopg.connect(
    host=os.getenv("PG_HOST", "localhost"), port=int(os.getenv("PG_PORT", "5433")),
    dbname=os.getenv("PG_DATABASE", "mcp_knowledge"), user=os.getenv("PG_USER", "mcp_user"), password=os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")
)
cur = conn.cursor()

cur.execute("SELECT file_link FROM arsip.surat_masuk WHERE file_link IS NOT NULL AND file_link != ''")
rows = cur.fetchall()

def extract_drive_id(url):
    if not url: return ""
    m = re.search(r'id=([^&]+)', url)
    if m: return m.group(1)
    m = re.search(r'/d/([^/]+)', url)
    if m: return m.group(1)
    return ""

ids = set()
for r in rows:
    vid = extract_drive_id(r[0])
    if vid: ids.add(vid)

print(f"Total Unique IDs in surat_masuk: {len(ids)}")

cur.execute("SELECT gdrive_url FROM public.vision_results WHERE status = 'success'")
vrows = cur.fetchall()
vids = set()
for r in vrows:
    vid = extract_drive_id(r[0])
    if vid: vids.add(vid)

print(f"Total Unique IDs in vision_results (success): {len(vids)}")

diff = ids - vids
print(f"IDs that are in surat_masuk but NOT in vision_results: {len(diff)}")

cur.close()
conn.close()
