#!/usr/bin/env python3
"""
ETL Script: Import data dari Google Sheets Arsip 2025 ke PostgreSQL.
Menangani ekstraksi Hyperlink dan insert ke tabel relasional schema `arsip`.
"""
import os
import sys
import psycopg
import re
from google.oauth2 import service_account
from googleapiclient.discovery import build

sys.path.insert(0, "/home/aseps/MCP")
from dotenv import load_dotenv
from scripts.load_env import load_env
load_env()

SPREADSHEET_ID = '1Urs7J-2wJobuRXB-MG5syDKuYGhE4V-rT8XejO3Ublw'
CREDS_PATH = "/home/aseps/MCP/config/credentials/google/mcp-gmail-482015-682b788ee191.json"

db_host = os.getenv("PG_HOST", "localhost")
db_port = os.getenv("PG_PORT", "5433")
db_name = os.getenv("PG_DATABASE", "mcp_knowledge")
db_user = os.getenv("PG_USER", "mcp_user")
db_password = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")

def get_sheet_data(service, range_name):
    print(f"Mengambil data dari: {range_name}...")
    result = service.spreadsheets().get(
        spreadsheetId=SPREADSHEET_ID,
        ranges=[range_name],
        includeGridData=True,
        fields="sheets.data.rowData.values(formattedValue,hyperlink)"
    ).execute()
    
    rows_data = []
    try:
        rows = result['sheets'][0]['data'][0].get('rowData', [])
        for row in rows:
            cells = row.get('values', [])
            row_extracted = []
            for cell in cells:
                val = cell.get('formattedValue', '')
                link = cell.get('hyperlink', '')
                row_extracted.append({"val": val, "link": link})
            rows_data.append(row_extracted)
    except Exception as e:
        print(f"Error parse {range_name}: {e}")
    return rows_data

def get_col(row, index, default=""):
    if index < len(row):
        return row[index]["val"].strip()
    return default

def get_link(row, index, default=""):
    if index < len(row):
        return row[index]["link"].strip()
    return default

def is_valid_url(url):
    if not url: return False
    return "drive.google.com" in url or "docs.google.com" in url or "http" in url

def normalize_kode(kode):
    if not kode: return ""
    return re.sub(r'\s+', '', kode).upper()

