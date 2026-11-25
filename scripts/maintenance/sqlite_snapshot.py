#!/usr/bin/env python3
"""Snapshot konsisten dan verifikasi restore untuk storage SQLite (Fase 4).

Snapshot memakai API `sqlite3.Connection.backup` sehingga berkas sumber dibaca
konsisten tanpa menghentikan layanan dan tanpa menulis ke basis data sumber.
Artefak disimpan di `storage/backups/sqlite/<storage_id>/` beserta manifest
SHA-256, jumlah tabel, dan jumlah baris.

Uji restore **hanya** menulis ke direktori sementara dengan akhiran
`_restore_test.db`; tidak pernah menimpa berkas produksi.

Prosedur ini on-demand: tidak menambah cron, port, layanan, atau dependensi.

Usage:
    python3 scripts/maintenance/sqlite_snapshot.py --list
    python3 scripts/maintenance/sqlite_snapshot.py --all --keep 14
    python3 scripts/maintenance/sqlite_snapshot.py --storage memory_v2
    python3 scripts/maintenance/sqlite_snapshot.py --dry-run --all
    python3 scripts/maintenance/sqlite_snapshot.py \
        --restore-verify storage/backups/sqlite/memory_v2/memory_v2_<ts>.db.gz
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

ROOT = next(
    (
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "config" / "modular-servers.json").exists()
    ),
    Path(__file__).resolve().parents[2],
)
if str(ROOT) not in sys.path:  # pragma: no cover - import path bootstrap
    sys.path.insert(0, str(ROOT))

from scripts.ops.audit_data_ownership import (  # noqa: E402
    STORAGE_REGISTRY,
    StorageRecord,
    _effective_path,
)

SNAPSHOT_ROOT_REL = "storage/backups/sqlite"
RESTORE_DIR_REL = "storage/temp/restore_test"
DEFAULT_KEEP = 14


def select_targets(
    registry: Sequence[StorageRecord] = STORAGE_REGISTRY,
    include_artifacts: bool = False,
) -> Tuple[StorageRecord, ...]:
    """Pilih storage SQLite yang layak di-snapshot (default: runtime saja)."""
    kinds = {"runtime"}
    if include_artifacts:
        kinds.add("artifact")
    return tuple(
        record
        for record in registry
        if record.engine == "sqlite" and record.kind in kinds
    )


def _now_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _table_names(conn: sqlite3.Connection) -> List[str]:
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    return [str(row[0]) for row in rows]


def _row_counts(conn: sqlite3.Connection, tables: Sequence[str]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for table in tables:
        try:
            counts[table] = int(
                conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            )
        except sqlite3.Error:
            # Tabel virtual (mis. vec0/fts5) bisa butuh ekstensi; lewati dengan aman.
            continue
    return counts


def snapshot_storage(
    source: Path,
    storage_id: str,
    backup_root: Path,
    timestamp: Optional[str] = None,
) -> Dict[str, Any]:
    """Buat snapshot gzip konsisten + manifest untuk satu basis data SQLite."""
    source = Path(source)
    if not source.exists():
        return {
            "ok": False,
            "status": "missing",
            "storage_id": storage_id,
            "source": str(source),
            "reason": "berkas sumber tidak ada",
        }
    source_bytes = source.stat().st_size
    if source_bytes == 0:
        return {
            "ok": True,
            "status": "skipped",
            "storage_id": storage_id,
            "source": str(source),
            "reason": "berkas kosong",
        }

    directory = Path(backup_root) / storage_id
    directory.mkdir(parents=True, exist_ok=True)
    stamp = timestamp or _now_stamp()
    target = directory / f"{storage_id}_{stamp}.db.gz"
    manifest_path = directory / f"{storage_id}_{stamp}.json"

    workspace = Path(tempfile.mkdtemp(dir=str(directory), prefix=".tmp-"))
    try:
        plain = workspace / f"{storage_id}.db"
        reader = sqlite3.connect(f"file:{source}?mode=ro", uri=True, timeout=5)
        writer = sqlite3.connect(plain)
        try:
            with writer:
                reader.backup(writer)
        finally:
            reader.close()
            writer.close()

        check = sqlite3.connect(f"file:{plain}?mode=ro", uri=True, timeout=5)
        try:
            integrity = str(check.execute("PRAGMA integrity_check").fetchone()[0])
            tables = _table_names(check)
            rows = _row_counts(check, tables)
        finally:
            check.close()
        if integrity != "ok":
            return {
                "ok": False,
                "status": "integrity_failed",
                "storage_id": storage_id,
                "source": str(source),
                "reason": integrity[:200],
            }

        with open(plain, "rb") as reader_fp, gzip.open(target, "wb", compresslevel=6) as out:
            shutil.copyfileobj(reader_fp, out)
    finally:
        shutil.rmtree(workspace, ignore_errors=True)

    manifest = {
        "storage_id": storage_id,
        "source": str(source),
        "snapshot": str(target),
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_bytes": source_bytes,
        "snapshot_bytes": target.stat().st_size,
        "sha256": _sha256(target),
        "integrity": integrity,
        "tables": len(tables),
        "table_names": tables,
        "rows": rows,
        "procedure": "sqlite3.Connection.backup (konsisten, tanpa menghentikan layanan)",
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return {
        "ok": True,
        "status": "created",
        "storage_id": storage_id,
        "source": str(source),
        "snapshot": str(target),
        "manifest": str(manifest_path),
        "sha256": manifest["sha256"],
        "tables": len(tables),
        "rows": rows,
        "source_bytes": source_bytes,
        "snapshot_bytes": manifest["snapshot_bytes"],
    }


def prune_snapshots(directory: Path, keep: int = DEFAULT_KEEP) -> List[Path]:
    """Sisakan `keep` snapshot terbaru; hapus sisanya beserta manifest pasangannya."""
    if keep <= 0:
        raise ValueError("keep harus bilangan bulat positif")
    directory = Path(directory)
    if not directory.is_dir():
        return []
    snapshots = sorted(directory.glob("*.db.gz"), key=lambda path: path.name, reverse=True)
    removed: List[Path] = []
    for stale in snapshots[keep:]:
        stale.unlink()
        removed.append(stale)
        sidecar = stale.with_name(stale.name[: -len(".db.gz")] + ".json")
        if sidecar.exists():
            sidecar.unlink()
            removed.append(sidecar)
    return removed


def restore_verify(
    snapshot_path: Path, target_dir: Path = ROOT / RESTORE_DIR_REL
) -> Dict[str, Any]:
    """Uji restore ke berkas sementara `*_restore_test.db`, bukan ke produksi."""
    snapshot_path = Path(snapshot_path)
    if not snapshot_path.exists():
        return {
            "ok": False,
            "reason": "snapshot_tidak_ada",
            "snapshot": str(snapshot_path),
        }

    target_dir = Path(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    stem = snapshot_path.name[: -len(".db.gz")] if snapshot_path.name.endswith(".db.gz") else snapshot_path.stem
    restored = target_dir / f"{stem}_restore_test.db"

    try:
        with gzip.open(snapshot_path, "rb") as reader, open(restored, "wb") as writer:
            shutil.copyfileobj(reader, writer)
    except (OSError, EOFError):
        if restored.exists():
            restored.unlink()
        return {
            "ok": False,
            "reason": "gzip_atau_io_gagal",
            "snapshot": str(snapshot_path),
        }

    try:
        conn = sqlite3.connect(f"file:{restored}?mode=ro", uri=True, timeout=5)
        try:
            integrity = str(conn.execute("PRAGMA integrity_check").fetchone()[0])
            tables = _table_names(conn)
            rows = _row_counts(conn, tables)
        finally:
            conn.close()
    except sqlite3.Error as exc:
        return {
            "ok": False,
            "reason": "sqlite_tidak_terbaca",
            "snapshot": str(snapshot_path),
            "detail": type(exc).__name__,
        }
    if integrity != "ok":
        return {
            "ok": False,
            "reason": "integrity_gagal",
            "snapshot": str(snapshot_path),
            "restored": str(restored),
            "integrity": integrity[:200],
        }
    return {
        "ok": True,
        "reason": None,
        "snapshot": str(snapshot_path),
        "restored": str(restored),
        "integrity": integrity,
        "tables": len(tables),
        "rows": rows,
    }


def _load_environment() -> None:
    """Muat env resmi agar path/DSN mengikuti loader kanonik (bila tersedia)."""
    try:
        from scripts.load_env import load_env

        load_env(verbose=False)
    except Exception:  # pragma: no cover - loader opsional
        return None


def _print_result(result: Dict[str, Any]) -> None:
    if result.get("ok"):
        if result.get("status") == "created":
            print(
                f"OK   {result['storage_id']:26} {result['source_bytes'] / 1024:.0f}K -> "
                f"{result['snapshot_bytes'] / 1024:.0f}K  {result['snapshot']}"
            )
        elif result.get("status") == "skipped":
            print(f"SKIP {result['storage_id']:26} {result['reason']}")
        else:
            print(f"OK   {result.get('storage_id', '-'):26} {result.get('reason') or ''}")
    else:
        print(
            f"FAIL {result.get('storage_id', '-'):26} "
            f"{result.get('reason') or result.get('status') or 'gagal'}"
        )


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Snapshot konsisten dan verifikasi restore storage SQLite (Fase 4)."
    )
    parser.add_argument("--list", action="store_true", help="tampilkan target yang layak")
    parser.add_argument(
        "--storage",
        action="append",
        default=[],
        metavar="ID",
        help="storage_id yang di-snapshot (boleh berulang)",
    )
    parser.add_argument("--all", action="store_true", help="snapshot semua storage runtime SQLite")
    parser.add_argument(
        "--include-artifacts",
        action="store_true",
        help="ikutkan storage berjenis artefak pada --all",
    )
    parser.add_argument("--keep", type=int, default=DEFAULT_KEEP, help="jumlah snapshot disimpan")
    parser.add_argument("--dry-run", action="store_true", help="tampilkan rencana tanpa menulis")
    parser.add_argument("--backup-root", default=str(ROOT / SNAPSHOT_ROOT_REL))
    parser.add_argument("--restore-verify", metavar="SNAPSHOT", help="uji restore snapshot ini")
    parser.add_argument("--restore-dir", default=str(ROOT / RESTORE_DIR_REL))
    parser.add_argument("--json", action="store_true", help="keluarkan JSON")
    args = parser.parse_args(argv)

    _load_environment()

    if args.restore_verify:
        result = restore_verify(Path(args.restore_verify), Path(args.restore_dir))
        if args.json:
            print(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            _print_result(result)
            if result.get("ok"):
                print(f"     berkas uji: {result['restored']}")
                print(f"     integrity : {result['integrity']}")
        return 0 if result.get("ok") else 1

    candidates = select_targets(STORAGE_REGISTRY, include_artifacts=args.include_artifacts)
    if args.storage:
        wanted = set(args.storage)
        candidates = tuple(record for record in candidates if record.storage_id in wanted)
        unknown = wanted - {record.storage_id for record in candidates}
        if unknown:
            print(
                "storage tidak dikenal atau bukan SQLite runtime: " + ", ".join(sorted(unknown)),
                file=sys.stderr,
            )
            return 2
    elif not args.all and not args.list:
        parser.error("pilih --all, --storage ID, --list, atau --restore-verify")

    if args.list:
        payload = [
            {
                "storage_id": record.storage_id,
                "owner_server": record.owner_server,
                "path": str(_effective_path(record, ROOT, os.environ) or "(tidak ada)"),
                "backup_coverage": record.backup_coverage,
                "retention_days": record.retention_days,
            }
            for record in candidates
        ]
        if args.json:
            print(json.dumps(payload, indent=2, ensure_ascii=False))
        else:
            for item in payload:
                print(
                    f"{item['storage_id']:26} {item['owner_server']:10} "
                    f"{item['backup_coverage']:10} {item['path']}"
                )
        return 0

    results: List[Dict[str, Any]] = []
    for record in candidates:
        source = _effective_path(record, ROOT, os.environ)
        if source is None:
            results.append(
                {
                    "ok": False,
                    "status": "missing",
                    "storage_id": record.storage_id,
                    "reason": "path tidak dapat ditentukan",
                }
            )
            continue
        if args.dry_run:
            results.append(
                {
                    "ok": True,
                    "status": "dry_run",
                    "storage_id": record.storage_id,
                    "source": str(source),
                }
            )
            continue
        result = snapshot_storage(source, record.storage_id, Path(args.backup_root))
        if result.get("status") == "created":
            removed = prune_snapshots(
                Path(args.backup_root) / record.storage_id, keep=args.keep
            )
            result["pruned"] = [path.name for path in removed]
        results.append(result)

    if args.json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
    else:
        for result in results:
            _print_result(result)

    return 0 if all(result.get("ok") for result in results) else 1


if __name__ == "__main__":  # pragma: no cover - entrypoint CLI
    raise SystemExit(main())
