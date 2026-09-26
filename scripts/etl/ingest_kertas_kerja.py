#!/usr/bin/env python3
"""
ETL Ingestion Script 3: Konsolidasi 137 Berkas Kertas Kerja Kabupaten/Kota
Membaca seluruh berkas .xlsx di subfolder provinsi dan menyimpannya ke PostgreSQL (Relasional + JSONB).
"""
import os
import openpyxl
import hashlib
import json
import sys

sys.path.insert(0, '/home/aseps/MCP')
from scripts.etl.db_helper import get_connection

def calculate_md5(filepath):
    hash_md5 = hashlib.md5()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()

def clean_str(val):
    if val is None:
        return ""
    return str(val).strip()

def run():
    base_dir = '/home/aseps/MCP/workspace/Gdrive-sync/Pertumbuhan-ekonomi/Rakor Pertumbuhan Ekonomi/Pengumpulan Kertas Kerja Kabupaten_Kota'
    if not os.path.exists(base_dir):
        print(f"Direktori {base_dir} tidak ditemukan!")
        return

    print("🚀 Membuka koneksi database...")
    conn = get_connection()
    cur = conn.cursor()

    # Pastikan tipe kolom aman dan fleksibel
    cur.execute("""
        ALTER TABLE trx_kertas_kerja_submission 
            ALTER COLUMN folder_provinsi TYPE VARCHAR(255),
            ALTER COLUMN nama_provinsi_isian TYPE VARCHAR(255),
            ALTER COLUMN nama_kabkota_isian TYPE VARCHAR(255),
            ALTER COLUMN penanggung_jawab_isian TYPE TEXT;
    """)
    conn.commit()

    total_files = 0
    success_files = 0

    print(f"📂 Memindai berkas kertas kerja di: {base_dir}...")
    for root, dirs, files in os.walk(base_dir):
        folder_prov = os.path.basename(root)[:250]
        if root == base_dir:
            continue

        for f in files:
            if not f.endswith('.xlsx') or f.startswith('~$'):
                continue

            total_files += 1
            full_path = os.path.join(root, f)
            file_size = os.path.getsize(full_path)
            checksum = calculate_md5(full_path)

            prov_isian = folder_prov
            kabkota_isian = f.replace('.xlsx', '').replace('Kertas Kerja', '').replace('KERTAS KERJA', '').strip()[:250]
            pj_isian = ""
            payload_data = {}

            try:
                wb = openpyxl.load_workbook(full_path, data_only=True, read_only=True)
                ws = wb.active
                
                raw_rows = []
                for row_idx, row in enumerate(ws.iter_rows(values_only=True, max_row=40)):
                    row_vals = [clean_str(c) for c in row if c is not None]
                    if not row_vals:
                        continue
                    
                    line_text = " ".join(row_vals)
                    if 'provinsi' in line_text.lower() and ':' in line_text:
                        prov_isian = line_text.split(':', 1)[1].strip()[:250]
                    if ('kabupaten' in line_text.lower() or 'kota' in line_text.lower()) and ':' in line_text:
                        kabkota_isian = line_text.split(':', 1)[1].strip()[:250]
                    if 'penanggung jawab' in line_text.lower() and ':' in line_text:
                        pj_isian = line_text.split(':', 1)[1].strip()

                    raw_rows.append(row_vals)

                wb.close()
                payload_data = {
                    "sheet_count": len(wb.sheetnames) if hasattr(wb, 'sheetnames') else 1,
                    "sample_entries": raw_rows[:15]
                }
            except Exception as e:
                payload_data = {"error_reading_excel": str(e)}

            # Simpan ke trx_kertas_kerja_submission
            cur.execute("""
                INSERT INTO trx_kertas_kerja_submission (
                    folder_provinsi, nama_file, file_path, file_size_bytes, checksum_md5,
                    nama_provinsi_isian, nama_kabkota_isian, penanggung_jawab_isian,
                    status_verifikasi, payload_kualitatif
                ) VALUES (
                    %s, %s, %s, %s, %s,
                    %s, %s, %s,
                    'SUBMITTED', %s
                )
                ON CONFLICT (folder_provinsi, nama_file) DO UPDATE SET
                    file_size_bytes = EXCLUDED.file_size_bytes,
                    checksum_md5 = EXCLUDED.checksum_md5,
                    nama_provinsi_isian = EXCLUDED.nama_provinsi_isian,
                    nama_kabkota_isian = EXCLUDED.nama_kabkota_isian,
                    payload_kualitatif = EXCLUDED.payload_kualitatif;
            """, (
                folder_prov, f[:250], full_path, file_size, checksum,
                prov_isian, kabkota_isian, pj_isian,
                json.dumps(payload_data)
            ))
            success_files += 1

            if success_files % 25 == 0:
                conn.commit()

    conn.commit()
    cur.close()
    conn.close()
    print(f"✅ Ingest Kertas Kerja Selesai: {success_files}/{total_files} berkas berhasil direkam ke database.")

if __name__ == '__main__':
    run()
