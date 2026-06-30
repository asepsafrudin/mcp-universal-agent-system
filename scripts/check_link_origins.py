import sys
from google.oauth2 import service_account
from googleapiclient.discovery import build

SPREADSHEET_ID = '1Urs7J-2wJobuRXB-MG5syDKuYGhE4V-rT8XejO3Ublw'
CREDS_PATH = "/home/aseps/MCP/config/credentials/google/mcp-gmail-482015-682b788ee191.json"

creds = service_account.Credentials.from_service_account_file(
    CREDS_PATH, scopes=['https://www.googleapis.com/auth/spreadsheets.readonly']
)
service = build('sheets', 'v4', credentials=creds)

def search_link(link_id):
    print(f"\n--- Searching for {link_id} ---")
    for sheet in ["Surat Masuk!A2:I", "Lembar Disposisi Dirjen!A2:D", "Dispo DJ/TU Pim!A2:H", "Dispo Ses!A2:H"]:
        res = service.spreadsheets().get(
            spreadsheetId=SPREADSHEET_ID,
            ranges=[sheet],
            includeGridData=True,
            fields="sheets.data.rowData.values(formattedValue,hyperlink)"
        ).execute()
        rows = res['sheets'][0]['data'][0].get('rowData', [])
        for i, row in enumerate(rows):
            cells = row.get('values', [])
            for j, c in enumerate(cells):
                href = c.get('hyperlink', '')
                if link_id in href:
                    row_vals = [x.get('formattedValue', '') for x in cells]
                    print(f"Found in {sheet} Row {i+2} Col {j+1}: {href}")
                    print(f"Row data: {row_vals}")

search_link("1CWM18vNE550-McPn0ZiAj-5sf3h5R3Lyj-xD_01ZKzs")
search_link("1DVefctWwSABof9M9vwWfg7FwgskpkrWl")
