import os
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

TOKEN_PATH = "/home/aseps/MCP/config/credentials/google/token_user.json"
CLIENT_SECRET = "/home/aseps/MCP/config/credentials/google/client_secret_501243520118-u0oressl06tm82ai5m9ukpbtsosr4s0v.apps.googleusercontent.com.json"

def main():
    if not os.path.exists(TOKEN_PATH):
        print("token_user.json tidak ditemukan")
        return

    creds = Credentials.from_authorized_user_file(TOKEN_PATH, scopes=['https://www.googleapis.com/auth/drive'])
    
    if creds.expired and creds.refresh_token:
***REMOVED***
            creds.refresh(Request())
            print("Token berhasil di-refresh!")
        except Exception as e:
            print(f"Gagal refresh token: {e}")
            return

    service = build('drive', 'v3', credentials=creds)
    file_id = "1DVefctWwSABof9M9vwWfg7FwgskpkrWl"
    
    print("Mencoba membaca 0036/L menggunakan user token...")
    try:
        fmeta = service.files().get(fileId=file_id, fields="id, name, mimeType", supportsAllDrives=True).execute()
        print(f"✅ BERHASIL MEMBACA! File: {fmeta.get('name')} ({fmeta.get('mimeType')})")
    except Exception as e:
        print(f"❌ GAGAL MEMBACA: {e}")

if __name__ == "__main__":
    main()
