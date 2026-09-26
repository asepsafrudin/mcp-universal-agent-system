#!/usr/bin/env python3
"""
ETL Ingestion Script 2: Data Makro BPS PDRB Q1 & Q2 2026
Membaca data PDRB Lapangan Usaha & Pengeluaran dari Excel BPS ke PostgreSQL.
"""
import os
import openpyxl
import sys

sys.path.insert(0, '/home/aseps/MCP')
from scripts.etl.db_helper import get_connection

def clean_float(val):
    if val is None or val == '' or val == '-' or val == '...':
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None

def ingest_lapangan_usaha(conn, base_path):
    lu_file = os.path.join(base_path, 'PDRB Triwulanan Provinsi-Kabupaten-Kota Q1-2026 (kirim Kemendagri)_fin (1).xlsx')
    if not os.path.exists(lu_file):
        print(f"File {lu_file} tidak ditemukan!")
        return

    print(f"📊 Memproses PDRB Lapangan Usaha: {os.path.basename(lu_file)}...")
    wb = openpyxl.load_workbook(lu_file, data_only=True)
    cur = conn.cursor()

    sheets_to_process = [
        ('Rekap_ADHB', 'ADHB'),
        ('Rekap_ADHK', 'ADHK'),
        ('Rekap_YoY', 'YoY'),
        ('Rekap_QtQ', 'QtQ'),
        ('Rekap_CtC', 'CtC'),
        ('Rekap_Dist', 'Dist'),
        ('Rekap_SoG', 'SoG')
    ]

    total_rows = 0
    for sheet_name, table_type in sheets_to_process:
        if sheet_name not in wb.sheetnames:
            continue
        ws = wb[sheet_name]
        
        # Read header / periode from row 2 (e.g. ('Periode', 'Q1-2026') or ('Periode', 'Q2-2026'))
        row2 = [cell for cell in ws.iter_rows(values_only=True, min_row=2, max_row=2)][0]
        periode = 'Q1-2026'
        for item in row2:
            if item and isinstance(item, str) and ('Q1' in item or 'Q2' in item or '2026' in item):
                periode = item.strip()
                break

        tahun = 2026
        triwulan = 2 if 'Q2' in periode else 1

        for row in ws.iter_rows(values_only=True, min_row=4):
            if not row or len(row) < 4:
                continue
            kode_prov = str(row[0]).strip() if row[0] is not None else None
            kode_wil = str(row[1]).strip() if row[1] is not None else None
            nama_wil = str(row[2]).strip() if row[2] is not None else None
            
            if not nama_wil or not kode_wil:
                continue

            level_wilayah = 'Kab/Kota'
            if 'pulau' in nama_wil.lower():
                level_wilayah = 'Pulau'
            elif 'provinsi' in nama_wil.lower() or kode_prov == '00':
                level_wilayah = 'Provinsi'
            elif 'indonesia' in nama_wil.lower():
                level_wilayah = 'Nasional'

            pdrb_tot = clean_float(row[3]) if len(row) > 3 else None
            pdrb_tm = clean_float(row[4]) if len(row) > 4 else None
            
            # Sektor A s/d Q (columns 5 s/d 21)
            sektors = [clean_float(row[col_idx]) if len(row) > col_idx else None for col_idx in range(5, 22)]
            while len(sektors) < 17:
                sektors.append(None)

            cur.execute("""
                INSERT INTO fact_pdrb_lapangan_usaha (
                    kode_prov, kode_wilayah, nama_wilayah, level_wilayah,
                    tahun, triwulan, periode, jenis_tabel,
                    pdrb_total, pdrb_tanpa_migas,
                    sektor_a_pertanian, sektor_b_pertambangan, sektor_c_industri,
                    sektor_d_pengadaan_listrik, sektor_e_pengadaan_air, sektor_f_konstruksi,
                    sektor_g_perdagangan, sektor_h_transportasi, sektor_i_akmamin,
                    sektor_j_informasi_komunikasi, sektor_k_jasa_keuangan, sektor_l_real_estate,
                    sektor_m_n_jasa_perusahaan, sektor_o_administrasi_pemerintahan, sektor_p_jasa_pendidikan,
                    sektor_q_jasa_kesehatan, sektor_r_s_t_u_jasa_lainnya
                ) VALUES (
                    %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s,
                    %s, %s, %s,
                    %s, %s, %s,
                    %s, %s, %s,
                    %s, %s, %s,
                    %s, %s, %s,
                    %s, %s
                )
                ON CONFLICT (kode_wilayah, periode, jenis_tabel) DO UPDATE SET
                    pdrb_total = EXCLUDED.pdrb_total,
                    pdrb_tanpa_migas = EXCLUDED.pdrb_tanpa_migas,
                    sektor_a_pertanian = EXCLUDED.sektor_a_pertanian,
                    sektor_c_industri = EXCLUDED.sektor_c_industri;
            """, (
                kode_prov, kode_wil, nama_wil, level_wilayah,
                tahun, triwulan, periode, table_type,
                pdrb_tot, pdrb_tm,
                *sektors
            ))
            total_rows += 1

    conn.commit()
    cur.close()
    wb.close()
    print(f"✅ Ingest Lapangan Usaha selesai: {total_rows} baris diproses.")

