import json
import os
import sys
from google.oauth2 import service_account
from googleapiclient.discovery import build

def fetch_sheet_data(spreadsheet_id, sheet_name="Juli"):
    sa_file = "/home/aseps/MCP/config/credentials/google/mcp-gmail-482015-682b788ee191.json"
    if not os.path.exists(sa_file):
        raise Exception(f"Service account file not found: {sa_file}")
        
    creds = service_account.Credentials.from_service_account_file(
        sa_file, scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"]
    )

    service = build('sheets', 'v4', credentials=creds)
    sheet = service.spreadsheets()
    
    result = sheet.values().get(spreadsheetId=spreadsheet_id, range=f"{sheet_name}!A1:F100").execute()
    values = result.get('values', [])
    
    if not values:
        return {"success": False, "values": []}
        
    return {"success": True, "values": values}

if __name__ == '__main__':
    if len(sys.argv) < 3:
        print("Usage: python sync_gdrive.py <spreadsheet_id> <sheet_name>")
        sys.exit(1)
        
    spreadsheet_id = sys.argv[1]
    sheet_name = sys.argv[2]
    
    try:
        data = fetch_sheet_data(spreadsheet_id, sheet_name)
        out_path = f"/home/aseps/{sheet_name.lower()}_sikerja_fixed.json"
        with open(out_path, "w") as f:
            json.dump(data, f)
        print(f"Success! Exported {len(data['values'])} rows to {out_path}")
    except Exception as e:
        print(f"Error: {e}")
