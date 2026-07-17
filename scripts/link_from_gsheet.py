#!/usr/bin/env python3
"""
link_from_gsheet.py

Script ini mengekstrak hyperlink (tautan file PDF Google Drive) secara langsung dari 
Google Spreadsheet (sebagai sumber kebenaran utama) dan menyimpannya ke kolom `file_link` 
di tabel `arsip.surat_masuk`.

Ini menyelesaikan masalah nama file GDrive yang tidak beraturan dengan mengandalkan 
hyperlink yang sudah disematkan pada baris data (berbasis `kode_surat`).
"""

import os
import sys
import psycopg
import argparse
from google.oauth2 import service_account
from googleapiclient.discovery import build

sys.path.insert(0, "/home/aseps/MCP")
from dotenv import load_dotenv
from scripts.load_env import load_env
load_env()

SPREADSHEET_ID = '1Urs7J-2wJobuRXB-MG5syDKuYGhE4V-rT8XejO3Ublw'
CREDS_PATH = "/home/aseps/MCP/config/credentials/google/mcp-gmail-482015-682b788ee191.json"

DB_HOST = os.getenv("PG_HOST", "localhost")
DB_PORT = os.getenv("PG_PORT", "5433")
DB_NAME = os.getenv("PG_DATABASE", "mcp_knowledge")
DB_USER = os.getenv("PG_USER", "mcp_user")
DB_PASSWORD = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")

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

def extract_hyperlinks_from_row(row):
***REMOVED***Mencari hyperlink pertama yang valid di seluruh kolom dalam baris."""
    for i in range(len(row)):
        link = get_link(row, i)
        if link and 'drive.google.com' in link:
            return link
    return None

def main():
    parser = argparse.ArgumentParser(description="Link documents directly from Google Sheet Hyperlinks")
    parser.add_argument("--apply", action="store_true", help="Update database with found links")
    args = parser.parse_args()

    print("=== Memulai Ekstraksi Hyperlink dari Google Sheets ===")
    
    if not os.path.isfile(CREDS_PATH):
        print(f"[ERROR] Credentials tidak ditemukan di {CREDS_PATH}")
        sys.exit(1)

    creds = service_account.Credentials.from_service_account_file(
        CREDS_PATH, scopes=['https://www.googleapis.com/auth/spreadsheets.readonly']
    )
    service = build('sheets', 'v4', credentials=creds, cache_discovery=False)
    
    # Simpan mapping kode_surat -> file_link
    extracted_links = {}

    # 1. Tab Surat Masuk
    sm_data = get_sheet_data(service, "Surat Masuk!A2:K")
    for row in sm_data:
        kode_surat = get_col(row, 8) # Asumsi Col I (index 8) adalah kode_surat
        if not kode_surat or len(kode_surat) < 3:
            # Jika Col I kosong, kita coba deteksi kode surat dari struktur regex atau cukup lewati
            continue
            
        link = extract_hyperlinks_from_row(row)
        if link:
            extracted_links[kode_surat] = link

    # 2. Tab Disposisi Dirjen
    dirjen_data = get_sheet_data(service, "Lembar Disposisi Dirjen!A2:E")
    for row in dirjen_data:
        kode_surat = get_col(row, 0) # Col A
        if kode_surat and kode_surat not in extracted_links:
            link = extract_hyperlinks_from_row(row)
            if link:
                extracted_links[kode_surat] = link

    # 3. Tab Disposisi TU Pim
    tupim_data = get_sheet_data(service, "Dispo DJ/TU Pim!A2:I")
    for row in tupim_data:
        kode_surat = get_col(row, 1) # Col B
        if kode_surat and kode_surat not in extracted_links:
            link = extract_hyperlinks_from_row(row)
            if link:
                extracted_links[kode_surat] = link

    # 4. Tab Disposisi Ses
    ses_data = get_sheet_data(service, "Dispo Ses!A2:I")
    for row in ses_data:
        kode_surat = get_col(row, 1) # Col B
        if kode_surat and kode_surat not in extracted_links:
            link = extract_hyperlinks_from_row(row)
            if link:
                extracted_links[kode_surat] = link

    print(f"\n🔍 Ditemukan {len(extracted_links)} link unik dari spreadsheet.")
    for kode, link in list(extracted_links.items())[:10]:
        print(f"   [FOUND] {kode} -> {link}")
    
    if len(extracted_links) > 10:
        print(f"   ... dan {len(extracted_links) - 10} lainnya.")

    if args.apply:
        print("\n⏳ Menyimpan link ke database arsip.surat_masuk...")
        conn = psycopg.connect(
            host=DB_HOST, port=int(DB_PORT),
            dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD,
            autocommit=False
        )
        cur = conn.cursor()
***REMOVED***
            update_data = [(link, kode) for kode, link in extracted_links.items()]
            cur.executemany(
                "UPDATE arsip.surat_masuk SET file_link = %s WHERE kode_surat = %s",
                update_data
            )
            conn.commit()
            print(f"✅ Berhasil mengupdate {cur.rowcount} baris dengan hyperlink PDF!")
        except Exception as e:
            conn.rollback()
            print(f"❌ Gagal menyimpan ke database: {e}")
        finally:
            cur.close()
            conn.close()
    else:
        print("\n⚠️ Mode dry-run. Gunakan argumen `--apply` untuk menyimpan perubahan ke database.")

if __name__ == '__main__':
    main()
