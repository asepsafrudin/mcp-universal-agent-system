import os
import json
import glob

BASE_DIR = "/home/aseps/MCP"
REPORTS_DIR = os.path.join(BASE_DIR, "storage/reports")
LTM_DIR = os.path.join(BASE_DIR, "storage/admin_data/ltm_snapshots")

master_file = os.path.join(REPORTS_DIR, "master_dim_24_kl_uu23.json")
with open(master_file, "r", encoding="utf-8") as f:
    master = json.load(f)

# 7 Standard Pillars
VALID_PILLARS = [
    "Pilar 1: Keselarasan Hierarki & Harmonisasi PUU",
    "Pilar 2: Akuntabilitas, PUEBI & Legal Drafting Standard",
    "Pilar 3: Kewenangan & Hubungan Antar Susunan Pemerintahan",
    "Pilar 4: Tata Kelola Kelembagaan, Perangkat Daerah & Forkopimda",
    "Pilar 5: Transformasi Digital SPBE, Keamanan Siber & Satu Data",
    "Pilar 6: Kerja Sama Antar-Daerah (KAD) & Sinergi Pembangunan",
    "Pilar 7: Arsitektur Fiskal, Ketahanan Pangan & SPM"
]

def clean_signer(val):
    if isinstance(val, dict):
        nama = val.get("nama", "")
        jabatan = val.get("jabatan", "")
        if nama and jabatan:
            return f"{nama} ({jabatan})"
        return nama or jabatan or "Pejabat Berwenang"
    return str(val) if val else "—"

def clean_clause(val):
    if isinstance(val, dict):
        parts = []
        for k, v in val.items():
            parts.append(f"{k.replace('_', ' ').title()}: {v}")
        return " | ".join(parts)
    return str(val) if val else "—"

def map_pillar(val):
    val_str = str(val)
    if "Pilar 1" in val_str or "Hierarki" in val_str:
        return "Pilar 1: Keselarasan Hierarki & Harmonisasi PUU"
    elif "Pilar 2" in val_str or "PUEBI" in val_str:
        return "Pilar 2: Akuntabilitas, PUEBI & Legal Drafting Standard"
    elif "Pilar 3" in val_str or "Kewenangan" in val_str or "Pembagian Urusan" in val_str:
        return "Pilar 3: Kewenangan & Hubungan Antar Susunan Pemerintahan"
    elif "Pilar 4" in val_str or "Kelembagaan" in val_str or "Perangkat Daerah" in val_str:
        return "Pilar 4: Tata Kelola Kelembagaan, Perangkat Daerah & Forkopimda"
    elif "Pilar 5" in val_str or "SPBE" in val_str or "Siber" in val_str or "Digital" in val_str:
        return "Pilar 5: Transformasi Digital SPBE, Keamanan Siber & Satu Data"
    elif "Pilar 6" in val_str or "Kerja Sama" in val_str or "KAD" in val_str:
        return "Pilar 6: Kerja Sama Antar-Daerah (KAD) & Sinergi Pembangunan"
    elif "Pilar 7" in val_str or "Fiskal" in val_str or "Pangan" in val_str or "SPM" in val_str:
        return "Pilar 7: Arsitektur Fiskal, Ketahanan Pangan & SPM"
    return "Pilar 3: Kewenangan & Hubungan Antar Susunan Pemerintahan"

def map_status_neutral(val, pilar, masalah, usulan):
    val_str = str(val).lower()
    combined_txt = (str(masalah) + " " + str(usulan)).lower()
    
    if "harmonisasi" in val_str or "antar-sektor" in val_str or "lintas" in combined_txt or "kemenkes" in combined_txt or "lintas sektor" in combined_txt:
        return "Perlu Harmonisasi Lintas-K/L"
    elif "teknis" in val_str or "permen" in val_str or "nspk" in combined_txt or "sop" in combined_txt:
        return "Delegasi Regulasi Teknis (PP/Permen)"
    else:
        return "Terinventarisasi (Bahan Pembahasan)"

cleaned_items = []
pillar_dist = {p: 0 for p in VALID_PILLARS}
status_dist = {}

# Group items by instansi for updating individual files
kl_items_map = {}

