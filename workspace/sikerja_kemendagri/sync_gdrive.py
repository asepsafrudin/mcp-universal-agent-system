#!/usr/bin/env python3
"""Ekspor tab spreadsheet ke JSON sumber di ``storage/sikerja/source/``.

Dipakai sebagai jalan darurat bila ``scripts/fetch_sikerja_sheet.py`` tidak
bisa dijalankan. Output **tidak** ditulis ke direktori source (storage isolation).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from google.oauth2 import service_account
from googleapiclient.discovery import build

SA_FILE = "/home/aseps/MCP/config/credentials/google/asepsafrudin/sa-new-mcp-unified.json"
DEFAULT_OUTPUT_DIR = Path("/home/aseps/MCP/storage/sikerja/source")


def fetch_sheet_data(spreadsheet_id: str, sheet_name: str = "Juli", max_rows: int = 3000):
    sa_path = Path(SA_FILE)
    if not sa_path.is_file():
        raise FileNotFoundError(f"Service account tidak ditemukan: {sa_path}")

    creds = service_account.Credentials.from_service_account_file(
        str(sa_path), scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"]
    )
    service = build("sheets", "v4", credentials=creds)
    result = (
        service.spreadsheets()
        .values()
        .get(spreadsheetId=spreadsheet_id, range=f"{sheet_name}!A1:E{max_rows}")
        .execute()
    )
    values = result.get("values", [])
    return {"success": bool(values), "values": values}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ekspor tab SIKERJA ke JSON sumber")
    parser.add_argument("spreadsheet_id", help="ID Google Spreadsheet")
    parser.add_argument("sheet_name", help="Nama tab (mis. November)")
    parser.add_argument("--max-rows", type=int, default=3000, help="Batas baris yang dibaca")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR), help="Direktori keluaran")
    args = parser.parse_args(argv)

    data = fetch_sheet_data(args.spreadsheet_id, args.sheet_name, args.max_rows)
    target_dir = Path(args.output_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / f"{args.sheet_name.lower()}.json"
    out_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Tersimpan: {out_path} ({len(data['values'])} baris)")
    return 0 if data["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
