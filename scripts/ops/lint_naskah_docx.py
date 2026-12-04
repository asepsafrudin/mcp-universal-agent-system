#!/usr/bin/env python3
"""CLI audit format DOCX naskah dinas (pembungkus tipis).

Seluruh aturan berada di ``servers/office/tools/docx_audit.py`` agar CLI dan tool
MCP memakai logika yang sama. Skrip ini hanya menangani argumen, format keluaran,
dan kode keluar.

Contoh:
    python3 scripts/ops/lint_naskah_docx.py storage/naskah_dinas_output/ND.docx
    make naskah-check NASKAH=storage/naskah_dinas_output/ND.docx
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from servers.office.tools.docx_audit import periksa  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Audit format DOCX naskah dinas.")
    p.add_argument("berkas", type=Path, help="jalur berkas .docx")
    p.add_argument("--json", action="store_true", help="keluaran JSON")
    p.add_argument("--strict", action="store_true", help="peringatan dihitung gagal")
    p.add_argument("--profil", choices=("umum", "nota"), default="umum",
                   help="profil 'nota' mewajibkan kop Garuda")
    args = p.parse_args(argv)

    try:
        hasil = periksa(args.berkas, profil=args.profil)
    except (FileNotFoundError, ValueError) as exc:
        print(f"GAGAL: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(hasil, ensure_ascii=False, indent=2))
    else:
        print(f"Berkas : {hasil['berkas']}")
        print(f"Struktur: {hasil['paragraf']} paragraf · {hasil['tabel']} tabel · "
              f"{hasil['drawing']} drawing")
        for t in hasil["temuan"]:
            print(f"[{t['tingkat']:5s}] {t['kode']:12s} {t['pesan']}")
        if not hasil["temuan"]:
            print("Bersih: tidak ada temuan.")
        print(f"Ringkasan: {hasil['error']} error, {hasil['peringatan']} peringatan, "
              f"{hasil['catatan']} catatan")

    if hasil["error"]:
        return 1
    if args.strict and hasil["peringatan"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
