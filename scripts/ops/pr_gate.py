#!/usr/bin/env python3
"""Gerbang wajib CI untuk pull request (TASK-350) — read-only dan fail-closed.

Latar (terverifikasi 2026-12-08): repositori ini **privat pada paket GitHub
Free**, sehingga `required_status_checks` / repository ruleset tidak dapat
dipasang (HTTP 403 "Upgrade to GitHub Pro or make this repository public").
Sampai paket dinaikkan (atau repo dipublikasikan), gerbang dijalankan sebagai
pemeriksaan deterministik SEBELUM merge:

    make pr-gate PR=2

Sifat fail-closed:
- setiap check di `config/ci-required-checks.json` wajib **ada**;
- bila salah satu kemunculannya `fail`, hasil GAGAL (tidak dirata-ratakan);
- `pending`/`skipping` tidak pernah dianggap lulus (exit 2 = belum siap).

Skrip ini **tidak menulis apa pun** ke GitHub (hanya `gh pr view --json`).

Usage:
    python3 scripts/ops/pr_gate.py --pr 2
    python3 scripts/ops/pr_gate.py --pr 2 --repo owner/name
    python3 scripts/ops/pr_gate.py --pr 2 --json
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config" / "ci-required-checks.json"

LULUS = "lulus"
BELUM_SIAP = "belum_siap"
GAGAL = "gagal"

_KODE_EXIT = {LULUS: 0, GAGAL: 1, BELUM_SIAP: 2}
_BUCKET_GAGAL = {"fail", "failure", "cancel", "cancelled", "timed_out", "startup_failure"}
_BUCKET_LULUS = {"pass", "success"}


def load_manifest(path: Path = CONFIG) -> dict[str, Any]:
    """Baca manifest check wajib (Tier 1: konfigurasi mesin, bukan prosa)."""
    return json.loads(path.read_text(encoding="utf-8"))


def required_names(manifest: dict[str, Any]) -> list[str]:
    """Nama check wajib, urut sesuai manifest."""
    return [item["name"] for item in manifest.get("required_checks", [])]


def _bucket(check: dict[str, Any]) -> str:
    """Ambil bucket ternormalisasi (gh menamai 'bucket'; fallback ke 'state')."""
    nilai = check.get("bucket") or check.get("state") or ""
    return str(nilai).strip().lower()


_CONCLUSION_LULUS = {"SUCCESS"}
_CONCLUSION_GAGAL = {
    "FAILURE",
    "TIMED_OUT",
    "CANCELLED",
    "ACTION_REQUIRED",
    "STARTUP_FAILURE",
    "STALE",
    "ERROR",
}


def _bucket_dari(nilai: str) -> str:
    """Petakan conclusion/state GitHub ke bucket gerbang.

    Selain SUCCESS dianggap belum lulus (fail-closed): nilai kosong/IN_PROGRESS/
    QUEUED/NEUTRAL/SKIPPED semuanya menjadi `pending`, bukan `pass`.
    """
    kode = str(nilai or "").strip().upper()
    if kode in _CONCLUSION_LULUS:
        return "pass"
    if kode in _CONCLUSION_GAGAL:
        return "fail"
    return "pending"


def normalisasi_rollup(rollup: Sequence[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """Ubah `statusCheckRollup` (CheckRun/StatusContext) menjadi bentuk check biasa.

    `gh pr checks` tidak mendukung `--json`, sehingga sumber datanya
    `gh pr view --json statusCheckRollup`. Status yang belum selesai (conclusion
    kosong) dipetakan ke `pending` — tidak pernah dianggap lulus.
    """
    hasil: list[dict[str, Any]] = []
    for item in rollup or []:
        nama = str(item.get("name") or item.get("context") or "").strip()
        if not nama:
            continue
        if item.get("__typename") == "StatusContext":
            kode = str(item.get("state") or "")
        else:
            kode = str(item.get("conclusion") or item.get("status") or "")
        hasil.append(
            {
                "name": nama,
                "bucket": _bucket_dari(kode),
                "state": kode,
                "link": item.get("detailsUrl") or item.get("targetUrl") or "",
            }
        )
    return hasil


def evaluate(required: Sequence[str], checks: Sequence[dict[str, Any]]) -> tuple[str, list[str]]:
    """Nilai status gerbang secara fail-closed.

    Mengembalikan (status, pesan). Status = ``lulus`` | ``belum_siap`` | ``gagal``.
    Bila satu nama check muncul beberapa kali (mis. run `push` dan
    `pull_request`), kegagalan pada salah satunya tetap menggagalkan gerbang.
    """
    pesan: list[str] = []
    ada_gagal = False
    ada_belum = False

    for nama in required:
        kemunculan = [c for c in checks if str(c.get("name", "")) == nama]
        if not kemunculan:
            ada_gagal = True
            pesan.append(f"GAGAL  {nama}: check tidak ditemukan pada PR ini")
            continue

        buckets = [_bucket(c) for c in kemunculan]
        if any(b in _BUCKET_GAGAL for b in buckets):
            ada_gagal = True
            pesan.append(f"GAGAL  {nama}: {sorted(set(buckets))}")
        elif any(b in _BUCKET_LULUS for b in buckets):
            pesan.append(f"LULUS  {nama}")
        else:
            ada_belum = True
            pesan.append(f"TUNGGU {nama}: {sorted(set(buckets))}")

    if ada_gagal:
        return GAGAL, pesan
    if ada_belum:
        return BELUM_SIAP, pesan
    return LULUS, pesan


def _gh(args: Sequence[str], repo: str | None) -> str:
    """Jalankan `gh` read-only; galat diangkat sebagai RuntimeError (fail-closed)."""
    cmd = ["gh", *args]
    if repo:
        cmd.extend(["--repo", repo])
    hasil = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if hasil.returncode != 0:
        raise RuntimeError(
            f"perintah gh gagal (exit {hasil.returncode}): {' '.join(cmd)}\n"
            f"{hasil.stderr.strip()}"
        )
    return hasil.stdout


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Gerbang wajib CI pada pull request (read-only).")
    parser.add_argument("--pr", type=int, required=True, help="Nomor pull request")
    parser.add_argument("--repo", default=None, help="owner/name (default: repo aktif gh)")
    parser.add_argument("--json", action="store_true", help="Keluarkan hasil sebagai JSON")
    parser.add_argument("--config", type=Path, default=CONFIG, help="Manifest check wajib")
    args = parser.parse_args(argv)

    manifest = load_manifest(args.config)
    required = required_names(manifest)

    try:
        info = json.loads(
            _gh(
                [
                    "pr",
                    "view",
                    str(args.pr),
                    "--json",
                    "state,isDraft,url,statusCheckRollup",
                ],
                args.repo,
            )
        )
    except (RuntimeError, json.JSONDecodeError) as exc:
        print(f"[pr-gate] ERROR: {exc}", file=sys.stderr)
        return _KODE_EXIT[GAGAL]

    checks = normalisasi_rollup(info.get("statusCheckRollup"))

    status, pesan = evaluate(required, checks)
    if info.get("state") != "OPEN":
        status = GAGAL
        pesan = [*pesan, f"GAGAL  PR berstatus {info.get('state')} (bukan OPEN)"]
    elif info.get("isDraft"):
        pesan.append("TUNGGU PR masih DRAFT (belum siap merge)")
        if status == LULUS:
            status = BELUM_SIAP

    if args.json:
        print(
            json.dumps(
                {
                    "pr": args.pr,
                    "url": info.get("url"),
                    "status": status,
                    "required": required,
                    "messages": pesan,
                    "server_side_enforcement": manifest.get("server_side_enforcement", {}).get(
                        "status", "unknown"
                    ),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(f"[pr-gate] PR #{args.pr} — {info.get('url', '')}")
        for baris in pesan:
            print(f"  {baris}")
        print(f"[pr-gate] HASIL: {status.upper()} (exit {_KODE_EXIT[status]})")
        if manifest.get("server_side_enforcement", {}).get("status") == "blocked":
            print(
                "[pr-gate] Catatan: required status checks sisi-server BELUM aktif "
                "(repo privat/paket Free). Lihat config/ci-required-checks.json."
            )

    return _KODE_EXIT[status]


if __name__ == "__main__":
    raise SystemExit(main())
