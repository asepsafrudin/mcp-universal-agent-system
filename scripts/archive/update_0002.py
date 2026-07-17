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

new_link = "https://drive.google.com/open?id=1d_wMAZfWiMwCLOVoWM7n3tMtU7OMgb31"

cur.execute("UPDATE arsip.surat_masuk SET file_link = %s WHERE kode_surat = '0002/L'", (new_link,))
conn.commit()

print("Berhasil mengupdate link 0002/L di database!")
cur.close()
conn.close()
