#!/usr/bin/env python3
"""
Generator Laporan Indeks Surat Menteri
Menghasilkan:
1. storage/reports/laporan_indeks_surat_menteri.html (Tampilan Visual Interaktif)
2. /home/aseps/.gemini/antigravity-ide/brain/c1650c1e-af36-422e-9a5a-6843839dbb45/laporan_indeks_surat_menteri.md (Canvas Artifact)
"""
import json
import os
from datetime import datetime

CONV_ID = "c1650c1e-af36-422e-9a5a-6843839dbb45"
APP_DATA_DIR = "/home/aseps/.gemini/antigravity-ide"
CANVAS_DIR = os.path.join(APP_DATA_DIR, "brain", CONV_ID)
REPORT_HTML = "/home/aseps/MCP/storage/reports/laporan_indeks_surat_menteri.html"
CANVAS_MD = os.path.join(CANVAS_DIR, "laporan_indeks_surat_menteri.md")
RAW_DATA_PATH = "/home/aseps/MCP/storage/reports/surat_menteri_raw_index.json"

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
        return "Kebijakan & Dukungan Penyelenggaraan"

def main():
    with open(RAW_DATA_PATH, 'r', encoding='utf-8') as f:
        items = json.load(f)

    # Sort items: Year descending, then name
    def get_year_key(x):
        fp = x.get('folder_path', '')
        parts = fp.split('/')
        if len(parts) > 1 and parts[1].isdigit():
            return int(parts[1])
        return 9999 if "index" in x.get('name', '').lower() else 2000

    items_sorted = sorted(items, key=lambda x: (get_year_key(x), x.get('name', '')), reverse=True)

    # Breakdown statistics
    total_docs = len(items_sorted)
    by_year = {}
    by_cat = {}

    for it in items_sorted:
        yr = "Root / Master Index"
        fp = it.get('folder_path', '')
        parts = fp.split('/')
        if len(parts) > 1:
            yr = parts[1]
        by_year[yr] = by_year.get(yr, 0) + 1
        cat = categorize(it['name'], fp)
        it['category'] = cat
        by_cat[cat] = by_cat.get(cat, 0) + 1

    # Generate Markdown Content for Canvas
    md_lines = [
        "# 📑 Laporan Indeks Dokumen Surat Menteri",
        "",
        "> **Sumber Data:** Google Drive Folder `Surat Menteri` (`1f6L6jxw3MZGhhlCLc5VouX6Rj-AWraDH`)  ",
        f"> **Tanggal Sinkronisasi:** {datetime.now().strftime('%d %B %Y %H:%M:%S')}  ",
        f"> **Total Dokumen Terindeks:** {total_docs} Dokumen",
        "",
        "---",
        "",
        "## 📊 1. Ringkasan Eksekutif & Statistik",
        "",
        "### Distribusi Menurut Tahun Terbit Dokumen",
        "| Tahun / Direktori | Jumlah Dokumen | Proporsi (%) | Keterangan Fokus |",
        "| :--- | :---: | :---: | :--- |",
    ]

    focus_map = {
        "2026": "Evaluasi RTRW Daerah, DTSEN, NUFReP, Monev UCJ, Tinjut Rakortekrenbang",
        "2025": "Instruksi & Surat Edaran UCJ Gubernur se-Indonesia",
        "2022": "Pemutakhiran Pendataan Keluarga & Basis Data Tunggal Koperasi/UMKM",
        "2021": "Penyaluran BLT Kemiskinan Ekstrem TA 2021",
        "2020": "Grand Design Kependudukan, Rembuk Stunting, Percepatan Perda RTRW OSS, SIPD",
        "Surat Menteri": "Dokumen Master Indeks Google Docs (Log Drive Otomatis)"
    }

    for yr, count in sorted(by_year.items(), key=lambda x: str(x[0]), reverse=True):
        pct = (count / total_docs) * 100
        foc = focus_map.get(yr, "Dokumen Kebijakan Daerah")
        md_lines.append(f"| **{yr}** | **{count}** | {pct:.1f}% | {foc} |")

    md_lines.extend([
        "",
        "### Distribusi Berdasarkan Kluster Tematik",
        "| Kluster Tematik | Jumlah | Persentase |",
        "| :--- | :---: | :---: |",
    ])
    for c_name, c_cnt in sorted(by_cat.items(), key=lambda x: x[1], reverse=True):
        md_lines.append(f"| {c_name} | {c_cnt} | {(c_cnt/total_docs)*100:.1f}% |")

    md_lines.extend([
        "",
        "---",
        "",
        "## 📁 2. Daftar Lengkap Indeks Dokumen Surat Menteri",
        "",
        "| No | Judul / Nama Berkas Dokumen | Tahun | Kluster Tematik | Ukuran | Tautan Google Drive |",
        "| :---: | :--- | :---: | :--- | :---: | :---: |"
    ])

    for i, it in enumerate(items_sorted, 1):
        yr = it.get('folder_path', '').split('/')[-1]
        link = f"[Buka Dokumen]({it.get('webViewLink')})"
        size_str = format_size(it.get('size'))
        md_lines.append(f"| {i} | **{it['name']}** | `{yr}` | {it['category']} | `{size_str}` | {link} |")

    md_lines.extend([
        "",
        "---",
        "",
        "## 💡 3. Catatan Teknis & Rekomendasi Integrasi",
        "1. **Tautan Langsung**: Seluruh berkas terhubung langsung ke Google Drive API (`webViewLink`) dengan akses resmi akun pemangku kepentingan.",
        "2. **Dukungan RAG / OCR**: Dokumen berkas PDF tahun 2026 siap dimasukkan ke pipeline ekstraksi cerdas (`ingest_evaluasi_regulasi_rag.py`) untuk analisis otomasi kepatuhan daerah.",
        "3. **Sinkronisasi Periodik**: Indeks dapat di-refresh sewaktu-waktu menggunakan perintah otomatis `python3 workspace/Gdrive-sync/dokumentasi-produk-hukum-kebijakan/generate_tree.py`."
    ])

    # Write Markdown Canvas Artifact
    os.makedirs(CANVAS_DIR, exist_ok=True)
    with open(CANVAS_MD, 'w', encoding='utf-8') as f:
        f.write("\n".join(md_lines))
    print(f"✅ Canvas Artifact tersimpan: {CANVAS_MD}")

    # Generate HTML Standalone Dashboard
    html_content = f"""<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Laporan Indeks Dokumen Surat Menteri</title>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <style>
        :root {{
            --bg-primary: #0f172a;
            --bg-secondary: #1e293b;
            --bg-card: rgba(30, 41, 59, 0.7);
            --border: rgba(148, 163, 184, 0.15);
            --text-primary: #f8fafc;
            --text-secondary: #94a3b8;
            --accent-blue: #38bdf8;
            --accent-cyan: #06b6d4;
            --accent-emerald: #10b981;
            --accent-amber: #f59e0b;
            --badge-bg: rgba(56, 189, 248, 0.1);
        }}
        * {{ margin: 0; padding: 0; box-sizing: border-box; font-family: 'Inter', sans-serif; }}
        body {{
            background: radial-gradient(circle at top right, #1e1b4b 0%, var(--bg-primary) 50%, #030712 100%);
            color: var(--text-primary);
            min-height: 100vh;
            padding: 2.5rem 1.5rem;
            line-height: 1.6;
        }}
        .container {{ max-width: 1400px; margin: 0 auto; }}
        header {{
            margin-bottom: 2.5rem;
            background: var(--bg-card);
            backdrop-filter: blur(12px);
            padding: 2rem;
            border-radius: 1rem;
            border: 1px solid var(--border);
            box-shadow: 0 10px 30px -10px rgba(0,0,0,0.5);
        }}
        .badge {{
            display: inline-block;
            background: var(--badge-bg);
            color: var(--accent-blue);
            border: 1px solid rgba(56, 189, 248, 0.3);
            font-size: 0.75rem;
            font-weight: 600;
            padding: 0.3rem 0.8rem;
            border-radius: 9999px;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            margin-bottom: 0.75rem;
        }}
        h1 {{ font-size: 2.2rem; font-weight: 700; color: #fff; margin-bottom: 0.5rem; }}
        .subtitle {{ color: var(--text-secondary); font-size: 1rem; }}
        
        .grid-stats {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
            gap: 1.25rem;
            margin-bottom: 2rem;
        }}
        .card-stat {{
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 0.875rem;
            padding: 1.5rem;
            transition: transform 0.2s, border-color 0.2s;
        }}
        .card-stat:hover {{ transform: translateY(-3px); border-color: var(--accent-blue); }}
        .stat-label {{ color: var(--text-secondary); font-size: 0.85rem; font-weight: 500; text-transform: uppercase; }}
        .stat-val {{ font-size: 2.2rem; font-weight: 700; color: #fff; margin: 0.3rem 0; }}
        .stat-desc {{ font-size: 0.8rem; color: var(--accent-cyan); }}

        .toolbar {{
            display: flex;
            gap: 1rem;
            margin-bottom: 1.5rem;
            flex-wrap: wrap;
        }}
        .search-box {{
            flex: 1;
            min-width: 300px;
            background: var(--bg-secondary);
            border: 1px solid var(--border);
            border-radius: 0.625rem;
            padding: 0.75rem 1rem;
            color: #fff;
            font-size: 0.95rem;
            outline: none;
        }}
        .search-box:focus {{ border-color: var(--accent-blue); }}
        .filter-select {{
            background: var(--bg-secondary);
            border: 1px solid var(--border);
            border-radius: 0.625rem;
            padding: 0.75rem 1rem;
            color: #fff;
            font-size: 0.95rem;
            outline: none;
            cursor: pointer;
        }}

        .table-container {{
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 1rem;
            overflow-x: auto;
            box-shadow: 0 8px 25px rgba(0,0,0,0.4);
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            text-align: left;
            font-size: 0.925rem;
        }}
        th {{
            background: rgba(15, 23, 42, 0.9);
            color: var(--text-secondary);
            padding: 1rem 1.25rem;
            font-weight: 600;
            border-bottom: 1px solid var(--border);
            text-transform: uppercase;
            font-size: 0.75rem;
            letter-spacing: 0.05em;
        }}
        td {{
            padding: 1rem 1.25rem;
            border-bottom: 1px solid rgba(148, 163, 184, 0.08);
            vertical-align: middle;
        }}
        tr:hover td {{ background: rgba(56, 189, 248, 0.04); }}
        .tag-year {{
            background: rgba(148, 163, 184, 0.15);
            color: #cbd5e1;
            padding: 0.25rem 0.6rem;
            border-radius: 0.375rem;
            font-size: 0.8rem;
            font-weight: 600;
        }}
        .tag-year.y2026 {{ background: rgba(16, 185, 129, 0.15); color: #34d399; }}
        .tag-year.y2025 {{ background: rgba(56, 189, 248, 0.15); color: #38bdf8; }}
        .tag-cat {{
            font-size: 0.8rem;
            color: #94a3b8;
            background: rgba(30, 41, 59, 0.8);
            padding: 0.25rem 0.5rem;
            border-radius: 0.375rem;
            display: inline-block;
        }}
        .btn-view {{
            background: linear-gradient(135deg, #0284c7, #0369a1);
            color: white;
            text-decoration: none;
            padding: 0.45rem 0.9rem;
            border-radius: 0.5rem;
            font-size: 0.825rem;
            font-weight: 500;
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            transition: opacity 0.2s, transform 0.1s;
        }}
        .btn-view:hover {{ opacity: 0.9; transform: translateY(-1px); }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <span class="badge">Master Index Repository</span>
            <h1>Laporan Indeks Dokumen Surat Menteri</h1>
            <p class="subtitle">Direktori Sinkronisasi Google Drive: <code>1f6L6jxw3MZGhhlCLc5VouX6Rj-AWraDH</code> | Total <strong>{total_docs} Dokumen</strong> Terdata</p>
        </header>

        <div class="grid-stats">
            <div class="card-stat">
                <div class="stat-label">Total Dokumen</div>
                <div class="stat-val">{total_docs}</div>
                <div class="stat-desc">Semua Berkas Aktif</div>
            </div>
            <div class="card-stat">
                <div class="stat-label">Terbitan Tahun 2026</div>
                <div class="stat-val" style="color: #34d399;">{by_year.get('2026', 0)}</div>
                <div class="stat-desc">Fokus Evaluasi RTRW & DTSEN</div>
            </div>
            <div class="card-stat">
                <div class="stat-label">Terbitan Tahun 2025</div>
                <div class="stat-val" style="color: #38bdf8;">{by_year.get('2025', 0)}</div>
                <div class="stat-desc">Kebijakan UCJ & SPM</div>
            </div>
            <div class="card-stat">
                <div class="stat-label">Arsip 2020 - 2022</div>
                <div class="stat-val" style="color: #fbbf24;">{by_year.get('2020',0) + by_year.get('2021',0) + by_year.get('2022',0)}</div>
                <div class="stat-desc">Penataan Daerah & OSS</div>
            </div>
        </div>

        <div class="toolbar">
            <input type="text" id="searchInput" class="search-box" placeholder="Cari nama surat, daerah, nomor, atau topik...">
            <select id="yearFilter" class="filter-select">
                <option value="">Semua Tahun</option>
                <option value="2026">2026</option>
                <option value="2025">2025</option>
                <option value="2022">2022</option>
                <option value="2021">2021</option>
                <option value="2020">2020</option>
                <option value="Surat Menteri">Root / Index</option>
            </select>
            <select id="catFilter" class="filter-select">
                <option value="">Semua Kluster</option>
                {"".join(f'<option value="{c}">{c}</option>' for c in sorted(by_cat.keys()))}
            </select>
        </div>

        <div class="table-container">
            <table id="docTable">
                <thead>
                    <tr>
                        <th style="width: 50px;">No</th>
                        <th>Nama Dokumen Surat Menteri</th>
                        <th style="width: 100px;">Tahun</th>
                        <th>Kluster Tematik</th>
                        <th style="width: 100px;">Ukuran</th>
                        <th style="width: 140px;">Aksi</th>
                    </tr>
                </thead>
                <tbody>
    """

    for idx, item in enumerate(items_sorted, 1):
        fp = item.get('folder_path', '')
        yr = fp.split('/')[-1]
        yr_class = f"y{yr}" if yr in ["2026", "2025"] else ""
        size_display = format_size(item.get('size'))
        view_link = item.get('webViewLink', '#')

        html_content += f"""
                    <tr data-year="{yr}" data-category="{item['category']}">
                        <td style="color: var(--text-secondary); text-align: center;">{idx}</td>
                        <td style="font-weight: 500; color: #fff;">{item['name']}</td>
                        <td><span class="tag-year {yr_class}">{yr}</span></td>
                        <td><span class="tag-cat">{item['category']}</span></td>
                        <td style="color: var(--text-secondary);">{size_display}</td>
                        <td><a href="{view_link}" target="_blank" class="btn-view">Buka File ↗</a></td>
                    </tr>"""

    html_content += """
                </tbody>
            </table>
        </div>
    </div>

    <script>
        const searchInput = document.getElementById('searchInput');
        const yearFilter = document.getElementById('yearFilter');
        const catFilter = document.getElementById('catFilter');
        const rows = document.querySelectorAll('#docTable tbody tr');

        function filterTable() {
            const query = searchInput.value.toLowerCase();
            const selectedYear = yearFilter.value;
            const selectedCat = catFilter.value;

            rows.forEach(row => {
                const text = row.innerText.toLowerCase();
                const rowYear = row.getAttribute('data-year');
                const rowCat = row.getAttribute('data-category');

                const matchesSearch = text.includes(query);
                const matchesYear = !selectedYear || rowYear === selectedYear;
                const matchesCat = !selectedCat || rowCat === selectedCat;

                if (matchesSearch && matchesYear && matchesCat) {
                    row.style.display = '';
                } else {
                    row.style.display = 'none';
                }
            });
        }

        searchInput.addEventListener('input', filterTable);
        yearFilter.addEventListener('change', filterTable);
        catFilter.addEventListener('change', filterTable);
    </script>
</body>
</html>
"""

    with open(REPORT_HTML, 'w', encoding='utf-8') as f:
        f.write(html_content)
    print(f"✅ HTML Report tersimpan: {REPORT_HTML}")

if __name__ == '__main__':
    main()
