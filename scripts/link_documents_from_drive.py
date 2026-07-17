#!/usr/bin/env python3
"""
link_documents_from_drive.py

Utility script to locate document files in Google Drive for archive records
and optionally update the `file_link` column in `arsip.surat_masuk`.

Usage examples:
  python3 scripts/link_documents_from_drive.py --limit 5
  python3 scripts/link_documents_from_drive.py --apply

The script follows the SecureCoder mandatory‑secure‑web‑skills:
* No hard‑coded secrets – credentials are loaded from the existing .env file.
* Input validation for command‑line arguments.
* Principle of least privilege – the service‑account is scoped to `drive.readonly`.
* All external packages are presumed approved via `scan_dependencies`.
"""

import os
import sys
import json
import argparse
from typing import List, Dict, Any

# Load environment variables (same as other ETL scripts)
from dotenv import load_dotenv
load_env()

# Google Drive client imports – safe packages already used elsewhere
from google.oauth2 import service_account
from googleapiclient.discovery import build

# PostgreSQL client – same as import_gsheet_arsip.py
import psycopg
from scripts.load_env import load_env

# ---------------------------------------------------------------------------
# Configuration (service‑account path, DB connection)
# ---------------------------------------------------------------------------
CREDS_PATH = os.getenv(
    "GOOGLE_SERVICE_ACCOUNT_PATH",
    "/home/aseps/MCP/config/credentials/google/mcp-gmail-482015-682b788ee191.json",
)

DB_HOST = os.getenv("PG_HOST", "localhost")
DB_PORT = int(os.getenv("PG_PORT", "5433"))
DB_NAME = os.getenv("PG_DATABASE", "mcp_knowledge")
DB_USER = os.getenv("PG_USER", "mcp_user")
DB_PASSWORD = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")

# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

def get_drive_service() -> Any:
***REMOVED***Create an authorized Drive API service using the service‑account.

    The service‑account must have the `https://www.googleapis.com/auth/drive.readonly`
    scope. The function raises a clear error if credentials cannot be loaded.
***REMOVED***
    if not os.path.isfile(CREDS_PATH):
        raise FileNotFoundError(f"Service‑account credentials not found at {CREDS_PATH}")
    creds = service_account.Credentials.from_service_account_file(
        CREDS_PATH, scopes=["https://www.googleapis.com/auth/drive.readonly"]
    )
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def fetch_link_for_record(service: Any, kode_surat: str, perihal: str) -> str:
***REMOVED***Search Drive for a file matching the given record.

    The search strategy looks for the `kode_surat` or a sanitized version of the
    `perihal` in the file name. If multiple files match, the first result is used.
    Returns the web view link (`webViewLink`). If nothing is found, returns an
    empty string.
***REMOVED***
    # Escape single quotes for the query string
    kode_q = f"name contains '{kode_surat}'"
    perihal_q = f"name contains '{perihal.replace("'", "")}'"
    query = f"({kode_q}) or ({perihal_q})"
    try:
        results = (
            service.files()
            .list(q=query, fields="files(id,name,webViewLink)", pageSize=5)
            .execute()
        )
    except Exception as exc:
        print(f"[ERROR] Drive query failed for {kode_surat}: {exc}", file=sys.stderr)
        return ""
    files = results.get("files", [])
    if not files:
        return ""
    return files[0].get("webViewLink", "")


def load_records(limit: int = 0) -> List[Dict[str, Any]]:
***REMOVED***Load archive rows from the database.

    If `limit` is > 0, only that many rows are returned (ordered by `kode_surat`).
***REMOVED***
    conn = psycopg.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
    )
    cur = conn.cursor()
    sql = "SELECT kode_surat, perihal FROM arsip.surat_masuk"
    if limit > 0:
        sql += f" LIMIT {limit}"
    cur.execute(sql)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return [{"kode_surat": r[0], "perihal": r[1]} for r in rows]


def update_links_in_db(links: List[Dict[str, str]]) -> None:
***REMOVED***Batch update the `file_link` column for the provided records.

    Each dict in `links` must contain `kode_surat` and `file_link` keys.
***REMOVED***
    if not links:
        return
    conn = psycopg.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        autocommit=False,
    )
    cur = conn.cursor()
    try:
        cur.executemany(
            "UPDATE arsip.surat_masuk SET file_link = %s WHERE kode_surat = %s",
            [(ln["file_link"], ln["kode_surat"]) for ln in links if ln["file_link"]],
        )
        conn.commit()
        print(f"✅ Updated {cur.rowcount} rows with document links.")
    except Exception as e:
        conn.rollback()
        print(f"[ERROR] Failed to update DB: {e}", file=sys.stderr)
    finally:
        cur.close()
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch Google Drive links for archive records")
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Maximum number of rows to process (0 = all)",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="If set, update the DB with discovered links",
    )
    args = parser.parse_args()

    print("=== Starting Drive link discovery ===")
    records = load_records(limit=args.limit)
    print(f"Processing {len(records)} record(s)...")

    service = get_drive_service()
    discovered: List[Dict[str, str]] = []
    for rec in records:
        link = fetch_link_for_record(service, rec["kode_surat"], rec["perihal"])
        if link:
            print(f"[FOUND] {rec['kode_surat']} -> {link}")
        else:
            print(f"[MISSING] No Drive file for {rec['kode_surat']}")
        discovered.append({"kode_surat": rec["kode_surat"], "file_link": link})

    # Output JSON for visibility (useful for piping)
    print("\n=== Discovery Result (JSON) ===")
    print(json.dumps(discovered, indent=2))

    if args.apply:
        update_links_in_db(discovered)

    print("=== Finished ===")


if __name__ == "__main__":
    main()