for idx, it in enumerate(master["items"], 1):
    inst = str(it.get("instansi", "")).strip()
    pilar = map_pillar(it.get("pilar_dim"))
    status_neutral = map_status_neutral(
        it.get("status_rekomendasi", it.get("status_inventarisasi", "")),
        pilar,
        it.get("permasalahan", ""),
        it.get("usulan_perubahan", "")
    )
    
    cleaned_it = {
        "id_dim": f"DIM-UU23-{inst[:8].upper().replace(' ', '').replace('/', '')}-{idx:03d}" if not it.get("id_dim") or "{" in str(it.get("id_dim")) else it.get("id_dim"),
        "instansi": inst,
        "nomor_surat": str(it.get("nomor_surat", "")).strip(),
        "tanggal_surat": str(it.get("tanggal_surat", "")).strip(),
        "penandatangan": clean_signer(it.get("penandatangan")),
        "pasal_terkait": clean_clause(it.get("pasal_terkait")),
        "pokok_substansi": str(it.get("pokok_substansi", "")).replace("\n", " ").strip(),
        "permasalahan": str(it.get("permasalahan", "")).replace("\n", " ").strip(),
        "usulan_perubahan": str(it.get("usulan_perubahan", "")).replace("\n", " ").strip(),
        "pilar_dim": pilar,
        "kategori_aksi": str(it.get("kategori_aksi", "Ubah Rumusan")).strip(),
        "status_inventarisasi": status_neutral,
        "gdrive_url": str(it.get("gdrive_url", "")).strip()
    }
    pillar_dist[pilar] += 1
    status_dist[status_neutral] = status_dist.get(status_neutral, 0) + 1
    cleaned_items.append(cleaned_it)
    
    if inst not in kl_items_map:
        kl_items_map[inst] = []
    kl_items_map[inst].append(cleaned_it)

# Update Master JSON
master["items"] = cleaned_items
master["total_seluruh_dim"] = len(cleaned_items)
master["distribusi_pilar"] = pillar_dist
master["distribusi_status_inventarisasi"] = status_dist

with open(master_file, "w", encoding="utf-8") as f:
    json.dump(master, f, indent=2, ensure_ascii=False)

# Re-render Master Markdown
master_md = []
master_md.append("# GRAND MASTER DAFTAR INVENTARISASI MASALAH (DIM) REVISI UU NO. 23 TAHUN 2014")
master_md.append("## KONSOLIDASI NASIONAL MASUKAN RESMI DARI 24 KEMENTERIAN DAN LEMBAGA NEGARA\n")
master_md.append(f"- **Total K/L Terinventarisasi**: `24 Kementerian/Lembaga (100% Selesai)`")
master_md.append(f"- **Total Butir Usulan DIM**: `{len(cleaned_items)} Butir Rekomendasi Terpetakan`")
master_md.append(f"- **Standar Evaluasi**: `Taksonomi 7 Pilar DIM v2.0 (Legal-Agent Bangda)`")
master_md.append(f"- **Status Penelaahan**: `Netral / Bahan Pembahasan Antar-Kementerian (PAK)`")
master_md.append(f"- **Folder Master GDrive**: [Rekomendasi UU 23/2014](https://drive.google.com/drive/folders/1l8lBkA9alVVz3oH28qVli99HBJr8ajs0)\n")
master_md.append("---\n")

master_md.append("### TABEL 1: REKAPITULASI SEBARAN STATUS INVENTARISASI NASIONAL\n")
master_md.append("| No | Status Inventarisasi | Makna Operasional Sekretariat | Jumlah Butir DIM | Persentase |")
master_md.append("|:---:|:---|:---|:---:|:---:|")

status_desc = {
    "Terinventarisasi (Bahan Pembahasan)": "Usulan resmi K/L telah tercatat lengkap, terverifikasi keabsahan suratnya, dan siap dijadikan materi telaah bersama di forum Panitia Antar-Kementerian (PAK).",
    "Perlu Harmonisasi Lintas-K/L": "Usulan memiliki irisan substantif langsung dengan portofolio K/L mitra lainnya, memerlukan sinkronisasi meja bersama.",
    "Delegasi Regulasi Teknis (PP/Permen)": "Materi muatan bersifat operasional mikro/NSPK yang direkomendasikan didelegasikan ke level Peraturan Pemerintah atau Peraturan Menteri."
}

for s_idx, (s_name, count) in enumerate(status_dist.items(), 1):
    pct = (count / len(cleaned_items)) * 100
    master_md.append(f"| {s_idx} | **`{s_name}`** | {status_desc.get(s_name, 'Bahan inventarisasi regulasi.')} | **{count}** | {pct:.1f}% |")

master_md.append("\n---\n")

