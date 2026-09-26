#!/usr/bin/env python3
"""
Re-autentikasi Google Workspace & Drive OAuth2 untuk Akun asepsafrudin
======================================================================
"""
import os
import sys
import json

# Wajib: Google menambahkan 'openid' otomatis, sehingga perlu relax token scope
os.environ['OAUTHLIB_RELAX_TOKEN_SCOPE'] = '1'

from google_auth_oauthlib.flow import InstalledAppFlow

PROJECT_ROOT = "/home/aseps/MCP"
CLIENT_SECRET_FILE = os.path.join(PROJECT_ROOT, "config/credentials/google/client_secret_501243520118-u0oressl06tm82ai5m9ukpbtsosr4s0v.apps.googleusercontent.com.json")
TOKEN_ASEP = os.path.join(PROJECT_ROOT, "config/credentials/google/asepsafrudin/token.json")
TOKEN_USER = os.path.join(PROJECT_ROOT, "config/credentials/google/token_user.json")

SCOPES = [
    'https://www.googleapis.com/auth/drive',
    'https://www.googleapis.com/auth/drive.readonly',
    'https://www.googleapis.com/auth/spreadsheets',
    'https://www.googleapis.com/auth/documents',
    'https://www.googleapis.com/auth/userinfo.profile',
    'https://www.googleapis.com/auth/userinfo.email',
]

def main():
    print("=" * 60)
    print("🔐 GOOGLE OAUTH2 RE-AUTHENTICATION (asepsafrudin)")
    print("=" * 60)
    
    flow = InstalledAppFlow.from_client_secrets_file(
        CLIENT_SECRET_FILE,
        scopes=SCOPES
    )
    
    # Gunakan port 8085 dengan open_browser=False agar tidak error xdg-open di WSL
    # dan tampilkan URL langsung untuk dibuka di browser host
    creds = flow.run_local_server(
        host='localhost',
        port=8085,
        open_browser=False,
        prompt='consent',
        access_type='offline',
        success_message='Otentikasi berhasil! Silakan kembali ke terminal.'
    )

    token_data = json.loads(creds.to_json())
    
    # Simpan ke asepsafrudin/token.json
    os.makedirs(os.path.dirname(TOKEN_ASEP), exist_ok=True)
    with open(TOKEN_ASEP, 'w', encoding='utf-8') as f:
        json.dump(token_data, f, indent=2)
    print(f"\n✅ Berhasil menyimpan token baru ke: {TOKEN_ASEP}")
    
    # Simpan salinan ke token_user.json
    with open(TOKEN_USER, 'w', encoding='utf-8') as f:
        json.dump(token_data, f, indent=2)
    print(f"✅ Salinan disimpan ke: {TOKEN_USER}")

if __name__ == '__main__':
    main()
