import os
import sys
import json
import requests
from dotenv import load_dotenv

ENV_PATH = "/home/aseps/MCP/workspace/Gdrive-sync/.env"
load_dotenv(ENV_PATH)

results = {}

# 1. Test OPENAI_API_KEY
openai_key = os.getenv("OPENAI_API_KEY", "")
print("1. Testing OPENAI_API_KEY...")
if openai_key:
    try:
        r = requests.get(
            "https://api.openai.com/v1/models",
            headers={"Authorization": f"Bearer {openai_key}"},
            timeout=5
        )
        if r.status_code == 200:
            results["OPENAI_API_KEY"] = "✅ VALID (Berfungsi normal)"
        else:
            results["OPENAI_API_KEY"] = f"❌ GAGAL (HTTP {r.status_code}: {r.json().get('error', {}).get('message', r.text)})"
    except Exception as e:
        results["OPENAI_API_KEY"] = f"❌ ERROR: {e}"
else:
    results["OPENAI_API_KEY"] = "⚠️ NOT SET"

# 2. Test RunPod Endpoint
runpod_endpoint = os.getenv("runpod-ocr-worker-endpoint", "")
print("2. Testing RunPod Endpoint...")
if runpod_endpoint:
    results["runpod-ocr-worker-endpoint"] = f"ℹ️ Configured ({runpod_endpoint[:15]}...)"
else:
    results["runpod-ocr-worker-endpoint"] = "⚠️ NOT SET"

# 3. Test Service Account (Google)
sa_dir = os.getenv("GDRIVE_CREDENTIALS_PATH", "")
sa_file = os.getenv("GDRIVE_SERVICE_ACCOUNT_FILE", "")
sa_full = os.path.join(sa_dir, sa_file)
print("3. Testing Service Account File...")
if os.path.exists(sa_full):
    try:
        from google.oauth2 import service_account
        from google.auth.transport.requests import Request
        creds = service_account.Credentials.from_service_account_file(
            sa_full, scopes=['https://www.googleapis.com/auth/drive.readonly']
        )
        req = Request()
        creds.refresh(req)
        results["GDRIVE_SERVICE_ACCOUNT_FILE"] = "✅ VALID"
    except Exception as e:
        results["GDRIVE_SERVICE_ACCOUNT_FILE"] = f"❌ GAGAL ({type(e).__name__}: Invalid JWT Signature / Key Expired)"
else:
    results["GDRIVE_SERVICE_ACCOUNT_FILE"] = "❌ FILE NOT FOUND"

# 4. Test User / Workspace Token (puubangda/token.json)
token_path = os.getenv("GDRIVE_TOKEN", "")
print("4. Testing GDRIVE_TOKEN (puubangda/token.json)...")
if os.path.exists(token_path):
    try:
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request
        creds = Credentials.from_authorized_user_file(token_path)
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            with open(token_path, "w") as f:
                f.write(creds.to_json())
        results["GDRIVE_TOKEN"] = f"✅ VALID & ACTIVE (Scopes: {', '.join(creds.scopes)})"
        
        # Test access to folders with this token
        from googleapiclient.discovery import build
        drive_srv = build('drive', 'v3', credentials=creds)
        sheets_srv = build('sheets', 'v4', credentials=creds)
        
        # Test Target Folder
        target_folder = os.getenv("TARGET_FOLDER_ID")
        try:
            m = drive_srv.files().get(fileId=target_folder, fields="id, name").execute()
            results["TARGET_FOLDER_ID"] = f"✅ DAPAT DIAKSES: '{m.get('name')}'"
        except Exception as e:
            results["TARGET_FOLDER_ID"] = f"❌ Tidak dapat diakses via token ({e})"
            
        # Test Tim Kerja Folder
        tim_kerja_folder = "1RQJki7P0aMLra3cCR5QnyQmTMW5xn47m"
        try:
            m = drive_srv.files().get(fileId=tim_kerja_folder, fields="id, name").execute()
            results["TIM_KERJA_FOLDER_ID"] = f"✅ DAPAT DIAKSES: '{m.get('name')}'"
        except Exception as e:
            results["TIM_KERJA_FOLDER_ID"] = f"❌ Tidak dapat diakses via token ({e})"
            
        # Test Aplikasi Rekap Sheet
        sheet_id = os.getenv("APLIKASI_REKAP")
        try:
            s = sheets_srv.spreadsheets().get(spreadsheetId=sheet_id, fields="properties/title").execute()
            results["APLIKASI_REKAP"] = f"✅ DAPAT DIAKSES: '{s.get('properties', {}).get('title')}'"
        except Exception as e:
            results["APLIKASI_REKAP"] = f"❌ Tidak dapat diakses ({e})"

        # Test PUU 2026 Folder
        puu_folder = os.getenv("PUU_2026_FOLDER_ID")
        try:
            m = drive_srv.files().get(fileId=puu_folder, fields="id, name").execute()
            results["PUU_2026_FOLDER_ID"] = f"✅ DAPAT DIAKSES: '{m.get('name')}'"
        except Exception as e:
            results["PUU_2026_FOLDER_ID"] = f"❌ Tidak dapat diakses ({e})"
            
    except Exception as e:
        results["GDRIVE_TOKEN"] = f"❌ GAGAL REFRESH ({e})"
else:
    results["GDRIVE_TOKEN"] = "❌ FILE NOT FOUND"

print("\n" + "=" * 80)
print("HASIL AUDIT LENGKAP .ENV:")
print("=" * 80)
for k, v in results.items():
    print(f"{k:<35}: {v}")
