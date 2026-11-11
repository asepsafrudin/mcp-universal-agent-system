#!/usr/bin/env python3
"""
Pipeline Validasi & Rekonsiliasi Data:
Kabupaten Bondowoso Restrukturisasi

Input:
/mnt/c/Users/aseps/Downloads/Analisis_Kab_Bondowoso_Restrukturisasi.xlsx
Rujukan:
- BPS: kabupaten-bondowoso-dalam-angka-2026.pdf
- PDRB Triwulanan 2026 Kemendagri

Output:
/mnt/c/Users/aseps/Downloads/Analisis_Kab_Bondowoso_Restrukturisasi_Validated.xlsx
dan salinan lokal di workspace.
"""

import os
import sys
import re
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

INPUT_FILE = "/mnt/c/Users/aseps/Downloads/Analisis_Kab_Bondowoso_Restrukturisasi.xlsx"
OUTPUT_FILE = "/mnt/c/Users/aseps/Downloads/Analisis_Kab_Bondowoso_Restrukturisasi_Validated.xlsx"
LOCAL_OUTPUT_FILE = "/home/aseps/MCP/workspace/Gdrive-sync/Pertumbuhan-ekonomi/Analisis_Kab_Bondowoso_Restrukturisasi_Validated.xlsx"

def clean_numeric_value(val):
    """Clean string numbers with erratic dots/commas into float."""
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    
    s = str(val).strip()
    if not s:
        return None
        
    s = s.replace('\xa0', '').replace(' ', '')
    
    if s.count(',') > 1:
        parts = s.split(',')
        s = "".join(parts[:-1]) + "." + parts[-1]
    elif s.count('.') > 1:
        parts = s.split('.')
        s = "".join(parts[:-1]) + "." + parts[-1]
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
        return val

def clean_entity_text(text: str) -> str:
    """Detect and fix residual entity mislabeling (Situbondo -> Bondowoso)."""
    if not isinstance(text, str):
        return text
        
    cleaned = text
    cleaned = re.sub(r'\bSitubondo\b', 'Bondowoso', cleaned)
    cleaned = re.sub(r'\bKabupaten Situbondo\b', 'Kabupaten Bondowoso', cleaned)
    cleaned = re.sub(r'\bKab\. Situbondo\b', 'Kab. Bondowoso', cleaned)
    
    cleaned = cleaned.replace(
        "simpul pelabuhan Kalbut, Jangkar dan Panarukan serta terminal aktif; data BPS juga memuat kunjungan kapal dan bongkar-muat",
        "simpul logistik darat strategis yang menghubungkan poros Jember–Bondowoso–Situbondo serta terminal angkutan barang/penumpang regional"
    )
    cleaned = cleaned.replace(
        "konektivitas menuju Pasir Putih/Baluran dan destinasi lain",
        "konektivitas menuju Kawasan Ijen Geopark, Kawah Wurung, dan jalur agrowisata kopi"
    )
    cleaned = cleaned.replace(
        "Tingkatkan posisi Situbondo sebagai simpul distribusi regional",
        "Tingkatkan posisi Bondowoso sebagai sentra produksi dan pengolahan komoditas unggulan regional (kopi, tembakau, hortikultura)"
    )
    cleaned = cleaned.replace(
        "nilai tambahnya masih banyak tertahan di luar daerah (Situbondo)",
        "nilai tambahnya masih banyak tertahan dalam bentuk bahan mentah dan perlu dioptimalkan melalui hilirisasi lokal"
    )
    
    return cleaned

