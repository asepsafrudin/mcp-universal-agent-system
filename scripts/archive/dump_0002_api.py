import sys
import os
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials

TOKEN_FILE = "/home/aseps/MCP/config/credentials/google/token_user.json"
SCOPES = ["https://www.googleapis.com/auth/drive.readonly", "https://www.googleapis.com/auth/spreadsheets.readonly"]
creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
service = build('sheets', 'v4', credentials=creds)

SHEET_ID = "1gV_c93s_6zVp0nKqH5wO1pZIfVn3rW0v2kP3Xk5_gQw"

result = service.spreadsheets().values().get(
    spreadsheetId=SHEET_ID, range="Surat Masuk!A1:N"
).execute()
rows = result.get('values', [])
headers = rows[0]

for row in rows[1:]:
    if len(row) > 8 and "0002/L" in row[8].upper():
        print("--- SURAT MASUK ---")
        for i, val in enumerate(row):
            print(f"{headers[i] if i < len(headers) else i}: {val}")

result2 = service.spreadsheets().values().get(
    spreadsheetId=SHEET_ID, range="Lembar Disposisi Dirjen!A1:K"
).execute()
rows2 = result2.get('values', [])
headers2 = rows2[0]

for row in rows2[1:]:
    if len(row) > 1 and "0002/L" in row[1].upper():
        print("--- DISPO DIRJEN ---")
        for i, val in enumerate(row):
            print(f"{headers2[i] if i < len(headers2) else i}: {val}")

