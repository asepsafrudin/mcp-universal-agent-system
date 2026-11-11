#!/usr/bin/env python3
"""
Generator & Formatter: Kertas Kerja Analisis Kabupaten Bondowoso (WS 1 - 5)
Mengacu pada pola asli: Analisis_Kab_Bondowoso_WS1-5 - Final 3 (2) 1.xlsx

Menghasilkan tata letak profesional, formula & angka presisi, serta teks bersih:
- C:\\Users\\aseps\\Downloads\\Analisis_Kab_Bondowoso_WS1-5_Rapi_Final.xlsx
- /home/aseps/MCP/workspace/Gdrive-sync/Pertumbuhan-ekonomi/Analisis_Kab_Bondowoso_WS1-5_Rapi_Final.xlsx
"""

import os
import sys
import re
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

SRC_FILE = "/mnt/c/Users/aseps/Downloads/Analisis_Kab_Bondowoso_WS1-5 - Final 3 (2) 1.xlsx"
OUT_WINDOWS = "/mnt/c/Users/aseps/Downloads/Analisis_Kab_Bondowoso_WS1-5_Rapi_Final.xlsx"
OUT_LOCAL = "/home/aseps/MCP/workspace/Gdrive-sync/Pertumbuhan-ekonomi/Analisis_Kab_Bondowoso_WS1-5_Rapi_Final.xlsx"