def main():
    print("=== Memulai Proses ETL Arsip Korespondensi 2025 (Versi Fleksibel) ===")
    
    creds = service_account.Credentials.from_service_account_file(
        CREDS_PATH, scopes=['https://www.googleapis.com/auth/spreadsheets.readonly']
    )
    service = build('sheets', 'v4', credentials=creds)
    
    conn = psycopg.connect(
        host=db_host, port=int(db_port),
        dbname=db_name, user=db_user, password=db_password,
        autocommit=False
    )
    cur = conn.cursor()

    try:
        sm_data = get_sheet_data(service, "Surat Masuk!A2:I")
        print(f"Total baris Surat Masuk: {len(sm_data)}")
        
        valid_kode_map = {}
        sm_records = []
        global_links = {} # mapping dari clean_kode ke link GDrive yang valid
        
        # 1. Parse Surat Masuk
        for row in sm_data:
            kode_surat = get_col(row, 8) # Col I
            if not kode_surat or len(kode_surat) < 3:
                continue
            
            clean_k = normalize_kode(kode_surat)
            valid_kode_map[clean_k] = kode_surat
            
            pengirim = get_col(row, 1) # Col B
            no_surat = get_col(row, 2) # Col C
            tgl_surat = get_col(row, 3) # Col D
            tgl_terima = get_col(row, 4) # Col E
            perihal = get_col(row, 5) # Col F
            
            file_link = get_link(row, 6)
            if not file_link:
                file_link = get_col(row, 6)
                
            dispo_awal = get_col(row, 7) # Col H
            
            if is_valid_url(file_link):
                global_links[clean_k] = file_link
                
            sm_records.append({
                "kode": kode_surat, "clean": clean_k,
                "pengirim": pengirim, "no_surat": no_surat,
                "tgl_surat": tgl_surat, "tgl_terima": tgl_terima,
                "perihal": perihal, "file_link": file_link,
                "dispo_awal": dispo_awal
            })

        # B. TAB DISPOSISI DIRJEN (Ambil A2:D)
        dirjen_data = get_sheet_data(service, "Lembar Disposisi Dirjen!A2:D")
        dirjen_records = []
        for row in dirjen_data:
            raw_kode = get_col(row, 0) # Col A
            clean_k = normalize_kode(raw_kode)
            catatan = get_col(row, 3) # Col D
            link = get_link(row, 3)
            
            # Jangan ambil file_link dari tab Lembar Disposisi Dirjen karena sering berisi link lembar disposisi, bukan dokumen asli
            # if is_valid_url(link) and clean_k not in global_links:
            #     global_links[clean_k] = link
                
            if link:
                catatan = f"{catatan} [Link: {link}]" if catatan else f"[Link: {link}]"
                
            if clean_k in valid_kode_map and catatan:
                dirjen_records.append((valid_kode_map[clean_k], catatan))

        # C. TAB DISPOSISI TU PIM (Ambil A2:H)
        tupim_data = get_sheet_data(service, "Dispo DJ/TU Pim!A2:H")
        tupim_records = []
        for row in tupim_data:
            raw_kode = get_col(row, 1) # Col B
            clean_k = normalize_kode(raw_kode)
            if clean_k not in valid_kode_map:
                continue
            
            catatan_parts = []
            for i in range(2, 8):
                val = get_col(row, i)
                link = get_link(row, i)
                
                if is_valid_url(link) and clean_k not in global_links:
                    global_links[clean_k] = link
                    
                if val or link:
                    part = val
                    if link:
                        part = f"{part} [Link: {link}]" if part else f"[Link: {link}]"
                    catatan_parts.append(part)
            
            if catatan_parts:
                tujuan_catatan = " | ".join(catatan_parts)
                tupim_records.append((valid_kode_map[clean_k], tujuan_catatan))

        # D. TAB DISPOSISI SES (Ambil A2:H)
        ses_data = get_sheet_data(service, "Dispo Ses!A2:H")
        ses_records = []
        for row in ses_data:
            raw_kode = get_col(row, 1) # Col B
            clean_k = normalize_kode(raw_kode)
            if clean_k not in valid_kode_map:
                continue
            
            catatan_parts = []
            for i in range(2, 8):
                val = get_col(row, i)
                link = get_link(row, i)
                
                if is_valid_url(link) and clean_k not in global_links:
                    global_links[clean_k] = link
                    
                if val or link:
                    part = val
                    if link:
                        part = f"{part} [Link: {link}]" if part else f"[Link: {link}]"
                    catatan_parts.append(part)
            
            if catatan_parts:
                tujuan_catatan = " | ".join(catatan_parts)
                ses_records.append((valid_kode_map[clean_k], tujuan_catatan))

        # UPDATE FILE LINK jika valid url ada dari global_links
        sm_final = []
        for r in sm_records:
            final_link = global_links.get(r['clean'], r['file_link'])
            if r['file_link'] != final_link:
                # it means original was not valid, but we found a valid one in other tabs!
                r['file_link'] = final_link
            sm_final.append((r['kode'], r['pengirim'], r['no_surat'], r['tgl_surat'], r['tgl_terima'], r['perihal'], r['file_link'], r['dispo_awal']))

        cur.execute("TRUNCATE TABLE arsip.surat_masuk CASCADE;")
        cur.executemany("""
            INSERT INTO arsip.surat_masuk (kode_surat, pengirim, no_surat, tgl_surat, tgl_terima, perihal, file_link, disposisi_awal)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT (kode_surat) DO NOTHING;
    ***REMOVED***, sm_final)
        print(f"✅ Inserted {len(sm_final)} records ke arsip.surat_masuk")

        cur.execute("TRUNCATE TABLE arsip.dispo_dirjen RESTART IDENTITY CASCADE;")
        cur.executemany("INSERT INTO arsip.dispo_dirjen (kode_surat, catatan_dirjen) VALUES (%s, %s);", dirjen_records)
        print(f"✅ Inserted {len(dirjen_records)} records ke arsip.dispo_dirjen")

        cur.execute("TRUNCATE TABLE arsip.dispo_tupim RESTART IDENTITY CASCADE;")
        cur.executemany("INSERT INTO arsip.dispo_tupim (kode_surat, tujuan_catatan) VALUES (%s, %s);", tupim_records)
        print(f"✅ Inserted {len(tupim_records)} records ke arsip.dispo_tupim")

        cur.execute("TRUNCATE TABLE arsip.dispo_ses RESTART IDENTITY CASCADE;")
        cur.executemany("INSERT INTO arsip.dispo_ses (kode_surat, tujuan_catatan) VALUES (%s, %s);", ses_records)
        print(f"✅ Inserted {len(ses_records)} records ke arsip.dispo_ses")

        conn.commit()
        print("\n✅ ETL Selesai dan disimpan ke PostgreSQL secara permanen!")

    except Exception as e:
        conn.rollback()
        print(f"\n❌ Terjadi kesalahan ETL: {e}")
    finally:
        cur.close()
        conn.close()

if __name__ == '__main__':
    main()
