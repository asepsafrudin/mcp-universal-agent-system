#!/usr/bin/env python3
"""scripts/ops/archive_paths.py — Pindahkan path legacy ke archive/ secara fail-closed.

Dibuat untuk Fase 1 PRD v3.1 (TASK-358), mengikuti pola `prune_storage_backups.py`:

- **Dry-run default**: perubahan hanya terjadi dengan `--apply`.
- **Fail-closed**: menolak jalan bila daftar proteksi di manifest kosong, bila sumber
  termasuk/di dalam path terproteksi, bila sumber punya rujukan aktif (`git grep`),
  atau bila ukuran total melebihi `max_total_mb`.
- **Manifest laporan** ditulis ke `storage/reports/migration_phase1/` sebelum aksi.

Mode per entri manifest (`config/archive-manifest.json`):
- `archive_tracked`    : `git mv` ke tujuan yang dilacak git.
- `relocate_ignored`   : tujuan gitignored; berkas terlacak di-`git rm --cached`, lalu
                         seluruh direktori dipindah dengan `shutil.move`.

Contoh:
    python3 scripts/ops/archive_paths.py            # dry-run
    python3 scripts/ops/archive_paths.py --apply
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = REPO_ROOT / "config" / "archive-manifest.json"
REPORT_DIR = REPO_ROOT / "storage" / "reports" / "migration_phase1"
MODES = {"archive_tracked", "relocate_ignored"}
# Berkas yang membahas rencana migrasi itu sendiri tidak dihitung sebagai konsumen.
REF_EXCLUDES = (
    ":(exclude)tasks/",
    ":(exclude)docs/migration/",
    ":(exclude)docs/archive/",
    ":(exclude)docs/09-proposals/PRD*",
    ":(exclude)config/archive-manifest.json",
    ":(exclude).gitignore",
)


def _git(args: list[str], root: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)


def _under(path: Path, other: Path) -> bool:
    return path == other or other in path.parents


def dir_size_mb(path: Path) -> float:
    if path.is_file():
        return path.stat().st_size / (1024 * 1024)
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file()) / (1024 * 1024)


def find_references(root: Path, source: Path, allowed: tuple[str, ...] = ()) -> list[str]:
    """Rujukan aktif ke `source` (berkas tunggal maupun anggota direktori, git grep)."""
    rel = source.relative_to(root).as_posix()
    if source.is_file():
        patterns = [rel.replace(".", r"\.")]
        if source.suffix == ".py":
            mod_dotted = rel[:-3].replace("/", r"\.")
            patterns.append(mod_dotted)
            patterns.append(rf"\b{re.escape(source.stem)}\b")
        pattern = "|".join(patterns)
        self_exclude = f":(exclude){rel}"
        out = _git(
            ["grep", "--recurse-submodules", "-nE", pattern, "--", ".", self_exclude, *REF_EXCLUDES],
            root,
        )
    else:
        members = sorted(p.name for p in source.iterdir() if p.name != "__pycache__")
        if not members:
            return []
        pattern = "|".join(f"{rel}/{m}" for m in members).replace(".", r"\.")
        out = _git(["grep", "--recurse-submodules", "-nE", pattern, "--", ".", *REF_EXCLUDES], root)
    # `allowed`: berkas yang terbukti hanya menyebut path serupa milik proyek lain (false positive).
    return [
        ln for ln in out.stdout.splitlines()
        if ln.strip() and not ln.startswith(allowed)
    ]


def find_prefix_warnings(
    root: Path, source: Path, allowed: tuple[str, ...] = ()
) -> list[str]:
    """Cari mention teks `<source>/...` yang tidak termasuk anggota aktual (warning non-blokir)."""
    rel = source.relative_to(root).as_posix().replace(".", r"\.")
    out = _git(
        ["grep", "--recurse-submodules", "-nE", rf"(^|[^A-Za-z0-9_./-]){rel}/", "--", ".", *REF_EXCLUDES],
        root,
    )
    return [
        ln for ln in out.stdout.splitlines()
        if ln.strip() and not ln.startswith(allowed)
    ]


def validate(manifest: dict, root: Path) -> tuple[list[dict], list[str], list[str]]:
    """Kembalikan (rencana_valid, galat, peringatan). Galat tidak kosong => ABORT."""
    errors: list[str] = []
    warnings: list[str] = []
    protected = [root / p for p in manifest.get("protected", [])]
    if not protected:
        return [], ["ABORT: daftar `protected` kosong (fail-closed)."], []
    plan: list[dict] = []
    total_mb = 0.0
    for entry in manifest.get("moves", []):
        src, dest = root / entry["source"], root / entry["dest"]
        label = entry["source"]
        if entry.get("mode") not in MODES:
            errors.append(f"{label}: mode tidak dikenal {entry.get('mode')!r}")
            continue
        if not (src.is_dir() or src.is_file()):
            errors.append(f"{label}: sumber tidak ditemukan")
            continue
        allow_protected = bool(entry.get("allow_from_protected")) and bool(str(entry.get("reason", "")).strip())
        if any(_under(src, p) or _under(p, src) for p in protected):
            if not (allow_protected and src not in protected):
                errors.append(f"{label}: sumber bertabrakan dengan path terproteksi")
                continue
        if dest.exists():
            errors.append(f"{label}: tujuan sudah ada ({entry['dest']})")
            continue
        refs = find_references(root, src, tuple(entry.get("allowed_refs", ())))
        if refs:
            errors.append(f"{label}: {len(refs)} rujukan aktif, contoh: {refs[0]}")
            continue
        if src.is_dir():
            for w in find_prefix_warnings(root, src, tuple(entry.get("allowed_refs", ()))):
                warnings.append(f"{label}: mention path di luar berkas aktif -> {w}")
        size = dir_size_mb(src)
        total_mb += size
        plan.append({**entry, "size_mb": round(size, 3)})
    if total_mb > float(manifest.get("max_total_mb", 0)):
        errors.append(f"ukuran total {total_mb:.2f} MB melebihi max_total_mb")
    return plan, errors, warnings


def apply_move(entry: dict, root: Path) -> None:
    src, dest = root / entry["source"], root / entry["dest"]
    if src.is_dir():
        for cache in src.rglob("__pycache__"):
            shutil.rmtree(cache, ignore_errors=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if entry["mode"] == "archive_tracked":
        res = _git(["mv", entry["source"], entry["dest"]], root)
        if res.returncode != 0:
            raise RuntimeError(f"git mv gagal: {res.stderr.strip()}")
        return
    tracked = _git(["ls-files", "--", entry["source"]], root).stdout.split()
    if tracked:
        res = _git(["rm", "-q", "--cached", "--", *tracked], root)
        if res.returncode != 0:
            raise RuntimeError(f"git rm --cached gagal: {res.stderr.strip()}")
    shutil.move(str(src), str(dest))


def main() -> int:
    parser = argparse.ArgumentParser(description="Arsip path legacy via manifest (dry-run default, fail-closed)")
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--root", default=str(REPO_ROOT), help="Root repo (untuk uji)")
    parser.add_argument("--apply", action="store_true", help="Eksekusi pemindahan (tanpa ini hanya dry-run)")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    plan, errors, warnings = validate(manifest, root)

    print(
        f"Mode: {'APPLY' if args.apply else 'DRY-RUN'} | "
        f"entri valid: {len(plan)} | galat: {len(errors)} | peringatan: {len(warnings)}"
    )
    for item in plan:
        print(f"  [{item['mode']}] {item['source']} -> {item['dest']} ({item['size_mb']} MB)")
    for warn in warnings[:20]:
        print(f"  WARN: {warn}")
    if len(warnings) > 20:
        print(f"  WARN: ... ({len(warnings) - 20} peringatan lainnya tercatat di laporan)")
    for err in errors:
        print(f"  GALAT: {err}", file=sys.stderr)

    report_dir = root / "storage" / "reports" / "migration_phase1"
    report_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    report = report_dir / f"archive-{stamp}.json"
    report.write_text(
        json.dumps(
            {
                "mode": "apply" if args.apply else "dry-run",
                "plan": plan,
                "errors": errors,
                "warnings": warnings,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"Laporan: {report}")

    if errors:
        print("ABORT: tidak ada yang dipindahkan.", file=sys.stderr)
        return 2
    if not args.apply:
        print("DRY-RUN: tidak ada yang dipindahkan. Jalankan ulang dengan --apply.")
        return 0
    for item in plan:
        apply_move(item, root)
        print(f"DIPINDAH: {item['source']} -> {item['dest']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
