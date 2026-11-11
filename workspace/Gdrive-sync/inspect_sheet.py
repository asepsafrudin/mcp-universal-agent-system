import os
import json
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), 'shared'))
from google.oauth2.service_account import Credentials as ServiceAccountCredentials
from googleapiclient.discovery import build
from dotenv import load_dotenv

load_dotenv()

# We need spreadsheets scope
SCOPES = ['https://www.googleapis.com/auth/spreadsheets', 'https://www.googleapis.com/auth/drive']

cred_dir = os.getenv('GDRIVE_CREDENTIALS_PATH', '')
cred_file = os.getenv('GDRIVE_SERVICE_ACCOUNT_FILE', '')
service_account_path = os.path.join(cred_dir, cred_file)

creds = ServiceAccountCredentials.from_service_account_file(service_account_path, scopes=SCOPES)
service = build('sheets', 'v4', credentials=creds)

SPREADSHEET_ID = os.getenv('APLIKASI_REKAP', '1fBQU836qWrzac_ln42hZfK1dvwd9hIqrpSl6_rFpBe4')

# Let's inspect the sheets in the document
sheet_metadata = service.spreadsheets().get(spreadsheetId=SPREADSHEET_ID).execute()
sheets = sheet_metadata.get('sheets', '')
print("Available sheets:")
for sheet in sheets:
    print(f"- {sheet['properties']['title']}")

# Now get some data from "Data" tab
try:
    result = service.spreadsheets().values().get(spreadsheetId=SPREADSHEET_ID, range="Data!A1:Z10").execute()
    values = result.get('values', [])
    print("\nData from 'Data' tab (First 10 rows):")
    for row in values:
        print(row)
except Exception as e:
    print("Error fetching 'Data' tab:", e)
