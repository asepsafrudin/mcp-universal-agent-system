#!/usr/bin/env python3
"""Proteksi branch `main`: status & penerapan required status checks (TASK-350).

Dua subperintah, keduanya **fail-closed**:

    python3 scripts/ops/branch_protection.py status   # read-only
    python3 scripts/ops/branch_protection.py apply    # DRY-RUN (default)
    python3 scripts/ops/branch_protection.py apply --confirm

- `status` hanya membaca `GET /repos/{repo}/branches/{branch}/protection`.
  HTTP 403 berarti fitur belum tersedia (repo privat pada paket GitHub Free) —
  dilaporkan sebagai `blocked`, bukan error samar.
- `apply` **menolak** berjalan bila status masih `blocked` (tidak ada gunanya
  memaksa, dan menghindari kesan "sudah aktif"). Tanpa `--confirm` ia hanya
  mencetak payload (dry-run) lalu keluar 0. Setelah PUT, ia **memverifikasi
  ulang** lewat GET dan hanya melaporkan sukses bila konteks check benar-benar
  terpasang.

Daftar check wajib diambil dari `config/ci-required-checks.json` (Tier 1),
bukan hardcode di skrip.

Kode keluar: 0 berhasil/lulus · 1 galat · 3 terblokir (fitur belum tersedia).

Usage:
    make protection-status
    make protection-apply            # dry-run
    make protection-apply CONFIRM=1  # menerapkan
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Sequence

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config" / "ci-required-checks.json"
DEFAULT_REPO = "asepsafrudin/mcp-universal-agent-system"

SUKSES = "ok"
GALAT = "error"
TERBLOKIR = "blocked"

_KODE_EXIT = {SUKSES: 0, GALAT: 1, TERBLOKIR: 3}
_RE_HTTP = re.compile(r"HTTP (\d{3})")


def muat_manifest(path: Path = CONFIG) -> dict[str, Any]:
    """Baca manifest check wajib (sumber tunggal nama check)."""
    return json.loads(path.read_text(encoding="utf-8"))


def nama_check_wajib(manifest: dict[str, Any]) -> list[str]:
    return [item["name"] for item in manifest.get("required_checks", [])]


def bangun_payload(nama_checks: Sequence[str], strict: bool = False) -> dict[str, Any]:
    """Payload PUT protection. `strict=False` agar PR tidak wajib rebase dulu."""
    if not nama_checks:
        raise ValueError("daftar check wajib kosong — menolak menyusun payload (fail-closed)")
    return {
        "required_status_checks": {"strict": bool(strict), "contexts": list(nama_checks)},
        "enforce_admins": False,
        "required_pull_request_reviews": None,
        "restrictions": None,
        "allow_force_pushes": False,
        "allow_deletions": False,
    }


def klasifikasi_http(kode: int | None) -> str:
    """Terjemahkan kode HTTP GET protection menjadi status operasional."""
    if kode == 200:
        return SUKSES
    if kode in {403, 404}:
        return TERBLOKIR
    return GALAT


def ekstrak_kode_http(pesan: str) -> int | None:
    """Ambil kode HTTP dari stderr `gh api` (mis. 'gh: ... (HTTP 403)')."""
    cocok = _RE_HTTP.search(pesan or "")
    return int(cocok.group(1)) if cocok else None


def konteks_terpasang(body: dict[str, Any]) -> list[str]:
    """Ambil daftar contexts yang benar-benar aktif dari respons GET protection."""
    blok = (body or {}).get("required_status_checks") or {}
    return list(blok.get("contexts") or [])


def _gh_api(args: Sequence[str], stdin: str | None = None) -> tuple[int, str, str]:
    """Jalankan `gh api`; kembalikan (returncode, stdout, stderr)."""
    hasil = subprocess.run(
        ["gh", "api", *args], capture_output=True, text=True, input=stdin, check=False
    )
    return hasil.returncode, hasil.stdout, hasil.stderr


def jalur_protection(repo: str, branch: str) -> str:
    return f"repos/{repo}/branches/{branch}/protection"


def status_proteksi(repo: str, branch: str) -> tuple[str, int | None, dict[str, Any], str]:
    """Baca status proteksi; (status, kode_http, body, pesan)."""
    kode_rc, stdout, stderr = _gh_api([jalur_protection(repo, branch)])
    if kode_rc == 0:
        try:
            return SUKSES, 200, json.loads(stdout or "{}"), ""
        except json.JSONDecodeError:
            return GALAT, None, {}, f"respons bukan JSON: {stdout[:120]}"
    http = ekstrak_kode_http(stderr)
    return klasifikasi_http(http), http, {}, (stderr or "").strip()


def perintah_status(repo: str, branch: str, sebagai_json: bool) -> int:
    status, http, body, pesan = status_proteksi(repo, branch)
    contexts = konteks_terpasang(body)

    if sebagai_json:
        print(
            json.dumps(
                {
                    "repo": repo,
                    "branch": branch,
                    "status": status,
                    "http": http,
                    "contexts": contexts,
                    "message": pesan[:400],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(f"[protection] {repo}@{branch} → {status.upper()} (HTTP {http})")
        for konteks in contexts:
            print(f"  wajib: {konteks}")
        if status == TERBLOKIR:
            print(
                "  Catatan: branch protection untuk repo privat memerlukan paket "
                "GitHub Pro/Team (HTTP 403). Lihat docs/00-meta/15-… dan "
                "storage/reports/pra-publikasi-20261208.md."
            )
        elif pesan:
            print(f"  pesan: {pesan[:200]}")
    return _KODE_EXIT[status]


def perintah_apply(repo: str, branch: str, konfirmasi: bool) -> int:
    status, http, _body, pesan = status_proteksi(repo, branch)
    if status != SUKSES:
        print(
            f"[protection] MENOLAK menerapkan: status {status.upper()} (HTTP {http}). "
            "Tidak ada yang diubah."
        )
        if pesan:
            print(f"  sebab: {pesan[:240]}")
        return _KODE_EXIT[status]

    payload = bangun_payload(nama_check_wajib(muat_manifest()))
    teks = json.dumps(payload, indent=2, ensure_ascii=False)

    if not konfirmasi:
        print("[protection] DRY-RUN — payload berikut TIDAK dikirim (gunakan CONFIRM=1):")
        print(teks)
        return _KODE_EXIT[SUKSES]

    kode_rc, stdout, stderr = _gh_api(
        ["-X", "PUT", jalur_protection(repo, branch), "--input", "-"], stdin=teks
    )
    if kode_rc != 0:
        print(f"[protection] GAGAL menerapkan (HTTP {ekstrak_kode_http(stderr)}): {stderr[:240]}")
        return _KODE_EXIT[GALAT]

    status_pasca, http_pasca, body_pasca, _ = status_proteksi(repo, branch)
    contexts = konteks_terpasang(body_pasca)
    diharapkan = payload["required_status_checks"]["contexts"]
    hilang = [c for c in diharapkan if c not in contexts]

    print(f"[protection] Pasca-terap: {status_pasca.upper()} (HTTP {http_pasca})")
    for konteks in contexts:
        print(f"  wajib: {konteks}")
    if status_pasca != SUKSES or hilang:
        print(f"[protection] VERIFIKASI GAGAL — contexts belum terpasang: {hilang}")
        return _KODE_EXIT[GALAT]
    print("[protection] VERIFIKASI OK — required status checks aktif.")
    return _KODE_EXIT[SUKSES]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Proteksi branch: status & penerapan (fail-closed).")
    sub = parser.add_subparsers(dest="perintah", required=True)

    for nama in ("status", "apply"):
        p = sub.add_parser(nama)
        p.add_argument("--repo", default=DEFAULT_REPO)
        p.add_argument("--branch", default="main")
        if nama == "status":
            p.add_argument("--json", action="store_true")
        else:
            p.add_argument("--confirm", action="store_true", help="Kirim PUT (default dry-run)")

    args = parser.parse_args(argv)
    if args.perintah == "status":
        return perintah_status(args.repo, args.branch, args.json)
    return perintah_apply(args.repo, args.branch, args.confirm)


if __name__ == "__main__":
    raise SystemExit(main())
