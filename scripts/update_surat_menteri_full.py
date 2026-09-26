#!/usr/bin/env python3
"""
Pembaruan & Sinkronisasi Penuh Laporan Indeks Dokumen Surat Menteri
Menggunakan Template Formal SATRIA (Bebas Shortcut Duplikat).
"""
import os
import sys
import json
import re
from datetime import datetime

PROJECT_ROOT = "/home/aseps/MCP"
TEMPLATE_PATH = os.path.join(PROJECT_ROOT, "storage/templates/formal_report_template.html")
OUTPUT_FORMAL = os.path.join(PROJECT_ROOT, "storage/reports/laporan_indeks_surat_menteri_formal.html")
OUTPUT_MAIN = os.path.join(PROJECT_ROOT, "storage/reports/laporan_indeks_surat_menteri.html")
RAW_DATA_PATH = os.path.join(PROJECT_ROOT, "storage/reports/surat_menteri_raw_index.json")

CANVAS_DIR = "/home/aseps/.gemini/antigravity-ide/brain/c1650c1e-af36-422e-9a5a-6843839dbb45"
CANVAS_MD = os.path.join(CANVAS_DIR, "laporan_indeks_surat_menteri.md")

sys.path.append(os.path.join(PROJECT_ROOT, "workspace/Gdrive-sync/shared"))
from gdrive_ops import GoogleWorkspaceOps

ops = GoogleWorkspaceOps()
SM_FOLDER_ID = "1f6L6jxw3MZGhhlCLc5VouX6Rj-AWraDH"

def format_size(bytes_val):
    if not bytes_val:
        return "—"
    try:
        b = int(bytes_val)
        if b >= 1024 * 1024:
            return f"{b / (1024*1024):.1f} MB"
        elif b >= 1024:
            return f"{b / 1024:.0f} KB"
        return f"{b} B"
    except:
        return str(bytes_val)

def categorize(name, folder):
    name_l = name.lower()
    if "rtrw" in name_l or "qanun" in name_l or "raperda" in name_l:
        return "Evaluasi RTRW & Penataan Ruang"
    elif "dtsen" in name_l or "kependudukan" in name_l or "stunting" in name_l:
        return "Sosial, DTSEN & Kependudukan"
    elif "rakortekrenbang" in name_l or "dokren" in name_l or "sipd" in name_l or "rpjpd" in name_l:
        return "Perencanaan Pembangunan (SIPD/Rakortek)"
    elif "bpjs" in name_l or "ucj" in name_l or "kemiskinan" in name_l or "blt" in name_l:
        return "Perlindungan Sosial & Ketenagakerjaan"
    elif "nufrep" in name_l or "banjir" in name_l or "psn" in name_l or "tpa" in name_l:
        return "Infrastruktur, PSN & Bencana"
    elif "index-drive" in name_l:
        return "Master Indeks Folder"
    else:
        return "Kebijakan & Fasilitasi Penyelenggaraan"

def scan_surat_menteri(parent_id, path='Surat Menteri'):
    items = []
    page_token = None
    while True:
        resp = ops.drive_service.files().list(
            q=f"'{parent_id}' in parents and trashed=false",
            pageSize=1000,
            fields="nextPageToken, files(id, name, mimeType, size, modifiedTime, webViewLink)",
            pageToken=page_token
        ).execute()
        for f in resp.get('files', []):
            curr_path = f"{path}/{f['name']}"
            if f.get('mimeType') == 'application/vnd.google-apps.folder':
                items.extend(scan_surat_menteri(f['id'], curr_path))
            else:
                f['folder_path'] = path
                items.append(f)
        page_token = resp.get('nextPageToken')
        if not page_token:
            break
    return items

