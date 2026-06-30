#!/usr/bin/env python3
"""List files in Google Drive folder ID 1plwbXtGKhKWmFxjy6HN5i9pbyGgqj4fB5004Etwy6ILBzB3tDn-dQXwrN4JWW1LE56lqy3Mn"""
import os, json, sys
from google.oauth2 import service_account
from googleapiclient.discovery import build

CREDS_PATH = os.getenv(
    "GOOGLE_SERVICE_ACCOUNT_PATH",
    "/home/aseps/MCP/config/credentials/google/mcp-gmail-482015-682b788ee191.json",
)
if not os.path.isfile(CREDS_PATH):
    print(f"[ERROR] Service account not found at {CREDS_PATH}", file=sys.stderr)
    sys.exit(1)

creds = service_account.Credentials.from_service_account_file(
    CREDS_PATH, scopes=["https://www.googleapis.com/auth/drive.readonly"]
)
service = build("drive", "v3", credentials=creds, cache_discovery=False)

FOLDER_ID = "1plwbXtGKhKWmFxjy6HN5i9pbyGgqj4fB5004Etwy6ILBzB3tDn-dQXwrN4JWW1LE56lqy3Mn"
query = f"'{FOLDER_ID}' in parents and trashed = false"
try:
    results = (
        service.files()
        .list(q=query, fields="files(id,name,webViewLink)", pageSize=1000)
        .execute()
    )
except Exception as e:
    print(f"[ERROR] Drive request failed: {e}", file=sys.stderr)
    sys.exit(1)

files = results.get("files", [])
print(json.dumps(files, indent=2))
