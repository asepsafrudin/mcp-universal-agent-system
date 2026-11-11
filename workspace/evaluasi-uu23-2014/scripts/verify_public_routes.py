#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_public_routes.py — gerbang TASK-265.

Membuktikan pemisahan rute publik vs internal pada dua proses:

  publik   (UU23_SERVE_MODE=public)   : /, /peta, /api/usulan*, /dokumen/, /arsip/
  internal (UU23_SERVE_MODE=internal) : semua rute, termasuk /internal & /review/

Pemakaian:
    python3 scripts/verify_public_routes.py \
        --public http://127.0.0.1:8086 --internal http://127.0.0.1:8085
"""

from __future__ import annotations

import argparse
import json
from http.client import HTTPSConnection, HTTPConnection
from urllib.parse import urlparse

OK = "\033[32mPASS\033[0m"
BAD = "\033[31mFAIL\033[0m"


def probe(base: str, path: str, cookie: str | None = None) -> tuple[int, str]:
    url = urlparse(base)
    conn_cls = HTTPSConnection if url.scheme == "https" else HTTPConnection
    conn = conn_cls(url.hostname, url.port or 80, timeout=15)
    try:
        headers = {"Cookie": cookie} if cookie else {}
        conn.request("GET", path, headers=headers)
        resp = conn.getresponse()
        body = resp.read(1_000_000).decode("utf-8", "replace")
        return resp.status, body
    finally:
        conn.close()


def _health_public(body: str) -> tuple[bool, str]:
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        return False, "bukan JSON"
    if "sections" in data or "path" in body:
        return False, "membocorkan sections/path"
    return True, "minimal"


def _health_internal(body: str) -> tuple[bool, str]:
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        return False, "bukan JSON"
    return ("sections" in data), "lengkap" if "sections" in data else "tanpa sections"


def _no_internal_link(body: str) -> tuple[bool, str]:
    return ('href="/internal"' not in body), "tanpa tautan internal"


def _no_review_link(body: str) -> tuple[bool, str]:
    return ('href="/review' not in body), "tanpa tautan review"


PUBLIC_CASES = [
    ("landing", "/", 200, _no_internal_link),
    ("alias /peta", "/peta", 307, None),
    ("alias /peta/", "/peta/", 307, None),
    ("api daftar", "/api/usulan?objek=bab&id=VII", 200, None),
    ("api detail", "/api/usulan/SARM-DAERAH-01-001", 200, None),
    ("dokumen index", "/dokumen/", 200, None),
    ("dokumen halaman", "/dokumen/SARM_KL_01_Kemensos.html", 200, _no_review_link),
    ("arsip index", "/arsip/", 200, None),
    ("health minimal", "/health", 200, _health_public),
    ("internal tertutup", "/internal", 404, None),
    ("review tertutup", "/review/", 404, None),
    ("review riwayat tertutup", "/review/riwayat/", 404, None),
    ("openapi tertutup", "/openapi.json", 404, None),
    ("pdf sumber tertutup", "/dokumen/sumber/x.pdf", 404, None),
    ("traversal tertutup", "/dokumen/%2e%2e/serve/serve_reports.py", 404, None),
]

INTERNAL_CASES = [
    ("internal terbuka", "/internal", 200, None),
    ("review terbuka", "/review/", 200, None),
    ("review riwayat terbuka", "/review/riwayat/", 200, None),
    ("health lengkap", "/health", 200, _health_internal),
    ("dokumen", "/dokumen/", 200, None),
    ("arsip", "/arsip/", 200, None),
]


def run(base: str, cases, cookie: str | None = None) -> tuple[int, int]:
    passed = failed = 0
    for label, path, expected, validator in cases:
        try:
            status, body = probe(base, path, cookie)
        except Exception as exc:  # koneksi gagal
            print(f"  {BAD}  {label:<28} {path:<48} ERROR: {exc}")
            failed += 1
            continue
        ok = status == expected
        detail = str(status)
        if ok and validator:
            ok, extra = validator(body)
            detail += f" ({extra})"
        print(f"  {OK if ok else BAD}  {label:<28} {path:<48} {detail}")
        passed += ok
        failed += not ok
    return passed, failed


def main() -> int:
    ap = argparse.ArgumentParser(description="Gerbang rute publik/internal TASK-265")
    ap.add_argument("--public", default="http://127.0.0.1:8086")
    ap.add_argument("--internal", default="http://127.0.0.1:8085")
    ap.add_argument("--cookie", default=None, help="Cookie sesi akses, mis. 'uu23_access=...'")
    ap.add_argument("--skip-internal", action="store_true")
    args = ap.parse_args()

    print(f"PUBLIK   {args.public}")
    p_ok, p_bad = run(args.public, PUBLIC_CASES, args.cookie)

    i_ok = i_bad = 0
    if not args.skip_internal:
        print(f"\nINTERNAL {args.internal}")
        i_ok, i_bad = run(args.internal, INTERNAL_CASES)

    total_ok, total_bad = p_ok + i_ok, p_bad + i_bad
    print(f"\nHASIL: {total_ok} lolos, {total_bad} gagal")
    return 0 if total_bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
