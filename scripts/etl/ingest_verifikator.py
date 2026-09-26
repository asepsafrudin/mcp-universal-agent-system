#!/usr/bin/env python3
"""
ETL Ingestion Script 1: Verifikator & Master Wilayah
Membaca Username dan Password Verifikator Kendaliekonomi.xlsx dan memasukannya ke PostgreSQL.
"""
import os
import openpyxl
import sys

sys.path.insert(0, '/home/aseps/MCP')
from scripts.etl.db_helper import get_connection

def run():
    excel_path = '/home/aseps/MCP/workspace/Gdrive-sync/Pertumbuhan-ekonomi/Rakor Pertumbuhan Ekonomi/Username dan Password Verifikator Kendaliekonomi.xlsx'
    if not os.path.exists(excel_path):
        print(f"File {excel_path} tidak ditemukan!")
        return

    print("🚀 Membuka koneksi database...")
    conn = get_connection()
    cur = conn.cursor()

    # Pre-populate 6 Pulau
    pulau_list = [
        "Pulau Sumatera",
        "Pulau Jawa",
        "Pulau Bali-Nusa Tenggara",
        "Pulau Kalimantan",
        "Pulau Sulawesi",
        "Pulau Maluku-Papua"
    ]
    for p in pulau_list:
        cur.execute("""
            INSERT INTO ref_pulau (nama_pulau) 
            VALUES (%s) 
            ON CONFLICT (nama_pulau) DO NOTHING;
        """, (p,))

    print(f"📖 Membaca berkas {os.path.basename(excel_path)}...")
    wb = openpyxl.load_workbook(excel_path, data_only=True)
    ws = wb.active

    inserted_count = 0
    prov_count = 0
    kab_count = 0

    for i, row in enumerate(ws.iter_rows(values_only=True, min_row=2)):
        if not row or not row[1] or not row[2]:
            continue
        
        no_val = row[0]
        daerah_val = str(row[1]).strip()
        username_val = str(row[2]).strip()
        password_val = str(row[3]).strip() if len(row) > 3 and row[3] else "12345678"

        role = 'verifikator_daerah'
        if 'provinsi' in daerah_val.lower():
            role = 'pj_provinsi'
            prov_count += 1
            cur.execute("""
                INSERT INTO ref_provinsi (kode_prov, nama_provinsi)
                VALUES (%s, %s)
                ON CONFLICT (kode_prov) DO UPDATE SET nama_provinsi = EXCLUDED.nama_provinsi;
            """, (f"PRV_{prov_count:02d}", daerah_val))
        else:
            kab_count += 1

        cur.execute("""
            INSERT INTO users_verifikator (nama_daerah, username, password_hash, role)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (username) DO UPDATE 
            SET nama_daerah = EXCLUDED.nama_daerah,
                password_hash = EXCLUDED.password_hash,
                role = EXCLUDED.role;
        """, (daerah_val, username_val, password_val, role))
        inserted_count += 1

    conn.commit()
    cur.close()
    conn.close()
    wb.close()
    print(f"✅ Berhasil mengimpor {inserted_count} akun verifikator ({prov_count} Provinsi, {kab_count} Kab/Kota) ke users_verifikator!")

if __name__ == '__main__':
    run()