def main():
    print("=" * 60)
    print("🚀 MEMULAI PEMINDAIAN SURAT MENTERI DARI GOOGLE DRIVE")
    print("=" * 60)
    
    raw_files = scan_surat_menteri(SM_FOLDER_ID)
    print(f"Total berkas mentah ditemukan: {len(raw_files)}")

    # Simpan raw index terbaru
    with open(RAW_DATA_PATH, 'w', encoding='utf-8') as out:
        json.dump(raw_files, out, indent=2, ensure_ascii=False)

    # Filter kurasi: keluarkan shortcut dan duplikat persis
    curated = []
    seen_ids = set()

    for it in raw_files:
        fid = it.get('id')
        mtype = it.get('mimeType', '')
        
        # Saring shortcut Google Drive
        if mtype == 'application/vnd.google-apps.shortcut':
            continue

        if fid in seen_ids:
            continue
        seen_ids.add(fid)

        fp = it.get('folder_path', '')
        parts = fp.split('/')
        yr = parts[1] if len(parts) > 1 and parts[1].isdigit() else "Root / Index"
        it['year_clean'] = yr
        it['category'] = categorize(it['name'], fp)
        curated.append(it)

    # Urutkan: Tahun descending, lalu nama dokumen
    def get_sort_key(x):
        yr = x['year_clean']
        if yr.isdigit():
            return (int(yr), x['name'])
        return (9999 if "index" in x['name'].lower() else 2000, x['name'])

    curated.sort(key=get_sort_key, reverse=True)
    total_docs = len(curated)
    print(f"🎯 Total Dokumen Surat Menteri Terkurasi: {total_docs}")

    # Statistik Distribusi Tahun & Kluster
    by_year = {}
    by_cat = {}
    for it in curated:
        y = it['year_clean']
        c = it['category']
        by_year[y] = by_year.get(y, 0) + 1
        by_cat[c] = by_cat.get(c, 0) + 1

    # Format Summary Cards HTML
    summary_cards = [
        f"""<div class="summary-box">
          <div class="label">Total Surat Menteri</div>
          <div class="value">{total_docs}</div>
          <div class="desc">Dokumen Kebijakan & Edaran</div>
        </div>""",
        f"""<div class="summary-box">
          <div class="label">Tahun 2026</div>
          <div class="value">{by_year.get('2026', 0)}</div>
          <div class="desc">Evaluasi RTRW Daerah & DTSEN</div>
        </div>""",
        f"""<div class="summary-box">
          <div class="label">Tahun 2025</div>
          <div class="value">{by_year.get('2025', 0)}</div>
          <div class="desc">Edaran Srikandi & Monev UCJ</div>
        </div>""",
        f"""<div class="summary-box">
          <div class="label">Arsip 2020 – 2022</div>
          <div class="value">{by_year.get('2022', 0) + by_year.get('2021', 0) + by_year.get('2020', 0)}</div>
          <div class="desc">Penataan Daerah & SIPD</div>
        </div>"""
    ]
    summary_cards_html = "\n".join(summary_cards)

    # Focus descriptions
    focus_map = {
        "2026": "Konsultasi Evaluasi RTRW Daerah, Data Tunggal DTSEN, Ketangguhan Banjir NUFReP, Monev UCJ, Tinjut Rakortekrenbang",
        "2025": "Instruksi & Surat Edaran UCJ Gubernur se-Indonesia via Aplikasi Srikandi",
        "2022": "Pemutakhiran Pendataan Keluarga & Basis Data Tunggal Koperasi/UMKM",
        "2021": "Penyediaan & Penyaluran BLT Kemiskinan Ekstrem TA 2021",
        "2020": "Grand Design Pembangunan Kependudukan, Rembuk Stunting, Percepatan Perda RTRW OSS, Fasilitasi SIPD",
        "Root / Index": "Dokumen Rekapitulasi Master Indeks Google Docs (Log Otomatis Drive)"
    }

    dist_rows = []
    for yr, count in sorted(by_year.items(), key=lambda x: str(x[0]), reverse=True):
        pct = (count / total_docs) * 100
        foc = focus_map.get(yr, "Dokumen Kebijakan & Dukungan Penyelenggaraan Pemerintahan")
        dist_rows.append(f"""<tr>
          <td><strong>{yr}</strong></td>
          <td class="col-center"><strong>{count}</strong></td>
          <td class="col-center">{pct:.1f}%</td>
          <td>{foc}</td>
        </tr>""")
    dist_rows_html = "\n".join(dist_rows)

    # Year Options
    yr_opts = []
    for yr in ["2026", "2025", "2022", "2021", "2020", "Root / Index"]:
        if yr in by_year:
            yr_opts.append(f'<option value="{yr}">{yr}</option>')
    yr_opts_html = "\n".join(yr_opts)

    # Cat Options
    cat_opts = [f'<option value="{c}">{c}</option>' for c in sorted(by_cat.keys())]
    cat_opts_html = "\n".join(cat_opts)

    # Table Rows HTML
    tbl_rows = []
    for idx, item in enumerate(curated, 1):
        yr = item['year_clean']
        tag_cls = f"tag-year-{yr}" if yr in ["2026", "2025"] else ""
        size_display = format_size(item.get('size'))
        url = item.get('webViewLink', '#')

        tbl_rows.append(f"""<tr data-year="{yr}" data-cat="{item['category']}">
          <td class="col-center" style="color: var(--text-subtle);">{idx}</td>
          <td style="font-weight: 600;">{item['name']}</td>
          <td class="col-center"><span class="tag-badge {tag_cls}">{yr}</span></td>
          <td><span class="tag-badge">{item['category']}</span></td>
          <td class="col-right" style="color: var(--text-muted); font-size: 11.5px;">{size_display}</td>
          <td class="col-center"><a href="{url}" target="_blank" class="link-gdrive">Buka Berkas ↗</a></td>
        </tr>""")
    tbl_rows_html = "\n".join(tbl_rows)

    # Read template & replace
    with open(TEMPLATE_PATH, 'r', encoding='utf-8') as f:
        template = f.read()

    now_str = datetime.now().strftime("%d %B %Y")
    rendered = template
    replacements = {
        "{{REPORT_TITLE}}": "Laporan Rekapitulasi & Indeks Dokumen Surat Menteri",
        "{{INSTITUTION_NAME}}": "Kementerian Dalam Negeri Republik Indonesia",
        "{{HEADER_INSTITUTION_LEAD}}": "KEMENTERIAN DALAM NEGERI REPUBLIK INDONESIA",
        "{{HEADER_INSTITUTION_NAME}}": "DIREKTORAT JENDERAL BINA PEMBANGUNAN DAERAH",
        "{{HEADER_INSTITUTION_SUB}}": "Jl. Taman Makam Pahlawan No. 20, Kalibata, Jakarta Selatan 12750",
        "{{REPORT_DATE}}": now_str,
        "{{DATA_SOURCE}}": "Google Drive Repositori Produk Hukum & Kebijakan Ditjen Bangda",
        "{{FOLDER_ID}}": SM_FOLDER_ID,
        "{{TOTAL_COUNT}}": str(total_docs),
        "{{SUMMARY_CARDS_HTML}}": summary_cards_html,
        "{{DISTRIBUTION_ROWS_HTML}}": dist_rows_html,
        "{{YEAR_OPTIONS_HTML}}": yr_opts_html,
        "{{CAT_OPTIONS_HTML}}": cat_opts_html,
        "{{TABLE_ROWS_HTML}}": tbl_rows_html,
    }

    for k, v in replacements.items():
        rendered = rendered.replace(k, v)

    with open(OUTPUT_FORMAL, 'w', encoding='utf-8') as f:
        f.write(rendered)
    print(f"✅ Laporan HTML formal tersimpan di: {OUTPUT_FORMAL}")

    with open(OUTPUT_MAIN, 'w', encoding='utf-8') as f:
        f.write(rendered)
    print(f"✅ Salinan utama tersimpan di: {OUTPUT_MAIN}")

    # Buat Canvas Markdown Artifact
    md_lines = [
        "# 📑 Laporan Indeks Dokumen Surat Menteri",
        "",
        "> **Sumber Data:** Google Drive Folder `Surat Menteri` (`1f6L6jxw3MZGhhlCLc5VouX6Rj-AWraDH`)  ",
        f"> **Tanggal Sinkronisasi:** {now_str}  ",
        f"> **Total Dokumen Terindeks:** {total_docs} Dokumen  ",
        "> **Otoritas Verifikasi:** MCP Legal Agent Substansi Perundang-Undangan (SATRIA)",
        "",
        "---",
        "",
        "## 📊 1. Statistik & Distribusi Surat Menteri",
        "",
        "| Tahun / Kategori | Jumlah Dokumen | Proporsi (%) | Fokus Kebijakan & Arahan |",
        "| :--- | :---: | :---: | :--- |"
    ]

    for yr, count in sorted(by_year.items(), key=lambda x: str(x[0]), reverse=True):
        pct = (count / total_docs) * 100
        foc = focus_map.get(yr, "Dokumen Kebijakan & Dukungan Penyelenggaraan Pemerintahan")
        md_lines.append(f"| **{yr}** | **{count}** | {pct:.1f}% | {foc} |")

    md_lines.extend([
        "",
        "---",
        "",
        "## 📁 2. Daftar Lengkap Berkas Surat Menteri",
        "",
        "| No | Judul / Nama Berkas Surat | Tahun | Kluster Kebijakan | Ukuran | Tautan Google Drive |",
        "| :---: | :--- | :---: | :--- | :---: | :---: |"
    ])

    for idx, item in enumerate(curated, 1):
        link = f"[Buka Dokumen]({item.get('webViewLink')})"
        size_str = format_size(item.get('size'))
        md_lines.append(f"| {idx} | **{item['name']}** | `{item['year_clean']}` | {item['category']} | `{size_str}` | {link} |")

    md_lines.extend([
        "",
        "---",
        "",
        "## 🏛️ 3. Otoritas Verifikasi & Pengesahan Sistem",
        "",
        "> 🛡️ **SATRIA DIGITAL VERIFIED — MCP LEGAL CORE ENGINE**  ",
        "> **MCP LEGAL AGENT SUBSTANSI PERUNDANG-UNDANGAN (SATRIA)**  ",
        "> **Substansi Peraturan Perundang-undangan (PUU)**  ",
        "> **Direktorat Jenderal Bina Pembangunan Daerah**  ",
        "> **Kementerian Dalam Negeri Republik Indonesia**  ",
        f"> *Jakarta, {now_str}*"
    ])

    os.makedirs(CANVAS_DIR, exist_ok=True)
    with open(CANVAS_MD, 'w', encoding='utf-8') as f:
        f.write("\n".join(md_lines))
    print(f"✅ Canvas Markdown Artifact tersimpan di: {CANVAS_MD}")

if __name__ == '__main__':
    main()
