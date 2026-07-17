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

kode = '0036/L'

print(f"Mencari data untuk Kode Surat: {kode}")
print("-" * 50)

cur.execute("SELECT tujuan_catatan FROM arsip.dispo_tupim WHERE kode_surat = %s", (kode,))
tupim = cur.fetchall()
print("1. Tabel arsip.dispo_tupim (Dispo DJ/TU Pim):")
for r in tupim:
    print("   -", r[0])
if not tupim: print("   (Tidak ada data)")

cur.execute("SELECT tujuan_catatan FROM arsip.dispo_ses WHERE kode_surat = %s", (kode,))
ses = cur.fetchall()
print("\n2. Tabel arsip.dispo_ses (Dispo Ses):")
for r in ses:
    print("   -", r[0])
if not ses: print("   (Tidak ada data)")

# Also let's check one of the "null" records like 0001/L
kode2 = '0001/L'
print(f"\nMencari data untuk Kode Surat: {kode2} (yang file_link-nya null)")
print("-" * 50)
cur.execute("SELECT tujuan_catatan FROM arsip.dispo_tupim WHERE kode_surat = %s", (kode2,))
tupim2 = cur.fetchall()
print("1. Tabel arsip.dispo_tupim:")
for r in tupim2: print("   -", r[0])

cur.execute("SELECT tujuan_catatan FROM arsip.dispo_ses WHERE kode_surat = %s", (kode2,))
ses2 = cur.fetchall()
print("\n2. Tabel arsip.dispo_ses:")
for r in ses2: print("   -", r[0])

cur.close()
conn.close()
