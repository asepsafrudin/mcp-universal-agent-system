#!/usr/bin/env python3
"""scripts/ops/repair_knowledge_index_schema.py — Perbaiki drift skema knowledge index.

Latar belakang: `storage/admin_data/knowledge_v2.db` menyimpan tabel
`knowledge_chunks` versi lama (tanpa kolom `char_count`/`embedding`, `id` TEXT),
sehingga tool `knowledge_stats`/`knowledge_search` gagal dengan
`sqlite3.OperationalError: no such column: char_count`. `CREATE TABLE IF NOT
EXISTS` tidak menambah kolom, jadi drift tidak pernah sembuh sendiri.

Skrip ini mengikuti norma operasi destruktif fail-closed workspace:

- **Dry-run sebagai default**: perubahan hanya dengan `--apply`.
- **Backup + checksum lebih dulu**: berkas DB (beserta `-wal`/`-shm`) disalin ke
  `storage/backups/knowledge-index/` dan diverifikasi SHA256-nya.
- **Manifest ditulis sebelum aksi** ke `storage/reports/`, lalu diperbarui
  dengan hasil akhir.
- **Abort** bila daftar tabel proteksi kosong, DB tidak ada, `integrity_check`
  tidak `ok`, atau verifikasi backup tidak cocok.
- **Tanpa penghapusan data**: tabel legacy di-rename menjadi
  `<tabel>_legacy_<stamp>` di dalam DB oleh `init_database()`.

Contoh:
    python3 scripts/ops/repair_knowledge_index_schema.py            # dry-run
    python3 scripts/ops/repair_knowledge_index_schema.py --apply    # jalankan
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from servers.knowledge.tools import database  # noqa: E402

PROTECTED_TABLES = ("knowledge_chunks", "indexed_files")
CANONICAL_COLUMNS = {
    "knowledge_chunks": database.CHUNK_REQUIRED_COLUMNS,
    "indexed_files": database.INDEXED_FILE_REQUIRED_COLUMNS,
}


def sha256_file(path: Path) -> str:
    """Hitung SHA256 sebuah berkas."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def inspect_schema(db_path: Path) -> Dict[str, Any]:
    """Baca struktur tabel knowledge dan hitung barisnya."""
    report: Dict[str, Any] = {"path": str(db_path), "exists": db_path.exists()}
    if not db_path.exists():
        return report

    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        tables = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            )
        ]
        report["tables"] = tables
        report["legacy_tables"] = sorted(t for t in tables if "_legacy_" in t)
        report["schema"] = {}
        report["row_counts"] = {}
        for table in PROTECTED_TABLES:
            if table not in tables:
                report["schema"][table] = None
                report["row_counts"][table] = 0
                continue
            columns = database._table_columns(conn, table)
            report["schema"][table] = {
                name: meta["type"] for name, meta in columns.items()
            }
            report["row_counts"][table] = conn.execute(
                f'SELECT COUNT(*) FROM "{table}"'
            ).fetchone()[0]
        report["integrity_check"] = conn.execute("PRAGMA integrity_check").fetchone()[0]
        report["incompatible"] = [
            table
            for table, required in CANONICAL_COLUMNS.items()
            if table in tables
            and not database._is_schema_compatible(conn, table, required)
        ]
    return report