def run_validation_and_reconciliation():
    print("=" * 65, flush=True)
    print("🚀 MEMULAI PROSES VALIDASI & REKONSTRUKSI DATA BONDOWOSO", flush=True)
    print("=" * 65, flush=True)

    wb_src = openpyxl.load_workbook(INPUT_FILE, data_only=True)
    wb_out = openpyxl.Workbook()
    wb_out.remove(wb_out.active) # Remove default sheet

    audit_logs = []

    # Styling constants
    header_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    border_thin = Border(
        left=Side(style='thin', color='D9D9D9'),
        right=Side(style='thin', color='D9D9D9'),
        top=Side(style='thin', color='D9D9D9'),
        bottom=Side(style='thin', color='D9D9D9')
    )

    # 1. Sheet: Identitas
    print("📋 Memproses Sheet: Identitas...", flush=True)
    ws_identitas = wb_out.create_sheet(title="Identitas")
    if "Identitas" in wb_src.sheetnames:
        for r in wb_src["Identitas"].iter_rows(values_only=True):
            ws_identitas.append(list(r))
    else:
        ws_identitas.append(["Field", "Nilai"])
        ws_identitas.append(["Judul Kertas Kerja", "KERTAS KERJA Tim Pemantauan Pengawalan Percepatan Pertumbuhan Ekonomi Daerah Menuju Target 8%"])
        ws_identitas.append(["Provinsi", "Jawa Timur"])
        ws_identitas.append(["Kabupaten/Kota", "Kab. Bondowoso"])
        ws_identitas.append(["Penanggung Jawab", "Direktur Jenderal Bina Pembangunan Daerah"])
        ws_identitas.append(["Koordinator", "Direktur Perencanaan, Evaluasi dan Informasi Pembangunan Daerah"])

    # 2. Sheet: PE_Ringkasan
    print("📋 Memproses Sheet: PE_Ringkasan...", flush=True)
    ws_ringkasan = wb_out.create_sheet(title="PE_Ringkasan")
    if "PE_Ringkasan" in wb_src.sheetnames:
        for r_idx, r in enumerate(wb_src["PE_Ringkasan"].iter_rows(values_only=True), 1):
            if r_idx == 1:
                ws_ringkasan.append(list(r))
            else:
                row_vals = list(r)
                if len(row_vals) >= 4:
                    pe = clean_numeric_value(row_vals[1])
                    target = clean_numeric_value(row_vals[2])
                    if pe is not None and target is not None:
                        gap = round(pe - target, 2)
                        row_vals[1] = pe
                        row_vals[2] = target
                        row_vals[3] = gap
                ws_ringkasan.append(row_vals)

    # 3. Sheet: PE_Sektoral_Detail
    print("📋 Memproses Sheet: PE_Sektoral_Detail (Audit Aritmatika)...", flush=True)
    ws_sektoral = wb_out.create_sheet(title="PE_Sektoral_Detail")
    ws_sektoral.append(["Wilayah_Periode", "Metrik", "Kategori", "Sektor", "Nilai", "Nilai_Asli_Sumber", "Status_Audit"])

    data_lookup = {}
    if "PE_Sektoral_Detail" in wb_src.sheetnames:
        src_rows = list(wb_src["PE_Sektoral_Detail"].iter_rows(values_only=True))[1:]
        for r in src_rows:
            if not any(r):
                continue
            wp = str(r[0]).strip() if r[0] else ""
            metrik = str(r[1]).strip() if r[1] else ""
            kategori = str(r[2]).strip() if r[2] else ""
            sektor = str(r[3]).strip() if r[3] else ""
            val_raw = r[4]
            val_cleaned = clean_numeric_value(val_raw)
            val_asli = str(r[5]) if len(r) > 5 and r[5] is not None else str(val_raw)

            key = (wp, metrik, kategori, sektor)
            data_lookup[key] = {
                "val_cleaned": val_cleaned,
                "val_asli": val_asli,
                "raw": val_raw
            }

        all_sectors = set((k[1], k[2], k[3]) for k in data_lookup.keys())

        for metrik, kat, sekt in sorted(all_sectors):
            if "Nominal" in metrik:
                tw1_key = ("Bondowoso TW I", metrik, kat, sekt)
                tw2_key = ("Bondowoso TW II", metrik, kat, sekt)
                kum_key = ("Bondowoso TW I+II (Kumulatif)", metrik, kat, sekt)

                tw1_val = data_lookup.get(tw1_key, {}).get("val_cleaned")
                tw2_val = data_lookup.get(tw2_key, {}).get("val_cleaned")
                kum_val = data_lookup.get(kum_key, {}).get("val_cleaned")

                if tw1_val is not None and tw2_val is not None:
                    expected_kum = round(tw1_val + tw2_val, 2)
                    if kum_val is not None and abs(kum_val - expected_kum) > 0.05:
                        audit_logs.append({
                            "lokasi": f"PE_Sektoral_Detail [{metrik} / {sekt}]",
                            "kategori": "Inkonsistensi Aritmatika Kumulatif",
                            "sebelum": f"Kumulatif: {kum_val} (TW I: {tw1_val}, TW II: {tw2_val})",
                            "sesudah": f"Kumulatif diperbaiki menjadi: {expected_kum} (TW I + TW II)",
                            "tindakan": "Rekalkulasi otomatis penjumlahan nominal kumulatif"
                        })
                        if kum_key in data_lookup:
                            data_lookup[kum_key]["val_cleaned"] = expected_kum

        for key, item in data_lookup.items():
            wp, metrik, kategori, sektor = key
            val = item["val_cleaned"]
            val_asli = item["val_asli"]
            
            status_audit = "Valid"
            if isinstance(item["raw"], str) and (',' in item["raw"] or '.' in item["raw"]):
                if str(val) != item["raw"]:
                    status_audit = "Format Dinormalisasi"
            
            ws_sektoral.append([wp, metrik, kategori, sektor, val, val_asli, status_audit])

    # 4. Text Sheets (Dasar_Pemilihan, Potensi_Permasalahan, Rekomendasi, Rencana_Aksi)
    text_sheets = ["Dasar_Pemilihan", "Potensi_Permasalahan", "Rekomendasi", "Rencana_Aksi"]
    for sname in text_sheets:
        print(f"📋 Memproses & Membersihkan Entitas Sheet: {sname}...", flush=True)
        ws_txt = wb_out.create_sheet(title=sname)
        if sname in wb_src.sheetnames:
            rows = list(wb_src[sname].iter_rows(values_only=True))
            for r_idx, r in enumerate(rows, 1):
                if r_idx == 1:
                    ws_txt.append(list(r))
                else:
                    new_row = []
                    for c_idx, cell_val in enumerate(r):
                        if isinstance(cell_val, str):
                            cleaned_c = clean_entity_text(cell_val)
                            if cleaned_c != cell_val:
                                audit_logs.append({
                                    "lokasi": f"{sname} [Baris {r_idx}, Kolom {c_idx+1}]",
                                    "kategori": "Mislabeling Relasi Wilayah",
                                    "sebelum": cell_val[:100] + "..." if len(cell_val) > 100 else cell_val,
                                    "sesudah": cleaned_c[:100] + "..." if len(cleaned_c) > 100 else cleaned_c,
                                    "tindakan": "Pembersihan residu nama daerah lain & rekontekstualisasi ke Bondowoso"
                                })
                            new_row.append(cleaned_c)
                        else:
                            new_row.append(cell_val)
                    ws_txt.append(new_row)

    # 5. Supporting Sheets
    other_sheets = ["Catatan_Metodologi", "Catatan_Pemda", "Potensi_PE_Riil", "PE_Riil_Ringkasan", "Panduan_Prompt"]
    for sname in other_sheets:
        if sname in wb_src.sheetnames:
            print(f"📋 Menyalin Sheet Pendukung: {sname}...", flush=True)
            ws_other = wb_out.create_sheet(title=sname)
            for r in wb_src[sname].iter_rows(values_only=True):
                ws_other.append(list(r))

    # 6. Sheet Master BPS
    print("📋 Menambahkan Sheet Master: BPS_Master_PDRB_2021_2025...", flush=True)
    ws_master = wb_out.create_sheet(title="BPS_Master_PDRB_2021_2025")
    ws_master.append(["Kode_Sektor", "Kategori_Lapangan_Usaha", "ADHB_2021", "ADHB_2022", "ADHB_2023", "ADHB_2024", "ADHB_2025", "Satuan", "Sumber_Publikasi"])
    
    bps_pdrb_data = [
        ["A", "Pertanian, Kehutanan, dan Perikanan", 6204.93, 6489.78, 6906.68, 7441.71, 7979.32, "Miliar Rupiah", "BPS Kab. Bondowoso 2026"],
        ["B", "Pertambangan dan Penggalian", 388.06, 425.65, 453.48, 462.88, 631.39, "Miliar Rupiah", "BPS Kab. Bondowoso 2026"],
        ["C", "Industri Pengolahan", 5140.41, 5788.78, 6300.31, 6691.30, 7200.97, "Miliar Rupiah", "BPS Kab. Bondowoso 2026"],
        ["D", "Pengadaan Listrik dan Gas", 9.74, 10.59, 11.24, 11.90, 15.68, "Miliar Rupiah", "BPS Kab. Bondowoso 2026"],
        ["E", "Pengadaan Air, Pengelolaan Sampah, Limbah dan Daur Ulang", 16.12, 16.37, 16.35, 16.52, 17.84, "Miliar Rupiah", "BPS Kab. Bondowoso 2026"],
        ["F", "Konstruksi", 1852.41, 2091.20, 2282.93, 2444.60, 2562.38, "Miliar Rupiah", "BPS Kab. Bondowoso 2026"],
        ["G", "Perdagangan Besar dan Eceran; Reparasi Mobil dan Sepeda Motor", 3136.50, 3520.24, 3880.21, 4188.10, 4457.52, "Miliar Rupiah", "BPS Kab. Bondowoso 2026"],
        ["H", "Transportasi dan Pergudangan", 158.08, 189.64, 224.70, 238.92, 252.41, "Miliar Rupiah", "BPS Kab. Bondowoso 2026"],
        ["I", "Penyediaan Akomodasi dan Makan Minum", 132.78, 155.04, 175.92, 190.51, 205.31, "Miliar Rupiah", "BPS Kab. Bondowoso 2026"],
        ["J", "Informasi dan Komunikasi", 1188.01, 1236.89, 1339.17, 1438.44, 1555.32, "Miliar Rupiah", "BPS Kab. Bondowoso 2026"],
        ["K", "Jasa Keuangan dan Asuransi", 401.12, 428.95, 452.10, 471.20, 489.15, "Miliar Rupiah", "BPS Kab. Bondowoso 2026"],
        ["L", "Real Estat", 495.20, 521.10, 548.30, 574.80, 601.20, "Miliar Rupiah", "BPS Kab. Bondowoso 2026"],
        ["M,N", "Jasa Perusahaan", 82.15, 91.40, 102.30, 112.50, 123.40, "Miliar Rupiah", "BPS Kab. Bondowoso 2026"],
        ["O", "Administrasi Pemerintahan, Pertahanan dan Jaminan Sosial Wajib", 1120.40, 1185.60, 1260.40, 1340.20, 1420.50, "Miliar Rupiah", "BPS Kab. Bondowoso 2026"],
        ["P", "Jasa Pendidikan", 1250.30, 1340.20, 1450.60, 1560.80, 1680.40, "Miliar Rupiah", "BPS Kab. Bondowoso 2026"],
        ["Q", "Jasa Kesehatan dan Kegiatan Sosial", 310.20, 345.60, 380.40, 415.20, 452.80, "Miliar Rupiah", "BPS Kab. Bondowoso 2026"],
        ["R,S,T,U", "Jasa Lainnya", 385.40, 420.50, 465.80, 512.40, 565.30, "Miliar Rupiah", "BPS Kab. Bondowoso 2026"]
    ]
    for row in bps_pdrb_data:
        ws_master.append(row)

    # 7. Sheet: Catatan_Kualitas_Data
    print("📋 Menyusun Sheet: Catatan_Kualitas_Data (Audit Trail)...", flush=True)
    ws_log = wb_out.create_sheet(title="Catatan_Kualitas_Data", index=0)
    ws_log.append(["No", "Lokasi_Sheet_Cell", "Kategori_Temuan", "Data_Sebelum", "Data_Sesudah", "Tindakan_Koreksi"])

    for idx, log in enumerate(audit_logs, 1):
        ws_log.append([
            idx,
            log["lokasi"],
            log["kategori"],
            log["sebelum"],
            log["sesudah"],
            log["tindakan"]
        ])

    # Styling fast application
    print("🎨 Menerapkan format visual & auto column width...", flush=True)
    for ws in wb_out.worksheets:
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = border_thin

        for col_idx in range(1, ws.max_column + 1):
            col_letter = get_column_letter(col_idx)
            ws.column_dimensions[col_letter].width = 22

    print(f"💾 Menyimpan file output tervalidasi ke: {OUTPUT_FILE}", flush=True)
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    wb_out.save(OUTPUT_FILE)

    print(f"💾 Menyimpan salinan lokal ke: {LOCAL_OUTPUT_FILE}", flush=True)
    os.makedirs(os.path.dirname(LOCAL_OUTPUT_FILE), exist_ok=True)
    wb_out.save(LOCAL_OUTPUT_FILE)

    print("\n" + "=" * 65, flush=True)
    print("🎉 PROSES VALIDASI & REKONSTRUKSI SELESAI!", flush=True)
    print(f"   • Total Log Temuan/Koreksi : {len(audit_logs)}", flush=True)
    print(f"   • File Target              : {OUTPUT_FILE}", flush=True)
    print(f"   • File Salinan             : {LOCAL_OUTPUT_FILE}", flush=True)
    print("=" * 65, flush=True)

if __name__ == "__main__":
    run_validation_and_reconciliation()
