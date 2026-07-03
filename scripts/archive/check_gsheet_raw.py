import sys
import os
from google.oauth2 import service_account
from googleapiclient.discovery import build

SPREADSHEET_ID = '1Urs7J-2wJobuRXB-MG5syDKuYGhE4V-rT8XejO3Ublw'
CREDS_PATH = "/home/aseps/MCP/config/credentials/google/mcp-gmail-482015-682b788ee191.json"

creds = service_account.Credentials.from_service_account_file(
    CREDS_PATH, scopes=['https://www.googleapis.com/auth/spreadsheets.readonly']
)
service = build('sheets', 'v4', credentials=creds)

def find_kode(range_name, col_idx):
    res = service.spreadsheets().get(
        spreadsheetId=SPREADSHEET_ID,
        ranges=[range_name],
        includeGridData=True,
        fields="sheets.data.rowData.values(formattedValue,hyperlink)"
    ).execute()
    rows = res['sheets'][0]['data'][0].get('rowData', [])
    print(f"Searching in {range_name}:")
    for row in rows:
        cells = row.get('values', [])
        if len(cells) > col_idx:
            val = cells[col_idx].get('formattedValue', '')
            if '36/L' in val or '036' in val or '0001' in val or '001/L' in val:
                row_vals = [c.get('formattedValue', '') for c in cells]
                links = [c.get('hyperlink', '') for c in cells if c.get('hyperlink')]
                print(f"  Found Kode: '{val}' -> Row Data: {row_vals}")
                if links:
                    print(f"  Found Links: {links}")

find_kode("Dispo DJ/TU Pim!A2:H", 1)
find_kode("Dispo Ses!A2:H", 1)
