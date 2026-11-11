#!/usr/bin/env python3
"""Drift-gate: cegah berkas rule memicu salah-parse frontmatter di Antigravity.

Loader rule Antigravity memperlakukan blok di antara dua garis `---` sebagai
frontmatter YAML (didukung resmi di `.agents/rules/*.md`, mis. `paths:`).
Berkas yang memakai `---` sebagai garis horizontal CommonMark karena itu gagal
di-parse pada setiap request model: 1334 kegagalan / 28 jam terukur pada
.agents/rules/micro_precision_engineering.md (2026-10-27), yang tidak
berfrontmatter tetapi memuat 6 garis `---` (blok prosa di antaranya di-parse
sebagai YAML → "cannot unmarshal !!str `Ketelit...`").

Aturan yang ditegakkan pada `.agents/rules/**/*.md`:
  1. Jumlah garis pagar (`---`, `***`, `___`) harus genap (setiap blok ditutup).
  2. Setiap blok di antara pagar harus berupa mapping YAML yang sah.
  → Karena loader memperlakukan KETIGA varian sebagai pagar, berkas rule tidak
    boleh memakai garis pemisah horizontal sama sekali; cukup pisahkan dengan
    baris kosong.

Catatan: `AGENTS.md` dan `GEMINI.md` dimuat TANPA frontmatter (lihat
docs/00-meta/09-antigravity-native-config.md §2), jadi tidak dipindai di sini.

Pemakaian:
    python3 scripts/check_rule_frontmatter.py
    python3 scripts/check_rule_frontmatter.py --root /path/ke/rules
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Iterable, List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIRS = (REPO_ROOT / ".agents" / "rules",)
FENCE_RE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")
FENCE = "---"


def _parse_block(block: str) -> Tuple[bool, str]:
    """Validasi isi blok frontmatter sebagai mapping YAML."""
    try:
        import yaml
    except ImportError:  # pragma: no cover - hanya cek pasangan
        return True, ""
    try:
        parsed = yaml.safe_load(block)
    except Exception as exc:  # noqa: BLE001
        return False, f"bukan YAML sah: {exc}"
    if parsed is None:
        return False, "blok kosong (loader mengharapkan mapping)"
    if not isinstance(parsed, dict):
        return False, "harus berupa mapping YAML"
    return True, ""


def find_violations(text: str) -> List[str]:
    """Daftar pelanggaran berformat 'baris N: alasan' (kosong bila bersih)."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    fences = [i for i, line in enumerate(lines) if FENCE_RE.match(line)]
    if not fences:
        return []

    if len(fences) % 2:
        return [
            f"garis pemisah berjumlah ganjil ({len(fences)}); blok pada baris "
            f"{fences[-1] + 1} tidak ditutup"
        ]

    problems: List[str] = []
    for start, end in zip(fences[0::2], fences[1::2]):
        ok, message = _parse_block("\n".join(lines[start + 1 : end]))
        if not ok:
            problems.append(
                f"baris {start + 1}-{end + 1}: blok frontmatter {message} "
                f"(hapus garis pemisah; cukup pisahkan dengan baris kosong)"
            )
    return problems


def iter_rule_files(roots: Iterable[Path]) -> Iterable[Path]:
    for root in roots:
        if root.is_dir():
            yield from sorted(root.rglob("*.md"))
        elif root.is_file():
            yield root


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", action="append", default=[], help="direktori/berkas tambahan")
    args = ap.parse_args()

    roots = list(DEFAULT_DIRS) + [Path(r) for r in args.root]
    targets = list(iter_rule_files(roots))

    failures = 0
    checked = 0
    for path in targets:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            print(f"[!] gagal membaca {path}: {exc}")
            failures += 1
            continue
        checked += 1
        problems = find_violations(text)
        if problems:
            failures += 1
            print(f"[X] {path.relative_to(REPO_ROOT)}")
            for problem in problems:
                print(f"      - {problem}")

    if failures:
        print(f"\nGAGAL: {failures}/{checked} berkas rule bermasalah.")
        return 1
    print(f"OK: {checked} berkas rule bebas konflik frontmatter.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
