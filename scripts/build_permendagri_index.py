#!/usr/bin/env python3
"""
Penyusun & Pengekspor Laporan Indeks Peraturan Menteri Dalam Negeri (PERMENDAGRI)
Tahun 2020 s.d. 2026 (Hanya Dokumen Definitif/Salinan Resmi, Tanpa Draft & Nota Dinas)
Menggunakan Template Formal SATRIA.
"""
import os
import sys
import json
import re
from datetime import datetime

# Setup paths
PROJECT_ROOT = "/home/aseps/MCP"
TEMPLATE_PATH = os.path.join(PROJECT_ROOT, "storage/templates/formal_report_template.html")
OUTPUT_HTML = os.path.join(PROJECT_ROOT, "storage/reports/laporan_indeks_permendagri_2020_2026.html")
CANVAS_DIR = "/home/aseps/.gemini/antigravity-ide/brain/c1650c1e-af36-422e-9a5a-6843839dbb45"
CANVAS_MD = os.path.join(CANVAS_DIR, "laporan_indeks_permendagri_2020_2026.md")

sys.path.append(os.path.join(PROJECT_ROOT, "workspace/Gdrive-sync/shared"))
from gdrive_ops import GoogleWorkspaceOps

ops = GoogleWorkspaceOps()
PERM_FOLDER_ID = "1aDgqXNJU9E_J8CCQfx-kdmEIgVzNo3XI"
TARGET_YEARS = ['2020', '2021', '2022', '2023', '2024', '2025', '2026']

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

def extract_year(name, folder):
    # 1. Prioritas folder path jika spesifik tahun
    parts = folder.split('/')
    if len(parts) > 1 and parts[1] in TARGET_YEARS:
        return parts[1]
        
    # 2. Prioritas nomor peraturan dan tahun terbit
    m = re.search(r'(?:nomor|no[._\s]*)\d+[\s_]+tahun[\s_]+(\d{4})', name, re.IGNORECASE)
    if m and m.group(1) in TARGET_YEARS:
        return m.group(1)

    m2 = re.search(r'permendagri[-_\s]*(\d+)[-_\s]*(\d{4})', name, re.IGNORECASE)
    if m2 and m2.group(2) in TARGET_YEARS:
        return m2.group(2)

    for yr in ['2026', '2025', '2024', '2023', '2022', '2021', '2020']:
        if f"Tahun {yr}" in name or f"TAHUN {yr}" in name or f"Th {yr}" in name or f"Thn {yr}" in name or f"_{yr}" in name or f"-{yr}" in name:
            return yr
    return ""

def categorize_permendagri(name):
    name_l = name.lower()
    if "rkpd" in name_l:
        return "Pedoman Penyusunan RKPD"
    elif "spm" in name_l or "59" in name_l:
        return "Standar Pelayanan Minimal (SPM)"
    elif "rtrw" in name_l or "tata ruang" in name_l or "13" in name_l:
        return "Penataan Ruang & Tata Operasional"
    elif "87" in name_l or "arsip" in name_l or "klasifikasi" in name_l:
        return "Tata Kelola Administrasi & Kearsipan"
    elif "12" in name_l or "evaluasi" in name_l:
        return "Pengendalian & Evaluasi Pembangunan Daerah"
    elif "keuangan" in name_l or "apbd" in name_l:
        return "Pengelolaan Keuangan & APBD"
    elif "organisasi" in name_l or "tata kerja" in name_l or "53" in name_l:
        return "Kelembagaan & Tata Kerja Operasional"
    else:
        return "Pedoman Pembangunan & Urusan Daerah"

def is_draft_or_nd(name, mime_type, folder_path):
    n = name.lower()
    # 1. Google Drive shortcut
    if mime_type == 'application/vnd.google-apps.shortcut':
        return True
    
    # 2. Kata kunci draft / rancangan / undangan
    draft_keywords = [
        'draft', 'rancangan', 'rpmdn', 'und.', 'undangan', 'und ', 
        'pkpn', 'dummy', 'cover', 'autosaved'
    ]
    for kw in draft_keywords:
        if kw in n:
            return True

    # 3. Kata kunci nota dinas / saran masukan / rekap list
    nd_keywords = [
        'nd ', 'nota dinas', 'nd-', 'saran masukan', 'daftar permendagri',
        'rekapitulasi', 'tinjut permendagri'
    ]
    for kw in nd_keywords:
        if kw in n:
            return True

    # 4. Berkas tahun 2019 (misal Permendagri 31/2019 RKPD 2020)
    if "2019" in folder_path or "tahun 2019" in n:
        return True

    return False