def backup_database(db_path: Path, backup_dir: Path, stamp: str) -> Dict[str, Any]:
    """Salin DB + sidecar WAL/SHM lalu verifikasi checksum (fail-closed)."""
    backup_dir.mkdir(parents=True, exist_ok=True)
    target = backup_dir / f"{db_path.name}.{stamp}.bak"
    shutil.copy2(db_path, target)
    source_sha = sha256_file(db_path)
    target_sha = sha256_file(target)
    if source_sha != target_sha:
        raise RuntimeError(
            f"verifikasi backup gagal: {source_sha[:12]} != {target_sha[:12]}"
        )

    sidecars: List[Dict[str, str]] = []
    for suffix in ("-wal", "-shm"):
        candidate = Path(f"{db_path}{suffix}")
        if not candidate.exists():
            continue
        destination = backup_dir / f"{candidate.name}.{stamp}.bak"
        shutil.copy2(candidate, destination)
        sidecars.append({"path": str(destination), "sha256": sha256_file(destination)})

    return {
        "path": str(target),
        "sha256": target_sha,
        "bytes": target.stat().st_size,
        "sidecars": sidecars,
    }


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Perbaiki drift skema knowledge index (dry-run default)."
    )
    parser.add_argument(
        "--db-path", default=str(database.DB_PATH), help="Lokasi berkas knowledge DB"
    )
    parser.add_argument(
        "--backup-dir",
        default=str(REPO_ROOT / "storage" / "backups" / "knowledge-index"),
        help="Direktori backup DB sebelum perbaikan",
    )
    parser.add_argument(
        "--manifest-dir",
        default=str(REPO_ROOT / "storage" / "reports"),
        help="Direktori manifest audit",
    )
    parser.add_argument(
        "--apply", action="store_true", help="Terapkan perbaikan (default dry-run)"
    )
    args = parser.parse_args(argv)

    db_path = Path(args.db_path)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    manifest_dir = Path(args.manifest_dir)
    manifest_path = manifest_dir / f"knowledge-index-schema-repair-{stamp}.json"

    print("=" * 68)
    print("Repair Knowledge Index Schema — fail-closed")
    print("=" * 68)
    print(f"[*] DB path       : {db_path}")
    print(f"[*] Mode          : {'APPLY' if args.apply else 'DRY-RUN'}")
    print(f"[*] Tabel proteksi: {', '.join(PROTECTED_TABLES)}")

    # Guard 1: daftar proteksi wajib non-kosong (fail-closed).
    if not PROTECTED_TABLES:
        print("[!] FATAL: daftar tabel proteksi kosong — abort (fail-closed).")
        return 2

    # Guard 2: berkas DB wajib ada.
    if not db_path.exists():
        print(f"[!] FATAL: berkas DB tidak ditemukan: {db_path}")
        return 2

    before = inspect_schema(db_path)
    print(f"[*] integrity_check: {before['integrity_check']}")
    for table, columns in before["schema"].items():
        print(f"[*] {table}: {columns}")
    print(f"[*] Baris         : {before['row_counts']}")

    # Guard 3: integritas berkas wajib sehat.
    if before["integrity_check"] != "ok":
        print("[!] FATAL: integrity_check tidak 'ok' — abort.")
        return 2

    if not before["incompatible"]:
        print("[✓] Skema sudah kanonik. Tidak ada perbaikan diperlukan.")
        return 0

    print(f"[!] Tabel tidak kompatibel: {', '.join(before['incompatible'])}")

    backup_info = None
    if args.apply:
        backup_info = backup_database(db_path, Path(args.backup_dir), stamp)
        print(f"[✓] Backup        : {backup_info['path']}")
        print(f"[✓] Backup SHA256 : {backup_info['sha256']}")

    manifest: Dict[str, Any] = {
        "state": "prepared" if args.apply else "dry-run",
        "timestamp": stamp,
        "db_path": str(db_path),
        "protected_tables": list(PROTECTED_TABLES),
        "canonical_columns": {k: list(v) for k, v in CANONICAL_COLUMNS.items()},
        "incompatible_tables": before["incompatible"],
        "before": before,
        "backup": backup_info,
        "action": "init_database() -> karantina tabel legacy via rename",
    }
    manifest_dir.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"[✓] Manifest awal : {manifest_path}")

    if not args.apply:
        print("[i] Dry-run selesai. Jalankan ulang dengan --apply untuk menerapkan.")
        return 0

    # Aksi: init_database() me-rename tabel legacy lalu membuat skema kanonik.
    database.init_database()

    after = inspect_schema(db_path)
    manifest["state"] = "completed"
    manifest["after"] = after
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print("[*] Struktur setelah perbaikan:")
    for table, columns in after["schema"].items():
        print(f"    {table}: {columns}")
    print(f"[*] Baris         : {after['row_counts']}")
    print(f"[*] Tabel legacy  : {after['legacy_tables'] or '-'}")

    missing = [
        table
        for table, required in CANONICAL_COLUMNS.items()
        if not after["schema"].get(table)
        or not set(required).issubset(after["schema"][table])
    ]
    if missing or after["incompatible"]:
        print(f"[!] GAGAL: skema belum kanonik untuk {missing or after['incompatible']}")
        return 1

    print(f"[✓] Manifest final: {manifest_path}")
    print("[✓] Skema knowledge index kanonik dan siap dipakai.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
