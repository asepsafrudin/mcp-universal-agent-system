#!/usr/bin/env python3
"""
Penyusun & Pengekspor Laporan Indeks Peraturan Menteri Dalam Negeri (PERMENDAGRI)
Khusus Produk Hukum Inisiasi Direktorat Jenderal Bina Pembangunan Daerah
Tahun 2020 s.d. 2026 (Definitif 10 Regulasi)
Sumber: APLIKASI REKAP - DATA.csv (Ditjen Bina Bangda) & Salinan Resmi 2026.
Menggunakan Template Formal SATRIA & Standar Golden Pattern Kemendagri.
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
CONV_ID = "d4ddda14-7337-408a-bb06-7cb016579d7d"
ARTIFACT_DIR = f"/home/aseps/.gemini/antigravity/brain/{CONV_ID}"
ARTIFACT_MD = os.path.join(ARTIFACT_DIR, "matriks-indeks-permendagri-2020-2026.md")

PERM_DATA = [
    {
        "no": 1,
        "nomor": "Nomor 15 Tahun 2026",
        "tahun": "2026",
        "tentang": "Penyerahan Prasarana, Sarana, dan Utilitas Umum Perumahan Kepada Pemerintah Daerah Kabupaten/Kota",
        "kluster": "Perumahan & Pemukiman (SUPD II)",
        "tgl_pengesahan": "17 Juni 2026",
        "bnri": "Tahun 2026 No. 424",
        "status": "Berlaku",
        "direktorat": "Direktorat SUPD II",
        "ukuran": "678 KB (50 hal)",
        "link": "https://drive.google.com/file/d/1PEU139WTkyKAIX3N3f92PIamyO7VDwxS/view",
        "sumber": "Google Drive (Salinan Permendagri No. 15 Tahun 2026.pdf)"
    },
    {
        "no": 2,
        "nomor": "Nomor 14 Tahun 2026",
        "tahun": "2026",
        "tentang": "Pedoman Penyusunan Rencana Kerja Pemerintah Daerah Tahun 2027",
        "kluster": "Pedoman Penyusunan RKPD",
        "tgl_pengesahan": "11 Juni 2026",
        "bnri": "Tahun 2026 No. 395",
        "status": "Berlaku (Siklus RKPD 2027)",
        "direktorat": "Direktorat PEIPD",
        "ukuran": "1.44 MB (116 hal)",
        "link": "https://drive.google.com/file/d/1Z7WNJ49H9-j8_bv6iBS2ol4YT6qVe3ks/view",
        "sumber": "Google Drive (permendagri_no_14_tahun_2026_ttg_pedoman_umum_rkpd_20271.pdf)"
    },
    {
        "no": 3,
        "nomor": "Nomor 10 Tahun 2025",
        "tahun": "2025",
        "tentang": "Pedoman Penyusunan Rencana Kerja Pemerintah Daerah Tahun 2026",
        "kluster": "Pedoman Penyusunan RKPD",
        "tgl_pengesahan": "23 Juni 2025",
        "bnri": "Tahun 2025 No. 412",
        "status": "Berlaku (Siklus RKPD 2026)",
        "direktorat": "Direktorat PEIPD",
        "ukuran": "70.8 MB (133 hal)",
        "link": "https://drive.google.com/file/d/1lPN-LqsxuVTw8EbsX_cS-Hb1HZaQTu53/view",
        "sumber": "Google Drive (SALINAN PEMENDAGRI Nomor 10 Tahun 2025 tentang RKPD Tahun 2026.pdf)"
    },
    {
        "no": 4,
        "nomor": "Nomor 12 Tahun 2024",
        "tahun": "2024",
        "tentang": "Pedoman Penyusunan Rencana Kerja Pemerintah Daerah Tahun 2025",
        "kluster": "Pedoman Penyusunan RKPD",
        "tgl_pengesahan": "20 Agustus 2024",
        "bnri": "Tahun 2024 No. 518",
        "status": "Berlaku (Siklus RKPD 2025)",
        "direktorat": "Direktorat PEIPD",
        "ukuran": "24.8 MB (78 hal)",
        "link": "https://drive.google.com/file/d/1lJaeGPSfRpId9bzekf6bdEfz_4lkYyRe/view",
        "sumber": "Google Drive (Permendagri No. 12 Tahun 2024.pdf)"
    },
    {
        "no": 5,
        "nomor": "Nomor 10 Tahun 2023",
        "tahun": "2023",
        "tentang": "Pedoman Penyusunan Rencana Kerja Pemerintah Daerah Tahun 2024",
        "kluster": "Pedoman Penyusunan RKPD",
        "tgl_pengesahan": "09 Agustus 2023",
        "bnri": "Tahun 2023 No. 630",
        "status": "Berlaku Historis (Siklus RKPD 2024)",
        "direktorat": "Direktorat PEIPD",
        "ukuran": "2.12 MB (146 hal)",
        "link": "file:///mnt/c/Users/aseps/OneDrive/PUU%20BANGDA/PUU%202023/salinan%20Permendagri%20No.%2010%20Tahun%202023.pdf",
        "sumber": "OneDrive PUU 2023 & Buku Himpunan Peraturan 2023"
    },
    {
        "no": 6,
        "nomor": "Nomor 87 Tahun 2022",
        "tahun": "2022",
        "tentang": "Percepatan Layanan Sanitasi Berkelanjutan di Daerah Tahun 2022-2024",
        "kluster": "Sarana & Prasarana Daerah / Sanitasi Lingkungan",
        "tgl_pengesahan": "22 November 2022",
        "bnri": "Tahun 2022 No. 1162",
        "status": "Berlaku (Target 2022–2024)",
        "direktorat": "Direktorat SUPD II",
        "ukuran": "594 KB (24 hal)",
        "link": "https://drive.google.com/file/d/1N1HYgGL_eGrRmgo4tJ-eHmHLw-UUBCI2/view",
        "sumber": "Google Drive (Permendagri Nomor 87 Tahun 2022.pdf)"
    },
    {
        "no": 7,
        "nomor": "Nomor 81 Tahun 2022",
        "tahun": "2022",
        "tentang": "Pedoman Penyusunan Rencana Kerja Pemerintah Daerah Tahun 2023",
        "kluster": "Pedoman Penyusunan RKPD",
        "tgl_pengesahan": "13 Juni 2022",
        "bnri": "Tahun 2022 No. 574",
        "status": "Berlaku Historis (Siklus RKPD 2023)",
        "direktorat": "Direktorat PEIPD",
        "ukuran": "1.44 MB (109 hal)",
        "link": "https://drive.google.com/file/d/1bIme26R0YDi-zyY1XVlpYMWGhWRX7Pps/view",
        "sumber": "Google Drive (Permendagri Nomor 81 Tahun 2022 Tentang Pedoman Penyusunan RKPD 2023.pdf)"
    },
    {
        "no": 8,
        "nomor": "Nomor 59 Tahun 2021",
        "tahun": "2021",
        "tentang": "Penerapan Standar Pelayanan Minimal (Perubahan atas Permendagri No. 100 Tahun 2018)",
        "kluster": "Standar Pelayanan Minimal (SPM)",
        "tgl_pengesahan": "15 Desember 2021",
        "bnri": "Tahun 2021 No. 1400",
        "status": "Berlaku",
        "direktorat": "Sekretariat Ditjen (Tim SPM)",
        "ukuran": "2.5 MB (292 hal)",
        "link": "https://drive.google.com/file/d/1Bf57pS2GK4nbd12F0z9PC1DaKX4sOlV9/view",
        "sumber": "Google Drive (PERMENDAGRI 59 Th 2021.pdf)"
    },
    {
        "no": 9,
        "nomor": "Nomor 53 Tahun 2020",
        "tahun": "2020",
        "tentang": "Tata Kerja Penyelarasan Kerja Serta Pembinaan Kelembagaan dan Sumber Daya Manusia Tim Koordinasi Penanggulangan Kemiskinan Provinsi dan Tim Koordinasi Penanggulangan Kemiskinan Kabupaten/Kota",
        "kluster": "Penanggulangan Kemiskinan & Sosial Budaya",
        "tgl_pengesahan": "21 Juli 2020",
        "bnri": "Tahun 2020 No. 794",
        "status": "Berlaku",
        "direktorat": "Direktorat SUPD III (Subdit Sosial)",
        "ukuran": "168 KB (16 hal)",
        "link": "https://drive.google.com/file/d/1EvzCfhf3YVAo25K0kiyIAkGRoHz4Vsfn/view",
        "sumber": "Google Drive (Permendagri 53 Tahun 2020)"
    },
    {
        "no": 10,
        "nomor": "Nomor 40 Tahun 2020",
        "tahun": "2020",
        "tentang": "Pedoman Penyusunan Rencana Kerja Pemerintah Daerah Tahun 2021",
        "kluster": "Pedoman Penyusunan RKPD",
        "tgl_pengesahan": "09 Juni 2020",
        "bnri": "Tahun 2020 No. 583",
        "status": "Berlaku Historis (Siklus RKPD 2021)",
        "direktorat": "Direktorat PEIPD (Subdit Wilayah 4)",
        "ukuran": "2.6 MB (267 hal)",
        "link": "https://drive.google.com/file/d/1DsFStJopMFkZY1sXNHvQgGSB6UHQRNKa/view",
        "sumber": "Google Drive (PMDN No 40 Tahun 2020 tentang RKPD 2021)"
    }
]

def main():
    print("=" * 60)
    print("🚀 MEMULAI GENERASI LAPORAN INDEKS MATRIKS PERMENDAGRI DITJEN BANGDA (10 REGULASI)")
    print("=" * 60)

    total_docs = len(PERM_DATA)
    by_year = {}
    by_cat = {}
    for it in PERM_DATA:
        y = it['tahun']
        c = it['kluster']
        by_year[y] = by_year.get(y, 0) + 1
        by_cat[c] = by_cat.get(c, 0) + 1

    # Summary Cards HTML
    rkpd_count = sum(1 for it in PERM_DATA if "RKPD" in it['kluster'])
    spm_count = sum(1 for it in PERM_DATA if "SPM" in it['kluster'])
    infra_count = sum(1 for it in PERM_DATA if "Sarana" in it['kluster'] or "Perumahan" in it['kluster'])
    kemiskinan_count = sum(1 for it in PERM_DATA if "Kemiskinan" in it['kluster'])

    summary_cards = [
        f"""<div class="summary-box">
          <div class="label">Total Produk Ditjen Bangda</div>
          <div class="value">{total_docs}</div>
          <div class="desc">Definitif PERMENDAGRI (2020–2026)</div>
        </div>""",
        f"""<div class="summary-box">
          <div class="label">Kluster RKPD Tahunan</div>
          <div class="value">{rkpd_count}</div>
          <div class="desc">Pedoman RKPD 2021 s.d. RKPD 2027</div>
        </div>""",
        f"""<div class="summary-box">
          <div class="label">SPM & Infrastruktur Daerah</div>
          <div class="value">{spm_count + infra_count}</div>
          <div class="desc">SPM, Sanitasi & PSU Perumahan</div>
        </div>""",
        f"""<div class="summary-box">
          <div class="label">Penanggulangan Kemiskinan</div>
          <div class="value">{kemiskinan_count}</div>
          <div class="desc">TKPK Provinsi & Kab/Kota (SUPD III)</div>
        </div>"""
    ]
    summary_cards_html = "\n".join(summary_cards)

    # Focus descriptions
    focus_descriptions = {
        "2026": "Pedoman Umum RKPD 2027 (Permendagri 14/2026 - Dit PEIPD) & Penyerahan PSU Perumahan (Permendagri 15/2026 - Dit SUPD II)",
        "2025": "Pedoman Penyusunan RKPD Tahun 2026 (Permendagri 10/2025 - Dit PEIPD)",
        "2024": "Pedoman Penyusunan RKPD Tahun 2025 (Permendagri 12/2024 - Dit PEIPD)",
        "2023": "Pedoman Penyusunan RKPD Tahun 2024 (Permendagri 10/2023 - Dit PEIPD)",
        "2022": "Pedoman RKPD 2023 (Permendagri 81/2022) & Percepatan Sanitasi Berkelanjutan (Permendagri 87/2022)",
        "2021": "Penerapan Standar Pelayanan Minimal / SPM (Permendagri 59/2021 - Sekretariat Ditjen)",
        "2020": "Pedoman Penyusunan RKPD 2021 (PMDN 40/2020 - Dit PEIPD) & Tata Kerja TKPK Penanggulangan Kemiskinan (Permendagri 53/2020 - Dit SUPD III)"
    }

    dist_rows = []
    for yr in ["2026", "2025", "2024", "2023", "2022", "2021", "2020"]:
        cnt = by_year.get(yr, 0)
        pct = (cnt / total_docs) * 100
        foc = focus_descriptions.get(yr, "Regulasi Urusan Daerah Inisiasi Bangda")
        dist_rows.append(f"""<tr>
          <td><strong>Tahun {yr}</strong></td>
          <td class="col-center"><strong>{cnt}</strong></td>
          <td class="col-center">{pct:.1f}%</td>
          <td>{foc}</td>
        </tr>""")
    dist_rows_html = "\n".join(dist_rows)

    # Options
    yr_opts = ['<option value="">Semua Tahun (2020–2026)</option>'] + [f'<option value="{yr}">Tahun {yr}</option>' for yr in ["2026", "2025", "2024", "2023", "2022", "2021", "2020"]]
    yr_opts_html = "\n".join(yr_opts)

    cat_opts = ['<option value="">Semua Kluster Urusan</option>'] + [f'<option value="{c}">{c}</option>' for c in sorted(by_cat.keys())]
    cat_opts_html = "\n".join(cat_opts)

    # Table rows HTML
    tbl_rows = []
    for item in PERM_DATA:
        yr = item['tahun']
        tag_cls = f"tag-year-{yr}" if yr in ["2026", "2025"] else ""
        link = item['link']
        btn_label = "Buka Berkas ↗" if "drive.google.com" in link else "Buka Berkas Lokal 📁"

        status_badge = f'<span class="tag-badge" style="background:#ecfdf5;color:#065f46;border:1px solid #a7f3d0;">{item["status"]}</span>' if "Berlaku" in item["status"] and "Historis" not in item["status"] else (
            f'<span class="tag-badge" style="background:#eff6ff;color:#1e40af;border:1px solid #bfdbfe;">{item["status"]}</span>' if "Historis" in item["status"] else
            f'<span class="tag-badge" style="background:#fffbeb;color:#92400e;border:1px solid #fde68a;">{item["status"]}</span>'
        )

        tbl_rows.append(f"""<tr data-year="{yr}" data-cat="{item['kluster']}">
          <td class="col-center" style="color: var(--text-subtle); font-weight: bold;">{item['no']}</td>
          <td style="font-weight: 700; color: #1e3a8a;">Permendagri {item['nomor']}</td>
          <td style="font-weight: 500; line-height: 1.4;">
            <strong>{item['tentang']}</strong><br/>
            <small style="color: #64748b;">Pengesahan: {item['tgl_pengesahan']} | BNRI: {item['bnri']}</small><br/>
            <small style="color: #0369a1;">Direktorat Pemrakarsa: <strong>{item['direktorat']}</strong></small>
          </td>
          <td class="col-center"><span class="tag-badge {tag_cls}">{yr}</span></td>
          <td><span class="tag-badge">{item['kluster']}</span></td>
          <td class="col-center">{status_badge}</td>
          <td class="col-right" style="color: var(--text-muted); font-size: 11.5px; white-space: nowrap;">{item['ukuran']}</td>
          <td class="col-center"><a href="{link}" target="_blank" class="link-gdrive">{btn_label}</a></td>
        </tr>""")
    tbl_rows_html = "\n".join(tbl_rows)

    # Read template & render
    with open(TEMPLATE_PATH, 'r', encoding='utf-8') as f:
        template = f.read()

    now_str = datetime.now().strftime("%d %B %Y")
    rendered = template
    replacements = {
        "{{REPORT_TITLE}}": "Matriks Rekapitulasi & Indeks Peraturan Menteri Dalam Negeri (PERMENDAGRI) Inisiasi Ditjen Bina Pembangunan Daerah (2020 – 2026)",
        "{{INSTITUTION_NAME}}": "Kementerian Dalam Negeri Republik Indonesia",
        "{{HEADER_INSTITUTION_LEAD}}": "KEMENTERIAN DALAM NEGERI REPUBLIK INDONESIA",
        "{{HEADER_INSTITUTION_NAME}}": "DIREKTORAT JENDERAL BINA PEMBANGUNAN DAERAH",
        "{{HEADER_INSTITUTION_SUB}}": "Jl. Taman Makam Pahlawan No. 20, Kalibata, Jakarta Selatan 12750",
        "{{REPORT_DATE}}": now_str,
        "{{DATA_SOURCE}}": "APLIKASI REKAP - DATA.csv (Ditjen Bina Bangda) & Salinan Resmi 2026",
        "{{FOLDER_ID}}": "1aDgqXNJU9E_J8CCQfx-kdmEIgVzNo3XI",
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

if __name__ == '__main__':
    main()