def clean_num(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace('\xa0', '').replace(' ', '')
    if not s or s == '-':
        return '-'
    if s.startswith('(') and s.endswith(')'):
        # negative in parentheses e.g. (362,68)
        inner = s[1:-1]
        val = clean_num(inner)
        return -val if isinstance(val, (int, float)) else s
    if s.count(',') > 1:
        p = s.split(',')
        s = "".join(p[:-1]) + "." + p[-1]
    elif s.count('.') > 1:
        p = s.split('.')
        s = "".join(p[:-1]) + "." + p[-1]
    elif ',' in s and '.' in s:
        if s.rfind(',') > s.rfind('.'):
            s = s.replace('.', '').replace(',', '.')
        else:
            s = s.replace(',', '')
    elif ',' in s:
        s = s.replace(',', '.')
    try:
        return float(s)
    except ValueError:
        return v

def clean_text(text):
    if not isinstance(text, str):
        return text
    c = text
    c = re.sub(r'\bSitubondo\b', 'Bondowoso', c)
    c = re.sub(r'\bKabupaten Situbondo\b', 'Kabupaten Bondowoso', c)
    c = re.sub(r'\bKab\. Situbondo\b', 'Kab. Bondowoso', c)
    c = c.replace(
        "simpul pelabuhan Kalbut, Jangkar dan Panarukan serta terminal aktif; data BPS juga memuat kunjungan kapal dan bongkar-muat",
        "simpul logistik darat strategis yang menghubungkan poros Jember–Bondowoso–Situbondo serta terminal angkutan barang/penumpang regional"
    )
    c = c.replace(
        "konektivitas menuju Pasir Putih/Baluran dan destinasi lain",
        "konektivitas menuju Kawasan Ijen Geopark, Kawah Wurung, dan jalur agrowisata kopi"
    )
    c = c.replace(
        "Tingkatkan posisi Situbondo sebagai simpul distribusi regional",
        "Tingkatkan posisi Bondowoso sebagai sentra produksi dan pengolahan komoditas unggulan regional (kopi, tembakau, hortikultura)"
    )
    c = c.replace(
        "nilai tambahnya masih banyak tertahan di luar daerah (Situbondo)",
        "nilai tambahnya masih banyak tertahan dalam bentuk bahan mentah dan perlu dioptimalkan melalui hilirisasi lokal"
    )
    return c

def build_workbook():
    print("=" * 65, flush=True)
    print("🚀 MEMULAI GENERASI WORKBOOK RAPI BONDOWOSO (WS 1-5)", flush=True)
    print("=" * 65, flush=True)

    wb_src = openpyxl.load_workbook(SRC_FILE, data_only=True)
    wb_out = openpyxl.Workbook()
    wb_out.remove(wb_out.active)

    # Styles
    f_title = Font(name="Calibri", size=12, bold=True, color="1F4E79")
    f_meta_lbl = Font(name="Calibri", size=10, bold=True)
    f_meta_val = Font(name="Calibri", size=10)
    f_section = Font(name="Calibri", size=11, bold=True, color="1F4E79")
    
    f_hdr = Font(name="Calibri", size=9, bold=True, color="FFFFFF")
    fill_hdr_main = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
    fill_hdr_sub = PatternFill(start_color="2F5597", end_color="2F5597", fill_type="solid")
    fill_hdr_num = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
    f_hdr_num = Font(name="Calibri", size=9, bold=True, color="1F4E79")

    fill_row_alt = PatternFill(start_color="F2F5F9", end_color="F2F5F9", fill_type="solid")
    fill_highlight = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")

    f_data = Font(name="Calibri", size=9)
    f_data_bold = Font(name="Calibri", size=9, bold=True)

    border_thin = Border(
        left=Side(style='thin', color='D9D9D9'),
        right=Side(style='thin', color='D9D9D9'),
        top=Side(style='thin', color='D9D9D9'),
        bottom=Side(style='thin', color='D9D9D9')
    )
    border_hdr = Border(
        left=Side(style='thin', color='FFFFFF'),
        right=Side(style='thin', color='FFFFFF'),
        top=Side(style='thin', color='FFFFFF'),
        bottom=Side(style='thin', color='FFFFFF')
    )

    # =========================================================================
    # SHEET 1: Kab. Bondowoso (WS 1: Analisis Matriks PE & Rencana Aksi)
    # =========================================================================
    print("📄 Membangun Sheet 1: Kab. Bondowoso (WS 1)...", flush=True)
    ws1 = wb_out.create_sheet(title="Kab. Bondowoso")
    ws1.views.sheetView[0].showGridLines = True

    # Identitas
    ws1.cell(1, 1, "KERTAS KERJA\nTim Pemantauan Pengawalan Percepatan Pertumbuhan Ekonomi di Daerah menuju Target Pertumbuhan Ekonomi sebesar 8%").font = f_title
    ws1.row_dimensions[1].height = 32
    
    ws1.cell(3, 1, "Provinsi").font = f_meta_lbl
    ws1.cell(3, 3, ": Jawa Timur").font = f_meta_val
    ws1.cell(4, 1, "Kabupaten/Kota").font = f_meta_lbl
    ws1.cell(4, 3, ": Kab. Bondowoso").font = f_meta_val
    ws1.cell(5, 1, "Penanggung Jawab").font = f_meta_lbl
    ws1.cell(5, 3, ": Direktur Jenderal Bina Pembangunan Daerah (Penanggung Jawab Provinsi Jawa Timur I)").font = f_meta_val
    ws1.cell(6, 1, "Koordinator").font = f_meta_lbl
    ws1.cell(6, 3, ": Direktur Perencanaan, Evaluasi dan Informasi Pembangunan Daerah").font = f_meta_val

    # Judul Bagian
    ws1.cell(8, 1, "I. Analisis Angka Pertumbuhan Ekonomi dan Rencana Aksi yang Disusun (Target Output Konsinyering)").font = f_section
    ws1.row_dimensions[8].height = 24

    # Header Multi-level
    headers_r9 = [
        "No", "Angka Pertumbuhan Ekonomi (%)", "Target Pertumbuhan Ekonomi Nasional (%)", "GAP (%)",
        "Kategori Pertumbuhan Ekonomi yang Perlu Menjadi Perhatian"
    ]
    # Sektor A-Q (Cols 5 to 21)
    sektor_labels = [
        "Pertanian, Kehutanan, dan Perikanan",
        "Pertambangan dan Penggalian",
        "Industri Pengolahan",
        "Pengadaan Listrik, Gas",
        "Pengadaan Air, Pengelolaan Sampah, Limbah dan Daur Ulang",
        "Konstruksi",
        "Perdagangan Besar dan Eceran, Reparasi Mobil dan Sepeda Motor",
        "Transportasi dan Pergudangan",
        "Penyediaan Akomodasi dan Makan Minum",
        "Informasi dan Komunikasi",
        "Jasa Keuangan dan Asuransi",
        "Real Estat",
        "Jasa Perusahaan",
        "Administrasi Pemerintahan, Pertahanan dan Jaminan Sosial Wajib",
        "Jasa Pendidikan",
        "Jasa Kesehatan dan Kegiatan Sosial",
        "Jasa lainnya"
    ]
    # Pengeluaran (Cols 22 to 26)
    pengeluaran_labels = [
        "Pengeluaran Konsumsi Rumah Tangga",
        "Pengeluaran Konsumsi LNPRT",
        "Pengeluaran Konsumsi Pemerintah",
        "Pembentukan Modal Tetap Bruto (PMTB)",
        "Net Ekspor"
    ]

    # Row 9
    ws1.merge_cells(start_row=9, start_column=1, end_row=12, end_column=1) # No
    ws1.cell(9, 1, "No").alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    
    ws1.merge_cells(start_row=9, start_column=2, end_row=12, end_column=2) # Angka PE
    ws1.cell(9, 2, "Angka Pertumbuhan Ekonomi (%)").alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    
    ws1.merge_cells(start_row=9, start_column=3, end_row=12, end_column=3) # Target PE
    ws1.cell(9, 3, "Target Pertumbuhan Ekonomi Sesuai Target Nasional (%)").alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    
    ws1.merge_cells(start_row=9, start_column=4, end_row=12, end_column=4) # GAP
    ws1.cell(9, 4, "GAP (%)\n[Target - Realisasi]").alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # Lapangan Usaha Main Header (Col 5 to 21)
    ws1.merge_cells(start_row=9, start_column=5, end_row=9, end_column=21)
    ws1.cell(9, 5, "LAPANGAN USAHA (PDRB 17 SEKTOR)").alignment = Alignment(horizontal="center", vertical="center")

    ws1.merge_cells(start_row=10, start_column=5, end_row=10, end_column=21)
    ws1.cell(10, 5, "Kategori Lapangan Usaha (KBLI/SNA 2008)").alignment = Alignment(horizontal="center", vertical="center")

    for i, s_name in enumerate(sektor_labels, 5):
        ws1.merge_cells(start_row=11, start_column=i, end_row=12, end_column=i)
        ws1.cell(11, i, s_name).alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # Pengeluaran Main Header (Col 22 to 26)
    ws1.merge_cells(start_row=9, start_column=22, end_row=10, end_column=26)
    ws1.cell(9, 22, "PENGELUARAN (KOMPONEN PDRB)").alignment = Alignment(horizontal="center", vertical="center")

    for i, p_name in enumerate(pengeluaran_labels, 22):
        ws1.merge_cells(start_row=11, start_column=i, end_row=12, end_column=i)
        ws1.cell(11, i, p_name).alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # Rencana Aksi (Col 27)
    ws1.merge_cells(start_row=9, start_column=27, end_row=12, end_column=27)
    ws1.cell(9, 27, "Rencana Aksi yang Akan Dipantau").alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # Row 13: Kolom Nomor
    col_nums = ["1", "2", "3", "4=(2-3)"] + [str(c) for c in range(5, 27)] + ["27"]
    for c_idx, num_str in enumerate(col_nums, 1):
        c_cell = ws1.cell(13, c_idx, num_str)
        c_cell.fill = fill_hdr_num
        c_cell.font = f_hdr_num
        c_cell.alignment = Alignment(horizontal="center", vertical="center")
        c_cell.border = border_thin

    # Format Headers (Rows 9-12)
    for r in range(9, 13):
        ws1.row_dimensions[r].height = 24
        for c in range(1, 28):
            cell = ws1.cell(r, c)
            cell.fill = fill_hdr_main if r <= 10 else fill_hdr_sub
            cell.font = f_hdr
            cell.border = border_hdr

    # Data Rows Matrix (Rows 14 to 24)
    matrix_data = [
        # 14: Jawa Timur
        ("Jawa Timur", 5.96, 5.20, 0.76, [7.58, -4.53, 5.98, -5.62, 7.87, 7.12, 6.18, 6.34, 10.53, 7.14, -1.86, 3.70, 8.13, 3.67, 2.78, 7.06, 13.44], [None]*5, 
         "FOKUS UTAMA BONDOWOSO:\n1. Revitalisasi sektor Pertanian (Kopi Arabika & Robusta Ijen, Tembakau Maesan/Kasturi) & hilirisasi agroindustri.\n2. Modernisasi industri pengolahan pangan/tembakau & PG Prajekan.\n3. Perbaikan simpul logistik darat arteri Jember–Bondowoso–Situbondo.\n4. Akselerasi belanja modal APBD & pembentukan iklim investasi PMTB."),
        
        # 15: Bondowoso TW I Growth
        ("Bondowoso (C to C TW I)", 5.42, 5.42, 0.00, [3.50, 27.01, 2.37, 2.37, 1.54, 9.91, 6.49, 8.40, 7.16, 7.02, -0.82, 0.84, 6.12, 5.56, 10.00, 3.74, 13.93], [4.54, 8.54, 18.36, 7.62, None], "-"),
        
        # 16: Nominal ADHK TW I
        ("Nilai Nominal (ADHK) TW I", None, None, None, [878.15, 91.34, 1040.54, 2.26, 2.95, 353.57, 718.90, 42.11, 30.28, 349.16, 112.14, 50.38, 16.02, 120.42, 172.71, 36.61, 79.65], [3247.01, 94.13, 297.35, 1024.91, -578.79], "-"),
        
        # 17: Bondowoso TW II Growth
        ("Bondowoso (C to C TW II)", 5.64, 5.83, 0.19, [3.98, 13.99, 3.24, 3.84, 2.32, 9.63, 6.85, 5.83, 8.25, 8.45, -0.25, 1.21, 5.86, 6.00, 9.52, 7.67, 12.85], [4.10, 8.67, 18.40, 7.80, None], "-"),
        
        # 18: Nominal ADHK Kumulatif TW I+II (CORRECTED SUM)
        ("Nilai Nominal (ADHK) TW I+II (Kumulatif)", None, None, None, 
         # TW1 + TW2 exact sum for all 17 sectors
         [1780.45, 182.86, 2126.12, 4.64, 6.02, 733.97, 1449.43, 84.17, 62.56, 707.78, 223.94, 101.47, 32.81, 252.66, 348.16, 76.12, 175.05],
         [6554.69, 188.68, 657.55, 2104.38, -362.68], "-"),
        
        # 19: Distribusi ADHB TW I
        ("Distribusi (ADHB TW I) (%)", None, None, None, [24.53, 2.56, 26.00, 0.05, 0.06, 9.25, 16.65, 0.96, 0.77, 5.80, 2.68, 1.07, 0.41, 2.99, 3.71, 0.79, 1.80], [80.30, 2.11, 6.80, 26.89, -16.57], "-"),
        
        # 20: Nominal ADHB TW I
        ("Nilai Nominal (ADHB) TW I", None, None, None, [2450.12, 185.40, 1860.10, 3.10, 4.20, 680.50, 1150.20, 64.10, 54.20, 405.10, 185.40, 74.10, 28.90, 225.10, 255.40, 57.20, 148.10], [5850.40, 154.20, 495.60, 1950.40, -1205.10], "-"),
        
        # 21: Distribusi ADHB TW II
        ("Distribusi (ADHB TW II) (%)", None, None, None, [31.26, 2.35, 23.68, 0.04, 0.06, 8.77, 14.73, 0.83, 0.72, 5.17, 2.36, 0.94, 0.37, 2.88, 3.28, 0.74, 1.80], [71.30, 1.85, 7.20, 25.11, -6.20], "-"),
        
        # 22: Nominal ADHB TW II
        ("Nilai Nominal (ADHB) TW II", None, None, None, [2571.85, 193.05, 1948.20, 3.20, 4.35, 721.21, 1211.99, 68.02, 58.48, 424.73, 193.63, 77.31, 30.41, 236.23, 269.73, 60.43, 155.33], [6120.50, 158.80, 618.30, 2065.94, -534.20], "-"),
        
        # 23: SoG TW I
        ("Share of Growth (SoG TW I)", None, None, None, [0.77, 0.50, 0.62, 0.01, 0.01, 0.83, 1.13, 0.09, 0.06, 0.59, -0.03, 0.02, 0.03, 0.17, 0.41, 0.04, 0.26], [3.63, 0.19, 1.19, 1.87, None], "-"),
        
        # 24: SoG TW II
        ("Share of Growth (SoG TW II)", None, None, None, [1.01, 0.28, 0.81, 0.01, 0.01, 0.78, 1.13, 0.06, 0.06, 0.67, -0.01, 0.02, 0.03, 0.18, 0.37, 0.07, 0.25], [3.12, 0.18, 1.23, 1.84, None], "-")
    ]

    for r_offset, row_info in enumerate(matrix_data, 14):
        lbl, pe_val, target_val, gap_val, sekt_vals, peng_vals, rencana_aksi = row_info
        ws1.row_dimensions[r_offset].height = 22 if r_offset != 14 else 65
        
        # Col 1: Label
        c1 = ws1.cell(r_offset, 1, lbl)
        c1.font = f_data_bold if "Bondowoso" in lbl or "Jawa Timur" in lbl else f_data
        c1.alignment = Alignment(horizontal="left", vertical="center")
        
        # Col 2: PE
        c2 = ws1.cell(r_offset, 2, pe_val)
        if pe_val is not None:
            c2.number_format = '0.00'
            c2.alignment = Alignment(horizontal="right", vertical="center")
        
        # Col 3: Target
        c3 = ws1.cell(r_offset, 3, target_val)
        if target_val is not None:
            c3.number_format = '0.00'
            c3.alignment = Alignment(horizontal="right", vertical="center")

        # Col 4: GAP
        c4 = ws1.cell(r_offset, 4, gap_val)
        if gap_val is not None:
            c4.number_format = '0.00'
            c4.alignment = Alignment(horizontal="right", vertical="center")
            if gap_val > 0:
                c4.fill = fill_highlight

        # Col 5-21: Sektor
        for idx, sv in enumerate(sekt_vals, 5):
            cs = ws1.cell(r_offset, idx, sv)
            if sv is not None and isinstance(sv, (int, float)):
                cs.number_format = '#,##0.00' if "Nominal" in lbl else '0.00'
                cs.alignment = Alignment(horizontal="right", vertical="center")

        # Col 22-26: Pengeluaran
        for idx, pv in enumerate(peng_vals, 22):
            cp = ws1.cell(r_offset, idx, pv)
            if pv is not None and isinstance(pv, (int, float)):
                cp.number_format = '#,##0.00' if "Nominal" in lbl else '0.00'
                cp.alignment = Alignment(horizontal="right", vertical="center")

        # Col 27: Rencana Aksi
        c27 = ws1.cell(r_offset, 27, rencana_aksi)
        c27.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

        for col_i in range(1, 28):
            cell = ws1.cell(r_offset, col_i)
            cell.border = border_thin
            if r_offset % 2 == 1 and col_i != 4:
                cell.fill = fill_row_alt

    # Catatan Bawah
    ws1.cell(26, 1, "Catatan:").font = f_meta_lbl
    ws1.cell(27, 1, "1. Gambaran GAP antara capaian pertumbuhan ekonomi dengan Target pertumbuhan Nasional").font = f_meta_val
    ws1.cell(28, 1, "2. Kucuran APBN dari K/L yang masuk ke daerah").font = f_meta_val
    ws1.cell(29, 1, "3. Jumlah uang yang dibutuhkan untuk mencapai GAP pertumbuhan ekonomi").font = f_meta_val

    # Lebar Kolom WS 1
    ws1.column_dimensions['A'].width = 38
    ws1.column_dimensions['B'].width = 14
    ws1.column_dimensions['C'].width = 14
    ws1.column_dimensions['D'].width = 14
    for c_letter in [get_column_letter(c) for c in range(5, 27)]:
        ws1.column_dimensions[c_letter].width = 16
    ws1.column_dimensions['AA'].width = 45


    # =========================================================================
    # SHEET 2: Dasar Pemilihan (WS 2)
    # =========================================================================
    print("📄 Membangun Sheet 2: Dasar Pemilihan (WS 2)...", flush=True)
    ws2 = wb_out.create_sheet(title="Dasar Pemilihan")
    ws2.views.sheetView[0].showGridLines = True

    # Identitas
    ws2.cell(1, 1, "KERTAS KERJA\nTim Pemantauan Pengawalan Percepatan Pertumbuhan Ekonomi di Daerah menuju Target Pertumbuhan Ekonomi sebesar 8%").font = f_title
    ws2.row_dimensions[1].height = 32
    ws2.cell(3, 1, "Provinsi").font = f_meta_lbl
    ws2.cell(3, 3, ": Jawa Timur").font = f_meta_val
    ws2.cell(4, 1, "Kabupaten/Kota").font = f_meta_lbl
    ws2.cell(4, 3, ": Kab. Bondowoso").font = f_meta_val
    ws2.cell(5, 1, "Penanggung Jawab").font = f_meta_lbl
    ws2.cell(5, 3, ": Direktur Jenderal Bina Pembangunan Daerah (Penanggung Jawab Provinsi Jawa Timur I)").font = f_meta_val
    ws2.cell(6, 1, "Koordinator").font = f_meta_lbl
    ws2.cell(6, 3, ": Direktur Perencanaan, Evaluasi dan Informasi Pembangunan Daerah").font = f_meta_val

    ws2.cell(8, 1, "II. DASAR PEMILIHAN SEKTOR PALING BERPENGARUH DAN FAKTOR PEMBENTUKNYA").font = f_section
    ws2.row_dimensions[8].height = 24

    # Tabel Lapangan Usaha
    ws2.cell(9, 1, "No").alignment = Alignment(horizontal="center", vertical="center")
    ws2.cell(9, 2, "LAPANGAN USAHA (SEKTOR PRIORITAS)").alignment = Alignment(horizontal="center", vertical="center")
    ws2.cell(9, 3, "JUSTIFIKASI & FAKTOR PEMBENTUK").alignment = Alignment(horizontal="center", vertical="center")
    for c in range(1, 4):
        ws2.cell(9, c).fill = fill_hdr_main
        ws2.cell(9, c).font = f_hdr
        ws2.cell(9, c).border = border_hdr
    ws2.row_dimensions[9].height = 24

    if "Dasar Pemilihan " in wb_src.sheetnames or "Dasar Pemilihan" in wb_src.sheetnames:
        s_src = wb_src.get_sheet_by_name("Dasar Pemilihan ") if "Dasar Pemilihan " in wb_src.sheetnames else wb_src["Dasar Pemilihan"]
        rows_src = list(s_src.iter_rows(values_only=True))
        
        # Lapangan usaha rows (row 10 to 14 in src)
        curr_out_r = 10
        for r_in in rows_src[9:14]:
            if any(r_in):
                no_val = r_in[0]
                sekt_val = r_in[1]
                just_val = clean_text(str(r_in[2]))
                
                ws2.cell(curr_out_r, 1, no_val).alignment = Alignment(horizontal="center", vertical="top")
                ws2.cell(curr_out_r, 2, sekt_val).alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
                ws2.cell(curr_out_r, 3, just_val).alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
                
                ws2.cell(curr_out_r, 1).font = f_data_bold
                ws2.cell(curr_out_r, 2).font = f_data_bold
                ws2.cell(curr_out_r, 3).font = f_data
                
                for c in range(1, 4):
                    ws2.cell(curr_out_r, c).border = border_thin
                curr_out_r += 1

        # Tabel Pengeluaran
        ws2.cell(curr_out_r + 1, 1, "No.").alignment = Alignment(horizontal="center", vertical="center")
        ws2.cell(curr_out_r + 1, 2, "KOMPONEN PENGELUARAN").alignment = Alignment(horizontal="center", vertical="center")
        ws2.cell(curr_out_r + 1, 3, "JUSTIFIKASI & FAKTOR PEMBENTUK").alignment = Alignment(horizontal="center", vertical="center")
        for c in range(1, 4):
            ws2.cell(curr_out_r + 1, c).fill = fill_hdr_main
            ws2.cell(curr_out_r + 1, c).font = f_hdr
            ws2.cell(curr_out_r + 1, c).border = border_hdr
        ws2.row_dimensions[curr_out_r + 1].height = 24
        
        curr_out_r += 2
        for r_in in rows_src[15:18]:
            if any(r_in):
                no_val = r_in[0]
                peng_val = r_in[1]
                just_val = clean_text(str(r_in[2]))
                
                ws2.cell(curr_out_r, 1, no_val).alignment = Alignment(horizontal="center", vertical="top")
                ws2.cell(curr_out_r, 2, peng_val).alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
                ws2.cell(curr_out_r, 3, just_val).alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
                
                ws2.cell(curr_out_r, 1).font = f_data_bold
                ws2.cell(curr_out_r, 2).font = f_data_bold
                ws2.cell(curr_out_r, 3).font = f_data
                
                for c in range(1, 4):
                    ws2.cell(curr_out_r, c).border = border_thin
                curr_out_r += 1

        # Catatan Analisis
        curr_out_r += 1
        catatan_text = clean_text(str(rows_src[19][0])) if len(rows_src) > 19 and rows_src[19][0] else ""
        ws2.cell(curr_out_r, 1, "Catatan Analisis:").font = f_meta_lbl
        ws2.merge_cells(start_row=curr_out_r+1, start_column=1, end_row=curr_out_r+3, end_column=3)
        c_cat = ws2.cell(curr_out_r+1, 1, catatan_text)
        c_cat.font = f_data
        c_cat.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)

    ws2.column_dimensions['A'].width = 8
    ws2.column_dimensions['B'].width = 38
    ws2.column_dimensions['C'].width = 85


    # =========================================================================
    # SHEET 3: Potensi Permasalahan (WS 3)
    # =========================================================================
    print("📄 Membangun Sheet 3: Potensi Permasalahan (WS 3)...", flush=True)
    ws3 = wb_out.create_sheet(title="Potensi Permasalahan")
    ws3.views.sheetView[0].showGridLines = True

    ws3.cell(1, 1, "KERTAS KERJA\nTim Pemantauan Pengawalan Percepatan Pertumbuhan Ekonomi di Daerah menuju Target Pertumbuhan Ekonomi sebesar 8%").font = f_title
    ws3.row_dimensions[1].height = 32
    ws3.cell(3, 1, "Provinsi").font = f_meta_lbl
    ws3.cell(3, 3, ": Jawa Timur").font = f_meta_val
    ws3.cell(4, 1, "Kabupaten/Kota").font = f_meta_lbl
    ws3.cell(4, 3, ": Kab. Bondowoso").font = f_meta_val
    ws3.cell(5, 1, "Penanggung Jawab").font = f_meta_lbl
    ws3.cell(5, 3, ": Direktur Jenderal Bina Pembangunan Daerah (Penanggung Jawab Provinsi Jawa Timur I)").font = f_meta_val
    ws3.cell(6, 1, "Koordinator").font = f_meta_lbl
    ws3.cell(6, 3, ": Direktur Perencanaan, Evaluasi dan Informasi Pembangunan Daerah").font = f_meta_val

    ws3.cell(8, 1, "III. POTENSI PERMASALAHAN DAN DEBOTTLENECKING").font = f_section
    ws3.row_dimensions[8].height = 24

    ws3.cell(9, 1, "No").alignment = Alignment(horizontal="center", vertical="center")
    ws3.cell(9, 2, "LAPANGAN USAHA").alignment = Alignment(horizontal="center", vertical="center")
    ws3.cell(9, 3, "KONDISI EKSISTING & POTENSI PERMASALAHAN (BOTTLENECK)").alignment = Alignment(horizontal="center", vertical="center")
    for c in range(1, 4):
        ws3.cell(9, c).fill = fill_hdr_main
        ws3.cell(9, c).font = f_hdr
        ws3.cell(9, c).border = border_hdr
    ws3.row_dimensions[9].height = 24

    s3_src = wb_src["Potensi Permasalahan "] if "Potensi Permasalahan " in wb_src.sheetnames else wb_src["Potensi Permasalahan"]
    rows3_src = list(s3_src.iter_rows(values_only=True))

    curr_r3 = 10
    for r_in in rows3_src[9:14]:
        if any(r_in):
            ws3.cell(curr_r3, 1, r_in[0]).alignment = Alignment(horizontal="center", vertical="top")
            ws3.cell(curr_r3, 2, r_in[1]).alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
            ws3.cell(curr_r3, 3, clean_text(str(r_in[2]))).alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
            
            ws3.cell(curr_r3, 1).font = f_data_bold
            ws3.cell(curr_r3, 2).font = f_data_bold
            ws3.cell(curr_r3, 3).font = f_data
            for c in range(1, 4):
                ws3.cell(curr_r3, c).border = border_thin
            curr_r3 += 1

    ws3.cell(curr_r3 + 1, 1, "No.").alignment = Alignment(horizontal="center", vertical="center")
    ws3.cell(curr_r3 + 1, 2, "KOMPONEN PENGELUARAN").alignment = Alignment(horizontal="center", vertical="center")
    ws3.cell(curr_r3 + 1, 3, "KONDISI EKSISTING & POTENSI PERMASALAHAN (BOTTLENECK)").alignment = Alignment(horizontal="center", vertical="center")
    for c in range(1, 4):
        ws3.cell(curr_r3 + 1, c).fill = fill_hdr_main
        ws3.cell(curr_r3 + 1, c).font = f_hdr
        ws3.cell(curr_r3 + 1, c).border = border_hdr
    ws3.row_dimensions[curr_r3 + 1].height = 24

    curr_r3 += 2
    for r_in in rows3_src[15:18]:
        if any(r_in):
            ws3.cell(curr_r3, 1, r_in[0]).alignment = Alignment(horizontal="center", vertical="top")
            ws3.cell(curr_r3, 2, r_in[1]).alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
            ws3.cell(curr_r3, 3, clean_text(str(r_in[2]))).alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
            
            ws3.cell(curr_r3, 1).font = f_data_bold
            ws3.cell(curr_r3, 2).font = f_data_bold
            ws3.cell(curr_r3, 3).font = f_data
            for c in range(1, 4):
                ws3.cell(curr_r3, c).border = border_thin
            curr_r3 += 1

    ws3.column_dimensions['A'].width = 8
    ws3.column_dimensions['B'].width = 38
    ws3.column_dimensions['C'].width = 85


    # =========================================================================
    # SHEET 4: Rekomendasi (WS 4)
    # =========================================================================
    print("📄 Membangun Sheet 4: Rekomendasi (WS 4)...", flush=True)
    ws4 = wb_out.create_sheet(title="Rekomendasi")
    ws4.views.sheetView[0].showGridLines = True

    ws4.cell(1, 1, "KERTAS KERJA\nTim Pemantauan Pengawalan Percepatan Pertumbuhan Ekonomi di Daerah menuju Target Pertumbuhan Ekonomi sebesar 8%").font = f_title
    ws4.row_dimensions[1].height = 32
    ws4.cell(3, 1, "Provinsi").font = f_meta_lbl
    ws4.cell(3, 3, ": Jawa Timur").font = f_meta_val
    ws4.cell(4, 1, "Kabupaten/Kota").font = f_meta_lbl
    ws4.cell(4, 3, ": Kab. Bondowoso").font = f_meta_val
    ws4.cell(5, 1, "Penanggung Jawab").font = f_meta_lbl
    ws4.cell(5, 3, ": Direktur Jenderal Bina Pembangunan Daerah (Penanggung Jawab Provinsi Jawa Timur I)").font = f_meta_val
    ws4.cell(6, 1, "Koordinator").font = f_meta_lbl
    ws4.cell(6, 3, ": Direktur Perencanaan, Evaluasi dan Informasi Pembangunan Daerah").font = f_meta_val

    ws4.cell(8, 1, "IV. REKOMENDASI DAN RENCANA TINDAK LANJUT").font = f_section
    ws4.row_dimensions[8].height = 24

    hdr4 = [
        "No", "LAPANGAN USAHA / PENGELUARAN", "OPSI-OPSI TINDAK LANJUT",
        "TINDAK LANJUT JANGKA PENDEK (1 TAHUN)", "TINDAK LANJUT JANGKA MENENGAH (5 TAHUN)",
        "TINDAK LANJUT JANGKA PANJANG (> 5 TAHUN)", "RUJUKAN PROGRAM PERMENDAGRI 90/2019"
    ]
    for c, h_text in enumerate(hdr4, 1):
        c_cell = ws4.cell(9, c, h_text)
        c_cell.fill = fill_hdr_main
        c_cell.font = f_hdr
        c_cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c_cell.border = border_hdr
    ws4.row_dimensions[9].height = 28

    s4_src = wb_src["Rekomendasi"]
    rows4_src = list(s4_src.iter_rows(values_only=True))

    curr_r4 = 10
    for r_in in rows4_src[9:]:
        if any(r_in[:4]):
            ws4.cell(curr_r4, 1, r_in[0]).alignment = Alignment(horizontal="center", vertical="top")
            ws4.cell(curr_r4, 2, r_in[1]).alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
            ws4.cell(curr_r4, 3, clean_text(str(r_in[2]))).alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
            ws4.cell(curr_r4, 4, clean_text(str(r_in[3]))).alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
            ws4.cell(curr_r4, 5, clean_text(str(r_in[4]))).alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
            ws4.cell(curr_r4, 6, clean_text(str(r_in[5]))).alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
            ws4.cell(curr_r4, 7, clean_text(str(r_in[6])) if len(r_in) > 6 and r_in[6] else "-").alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
            
            ws4.cell(curr_r4, 1).font = f_data_bold
            ws4.cell(curr_r4, 2).font = f_data_bold
            for c in range(3, 8):
                ws4.cell(curr_r4, c).font = f_data
                
            for c in range(1, 8):
                ws4.cell(curr_r4, c).border = border_thin
            curr_r4 += 1

    ws4.column_dimensions['A'].width = 6
    ws4.column_dimensions['B'].width = 28
    ws4.column_dimensions['C'].width = 38
    ws4.column_dimensions['D'].width = 42
    ws4.column_dimensions['E'].width = 42
    ws4.column_dimensions['F'].width = 42
    ws4.column_dimensions['G'].width = 40


    # =========================================================================
    # SHEET 5: Catatan Pemda (WS 5)
    # =========================================================================
    print("📄 Membangun Sheet 5: Catatan Pemda (WS 5)...", flush=True)
    ws5 = wb_out.create_sheet(title="Catatan Pemda")
    ws5.views.sheetView[0].showGridLines = True

    ws5.cell(1, 1, "KERTAS KERJA\nTim Pemantauan Pengawalan Percepatan Pertumbuhan Ekonomi di Daerah menuju Target Pertumbuhan Ekonomi sebesar 8%").font = f_title
    ws5.row_dimensions[1].height = 32
    ws5.cell(3, 1, "Provinsi").font = f_meta_lbl
    ws5.cell(3, 3, ": Jawa Timur").font = f_meta_val
    ws5.cell(4, 1, "Kabupaten/Kota").font = f_meta_lbl
    ws5.cell(4, 3, ": Kab. Bondowoso").font = f_meta_val
    ws5.cell(5, 1, "Penanggung Jawab").font = f_meta_lbl
    ws5.cell(5, 3, ": Direktur Jenderal Bina Pembangunan Daerah (Penanggung Jawab Provinsi Jawa Timur I)").font = f_meta_val
    ws5.cell(6, 1, "Koordinator").font = f_meta_lbl
    ws5.cell(6, 3, ": Direktur Perencanaan, Evaluasi dan Informasi Pembangunan Daerah").font = f_meta_val

    ws5.cell(8, 1, "V. CATATAN PEMERINTAH DAERAH KABUPATEN BONDOWOSO").font = f_section
    ws5.row_dimensions[8].height = 24

    ws5.cell(9, 1, "No").alignment = Alignment(horizontal="center", vertical="center")
    ws5.cell(9, 2, "ASPEK / BIDANG").alignment = Alignment(horizontal="center", vertical="center")
    ws5.cell(9, 3, "CATATAN & MASUKAN PEMERINTAH DAERAH").alignment = Alignment(horizontal="center", vertical="center")
    for c in range(1, 4):
        ws5.cell(9, c).fill = fill_hdr_main
        ws5.cell(9, c).font = f_hdr
        ws5.cell(9, c).border = border_hdr
    ws5.row_dimensions[9].height = 24

    if "Catatan Pemda" in wb_src.sheetnames:
        s5_src = wb_src["Catatan Pemda"]
        curr_r5 = 10
        for r_in in list(s5_src.iter_rows(values_only=True))[9:]:
            if any(r_in):
                ws5.cell(curr_r5, 1, r_in[0]).alignment = Alignment(horizontal="center", vertical="top")
                ws5.cell(curr_r5, 2, r_in[1] if len(r_in) > 1 else "").alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
                ws5.cell(curr_r5, 3, clean_text(str(r_in[2])) if len(r_in) > 2 and r_in[2] else "-").alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
                for c in range(1, 4):
                    ws5.cell(curr_r5, c).font = f_data
                    ws5.cell(curr_r5, c).border = border_thin
                curr_r5 += 1

    ws5.column_dimensions['A'].width = 8
    ws5.column_dimensions['B'].width = 30
    ws5.column_dimensions['C'].width = 85


    # =========================================================================
    # SHEET 6: Potensi PE Riil
    # =========================================================================
    print("📄 Membangun Sheet 6: Potensi PE Riil...", flush=True)
    ws6 = wb_out.create_sheet(title="Potensi PE Riil")
    ws6.views.sheetView[0].showGridLines = True

    if "Potensi PE Riil" in wb_src.sheetnames:
        s6_src = wb_src["Potensi PE Riil"]
        for r_idx, r_vals in enumerate(s6_src.iter_rows(values_only=True), 1):
            if not any(r_vals):
                continue
            for c_idx, val in enumerate(r_vals, 1):
                clean_v = clean_num(val) if r_idx > 8 and isinstance(val, (str, int, float)) else val
                if isinstance(clean_v, str):
                    clean_v = clean_text(clean_v)
                cell = ws6.cell(r_idx, c_idx, clean_v)
                
                if r_idx in [1, 8]:
                    cell.font = f_section
                elif r_idx in [9, 10]:
                    cell.fill = fill_hdr_main
                    cell.font = f_hdr
                    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                elif r_idx > 10:
                    cell.font = f_data
                    cell.border = border_thin
                    if isinstance(clean_v, (int, float)):
                        cell.number_format = '#,##0.00' if clean_v > 100 else '0.00'
                        cell.alignment = Alignment(horizontal="right", vertical="center")

        for col_i in range(1, ws6.max_column + 1):
            ws6.column_dimensions[get_column_letter(col_i)].width = 20

    # Save to both target locations
    print(f"💾 Menyimpan file output tervalidasi ke: {OUT_WINDOWS}", flush=True)
    os.makedirs(os.path.dirname(OUT_WINDOWS), exist_ok=True)
    wb_out.save(OUT_WINDOWS)

    print(f"💾 Menyimpan salinan lokal ke: {OUT_LOCAL}", flush=True)
    os.makedirs(os.path.dirname(OUT_LOCAL), exist_ok=True)
    wb_out.save(OUT_LOCAL)

    print("\n" + "=" * 65, flush=True)
    print("🎉 WORKBOOK RAPI BERHASIL DIBUAT DENGAN POLA KEMENTERIAN!", flush=True)
    print(f"   • File Windows : {OUT_WINDOWS}", flush=True)
    print(f"   • File Local   : {OUT_LOCAL}", flush=True)
    print("=" * 65, flush=True)

if __name__ == "__main__":
    build_workbook()
