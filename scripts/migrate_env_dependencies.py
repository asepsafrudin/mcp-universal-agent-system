#!/usr/bin/env python3
"""
migrate_env_dependencies.py — Auto-migrasi Python scripts yang load `.env` root.

Mengganti pola:
  - `load_dotenv("/home/aseps/MCP/.env")` → `load_env()` (dari scripts.load_env)
  - `load_dotenv("../../.env")` → `load_env()`
  - `load_dotenv()` (no arg) → `load_env()` (asumsi CWD = repo root)

Plus, tambahkan import yang sesuai di atas file.

Usage:
    python3 scripts/migrate_env_dependencies.py --dry-run    # Preview perubahan
    python3 scripts/migrate_env_dependencies.py --apply      # Terapkan perubahan
    python3 scripts/migrate_env_dependencies.py --target=<file>  # Single file

Safety:
    - Backup file asli ke storage/backups/env-migration/<timestamp>/<file>
    - Hanya edit file yang terdeteksi oleh validate_env_migration.py
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKUP_DIR = REPO_ROOT / "storage" / "backups" / f"env-migration-{datetime.now().strftime('%Y%m%d_%H%M%S')}"

# Pola yang akan di-replace
REPLACEMENTS = [
    # Full path
    (
        re.compile(r'load_dotenv\s*\(\s*["\']/home/aseps/MCP/\.env["\']\s*\)'),
        'load_env()',
    ),
    # Relative path
    (
        re.compile(r'load_dotenv\s*\(\s*["\'](?:\.\./)+(?:[^"\']*?/)?\.env["\']\s*\)'),
        'load_env()',
    ),
    # No arg (CWD-based)
    (
        re.compile(r'^load_dotenv\s*\(\s*\)', re.MULTILINE),
        'load_env()',
    ),
    # Source .env in shell scripts
    (
        re.compile(r'^source\s+\.env\s*$', re.MULTILINE),
        'source config/env/.env.core',
    ),
]

# Import yang akan ditambahkan jika `load_env()` dipakai tapi belum di-import
REQUIRED_IMPORT = "from scripts.load_env import load_env"


def backup_file(path: Path) -> None:
***REMOVED***Backup file ke BACKUP_DIR dengan struktur yang sama."""
    rel = path.relative_to(REPO_ROOT)
    dest = BACKUP_DIR / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, dest)


def migrate_file(path: Path, dry_run: bool = True) -> Tuple[bool, List[str]]:
***REMOVED***Migrate satu file. Kembalikan (changed, changes_summary)."""
    try:
        content = path.read_text(encoding="utf-8", errors="ignore")
    except Exception as e:
        return False, [f"ERROR reading: {e}"]

    original = content
    changes: List[str] = []

    # Apply replacements
    for pattern, replacement in REPLACEMENTS:
        new_content, count = pattern.subn(replacement, content)
        if count > 0:
            content = new_content
            changes.append(f"  Replaced {count}x: {pattern.pattern[:60]} → {replacement}")

    # Check if load_env() is used but import is missing
    if "load_env()" in content and "from scripts.load_env import" not in content and "scripts.load_env" not in content:
        # Add import at top, after existing imports
        lines = content.splitlines(keepends=True)

        # Find last import line
        last_import_idx = -1
        for i, line in enumerate(lines):
            stripped = line.strip()
            if stripped.startswith("import ") or stripped.startswith("from "):
                last_import_idx = i

        if last_import_idx >= 0:
            # Insert after last import
            lines.insert(last_import_idx + 1, f"{REQUIRED_IMPORT}\n")
            changes.append(f"  Added import: {REQUIRED_IMPORT}")
        else:
            # No imports found, add at top
            lines.insert(0, f"{REQUIRED_IMPORT}\n\n")
            changes.append(f"  Added import (no existing imports): {REQUIRED_IMPORT}")

        content = "".join(lines)

    if content != original:
        if not dry_run:
            backup_file(path)
            path.write_text(content, encoding="utf-8")
        return True, changes
    return False, ["  No changes needed"]


def get_target_files() -> List[Path]:
***REMOVED***Ambil daftar file Python yang punya referensi .env root."""
    # Import dari validate_env_migration
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    from validate_env_migration import scan_all
    findings, _ = scan_all()
    return [Path(f["abs_path"]) for f in findings if f["type"] == ".py"]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Auto-migrasi Python scripts yang load .env root",
    )
    parser.add_argument("--dry-run", action="store_true", default=True,
                        help="Preview perubahan tanpa apply (default)")
    parser.add_argument("--apply", action="store_true", help="Terapkan perubahan")
    parser.add_argument("--target", type=Path, help="Single file target")
    args = parser.parse_args()

    dry_run = not args.apply

    if dry_run:
        print("[migrate] DRY-RUN mode (tidak ada perubahan)")
    else:
        print(f"[migrate] APPLY mode. Backup dir: {BACKUP_DIR}")
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    if args.target:
        targets = [args.target]
    else:
        targets = get_target_files()

    # Skip self to avoid self-modification
    self_path = Path(__file__).resolve()
    targets = [t for t in targets if t.resolve() != self_path]

    print(f"[migrate] {len(targets)} files to process")

    total_changed = 0
    for path in targets:
        changed, changes = migrate_file(path, dry_run=dry_run)
        marker = "🔄" if changed else "  "
        print(f"\n{marker} {path.relative_to(REPO_ROOT)}")
        for c in changes:
            print(c)
        if changed:
            total_changed += 1

    print(f"\n[migrate] Summary: {total_changed}/{len(targets)} files changed")
    if dry_run and total_changed > 0:
        print("[migrate] Run with --apply to actually apply changes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
