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

def find_kode(range_name):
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
        for c in cells:
            val = c.get('formattedValue', '')
            if '10206' in val or 'Upah Minimum' in val:
                row_vals = [x.get('formattedValue', '') for x in cells]
                links = [x.get('hyperlink', '') for x in cells if x.get('hyperlink')]
                print(f"  Found Row Data: {row_vals}")
                if links:
                    print(f"  Found Links: {links}")
                break

find_kode("Dispo DJ/TU Pim!A2:H")
find_kode("Dispo Ses!A2:H")
