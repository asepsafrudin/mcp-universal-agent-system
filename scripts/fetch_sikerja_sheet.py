import os
import json
from google.oauth2 import service_account
from googleapiclient.discovery import build

SA_FILE = '/home/aseps/MCP/config/credentials/google/asepsafrudin/sa-new-mcp-unified.json'
SPREADSHEET_ID = '1Zqgs66mY8SR_5FYEWUcSDTB31M7P1h-eXTk-pgH42zk'
OUTPUT_DIR = '/home/aseps/MCP/workspace/sikerja_kemendagri/data'

def fetch_tab(tab_name):
    creds = service_account.Credentials.from_service_account_file(
        SA_FILE, scopes=['https://www.googleapis.com/auth/spreadsheets.readonly']
    )
    service = build('sheets', 'v4', credentials=creds)
    
    print(f"Mengambil data dari tab '{tab_name}'...", flush=True)
    result = service.spreadsheets().values().get(
        spreadsheetId=SPREADSHEET_ID,
        range=f"{tab_name}!A1:F300"
    ).execute()
    
    values = result.get('values', [])
    print(f"Total baris ditemukan: {len(values)}", flush=True)
    
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    output_path = os.path.join(OUTPUT_DIR, f"{tab_name.lower()}.json")
    
    data = {
        "success": True,
        "spreadsheet_id": SPREADSHEET_ID,
        "tab": tab_name,
        "values": values
    }
    
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        
    print(f"Tersimpan di: {output_path}", flush=True)
    return values

if __name__ == "__main__":
    import sys
    tab = sys.argv[1] if len(sys.argv) > 1 else "Oktober"
    fetch_tab(tab)
