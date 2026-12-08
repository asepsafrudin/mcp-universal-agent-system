import os
import json
import psycopg2
from psycopg2.extras import execute_values
from dotenv import load_dotenv

BASE_DIR = "/home/aseps/MCP"
REPORTS_DIR = os.path.join(BASE_DIR, "storage/reports")
master_file = os.path.join(REPORTS_DIR, "master_dim_24_kl_uu23.json")

with open(master_file, "r", encoding="utf-8") as f:
    master = json.load(f)

# Build Citation Generators for each item
def generate_citations(it):
    instansi = it.get("instansi", "")
    nomor_surat = it.get("nomor_surat", "")
    pasal_terkait = it.get("pasal_terkait", "")
    gdrive_url = it.get("gdrive_url", "")
    id_dim = it.get("id_dim", "")
    pilar = it.get("pilar_dim", "")
    
    citations = []
    
    # 1. Official GDrive Source Document Citation
    if gdrive_url:
        citations.append({
            "tipe": "DOKUMEN_SUMBER_RESMI",
            "label": f"Surat & Matriks Resmi {instansi}",
            "deskripsi": f"Naskah otentik surat nomor {nomor_surat} yang tersimpan di Google Drive repository.",
            "url": gdrive_url,
            "target": "_blank",
            "kategori": "eksternal"
        })
        
    # 2. UU 23/2014 Lokus Citation Link
    if "Pasal" in pasal_terkait:
        # Extract article number if any
        import re
        m = re.search(r'Pasal\s+(\d+)', pasal_terkait)
        pasal_no = m.group(1) if m else "1"
        citations.append({
            "tipe": "LOKUS_UU23_BATANG_TUBUH",
            "label": f"Naskah Asli UU 23/2014 ({pasal_terkait})",
            "deskripsi": f"Tautan langsung ke modul Naskah Otentik Batang Tubuh Pasal {pasal_no}.",
            "url": f"/evaluasi-uu23/naskah-asli?search=Pasal%20{pasal_no}",
            "target": "_self",
            "kategori": "internal"
        })
    elif "Lampiran" in pasal_terkait or "Huruf" in pasal_terkait:
        # Extract letter code if any
        import re
        m = re.search(r'Huruf\s+([A-Z]+)', pasal_terkait)
        kode = m.group(1) if m else ""
        citations.append({
            "tipe": "LOKUS_UU23_LAMPIRAN",
            "label": f"Naskah Lampiran UU 23/2014 ({pasal_terkait})",
            "deskripsi": f"Tautan langsung ke modul Lampiran Pembagian 32 Urusan Pemerintahan.",
            "url": f"/evaluasi-uu23/lampiran?bidang={kode}" if kode else "/evaluasi-uu23/lampiran",
            "target": "_self",
            "kategori": "internal"
        })
        
    # 3. NSPK & Related Sectoral Law Citation Link
    nspk_keyword = ""
    if "Kesehatan" in instansi or "BPOM" in instansi:
        nspk_keyword = "Kesehatan"
    elif "Pangan" in instansi or "Bapanas" in instansi:
        nspk_keyword = "Pangan"
    elif "Sosial" in instansi:
        nspk_keyword = "Sosial"
    elif "Ketenagakerjaan" in instansi or "Naker" in instansi:
        nspk_keyword = "Ketenagakerjaan"
    elif "Siber" in instansi or "BSSN" in instansi or "Kominfo" in instansi:
        nspk_keyword = "Komunikasi"
    elif "Arsip" in instansi or "ANRI" in instansi:
        nspk_keyword = "Kearsipan"
    elif "Pertanahan" in instansi or "ATR" in instansi:
        nspk_keyword = "Pertanahan"
        
    if nspk_keyword:
        citations.append({
            "tipe": "REGULASI_NSPK_SEKTORAL",
            "label": f"Inventaris NSPK Sektor {nspk_keyword}",
            "deskripsi": f"Rujukan regulasi pelaksana dan NSPK Kementerian terkait di database evaluasi.",
            "url": f"/evaluasi-uu23/nspk?search={nspk_keyword}",
            "target": "_self",
            "kategori": "internal"
        })
        
    # 4. Korespondensi Surat Masuk Citation Link
    if nomor_surat and nomor_surat != "—":
        citations.append({
            "tipe": "ARSIP_KORESPONDENSI",
            "label": f"Arsip Korespondensi: {nomor_surat}",
            "deskripsi": f"Penelusuran berkas surat masuk pada modul Korespondensi & Arsip Ditjen Bangda.",
            "url": f"/evaluasi-uu23/korespondensi?search={nomor_surat}",
            "target": "_self",
            "kategori": "internal"
        })
        
    return citations

# Enrich all items
enriched_items = []
for it in master["items"]:
    citations = generate_citations(it)
    it["sumber_kutipan"] = citations
    enriched_items.append(it)

master["items"] = enriched_items

with open(master_file, "w", encoding="utf-8") as f:
    json.dump(master, f, indent=2, ensure_ascii=False)

print(f"✅ Enriched {len(enriched_items)} items with structured citation links in master JSON!")

# Ingest / Update PostgreSQL table dim_uu23_konsolidasi with sumber_kutipan (JSONB)
# TASK-154: config/env is the single source; the root .env was retired to
# .env.deprecated.20260929. .env.core holds the POSTGRES_* credentials.
for env_f in ['/home/aseps/MCP/config/env/.env.core', '/home/aseps/MCP/config/env/.env.workspace']:
    if os.path.exists(env_f):
        load_dotenv(env_f)

pg_host = os.getenv('POSTGRES_HOST', 'localhost')
pg_port = os.getenv('POSTGRES_PORT', '5433')
pg_db = os.getenv('POSTGRES_DB', 'mcp_knowledge')
pg_user = os.getenv('POSTGRES_USER', 'postgres')
pg_pass = os.getenv('POSTGRES_PASSWORD')
if not pg_pass:
    raise SystemExit(
        "POSTGRES_PASSWORD kosong. Muat dari config/env/.env.core (lihat docs/00-meta) "
        "sebelum menjalankan skrip ini — tidak ada fallback literal demi higiene secret (TASK-340)."
    )

conn = psycopg2.connect(host=pg_host, port=pg_port, dbname=pg_db, user=pg_user, password=pg_pass)
cur = conn.cursor()

cur.execute("ALTER TABLE dim_uu23_konsolidasi ADD COLUMN IF NOT EXISTS sumber_kutipan JSONB;")

for it in enriched_items:
    cur.execute("""
        UPDATE dim_uu23_konsolidasi 
        SET sumber_kutipan = %s
        WHERE id_dim = %s;
    """, (json.dumps(it["sumber_kutipan"]), it["id_dim"]))

conn.commit()
cur.execute("SELECT count(*) FROM dim_uu23_konsolidasi WHERE sumber_kutipan IS NOT NULL;")
print(f"✅ Database PostgreSQL dim_uu23_konsolidasi updated: {cur.fetchone()[0]} rows have structured citation links!")
conn.close()
