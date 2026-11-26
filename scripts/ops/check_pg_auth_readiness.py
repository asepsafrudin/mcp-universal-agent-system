#!/usr/bin/env python3
"""Preflight TASK-337 — kesiapan autentikasi password PostgreSQL `:5433`.

Sebelum `pg_hba.conf` diubah dari `trust` ke `scram-sha-256`, setiap konsumen
harus memasok password. Skrip ini memeriksa DSN pada ``config/env/`` dan
menginventarisasi pemakaian ``psql`` ke port 5433. **Tidak pernah mencetak
nilai rahasia** — hanya status ada/tidak.

Jalankan:
    .venv/bin/python scripts/ops/check_pg_auth_readiness.py            # laporan
    .venv/bin/python scripts/ops/check_pg_auth_readiness.py --strict   # gagal bila ada DSN tanpa password
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

BASE = Path(__file__).resolve().parents[2]
ENV_DIR = BASE / "config" / "env"
SCAN_DIRS = ("scripts", "services", "servers", "config")

DSN_KEYS = re.compile(r"(DATABASE_URL|_DSN|PG_DSN|_URL)$")
DSN_VALUE = re.compile(r"^postgres(?:ql)?://")
TARGET_PORTS = {"5433"}


def _iter_env(path: Path):
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        yield key.strip(), value.strip().strip('"').strip("'")


def _dsn_rows() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    if not ENV_DIR.is_dir():
        return rows
    for path in sorted(ENV_DIR.glob(".env.*")):
        if not path.is_file():
            continue
        for key, value in _iter_env(path):
            if not (DSN_KEYS.search(key) and DSN_VALUE.match(value)):
                continue
            parts = urlsplit(value)
            rows.append(
                {
                    "file": path.name,
                    "key": key,
                    "host": parts.hostname or "",
                    "port": str(parts.port or 5432),
                    "user": parts.username or "",
                    "password": bool(parts.password),
                }
            )
    return rows


def _psql_inventory() -> list[str]:
    hits: list[str] = []
    pattern = re.compile(r"psql\b")
    for folder in SCAN_DIRS:
        root = BASE / folder
        if not root.is_dir():
            continue
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix not in {".py", ".sh", ".md", ".yaml", ".yml"}:
                continue
            if "node_modules" in path.parts or ".venv" in path.parts:
                continue
            try:
                lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            for no, line in enumerate(lines, 1):
                if pattern.search(line) and "5433" in line:
                    hits.append(f"{path.relative_to(BASE)}:{no}")
    return sorted(set(hits))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true", help="exit 1 bila ada DSN loopback tanpa password")
    args = parser.parse_args()

    rows = _dsn_rows()
    print(f"DSN ditemukan: {len(rows)}")
    print(f"{'BERKAS':28} {'KUNCI':22} {'HOST':12} {'PORT':5} {'USER':16} PASSWORD")
    failures: list[dict[str, object]] = []
    for row in rows:
        status = "ADA" if row["password"] else "TIDAK ADA"
        print(
            f"{row['file']:28} {row['key']:22} {row['host']:12} {row['port']:5} "
            f"{row['user']:16} {status}"
        )
        loopback = row["host"] in {"127.0.0.1", "localhost", "::1"}
        if loopback and row["port"] in TARGET_PORTS and not row["password"]:
            failures.append(row)

    hits = _psql_inventory()
    print(f"\nPemakaian `psql` yang menyebut port 5433: {len(hits)} lokasi")
    for hit in hits[:20]:
        print(f"  - {hit}")
    if len(hits) > 20:
        print(f"  ... dan {len(hits) - 20} lainnya")

    print("\nCatatan: koneksi `local ... peer` (socket) tidak terpengaruh perubahan host-based auth.")
    print("Koneksi yang memakai `PGPASSWORD`/DSN ber-password akan tetap berjalan.")

    if failures:
        print(f"\nGAGAL: {len(failures)} DSN loopback :5433 tanpa password.")
        for row in failures:
            print(f"  - {row['file']}:{row['key']} (user={row['user']})")
        return 1 if args.strict else 0
    print("\nOK: semua DSN loopback :5433 sudah memuat password.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
