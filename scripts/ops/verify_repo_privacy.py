#!/usr/bin/env python3
"""Pastikan repositori TETAP privat + pengerasan visibilitas (TASK-350, opsi C).

Konteks keputusan: publikasi repositori **ditolak** (audit PII 2026-12-08), dan
paket GitHub tidak dinaikkan. Solusi yang dipilih: **tetap privat** + penjagaan
otomatis agar visibilitas tidak berubah tanpa sengaja.

Pemeriksaan (fail-closed, hanya membaca):
- `private == true` dan `visibility == "private"`.
- `allow_forking == false` (mengurangi permukaan penyebaran; gratis).
- `fork == false` (repositori ini bukan salinan, jadi tidak ada induk publik).

Kode keluar: 0 aman · 1 galat · 3 kebijakan dilanggar (perlu tindakan).

Usage:
    make privacy-check
    python3 scripts/ops/verify_repo_privacy.py --json
"""
from __future__ import annotations

import argparse
import json
import subprocess
from typing import Any, Sequence

REPO = "asepsafrudin/mcp-universal-agent-system"

AMAN = "aman"
GALAT = "galat"
DILANGGAR = "dilanggar"

_KODE_EXIT = {AMAN: 0, GALAT: 1, DILANGGAR: 3}


def periksa_kebijakan(repo_info: dict[str, Any]) -> list[str]:
    """Kembalikan daftar pelanggaran kebijakan privasi (kosong = aman).

    Hanya memuat hal yang **dapat ditindak**. `allow_forking` sengaja TIDAK
    dijadikan pelanggaran: GitHub menolak mengubahnya pada repositori privat
    milik akun pengguna (HTTP 422, hanya untuk repo privat milik organisasi),
    dan fork dari repo privat tetap privat. Status itu dilaporkan sebagai
    catatan informasi.
    """
    pelanggaran: list[str] = []

    if repo_info.get("private") is not True:
        pelanggaran.append("repo TIDAK privat (private != true)")
    if str(repo_info.get("visibility", "")).lower() != "private":
        pelanggaran.append(f"visibility={repo_info.get('visibility')!r} (harus 'private')")
    if repo_info.get("fork") is True:
        pelanggaran.append("repo adalah fork (induk dapat terlihat / berbeda kebijakan)")

    return pelanggaran


def catatan_informasi(repo_info: dict[str, Any]) -> list[str]:
    """Hal yang perlu diketahui tetapi bukan pelanggaran yang bisa ditindak."""
    catatan: list[str] = []
    if repo_info.get("allow_forking") is not False:
        catatan.append(
            "allow_forking=true tidak dapat diubah pada repo privat milik user "
            "(HTTP 422); fork repo privat tetap privat"
        )
    return catatan


def status_privasi(repo: str) -> tuple[str, dict[str, Any], list[str], list[str]]:
    """Baca metadata repo via `gh api`; (status, info, pelanggaran, catatan)."""
    hasil = subprocess.run(
        ["gh", "api", f"repos/{repo}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if hasil.returncode != 0:
        return GALAT, {}, [(hasil.stderr or "").strip()], []
    try:
        info = json.loads(hasil.stdout or "{}")
    except json.JSONDecodeError:
        return GALAT, {}, [f"respons bukan JSON: {hasil.stdout[:120]}"], []
    pelanggaran = periksa_kebijakan(info)
    return (DILANGGAR if pelanggaran else AMAN), info, pelanggaran, catatan_informasi(info)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verifikasi repo tetap privat (read-only).")
    parser.add_argument("--repo", default=REPO)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    status, info, pelanggaran, catatan = status_privasi(args.repo)

    if args.json:
        print(
            json.dumps(
                {
                    "repo": args.repo,
                    "status": status,
                    "private": info.get("private"),
                    "visibility": info.get("visibility"),
                    "allow_forking": info.get("allow_forking"),
                    "fork": info.get("fork"),
                    "violations": pelanggaran,
                    "notes": catatan,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(
            f"[privacy] {args.repo} → {status.upper()} "
            f"(private={info.get('private')}, visibility={info.get('visibility')}, "
            f"allow_forking={info.get('allow_forking')})"
        )
        for baris in catatan:
            print(f"  catatan: {baris}")
        for baris in pelanggaran:
            print(f"  pelanggaran: {baris}")
        if status != AMAN:
            print(
                "  Tindakan: pastikan repo privat (`gh api repos/<owner>/<repo>` → "
                "private=true). Publikasi DILARANG (lihat "
                "storage/reports/pra-publikasi-20261208.md)."
            )

    return _KODE_EXIT[status]


if __name__ == "__main__":
    raise SystemExit(main())
