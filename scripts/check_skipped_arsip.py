import os
import psycopg
from dotenv import load_dotenv
import re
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
    return url

conn = psycopg.connect(
    host=DB_HOST, port=int(DB_PORT),
    dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD
)
cur = conn.cursor()

cur.execute("""
    SELECT kode_surat, no_surat, file_link 
    FROM arsip.surat_masuk 
    WHERE file_link IS NOT NULL AND file_link != ''
""")
arsip_rows = cur.fetchall()

cur.execute("""
    SELECT gdrive_url, summary_ai, confidence_score, status
    FROM vision_results
""")
vision_all = cur.fetchall()

vision_lookup = {}
for v_url, summary, conf, status in vision_all:
    v_id = extract_drive_id(v_url)
    if v_id:
        vision_lookup[v_id] = {
            "summary": summary,
            "confidence": conf,
            "status": status
        }

skipped = []

for row in arsip_rows:
    kode_surat, no_surat, file_link = row
    drive_id = extract_drive_id(file_link)
    
    vision_data = vision_lookup.get(drive_id)
    if not vision_data:
        skipped.append((kode_surat, no_surat, "No Vision Result"))
        continue
        
    if vision_data["status"] != 'success':
        skipped.append((kode_surat, no_surat, f"Vision Status: {vision_data['status']}"))
        continue
        
    if vision_data["confidence"] is None or float(vision_data["confidence"]) < 0.85:
        skipped.append((kode_surat, no_surat, f"Low Confidence: {vision_data['confidence']}"))
        continue
        
    summary = vision_data.get("summary") or ""
    if len(summary) < 20 or "timeout" in summary.lower() or "failed" in summary.lower() or "unavailable" in summary.lower():
        skipped.append((kode_surat, no_surat, f"Summary Filtered: {summary[:30]}..."))
        continue

print(f"Total Arsip rows: {len(arsip_rows)}")
print(f"Total Skipped found: {len(skipped)}")
for s in skipped:
    print(s)

cur.close()
conn.close()