def ingest_pengeluaran(conn, base_path):
    q1_file = os.path.join(base_path, 'PDRB Kabupaten Kota pengeluaran Triwulanan q1-2026 kirim kemendagri.xlsx')
    if not os.path.exists(q1_file):
        print(f"File {q1_file} tidak ditemukan!")
        return

    print(f"📊 Memproses PDRB Pengeluaran Q1: {os.path.basename(q1_file)}...")
    wb = openpyxl.load_workbook(q1_file, data_only=True)
    cur = conn.cursor()

    sheets = [('ADHB', 'ADHB'), ('ADHK', 'ADHK'), ('Pertumbuhan Y-on-Y', 'YoY'), ('Pertumbuhan Q-to-Q', 'QtQ')]
    total_rows = 0
    for s_name, table_type in sheets:
        if s_name not in wb.sheetnames:
            continue
        ws = wb[s_name]
        for row in ws.iter_rows(values_only=True, min_row=4):
            if not row or len(row) < 3 or not row[0] or not row[1]:
                continue
            kode_kab = str(row[0]).strip()
            nama_kab = str(row[1]).strip()
            
            pk_rt = clean_float(row[2]) if len(row) > 2 else None
            pk_lnprt = clean_float(row[3]) if len(row) > 3 else None
            pk_p = clean_float(row[4]) if len(row) > 4 else None
            pmtb = clean_float(row[5]) if len(row) > 5 else None
            inv = clean_float(row[6]) if len(row) > 6 else None
            e_ln = clean_float(row[7]) if len(row) > 7 else None
            i_ln = clean_float(row[8]) if len(row) > 8 else None
            net_reg = clean_float(row[9]) if len(row) > 9 else None
            pdrb_tot = clean_float(row[10]) if len(row) > 10 else None

            cur.execute("""
                INSERT INTO fact_pdrb_pengeluaran (
                    kode_kabkota, nama_kabkota, tahun, triwulan, periode, jenis_tabel,
                    pk_rt, pk_lnprt, pk_p, pmtb, perubahan_inventori,
                    ekspor_luar_negeri, impor_luar_negeri, ekspor_netto_antar_daerah, pdrb_total
                ) VALUES (
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s,
                    %s, %s, %s, %s
                )
                ON CONFLICT (kode_kabkota, periode, jenis_tabel) DO UPDATE SET
                    pdrb_total = EXCLUDED.pdrb_total,
                    pk_rt = EXCLUDED.pk_rt,
                    pmtb = EXCLUDED.pmtb;
            """, (
                kode_kab, nama_kab, 2026, 1, 'Q1-2026', table_type,
                pk_rt, pk_lnprt, pk_p, pmtb, inv, e_ln, i_ln, net_reg, pdrb_tot
            ))
            total_rows += 1

    conn.commit()
    cur.close()
    wb.close()
    print(f"✅ Ingest Pengeluaran selesai: {total_rows} baris diproses.")

def run():
    base_path = '/home/aseps/MCP/workspace/Gdrive-sync/Pertumbuhan-ekonomi/Rakor Pertumbuhan Ekonomi'
    print("🚀 Membuka koneksi database...")
    conn = get_connection()
    ingest_lapangan_usaha(conn, base_path)
    ingest_pengeluaran(conn, base_path)
    conn.close()

if __name__ == '__main__':
    run()
