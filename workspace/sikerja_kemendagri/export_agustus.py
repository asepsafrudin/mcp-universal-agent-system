import os
import json
import sys
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

SPREADSHEET_ID = "1Zqgs66mY8SR_5FYEWUcSDTB31M7P1h-eXTk-pgH42zk"
TOKEN_PATH = "/home/aseps/MCP/config/credentials/google/puubangda/token.json"

def main():
    print("Loading credentials...", flush=True)
    creds = Credentials.from_authorized_user_file(TOKEN_PATH)
    if creds.expired and creds.refresh_token:
        print("Refreshing expired token...", flush=True)
        creds.refresh(Request())
        with open(TOKEN_PATH, "w") as token_file:
            token_file.write(creds.to_json())

    print("Building sheets service...", flush=True)
    service = build("sheets", "v4", credentials=creds)

    print("Fetching data from tab 'Agustus'...", flush=True)
    result = service.spreadsheets().values().get(
        spreadsheetId=SPREADSHEET_ID,
        range="Agustus!A1:F200"
    ).execute()

    values = result.get("values", [])
    output_file = "/home/aseps/MCP/workspace/sikerja_kemendagri/agustus_sikerja.json"
    data = {"success": True, "values": values}

    with open(output_file, "w") as f:
        json.dump(data, f, indent=2)

    print(f"SUCCESS: Exported {len(values)} rows to {output_file}", flush=True)
    if values:
        print(f"Header: {values[0]}", flush=True)
        print(f"Total data rows: {len(values)-1}", flush=True)

if __name__ == "__main__":
    main()
