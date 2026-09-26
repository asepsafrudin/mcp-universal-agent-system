#!/usr/bin/env python3
"""
Renderer Formal Government HTML Report
Menggunakan template: storage/templates/formal_report_template.html
"""
import os
import json
from datetime import datetime

TEMPLATE_PATH = "/home/aseps/MCP/storage/templates/formal_report_template.html"
RAW_DATA_PATH = "/home/aseps/MCP/storage/reports/surat_menteri_raw_index.json"
OUTPUT_FORMAL = "/home/aseps/MCP/storage/reports/laporan_indeks_surat_menteri_formal.html"
OUTPUT_MAIN = "/home/aseps/MCP/storage/reports/laporan_indeks_surat_menteri.html"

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
        return "Evaluasi RTRW / Penataan Ruang"
    elif "dtsen" in name_l or "sosial" in name_l or "kependudukan" in name_l or "stunting" in name_l:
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

def render_surat_menteri_report():
    with open(TEMPLATE_PATH, 'r', encoding='utf-8') as f:
        template = f.read()

    with open(RAW_DATA_PATH, 'r', encoding='utf-8') as f:
        raw_items = json.load(f)

    # Sort: Year descending, then name
    def get_year_key(x):
        fp = x.get('folder_path', '')
        parts = fp.split('/')
        if len(parts) > 1 and parts[1].isdigit():
            return int(parts[1])
        return 9999 if "index" in x.get('name', '').lower() else 2000

    items_sorted = sorted(raw_items, key=lambda x: (get_year_key(x), x.get('name', '')), reverse=True)

    total_count = len(items_sorted)
    by_year = {}
    by_cat = {}

    for it in items_sorted:
        fp = it.get('folder_path', '')
        parts = fp.split('/')
        yr = parts[1] if len(parts) > 1 else "Root / Index"
        it['year_clean'] = yr
        cat = categorize(it['name'], fp)
        it['category'] = cat
        by_year[yr] = by_year.get(yr, 0) + 1
        by_cat[cat] = by_cat.get(cat, 0) + 1

    # Summary Cards
    cards = [
        f"""<div class="summary-box">
          <div class="label">Total Berkas Terindeks</div>
          <div class="value">{total_count}</div>
          <div class="desc">Dokumen Surat & Kebijakan</div>
        </div>""",
        f"""<div class="summary-box">
          <div class="label">Penerbitan 2026</div>
          <div class="value">{by_year.get('2026', 0)}</div>
          <div class="desc">Evaluasi RTRW & DTSEN Aktif</div>
        </div>""",
        f"""<div class="summary-box">
          <div class="label">Penerbitan 2025</div>
          <div class="value">{by_year.get('2025', 0)}</div>
          <div class="desc">Edaran Srikandi & Monev UCJ</div>
        </div>""",
        f"""<div class="summary-box">
          <div class="label">Arsip 2020 – 2022</div>
          <div class="value">{by_year.get('2020', 0) + by_year.get('2021', 0) + by_year.get('2022', 0)}</div>
          <div class="desc">Penataan Daerah & SIPD</div>
        </div>"""
    ]
    summary_cards_html = "\n".join(cards)

    # Distribution Table
    focus_map = {
        "2026": "Konsultasi Evaluasi RTRW Daerah, Data Tunggal DTSEN, Ketangguhan Banjir NUFReP, Monev UCJ, Tinjut Rakortekrenbang",
        "2025": "Instruksi & Surat Edaran UCJ Gubernur se-Indonesia via Aplikasi Srikandi",
        "2022": "Pemutakhiran Pendataan Keluarga & Basis Data Tunggal Koperasi/UMKM",
        "2021": "Penyediaan & Penyaluran BLT Kemiskinan Ekstrem TA 2021",
        "2020": "Grand Design Pembangunan Kependudukan, Rembuk Stunting, Percepatan Perda RTRW OSS, Fasilitasi SIPD",
        "Surat Menteri": "Dokumen Rekapitulasi Master Indeks Google Docs (Log Otomatis Drive)"
    }

    dist_rows = []
    for yr, count in sorted(by_year.items(), key=lambda x: str(x[0]), reverse=True):
        pct = (count / total_count) * 100
        foc = focus_map.get(yr, "Dokumen Kebijakan & Dukungan Penyelenggaraan Pemerintahan")
        dist_rows.append(f"""<tr>
          <td><strong>{yr}</strong></td>
          <td class="col-center"><strong>{count}</strong></td>
          <td class="col-center">{pct:.1f}%</td>
          <td>{foc}</td>
        </tr>""")
    distribution_rows_html = "\n".join(dist_rows)

    # Filter Options
    year_options = []
    for yr in ["2026", "2025", "2022", "2021", "2020", "Surat Menteri"]:
        if yr in by_year:
            year_options.append(f'<option value="{yr}">{yr}</option>')
    year_options_html = "\n".join(year_options)

    cat_options = [f'<option value="{c}">{c}</option>' for c in sorted(by_cat.keys())]
    cat_options_html = "\n".join(cat_options)

    # Table Rows
    table_rows = []
    for idx, item in enumerate(items_sorted, 1):
        yr = item['year_clean']
        tag_cls = f"tag-year-{yr}" if yr in ["2026", "2025"] else ""
        size_display = format_size(item.get('size'))
        url = item.get('webViewLink', '#')

        table_rows.append(f"""<tr data-year="{yr}" data-cat="{item['category']}">
          <td class="col-center" style="color: var(--text-subtle);">{idx}</td>
          <td style="font-weight: 600;">{item['name']}</td>
          <td class="col-center"><span class="tag-badge {tag_cls}">{yr}</span></td>
          <td><span class="tag-badge">{item['category']}</span></td>
          <td class="col-right" style="color: var(--text-muted); font-size: 11.5px;">{size_display}</td>
          <td class="col-center"><a href="{url}" target="_blank" class="link-gdrive">Buka Dokumen ↗</a></td>
        </tr>""")
    table_rows_html = "\n".join(table_rows)

    # Placeholders replacement
    now_str = datetime.now().strftime("%d %B %Y")
    rendered = template
    replacements = {
        "{{REPORT_TITLE}}": "Laporan Rekapitulasi & Indeks Dokumen Surat Menteri",
        "{{INSTITUTION_NAME}}": "Kementerian Dalam Negeri Republik Indonesia",
        "{{HEADER_INSTITUTION_LEAD}}": "KEMENTERIAN DALAM NEGERI REPUBLIK INDONESIA",
        "{{HEADER_INSTITUTION_NAME}}": "DIREKTORAT JENDERAL BINA PEMBANGUNAN DAERAH",
        "{{HEADER_INSTITUTION_SUB}}": "Jl. Taman Makam Pahlawan No. 20, Kalibata, Jakarta Selatan 12750",
        "{{REPORT_DATE}}": now_str,
        "{{DATA_SOURCE}}": "Google Drive Repositori Produk Hukum & Kebijakan (ID: 1f6L6jxw3MZGhhlCLc5VouX6Rj-AWraDH)",
        "{{FOLDER_ID}}": "1f6L6jxw3MZGhhlCLc5VouX6Rj-AWraDH",
        "{{TOTAL_COUNT}}": str(total_count),
        "{{SUMMARY_CARDS_HTML}}": summary_cards_html,
        "{{DISTRIBUTION_ROWS_HTML}}": distribution_rows_html,
        "{{YEAR_OPTIONS_HTML}}": year_options_html,
        "{{CAT_OPTIONS_HTML}}": cat_options_html,
        "{{TABLE_ROWS_HTML}}": table_rows_html,
    }

    for k, v in replacements.items():
        rendered = rendered.replace(k, v)

    # Write both outputs
    with open(OUTPUT_FORMAL, 'w', encoding='utf-8') as f:
        f.write(rendered)
    print(f"✅ Formal Report saved to: {OUTPUT_FORMAL}")

    with open(OUTPUT_MAIN, 'w', encoding='utf-8') as f:
        f.write(rendered)
    print(f"✅ Main Report updated to: {OUTPUT_MAIN}")

if __name__ == '__main__':
    render_surat_menteri_report()