def scan_permendagri_folder(folder_id, path_prefix="PERMENDAGRI"):
    results = []
    page_token = None
    while True:
        resp = ops.drive_service.files().list(
            q=f"'{folder_id}' in parents and trashed=false",
            pageSize=1000,
            fields="nextPageToken, files(id, name, mimeType, size, modifiedTime, webViewLink)",
            pageToken=page_token
        ).execute()
        for f in resp.get('files', []):
            curr_path = f"{path_prefix}/{f['name']}"
            if f.get('mimeType') == 'application/vnd.google-apps.folder':
                results.extend(scan_permendagri_folder(f['id'], curr_path))
            else:
                f['folder_path'] = path_prefix
                results.append(f)
        page_token = resp.get('nextPageToken')
        if not page_token:
            break
    return results

def main():
    print("=" * 60)
    print("🚀 MEMULAI KURASI PERMENDAGRI RESMI 2020 - 2026")
    print("=" * 60)
    
    all_files = scan_permendagri_folder(PERM_FOLDER_ID)
    print(f"Total file ditemukan di PERMENDAGRI: {len(all_files)}")

    curated = []
    seen_ids = set()

    for f in all_files:
        fname = f.get('name', '')
        fpath = f.get('folder_path', '')
        mtype = f.get('mimeType', '')
        fid = f.get('id', '')

        # Filter out draft, rancangan, ND, shortcut
        if is_draft_or_nd(fname, mtype, fpath):
            continue

        yr = extract_year(fname, fpath)
        if yr not in TARGET_YEARS:
            continue

        if fid in seen_ids:
            continue
        seen_ids.add(fid)

        f['year'] = yr
        f['category'] = categorize_permendagri(fname)
        curated.append(f)

    # Sort descending by year, then name
    curated.sort(key=lambda x: (x['year'], x['name']), reverse=True)
    total_docs = len(curated)
    print(f"🎯 Total PERMENDAGRI Definitif 2020 - 2026: {total_docs} regulasi")
    for c in curated:
        print(f"  [{c['year']}] {c['name']} | {c['category']} ({format_size(c.get('size'))})")

    # Statistik Distribusi Tahun & Kluster
    by_year = {}
    by_cat = {}
    for it in curated:
        y = it['year']
        c = it['category']
        by_year[y] = by_year.get(y, 0) + 1
        by_cat[c] = by_cat.get(c, 0) + 1

    # Format Summary Cards HTML
    summary_cards = [
        f"""<div class="summary-box">
          <div class="label">Total Regulasi Definitif</div>
          <div class="value">{total_docs}</div>
          <div class="desc">Salinan Resmi PERMENDAGRI (2020–2026)</div>
        </div>""",
        f"""<div class="summary-box">
          <div class="label">Tahun 2024 – 2026</div>
          <div class="value">{by_year.get('2026', 0) + by_year.get('2025', 0) + by_year.get('2024', 0)}</div>
          <div class="desc">RKPD 2026 & Regulasi Terkini</div>
        </div>""",
        f"""<div class="summary-box">
          <div class="label">Tahun 2021 – 2022</div>
          <div class="value">{by_year.get('2022', 0) + by_year.get('2021', 0)}</div>
          <div class="desc">SPM, Tata Ruang, & Kearsipan</div>
        </div>""",
        f"""<div class="summary-box">
          <div class="label">Tahun 2020</div>
          <div class="value">{by_year.get('2020', 0)}</div>
          <div class="desc">Pedoman RKPD 2021 & Tata Kerja</div>
        </div>"""
    ]
    summary_cards_html = "\n".join(summary_cards)

    # Focus descriptions
    focus_descriptions = {
        "2026": "Peraturan Menteri Dalam Negeri Nomor 15 Tahun 2026 (Salinan Resmi)",
        "2025": "Pedoman Penyusunan RKPD Tahun 2026 (Permendagri No. 10 Tahun 2025)",
        "2024": "Pedoman Pengendalian dan Evaluasi Pembangunan Daerah (Permendagri No. 12 Tahun 2024)",
        "2022": "Pola Klasifikasi Kearsipan Pemda (Permendagri No. 87/2022) & Pedoman RKPD 2023 (Permendagri No. 81/2022)",
        "2021": "Penerapan SPM (Permendagri No. 59/2021) & Evaluasi Raperda RTRW (Permendagri No. 13/2021)",
        "2020": "Pedoman Penyusunan RKPD 2021 (PMDN No. 40/2020) & Tata Kerja Operasional Pemda (Permendagri No. 53/2020)",
    }

    dist_rows = []
    for yr in TARGET_YEARS[::-1]:
        cnt = by_year.get(yr, 0)
        if cnt == 0:
            continue
        pct = (cnt / total_docs) * 100
        foc = focus_descriptions.get(yr, "Regulasi Urusan Pemerintahan Daerah")
        dist_rows.append(f"""<tr>
          <td><strong>Tahun {yr}</strong></td>
          <td class="col-center"><strong>{cnt}</strong></td>
          <td class="col-center">{pct:.1f}%</td>
          <td>{foc}</td>
        </tr>""")
    dist_rows_html = "\n".join(dist_rows)

    # Year Options
    yr_opts = []
    for yr in TARGET_YEARS[::-1]:
        if yr in by_year:
            yr_opts.append(f'<option value="{yr}">Tahun {yr}</option>')
    yr_opts_html = "\n".join(yr_opts)

    # Cat Options
    cat_opts = [f'<option value="{c}">{c}</option>' for c in sorted(by_cat.keys())]
    cat_opts_html = "\n".join(cat_opts)

    # Table Rows HTML
    tbl_rows = []
    for idx, item in enumerate(curated, 1):
        yr = item['year']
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

    # Read template & render
    with open(TEMPLATE_PATH, 'r', encoding='utf-8') as f:
        template = f.read()

    now_str = datetime.now().strftime("%d %B %Y")
    rendered = template
    replacements = {
        "{{REPORT_TITLE}}": "Laporan Rekapitulasi & Indeks Peraturan Menteri Dalam Negeri (PERMENDAGRI) Tahun 2020 – 2026",
        "{{INSTITUTION_NAME}}": "Kementerian Dalam Negeri Republik Indonesia",
        "{{HEADER_INSTITUTION_LEAD}}": "KEMENTERIAN DALAM NEGERI REPUBLIK INDONESIA",
        "{{HEADER_INSTITUTION_NAME}}": "DIREKTORAT JENDERAL BINA PEMBANGUNAN DAERAH",
        "{{HEADER_INSTITUTION_SUB}}": "Jl. Taman Makam Pahlawan No. 20, Kalibata, Jakarta Selatan 12750",
        "{{REPORT_DATE}}": now_str,
        "{{DATA_SOURCE}}": "Google Drive Repositori Produk Hukum & Kebijakan Ditjen Bangda",
        "{{FOLDER_ID}}": PERM_FOLDER_ID,
        "{{TOTAL_COUNT}}": str(total_docs),
        "{{SUMMARY_CARDS_HTML}}": summary_cards_html,
        "{{DISTRIBUTION_ROWS_HTML}}": dist_rows_html,
        "{{YEAR_OPTIONS_HTML}}": yr_opts_html,
        "{{CAT_OPTIONS_HTML}}": cat_opts_html,
        "{{TABLE_ROWS_HTML}}": tbl_rows_html,
    }

    for k, v in replacements.items():
        rendered = rendered.replace(k, v)

    with open(OUTPUT_HTML, 'w', encoding='utf-8') as f:
        f.write(rendered)
    print(f"✅ Laporan HTML formal tersimpan di: {OUTPUT_HTML}")

    # Buat Canvas Markdown Artifact
    md_lines = [
        "# 📑 Laporan Indeks Peraturan Menteri Dalam Negeri (PERMENDAGRI) 2020 – 2026",
        "",
        "> **Sumber Data:** Google Drive Folder `PERMENDAGRI` (`1aDgqXNJU9E_J8CCQfx-kdmEIgVzNo3XI`)  ",
        f"> **Tanggal Sinkronisasi:** {now_str}  ",
        f"> **Total Salinan Regulasi Resmi:** {total_docs} Dokumen *(Draft, Rancangan & Nota Dinas Dikecualikan)*  ",
        "> **Otoritas Verifikasi:** MCP Legal Agent Substansi Perundang-Undangan (SATRIA)",
        "",
        "---",
        "",
        "## 📊 1. Statistik & Distribusi Regulasi Definitif",
        "",
        "| Tahun | Jumlah Salinan | Proporsi (%) | Fokus Kebijakan & Regulasi |",
        "| :---: | :---: | :---: | :--- |"
    ]

    for yr in TARGET_YEARS[::-1]:
        cnt = by_year.get(yr, 0)
        if cnt == 0:
            continue
        pct = (cnt / total_docs) * 100
        foc = focus_descriptions.get(yr, "Regulasi Urusan Daerah")
        md_lines.append(f"| **{yr}** | **{cnt}** | {pct:.1f}% | {foc} |")

    md_lines.extend([
        "",
        "---",
        "",
        "## 📁 2. Daftar Lengkap Salinan Resmi PERMENDAGRI (2020 – 2026)",
        "",
        "| No | Nama Dokumen Salinan Resmi | Tahun | Kluster Substansi | Ukuran | Tautan Berkas Drive |",
        "| :---: | :--- | :---: | :--- | :---: | :---: |"
    ])

    for idx, item in enumerate(curated, 1):
        link = f"[Buka Berkas]({item.get('webViewLink')})"
        size_str = format_size(item.get('size'))
        md_lines.append(f"| {idx} | **{item['name']}** | `{item['year']}` | {item['category']} | `{size_str}` | {link} |")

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
