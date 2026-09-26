#!/usr/bin/env python3
"""
OAuth2 Authorization Helper untuk akun asepsafrudin@gmail.com
============================================================
Cara pakai:
1. Dapatkan URL Otorisasi:
   /home/aseps/MCP/.venv/bin/python scripts/auth_asepsafrudin_drive.py --get-url

2. Buka URL tersebut di browser, login dengan akun asepsafrudin@gmail.com, dan izinkan akses.
   Browser akan diarahkan ke URL redirect (misal: http://localhost:8080/?code=...&state=...)

3. Salin URL lengkap atau nilai code dari address bar browser, lalu jalankan:
   /home/aseps/MCP/.venv/bin/python scripts/auth_asepsafrudin_drive.py --code "<PASTE_URL_ATAU_CODE>"
"""
import os
import sys
import json
import argparse
import urllib.parse
import secrets
import hashlib
import base64
import requests

CLIENT_SECRET_FILE = "/home/aseps/MCP/config/credentials/google/client_secret_501243520118-u0oressl06tm82ai5m9ukpbtsosr4s0v.apps.googleusercontent.com.json"
TARGET_DIR = "/home/aseps/MCP/config/credentials/google/asepsafrudin"
TOKEN_FILE = os.path.join(TARGET_DIR, "token.json")
STATE_FILE = "/tmp/asepsafrudin_oauth_state.json"
REDIRECT_URI = "http://localhost:8080/"

SCOPES = [
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/drive.readonly",
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/userinfo.profile",
    "https://www.googleapis.com/auth/userinfo.email"
]

def get_auth_url():
    os.makedirs(TARGET_DIR, exist_ok=True)
    
    code_verifier = secrets.token_urlsafe(64)
    code_challenge = base64.urlsafe_b64encode(
        hashlib.sha256(code_verifier.encode()).digest()
    ).rstrip(b'=').decode()
    state = secrets.token_urlsafe(16)

    with open(CLIENT_SECRET_FILE, 'r') as f:
        cs = json.load(f)
    installed = cs.get("installed") or cs.get("web")
    client_id = installed["client_id"]

    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": REDIRECT_URI,
        "scope": " ".join(SCOPES),
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        "access_type": "offline",
        "prompt": "consent",
    }
    auth_url = "https://accounts.google.com/o/oauth2/auth?" + urllib.parse.urlencode(params)

    with open(STATE_FILE, "w") as f:
        json.dump({"state": state, "code_verifier": code_verifier}, f)

    print("\n" + "=" * 80)
    print("🔑 LANGKAH 1: BUKA URL INI DI BROWSER (Login sebagai asepsafrudin@gmail.com):")
    print("=" * 80)
    print(auth_url)
    print("=" * 80)
    print("\nSetelah login dan klik 'Izinkan', browser akan dialihkan ke http://localhost:8080/?code=... (halaman mungkin error/kosong, itu normal).")
    print("Salin seluruh URL atau nilai 'code' dari address bar browser, lalu jalankan LANGKAH 2:\n")
    print(f'  /home/aseps/MCP/.venv/bin/python scripts/auth_asepsafrudin_drive.py --code "<PASTE_URL_ATAU_CODE>"')
    print("=" * 80)
    return auth_url

def exchange_code(raw_input_code):
    if not os.path.exists(STATE_FILE):
        print("❌ Error: File state tidak ditemukan. Jalankan dengan --get-url terlebih dahulu.")
        sys.exit(1)

    with open(STATE_FILE) as f:
        saved_state = json.load(f)

    # Parse code if full URL was pasted
    code = raw_input_code.strip()
    if "code=" in code:
        parsed = urllib.parse.urlparse(code)
        qs = urllib.parse.parse_qs(parsed.query)
        if "code" in qs:
            code = qs["code"][0]
        else:
            print("❌ Error: Parameter 'code' tidak ditemukan dalam URL yang diberikan.")
            sys.exit(1)

    with open(CLIENT_SECRET_FILE) as f:
        cs = json.load(f)
    installed = cs.get("installed") or cs.get("web")
    client_id = installed["client_id"]
    client_secret = installed["client_secret"]

    print(f"⏳ Menukarkan authorization code dengan token...")
    token_url = "https://oauth2.googleapis.com/token"
    data = {
        "client_id": client_id,
        "client_secret": client_secret,
        "code": code,
        "code_verifier": saved_state["code_verifier"],
        "grant_type": "authorization_code",
        "redirect_uri": REDIRECT_URI,
    }

    resp = requests.post(token_url, data=data, timeout=10)
    if resp.status_code != 200:
        print(f"❌ Gagal menukar token: HTTP {resp.status_code}")
        print(resp.text)
        sys.exit(1)

    token_data = resp.json()
    # Format token for google-auth Credentials.from_authorized_user_file
    formatted_token = {
        "token": token_data.get("access_token"),
        "refresh_token": token_data.get("refresh_token"),
        "token_uri": token_url,
        "client_id": client_id,
        "client_secret": client_secret,
        "scopes": SCOPES,
    }

    os.makedirs(TARGET_DIR, exist_ok=True)
    with open(TOKEN_FILE, "w") as f:
        json.dump(formatted_token, f, indent=2)

    print(f"\n🎉 AUTENTIKASI SUKSES!")
    print(f"✅ Token akun asepsafrudin@gmail.com berhasil disimpan di:")
    print(f"   {TOKEN_FILE}")
    
    # Clean up state file
    if os.path.exists(STATE_FILE):
        os.remove(STATE_FILE)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Google OAuth2 Helper untuk asepsafrudin@gmail.com")
    parser.add_argument("--get-url", action="store_true", help="Generate authorization URL")
    parser.add_argument("--code", type=str, help="Exchange code from browser redirect URL")
    args = parser.parse_args()

    if args.code:
        exchange_code(args.code)
    elif args.get_url:
        get_auth_url()
    else:
        get_auth_url()