master_md.append("### TABEL 2: REKAPITULASI SEBARAN TAKSONOMI 7 PILAR DIM NASIONAL\n")
master_md.append("| No | Pilar Taksonomi DIM | Deskripsi Fokus Kebijakan | Jumlah Butir DIM | Persentase |")
master_md.append("|:---:|:---|:---|:---:|:---:|")

pillar_desc = {
    "Pilar 1: Keselarasan Hierarki & Harmonisasi PUU": "Sinkronisasi norma UU 23/2014 dengan UU Sektoral (UU Cipta Kerja, UU Perencanaan, UU PSDN, UU Kearsipan)",
    "Pilar 2: Akuntabilitas, PUEBI & Legal Drafting Standard": "Standardisasi tata naskah dinas, klasifikasi kearsipan digital, dan kepatuhan redaksional Lampiran",
    "Pilar 3: Kewenangan & Hubungan Antar Susunan Pemerintahan": "Pembagian urusan konkuren Pusat, Provinsi, dan Kab/Kota (Pangan, Kesehatan/BPOM, Perhubungan, Pertanahan, Olahraga, Kelautan)",
    "Pilar 4: Tata Kelola Kelembagaan, Perangkat Daerah & Forkopimda": "Restrukturisasi OPD, fungsi Forkopimda, penguatan APIP/Inspektorat, dan penataan kelembagaan urusan wajib",
    "Pilar 5: Transformasi Digital SPBE, Keamanan Siber & Satu Data": "Integrasi arsitektur SPBE, integrasi aplikasi sektoral ke Satu Data Indonesia, dan mandat keamanan CSIRT/BSrE",
    "Pilar 6: Kerja Sama Antar-Daerah (KAD) & Sinergi Pembangunan": "Skema KAD wajib untuk inflasi pangan, pengelolaan DAS lintas wilayah, dan koridor logistik antardaerah",
    "Pilar 7: Arsitektur Fiskal, Ketahanan Pangan & SPM": "Mandat belanja wajib (mandatory spending) APBD, pendanaan DAU/DAK guru PPPK, penyediaan CPPD, dan SPM MBR"
}

for p_idx, (p_name, count) in enumerate(pillar_dist.items(), 1):
    pct = (count / len(cleaned_items)) * 100
    master_md.append(f"| {p_idx} | **{p_name}** | {pillar_desc.get(p_name, '')} | **{count}** | {pct:.1f}% |")

master_md.append("\n---\n")
master_md.append("### TABEL 3: REKAPITULASI SEBARAN MASUKAN PER KEMENTERIAN/LEMBAGA\n")
master_md.append("| No | Instansi Pemerintah | Nomor Surat Resmi | Tanggal Surat | Penandatangan | Total DIM | Tautan Berkas |")
master_md.append("|:---:|:---|:---|:---:|:---|:---:|:---:|")

for k_idx, (inst, items) in enumerate(kl_items_map.items(), 1):
    first_it = items[0]
    master_md.append(f"| {k_idx} | **{inst}** | `{first_it['nomor_surat']}` | {first_it['tanggal_surat']} | {first_it['penandatangan']} | **{len(items)}** | [Akses Dokumen]({first_it['gdrive_url']}) |")

master_md.append("\n---\n")
master_md.append("### TABEL 4: MATRIKS GRAND MASTER DIM LENGKAP LINTAS 24 K/L\n")
master_md.append("| No | ID DIM | Instansi Pengusul | Pokok Usulan & Pasal Sasaran | Permasalahan Lapangan | Rekomendasi Perubahan Norma | Pilar DIM | Aksi | Status Inventarisasi | Tautan Dokumen |")
master_md.append("|:---:|:---|:---|:---|:---|:---|:---|:---|:---|:---|")

for idx, it in enumerate(cleaned_items, 1):
    gurl = it["gdrive_url"]
    master_md.append(f"| {idx} | `{it['id_dim']}` | **{it['instansi']}** | **{it['pokok_substansi']}**<br>*{it['pasal_terkait']}* | {it['permasalahan']} | {it['usulan_perubahan']} | **{it['pilar_dim']}** | `{it['kategori_aksi']}` | `{it['status_inventarisasi']}` | [Akses File]({gurl}) |")

