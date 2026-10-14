#!/usr/bin/env python3
"""Bukti empiris: apa yang benar-benar dibaca oleh Antigravity IDE.

Memindai penyimpanan percakapan/brain Antigravity dan menghitung berapa banyak
berkas yang memuat penanda khas tiap sumber konfigurasi. Jalankan **setelah**
membuka sesi Antigravity baru (agar injeksi segar) sebagai bukti pendukung.

Penanda (marker) yang diuji:
  - GEMINI.md global (template v1 baru) : "ATURAN-GLOBAL-AGENT v1"
  - GEMINI.md global (versi lama v2.4)  : "Kebijakan BLACKBOX"
  - Rulebook kanonik .agents/AGENTS.md  : "Data Loss Prevention"
  - Skill proyek                        : "mcp-unified-operations"

Catatan: ini heuristik berbasis kecocokan string pada penyimpanan lokal — bukan
jaminan semantik, hanya bukti pendukung (sejalan dengan gaya investigasi
TASK-113/114).

Pemakaian:
    python3 scripts/check_antigravity_rules_injection.py
    python3 scripts/check_antigravity_rules_injection.py --root /path/tambahan
"""
from __future__ import annotations

import argparse
from pathlib import Path

HOME = Path.home()
DEFAULT_ROOTS = (
    HOME / ".gemini" / "antigravity-ide" / "conversations",
    HOME / ".gemini" / "antigravity-ide" / "brain",
    HOME / ".gemini" / "antigravity" / "brain",
)

MARKERS: dict[str, str] = {
    "GEMINI.md global (template v1 baru)": "ATURAN-GLOBAL-AGENT v1",
    "GEMINI.md global (versi lama v2.4)": "Kebijakan BLACKBOX",
    "Rulebook kanonik .agents/AGENTS.md": "Data Loss Prevention",
    "Skill proyek (contoh)": "mcp-unified-operations",
}


def _iter_files(roots: list[Path]):
    for root in roots:
        if not root.is_dir():
            continue
        for path in root.rglob("*"):
            if path.is_file():
                yield path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", action="append", default=[], help="root tambahan untuk dipindai")
    args = ap.parse_args()

    roots = list(DEFAULT_ROOTS) + [Path(r) for r in args.root]
    active = [r for r in roots if r.is_dir()]

    hits = {label: 0 for label in MARKERS}
    total = 0
    for path in _iter_files(roots):
        try:
            blob = path.read_bytes()
        except OSError:
            continue
        total += 1
        for label, needle in MARKERS.items():
            if needle.encode("utf-8") in blob:
                hits[label] += 1

    print(f"Berkas dipindai: {total} (dari {len(active)} root)\n")
    for label, needle in MARKERS.items():
        mark = "[✓]" if hits[label] else "[ ]"
        print(f"  {mark} {hits[label]:>5}  {label}  {needle!r}")

    print("\nInterpretasi:")
    print("  - 'template v1 baru' > 0  → GEMINI.md global hasil deploy TERINJEKSI (sukses).")
    print("  - 'Rulebook kanonik' > 0  → .agents/AGENTS.md ikut terbaca oleh IDE.")
    print("  - Jalankan lagi setelah restart/ sesi baru Antigravity untuk memperbarui bukti.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
