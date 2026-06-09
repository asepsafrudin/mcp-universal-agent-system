# 05-google-drive-integration — Standar Integrasi Google Drive

> **PENTING (BLACKBOX POLICY):** Perilaku standar AI Agent dalam mengunggah/menulis file ke personal Google Drive (gmail.com).

## ⚠️ Konteks dan Keterbatasan Service Account

Seringkali agent menggunakan *Service Account* (`mcp-gmail-*` atau `mcp-universal-*`) untuk berinteraksi dengan Google APIs. Meskipun Service Account ini sangat baik untuk **membaca** file yang telah dibagikan (Viewer) atau melakukan pemrosesan Cloud (Vertex/Vision), mereka memiliki keterbatasan kritis pada **Google Drive Personal**:

1.  **Tidak Memiliki Storage Quota:** Service Account gratis tidak diberikan kuota penyimpanan (0 Bytes).
2.  **Gagal Upload / Transfer Ownership:** Jika agent mencoba mengunggah file ke dalam folder milik akun personal (`@gmail.com`), Google API akan memunculkan error: `Service Accounts do not have storage quota. Leverage shared drives, or use OAuth delegation instead`.

## ✅ Standar Operasional: OAuth2 Desktop Flow (InstalledAppFlow)

Untuk mengatasi keterbatasan di atas, **seluruh agent MCP WAJIB** menggunakan otentikasi OAuth2 berbasis User Authorization (User Token) apabila ditugaskan untuk **membuat atau mengunggah file** langsung ke GDrive personal.

### Langkah-Langkah (SOP Agent)

1.  **Jangan Gunakan Password di `.env`:** Google API tidak mendukung basic auth (email/password). Jangan arahkan user untuk menaruh password di `.env`.
2.  **Gunakan `client_secret.json`:** Pastikan sistem memiliki file konfigurasi OAuth Client ID (biasanya berawalan `client_secret_*.json` yang tersimpan di `/home/aseps/MCP/config/credentials/google/`).
3.  **Buat/Gunakan Script OAuth Flow:** Buat script Python yang mengutilisasi `InstalledAppFlow` dari modul `google_auth_oauthlib`.
4.  **Arahkan User untuk Otorisasi:** Saat script dijalankan, ia akan menghasilkan URL / membuka browser. Minta *User* untuk login dan menyetujui akses.
5.  **Simpan Token:** Gunakan file `token_user.json` yang dihasilkan untuk proses *upload* selanjutnya sehingga tidak perlu otorisasi berulang kali.

### Referensi Kode Implementasi

```python
import os.path
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = ['https://www.googleapis.com/auth/drive']
CLIENT_SECRET_FILE = "/home/aseps/MCP/config/credentials/google/client_secret_501243520118-u0oressl06tm82ai5m9ukpbtsosr4s0v.apps.googleusercontent.com.json"
TOKEN_FILE = "/home/aseps/MCP/config/credentials/google/token_user.json"

def get_user_credentials():
    creds = None
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
    
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRET_FILE, SCOPES)
            # Akan meminta user untuk login via browser
            creds = flow.run_local_server(port=0)
        
        with open(TOKEN_FILE, 'w') as token:
            token.write(creds.to_json())
            
    return creds

# Gunakan creds untuk membangun service
# service = build("drive", "v3", credentials=get_user_credentials())
```

---
*Ditetapkan sebagai perilaku standar MCP Unified Agent.*
