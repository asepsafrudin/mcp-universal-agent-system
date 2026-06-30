import sys
from google.oauth2 import service_account
from googleapiclient.discovery import build

CREDS_PATH = "/home/aseps/MCP/config/credentials/google/mcp-gmail-482015-682b788ee191.json"

creds = service_account.Credentials.from_service_account_file(
    CREDS_PATH, scopes=['https://www.googleapis.com/auth/drive.readonly']
)
service = build('drive', 'v3', credentials=creds)

folder_id = "1h6SHatJX40je0UEYelTxEHBS7WwY8sLE7p3oRRGp672fzUahbzULeXzwuDvggeraHcqtMicl"
file_id = "1DVefctWwSABof9M9vwWfg7FwgskpkrWl"

print("1. Memeriksa akses ke spesifik file (0036/L)...")
try:
    fmeta = service.files().get(fileId=file_id, fields="id, name, mimeType", supportsAllDrives=True).execute()
    print(f"✅ Sukses! File ditemukan: {fmeta.get('name')} ({fmeta.get('mimeType')})")
except Exception as e:
    print(f"❌ Gagal akses file: {e}")

print("\n2. Memeriksa akses ke folder induk...")
try:
    folder_meta = service.files().get(fileId=folder_id, fields="id, name", supportsAllDrives=True).execute()
    print(f"✅ Sukses! Folder ditemukan: {folder_meta.get('name')}")
    
    print("Mencoba listing isi folder (limit 3)...")
    q = f"'{folder_id}' in parents"
    results = service.files().list(q=q, pageSize=3, fields="files(id, name)", supportsAllDrives=True, includeItemsFromAllDrives=True).execute()
    files = results.get('files', [])
    for f in files:
        print(f"   - {f['name']} ({f['id']})")
except Exception as e:
    print(f"❌ Gagal akses folder: {e}")

