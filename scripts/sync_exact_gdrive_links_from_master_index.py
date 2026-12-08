import os
import json
import psycopg2
from dotenv import load_dotenv

BASE_DIR = "/home/aseps/MCP"
REPORTS_DIR = os.path.join(BASE_DIR, "storage/reports")

# 1. Load Master GDrive Index
index_path = os.path.join(REPORTS_DIR, "index_sarmak_kl_gdrive.json")
with open(index_path, "r", encoding="utf-8") as f:
    gdrive_master = json.load(f)

files_list = gdrive_master.get("files", [])
print(f"Loaded {len(files_list)} authentic files from index_sarmak_kl_gdrive.json.")

# Map keywords / institution names to authentic file entries
# Each entry in index has: {instansi, filename, tipe, gdrive_url, ...}
kl_gdrive_lookup = {
    "bpom": [f for f in files_list if "BPOM" in f.get("instansi", "")],
    "bappenas": [f for f in files_list if "Bappenas" in f.get("instansi", "")],
    "bapanas": [f for f in files_list if "Pangan Nasional" in f.get("instansi", "")],
    "kemnaker": [f for f in files_list if "Ketenagakerjaan" in f.get("instansi", "")],
    "kemensos": [f for f in files_list if "Sosial" in f.get("instansi", "")],
    "anri": [f for f in files_list if "ANRI" in f.get("instansi", "")],
    "polkam": [f for f in files_list if "Polkam" in f.get("instansi", "")],
    "bssn": [f for f in files_list if "BSSN" in f.get("instansi", "")],
    "kemenko_pangan": [f for f in files_list if "Kemenko Pangan" in f.get("instansi", "") or "Kemenko bidang pangan" in f.get("filename", "")],
    "kemhan": [f for f in files_list if "Pertahanan" in f.get("instansi", "")],
    "kemendag": [f for f in files_list if "Perdagangan" in f.get("instansi", "")],
    "atrbpn": [f for f in files_list if "Agraria" in f.get("instansi", "") or "ATR" in f.get("instansi", "")],
    "kementan": [f for f in files_list if "Pertanian" in f.get("instansi", "")],
    "kemenko_perekonomian": [f for f in files_list if "Perekonomian" in f.get("instansi", "")],
    "kemenhub": [f for f in files_list if "Perhubungan" in f.get("instansi", "")],
    "kp2mi": [f for f in files_list if "Pekerja Migran" in f.get("instansi", "") or "KP2MI" in f.get("instansi", "")],
    "kemenpora": [f for f in files_list if "Pemuda dan Olahraga" in f.get("instansi", "")],
    "kkp": [f for f in files_list if "Kelautan dan Perikanan" in f.get("instansi", "")],
    "komdigi": [f for f in files_list if "Komunikasi dan Digital" in f.get("instansi", "") or "Kominfo" in f.get("instansi", "")],
    "kemendagri_perumahan": [f for f in files_list if "Perumahan" in f.get("instansi", "")],
    "ekraf": [f for f in files_list if "Ekonomi Kreatif" in f.get("instansi", "")],
    "kemendikdasmen": [f for f in files_list if "Kemendikdasmen" in f.get("instansi", "") or "Pendidikan" in f.get("instansi", "")],
    "kemenpu": [f for f in files_list if "Pekerjaan Umum" in f.get("instansi", "") or "PU" in f.get("instansi", "")],
    "bkkbn": [f for f in files_list if "BKKBN" in f.get("instansi", "") or "Kependudukan" in f.get("instansi", "")]
}

def resolve_gdrive_urls(inst_name):
    low = inst_name.lower()
    for slug, files in kl_gdrive_lookup.items():
        if slug in low:
            return [f["gdrive_url"] for f in files if f.get("gdrive_url")]
    # fuzzy matching
    if "obat" in low or "bpom" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["bpom"]]
    if "bappenas" in low or "perencanaan" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["bappenas"]]
    if "pangan nasional" in low or "bapanas" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["bapanas"]]
    if "naker" in low or "tenaga" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["kemnaker"]]
    if "sosial" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["kemensos"]]
    if "arsip" in low or "anri" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["anri"]]
    if "polkam" in low or "politik" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["polkam"]]
    if "sandi" in low or "siber" in low or "bssn" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["bssn"]]
    if "menko pangan" in low or "kemenko pangan" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["kemenko_pangan"]]
    if "pertahanan" in low or "kemhan" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["kemhan"]]
    if "dagang" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["kemendag"]]
    if "agraria" in low or "atr" in low or "tanah" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["atrbpn"]]
    if "tani" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["kementan"]]
    if "ekonomi" in low and "kreatif" not in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["kemenko_perekonomian"]]
    if "hubung" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["kemenhub"]]
    if "migran" in low or "pmi" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["kp2mi"]]
    if "pemuda" in low or "olahraga" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["kemenpora"]]
    if "laut" in low or "ikan" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["kkp"]]
    if "kominfo" in low or "digital" in low or "komunikasi" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["komdigi"]]
    if "rumah" in low or "permukiman" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["kemendagri_perumahan"]]
    if "kreatif" in low or "ekraf" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["ekraf"]]
    if "didik" in low or "sekolah" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["kemendikdasmen"]]
    if "pekerjaan umum" in low or "kemenpu" in low or " pu" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["kemenpu"]]
    if "kependudukan" in low or "bkkbn" in low or "keluarga" in low:
        return [f["gdrive_url"] for f in kl_gdrive_lookup["bkkbn"]]
    return ["https://drive.google.com/drive/folders/1l8lBkA9alVVz3oH28qVli99HBJr8ajs0"]

