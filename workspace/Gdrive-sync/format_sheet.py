import os
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), 'shared'))
from google.oauth2.service_account import Credentials as ServiceAccountCredentials
from googleapiclient.discovery import build
from dotenv import load_dotenv

load_dotenv()

SCOPES = ['https://www.googleapis.com/auth/spreadsheets', 'https://www.googleapis.com/auth/drive']
cred_dir = os.getenv('GDRIVE_CREDENTIALS_PATH', '')
cred_file = os.getenv('GDRIVE_SERVICE_ACCOUNT_FILE', '')
service_account_path = os.path.join(cred_dir, cred_file)

creds = ServiceAccountCredentials.from_service_account_file(service_account_path, scopes=SCOPES)
service = build('sheets', 'v4', credentials=creds)

SPREADSHEET_ID = os.getenv('APLIKASI_REKAP', '1fBQU836qWrzac_ln42hZfK1dvwd9hIqrpSl6_rFpBe4')

def clean_data():
    result = service.spreadsheets().values().get(
        spreadsheetId=SPREADSHEET_ID, 
        range="DATA!A:Z"
    ).execute()
    values = result.get('values', [])
    
    if not values:
        print("No data found.")
        return

    # New Headers for Opsi 2
    cleaned_values = [["JENIS PERATURAN", "NOMOR", "TAHUN", "JUDUL PERATURAN", "TGL PENGESAHAN", "UNIT KERJA", "KETERANGAN"]]
    
    for row in values[1:]:
        # Pad row to avoid index errors
        while len(row) < 14:
            row.append("")
            
        # Clean all cells
        row = [str(cell).strip().replace('\xa0', '') for cell in row]
        
        jenis = row[0]
        nomor = row[2]
        tahun = row[3]
        
        judul = row[7].title()
        
        tgl = row[9]
        if tgl == "30/12/1899" or not tgl:
            tgl = ""
            
        # Unit Kerja = Direktorat (10) + Subdit (11)
        direktorat = row[10]
        subdit = row[11]
        unit_kerja_parts = [p for p in [direktorat, subdit] if p]
        unit_kerja = " - ".join(unit_kerja_parts)
        
        # Keterangan = Jenis Kepmendagri (4), Provinsi (5), Perubahan (6), Periode (8)
        keterangan_parts = [p for p in [row[4], row[5], row[6], row[8]] if p]
        keterangan = " | ".join(keterangan_parts)
        
        cleaned_row = [jenis, nomor, tahun, judul, tgl, unit_kerja, keterangan]
        cleaned_values.append(cleaned_row)

    # First, clear the "DATA BARU" tab
    service.spreadsheets().values().clear(
        spreadsheetId=SPREADSHEET_ID,
        range="'DATA BARU'!A:Z"
    ).execute()

    # Write new structured data
    body = {
        'values': cleaned_values
    }
    result = service.spreadsheets().values().update(
        spreadsheetId=SPREADSHEET_ID,
        range="'DATA BARU'!A1",
        valueInputOption="USER_ENTERED",
        body=body
    ).execute()
    
    print(f"{result.get('updatedCells')} cells updated in 'DATA BARU'.")

if __name__ == '__main__':
    clean_data()
