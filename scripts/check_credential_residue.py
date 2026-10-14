#!/usr/bin/env python3
"""check_credential_residue.py — verifikasi residu kredensial (TASK-193).

Memindai lokasi NON-sanctioned untuk pola token rahasia. Nilai selalu di-mask
(prefix + panjang); tidak pernah dicetak utuh. Store kanonik `config/env/.env.*`
di-skip secara default (justru di sanalah kredensial memang harus berada), begitu
pula direktori noise (brain/log/conversations/tmp) agar hanya salinan "bocor"
yang terdeteksi.

Exit code: 0 = bersih, 1 = ada residu.

Usage:
    python3 scripts/check_credential_residue.py
    python3 scripts/check_credential_residue.py --json
    python3 scripts/check_credential_residue.py --include-noise --include-sanctioned
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

PATTERNS = {
    "github_ghp": re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    "github_pat": re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    "supabase_sbp": re.compile(r"sbp_[A-Za-z0-9]{20,}"),
    "runpod_rpa": re.compile(r"rpa_[A-Za-z0-9]{20,}"),
    "cloudflare_cfat": re.compile(r"cfat_[A-Za-z0-9]{20,}"),
    "openai_sk": re.compile(r"sk-[A-Za-z0-9]{20,}"),
    "groq_gsk": re.compile(r"gsk_[A-Za-z0-9]{20,}"),
    "huggingface_hf": re.compile(r"hf_[A-Za-z0-9]{20,}"),
    "slack_xoxb": re.compile(r"xoxb-[A-Za-z0-9-]{20,}"),
    "gcp_aiza": re.compile(r"AIza[0-9A-Za-z_\-]{30,}"),
}

DEFAULT_ROOTS = ["/home/aseps/.gemini", "/home/aseps/MCP/config"]
SKIP_DIR_NAMES = {"brain", "conversations", "tmp", "log", "logs", "crashes", "history"}
MAX_BYTES = 5_000_000


def _skip_dir(path: Path, include_noise: bool) -> bool:
    if include_noise:
        return False
    return path.name in SKIP_DIR_NAMES or path.name.startswith(".backup-")


def _skip_file(path: Path, include_sanctioned: bool) -> bool:
    if path.suffix == ".log":
        return True
    return (not include_sanctioned) and "/config/env/.env." in str(path)


def scan(roots: list[str], include_noise: bool, include_sanctioned: bool) -> list[dict]:
    findings: list[dict] = []
    for root in roots:
        base = Path(root).expanduser()
        if not base.exists():
            continue
        for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
            d = Path(dirpath)
            dirnames[:] = [n for n in dirnames if not _skip_dir(d / n, include_noise)]
            for fn in filenames:
                f = d / fn
                if _skip_file(f, include_sanctioned):
                    continue
                try:
                    if f.stat().st_size > MAX_BYTES:
                        continue
                    text = f.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                for name, rx in PATTERNS.items():
                    for m in rx.finditer(text):
                        v = m.group(0)
                        findings.append({
                            "file": str(f),
                            "pattern": name,
                            "masked": f"{v[:6]}…(<len {len(v)}>)",
                        })
    return findings


def main() -> int:
    ap = argparse.ArgumentParser(description="Verifikasi residu kredensial (TASK-193)")
    ap.add_argument("--root", action="append", dest="roots", help="root tambahan (bisa diulang); default: ~/.gemini + repo config")
    ap.add_argument("--include-noise", action="store_true", help="ikutkan brain/log/conversations/tmp")
    ap.add_argument("--include-sanctioned", action="store_true", help="ikutkan store kanonik config/env/.env.*")
    ap.add_argument("--json", action="store_true", help="output JSON")
    args = ap.parse_args()

    roots = args.roots or DEFAULT_ROOTS
    findings = scan(roots, args.include_noise, args.include_sanctioned)

    if args.json:
        print(json.dumps({"roots": roots, "count": len(findings), "findings": findings}, indent=2))
    else:
        print(f"Roots: {', '.join(roots)}")
        if not findings:
            print("BERSIH - tidak ada residu kredensial pada lokasi non-sanctioned.")
        else:
            print(f"Ditemukan {len(findings)} residu (nilai di-mask):")
            for fd in findings:
                print(f"  - {fd['file']}: {fd['pattern']} {fd['masked']}")
    return 0 if not findings else 1


if __name__ == "__main__":
    sys.exit(main())