with open(os.path.join(REPORTS_DIR, "master_dim_24_kl_uu23.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(master_md))

# Update individual 24 JSON and MD files
slug_map = {
    "Badan Pengawas Obat dan Makanan (BPOM)": "bpom",
    "Kementerian PPN / Bappenas": "bappenas",
    "Badan Pangan Nasional (Bapanas)": "bapanas",
    "Kementerian Ketenagakerjaan": "kemnaker",
    "Kementerian Sosial": "kemensos",
    "Arsip Nasional Republik Indonesia (ANRI)": "anri",
    "Kementerian Koordinator Bidang Politik dan Keamanan (Kemenko Polkam)": "polkam",
    "Badan Siber dan Sandi Negara (BSSN)": "bssn",
    "Kementerian Koordinator Bidang Pangan": "kemenko_pangan",
    "Kementerian Pertahanan RI": "kemhan",
    "Kementerian Perdagangan RI": "kemendag",
    "Kementerian ATR/BPN": "atrbpn",
    "Kementerian Pertanian RI": "kementan",
    "Kementerian Koordinator Bidang Perekonomian": "kemenko_perekonomian",
    "Kementerian Perhubungan RI": "kemenhub",
    "Kementerian Pelindungan Pekerja Migran Indonesia (KP2MI)": "kp2mi",
    "Kementerian Pemuda dan Olahraga RI": "kemenpora",
    "Kementerian Kelautan dan Perikanan RI": "kkp",
    "Kementerian Komunikasi dan Digital RI": "komdigi",
    "Kementerian Perumahan dan Kawasan Permukiman": "kemendagri_perumahan",
    "Kementerian Ekonomi Kreatif RI": "ekraf",
    "Kementerian Pendidikan Dasar dan Menengah": "kemendikdasmen",
    "Kementerian Pekerjaan Umum RI": "kemenpu",
    "Kementerian Kependudukan dan Pembangunan Keluarga / BKKBN": "bkkbn"
}

for inst, items in kl_items_map.items():
    slug = slug_map.get(inst, inst.lower().replace(" ", "_")[:15])
    
    # Save individual JSON
    kl_json_path = os.path.join(REPORTS_DIR, f"dim_resmi_uu23_{slug}.json")
    kl_data = {
        "instansi": inst,
        "nomor_surat": items[0]["nomor_surat"],
        "tanggal_surat": items[0]["tanggal_surat"],
        "penandatangan": items[0]["penandatangan"],
        "total_dim": len(items),
        "items": items
    }
    with open(kl_json_path, "w", encoding="utf-8") as f:
        json.dump(kl_data, f, indent=2, ensure_ascii=False)
        
    # Save individual Markdown
    kl_md_lines = []
    kl_md_lines.append(f"# DAFTAR INVENTARISASI MASALAH (DIM) RESMI PERUBAHAN UU NO. 23 TAHUN 2014")
    kl_md_lines.append(f"## {inst.upper()}\n")
    kl_md_lines.append(f"- **Nomor Surat**: `{items[0]['nomor_surat']}`")
    kl_md_lines.append(f"- **Tanggal Surat**: `{items[0]['tanggal_surat']}`")
    kl_md_lines.append(f"- **Penandatangan**: `{items[0]['penandatangan']}`")
    kl_md_lines.append(f"- **Total Butir DIM**: `{len(items)} Butir Rekomendasi Terinventarisasi`\n")
    kl_md_lines.append("---\n")
    kl_md_lines.append("### MATRIKS REKOMENDASI DIM 7 PILAR\n")
    kl_md_lines.append("| No | ID DIM | Pokok Substansi & Pasal Sasaran | Permasalahan Lapangan | Rekomendasi Perubahan Norma | Pilar Taksonomi DIM | Aksi | Status Inventarisasi | Tautan Dokumen |")
    kl_md_lines.append("|:---:|:---|:---|:---|:---|:---|:---|:---|:---|")
    
    for idx, it in enumerate(items, 1):
        gurl = it["gdrive_url"]
        kl_md_lines.append(f"| {idx} | `{it['id_dim']}` | **{it['pokok_substansi']}**<br>*{it['pasal_terkait']}* | {it['permasalahan']} | {it['usulan_perubahan']} | **{it['pilar_dim']}** | `{it['kategori_aksi']}` | `{it['status_inventarisasi']}` | [Akses File]({gurl}) |")
        
    kl_md_path = os.path.join(REPORTS_DIR, f"dim_resmi_uu23_{slug}.md")
    with open(kl_md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(kl_md_lines))

print(f"🎉 100% Successfully updated all 24 individual JSON/MD files and Master Matrices to neutral status taxonomy!")