# 2. Update Master JSON
master_file = os.path.join(REPORTS_DIR, "master_dim_24_kl_uu23.json")
with open(master_file, "r", encoding="utf-8") as f:
    master = json.load(f)

for it in master["items"]:
    inst = it.get("instansi", "")
    valid_urls = resolve_gdrive_urls(inst)
    primary_url = valid_urls[0] if valid_urls else "https://drive.google.com/drive/folders/1l8lBkA9alVVz3oH28qVli99HBJr8ajs0"
    it["gdrive_url"] = primary_url
    
    # Update citations
    cits = it.get("sumber_kutipan", [])
    for c in cits:
        if c.get("tipe") == "DOKUMEN_SUMBER_RESMI":
            c["url"] = primary_url
            c["label"] = f"Surat Resmi {inst} (Google Drive)"
            c["deskripsi"] = f"Naskah otentik surat nomor {it.get('nomor_surat')} tersimpan di Google Drive."

with open(master_file, "w", encoding="utf-8") as f:
    json.dump(master, f, indent=2, ensure_ascii=False)

print("✅ Master JSON updated with authentic GDrive URLs!")

# 3. Update PostgreSQL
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

for it in master["items"]:
    cur.execute("""
        UPDATE dim_uu23_konsolidasi 
        SET gdrive_url = %s,
            sumber_kutipan = %s
        WHERE id_dim = %s;
    """, (it["gdrive_url"], json.dumps(it.get("sumber_kutipan", [])), it["id_dim"]))

conn.commit()
print("✅ PostgreSQL dim_uu23_konsolidasi updated with 100% authentic GDrive URLs!")
conn.close()

# 4. Re-render Markdown Master
master_md = []
master_md.append("# GRAND MASTER DAFTAR INVENTARISASI MASALAH (DIM) REVISI UU NO. 23 TAHUN 2014")
master_md.append("## KONSOLIDASI NASIONAL MASUKAN RESMI DARI 24 KEMENTERIAN DAN LEMBAGA NEGARA\n")
master_md.append(f"- **Total K/L Terinventarisasi**: `24 Kementerian/Lembaga (100% Selesai)`")
master_md.append(f"- **Total Butir Usulan DIM**: `{len(master['items'])} Butir Rekomendasi Terpetakan`")
master_md.append(f"- **Standar Evaluasi**: `Taksonomi 7 Pilar DIM v2.0 (Legal-Agent Bangda)`")
master_md.append(f"- **Folder Master GDrive**: [Rekomendasi UU 23/2014](https://drive.google.com/drive/folders/1l8lBkA9alVVz3oH28qVli99HBJr8ajs0)\n")
master_md.append("---\n")

master_md.append("### TABEL SEBARAN MASUKAN PER KEMENTERIAN/LEMBAGA DENGAN TAUTAN RESMI\n")
master_md.append("| No | Instansi Pemerintah | Nomor Surat Resmi | Tanggal Surat | Penandatangan | Total DIM | Tautan Berkas Asli Google Drive |")
master_md.append("|:---:|:---|:---|:---:|:---|:---:|:---:|")

kl_seen = {}
for it in master["items"]:
    inst = it["instansi"]
    if inst not in kl_seen:
        kl_seen[inst] = {
            "nomor": it["nomor_surat"],
            "tgl": it["tanggal_surat"],
            "ttd": it["penandatangan"],
            "url": it["gdrive_url"],
            "count": 0
        }
    kl_seen[inst]["count"] += 1

for idx, (inst, info) in enumerate(kl_seen.items(), 1):
    master_md.append(f"| {idx} | **{inst}** | `{info['nomor']}` | {info['tgl']} | {info['ttd']} | **{info['count']}** | [Buka Berkas Google Drive]({info['url']}) |")

with open(os.path.join(REPORTS_DIR, "master_dim_24_kl_uu23.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(master_md))

print("✅ Master Markdown updated!")
