#!/usr/bin/env python3
"""Migrasi namespace memori secara terkendali (TASK-320 / Fase 4 A4).

Alat ini **tidak** dipakai untuk migrasi massal tanpa keputusan pemilik data.
Ia menyediakan tiga mode yang aman:

    plan   (default) : hitung dampak, tidak mengubah apa pun
    --apply          : pindahkan baris dalam satu transaksi + jejak audit per baris
    --rollback       : kembalikan baris yang tercatat pada tabel audit

Aturan yang ditegakkan:
    - namespace tujuan wajib `puu:*` atau `shared_*`, dan tidak boleh `default`;
    - migrasi memperbarui `memories` **dan** `memory_fts` (namespace ikut tersimpan di FTS);
    - setiap baris yang dipindahkan dicatat pada `memory_namespace_migration`
      (id, old_namespace, new_namespace, migrated_at, task_id) sehingga rollback presisi;
    - validasi pascamigrasi: jumlah baris total tidak berubah + `PRAGMA integrity_check`.

Usage:
    python3 scripts/maintenance/migrate_memory_namespace.py \\
        --from default --to puu:dokumen:verifikator
    python3 scripts/maintenance/migrate_memory_namespace.py \\
        --from default --to puu:dokumen:verifikator --apply
    python3 scripts/maintenance/migrate_memory_namespace.py --rollback --task-id TASK-320
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

PROJECT_ROOT = next(
    (
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "config" / "modular-servers.json").exists()
    ),
    Path(__file__).resolve().parents[2],
)
DEFAULT_DB = PROJECT_ROOT / "storage" / "admin_data" / "memory_v2.db"
DEFAULT_TASK_ID = "TASK-320"
ALLOWED_TARGET_PREFIXES = ("puu:", "shared_")
FORBIDDEN_TARGETS = {"default"}
AUDIT_TABLE = "memory_namespace_migration"
AUDIT_DDL = """
CREATE TABLE IF NOT EXISTS memory_namespace_migration (
    id TEXT PRIMARY KEY,
    old_namespace TEXT NOT NULL,
    new_namespace TEXT NOT NULL,
    migrated_at TEXT NOT NULL,
    task_id TEXT NOT NULL
)
"""


def _connect(db_path: Path) -> sqlite3.Connection:
    db_path = Path(db_path)
    if not db_path.is_file():
        raise FileNotFoundError(f"basis data tidak ditemukan: {db_path}")
    conn = sqlite3.connect(db_path, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def _validate_pair(source: str, target: str) -> None:
    if not source or not source.strip():
        raise ValueError("namespace sumber wajib diisi")
    if not target or not target.strip():
        raise ValueError("namespace tujuan wajib diisi")
    if source.strip() == target.strip():
        raise ValueError("namespace sumber dan tujuan tidak boleh sama")
    if target.strip().lower() in FORBIDDEN_TARGETS:
        raise ValueError("namespace 'default' dilarang menjadi tujuan migrasi")
    if not target.strip().startswith(ALLOWED_TARGET_PREFIXES):
        raise ValueError("namespace tujuan wajib berawalan 'puu:' atau 'shared_'")


def _count(conn: sqlite3.Connection, sql: str, params: Sequence[Any] = ()) -> int:
    return int(conn.execute(sql, params).fetchone()[0])


def plan(
    db_path: Path = DEFAULT_DB,
    source: str = "default",
    target: str = "puu:dokumen:verifikator",
    task_id: str = DEFAULT_TASK_ID,
) -> Dict[str, Any]:
    """Hitung dampak migrasi tanpa menulis apa pun."""
    _validate_pair(source, target)
    conn = _connect(db_path)
    try:
        eligible = _count(conn, "SELECT COUNT(*) FROM memories WHERE namespace = ?", (source,))
        fts_rows = _count(conn, "SELECT COUNT(*) FROM memory_fts WHERE namespace = ?", (source,))
        target_existing = _count(
            conn, "SELECT COUNT(*) FROM memories WHERE namespace = ?", (target,)
        )
        total = _count(conn, "SELECT COUNT(*) FROM memories")
        sample = [
            row[0]
            for row in conn.execute(
                "SELECT id FROM memories WHERE namespace = ? ORDER BY created_at LIMIT 3",
                (source,),
            )
        ]
        audit_exists = bool(
            conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (AUDIT_TABLE,)
            ).fetchone()
        )
    finally:
        conn.close()
    return {
        "mode": "plan",
        "database": str(db_path),
        "source": source,
        "target": target,
        "task_id": task_id,
        "eligible": eligible,
        "fts_rows": fts_rows,
        "target_existing": target_existing,
        "total_memories": total,
        "sample_ids": sample,
        "audit_table_exists": audit_exists,
        "fts_consistent": eligible == fts_rows,
    }


def apply(
    db_path: Path = DEFAULT_DB,
    source: str = "default",
    target: str = "puu:dokumen:verifikator",
    task_id: str = DEFAULT_TASK_ID,
) -> Dict[str, Any]:
    """Pindahkan baris dalam satu transaksi + audit per baris + validasi."""
    _validate_pair(source, target)
    conn = _connect(db_path)
    sekarang = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(AUDIT_DDL)
        total_before = _count(conn, "SELECT COUNT(*) FROM memories")
        conn.execute(
            f"INSERT OR IGNORE INTO {AUDIT_TABLE} "
            "(id, old_namespace, new_namespace, migrated_at, task_id) "
            "SELECT id, namespace, ?, ?, ? FROM memories WHERE namespace = ?",
            (target, sekarang, task_id, source),
        )
        moved = conn.execute(
            "UPDATE memories SET namespace = ?, updated_at = ? WHERE namespace = ?",
            (target, sekarang, source),
        ).rowcount
        punya_fts = bool(
            conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='memory_fts'"
            ).fetchone()
        )
        fts_moved = (
            conn.execute(
                "UPDATE memory_fts SET namespace = ? WHERE namespace = ?", (target, source)
            ).rowcount
            if punya_fts
            else 0
        )
        total_after = _count(conn, "SELECT COUNT(*) FROM memories")
        integrity = str(conn.execute("PRAGMA integrity_check").fetchone()[0])
        target_after = _count(conn, "SELECT COUNT(*) FROM memories WHERE namespace = ?", (target,))
        sisa_sumber = _count(conn, "SELECT COUNT(*) FROM memories WHERE namespace = ?", (source,))
        audit_rows = _count(conn, f"SELECT COUNT(*) FROM {AUDIT_TABLE} WHERE task_id = ?", (task_id,))
        if total_before != total_after:
            raise RuntimeError(
                f"jumlah baris berubah ({total_before} -> {total_after}); transaksi dibatalkan"
            )
        if integrity != "ok":
            raise RuntimeError(f"integrity_check gagal: {integrity}")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return {
        "mode": "apply",
        "database": str(db_path),
        "source": source,
        "target": target,
        "task_id": task_id,
        "moved": moved,
        "fts_moved": fts_moved,
        "audit_rows": audit_rows,
        "remaining_source": sisa_sumber,
        "target_after": target_after,
        "total_before": total_before,
        "total_after": total_after,
        "integrity": integrity,
    }


def rollback(
    db_path: Path = DEFAULT_DB,
    task_id: str = DEFAULT_TASK_ID,
    target: Optional[str] = None,
) -> Dict[str, Any]:
    """Kembalikan baris ke namespace asal berdasarkan tabel audit."""
    conn = _connect(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        ada = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (AUDIT_TABLE,)
        ).fetchone()
        if not ada:
            raise RuntimeError("tabel audit tidak ada; tidak ada yang bisa di-rollback")
        query = f"SELECT id, old_namespace, new_namespace FROM {AUDIT_TABLE} WHERE task_id = ?"
        params: list = [task_id]
        if target:
            query += " AND new_namespace = ?"
            params.append(target)
        rows = conn.execute(query, params).fetchall()
        restored = 0
        fts_restored = 0
        punya_fts = bool(
            conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='memory_fts'"
            ).fetchone()
        )
        for row in rows:
            restored += conn.execute(
                "UPDATE memories SET namespace = ?, updated_at = ? WHERE id = ?",
                (row["old_namespace"], datetime.now(timezone.utc).isoformat(timespec="seconds"), row["id"]),
            ).rowcount
            if punya_fts:
                fts_restored += conn.execute(
                    "UPDATE memory_fts SET namespace = ? WHERE memory_id = ?",
                    (row["old_namespace"], row["id"]),
                ).rowcount
        conn.execute(f"DELETE FROM {AUDIT_TABLE} WHERE task_id = ?", (task_id,))
        integrity = str(conn.execute("PRAGMA integrity_check").fetchone()[0])
        if integrity != "ok":
            raise RuntimeError(f"integrity_check gagal setelah rollback: {integrity}")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return {
        "mode": "rollback",
        "database": str(db_path),
        "task_id": task_id,
        "restored": restored,
        "fts_restored": fts_restored,
        "integrity": integrity,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Migrasi namespace memori: dry-run (default), --apply, atau --rollback."
    )
    parser.add_argument("--db", default=str(DEFAULT_DB), help="path memory_v2.db")
    parser.add_argument("--from", dest="source", default="default", help="namespace sumber")
    parser.add_argument(
        "--to", dest="target", default="puu:dokumen:verifikator", help="namespace tujuan"
    )
    parser.add_argument("--task-id", default=DEFAULT_TASK_ID, help="id task untuk jejak audit")
    parser.add_argument("--apply", action="store_true", help="jalankan migrasi (default: dry-run)")
    parser.add_argument("--rollback", action="store_true", help="batalkan migrasi via tabel audit")
    parser.add_argument("--json", action="store_true", help="keluarkan JSON")
    args = parser.parse_args(argv)

    try:
        if args.rollback:
            hasil = rollback(Path(args.db), task_id=args.task_id, target=args.target)
        elif args.apply:
            hasil = apply(Path(args.db), args.source, args.target, task_id=args.task_id)
        else:
            hasil = plan(Path(args.db), args.source, args.target, task_id=args.task_id)
    except (FileNotFoundError, ValueError, RuntimeError, sqlite3.Error) as exc:
        print(f"GAGAL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(hasil, indent=2, ensure_ascii=False))
        return 0

    if hasil["mode"] == "plan":
        print(
            f"DRY-RUN {hasil['source']} -> {hasil['target']}: {hasil['eligible']} baris "
            f"(FTS {hasil['fts_rows']}), target saat ini {hasil['target_existing']}, "
            f"total memories {hasil['total_memories']}, FTS konsisten={hasil['fts_consistent']}"
        )
        print("Tidak ada perubahan ditulis. Jalankan dengan --apply untuk mengeksekusi.")
    elif hasil["mode"] == "apply":
        print(
            f"APPLIED {hasil['source']} -> {hasil['target']}: dipindah {hasil['moved']} baris "
            f"(FTS {hasil['fts_moved']}), sisa sumber {hasil['remaining_source']}, "
            f"target kini {hasil['target_after']}, total {hasil['total_before']}→{hasil['total_after']}, "
            f"integrity={hasil['integrity']}, audit={hasil['audit_rows']}"
        )
    else:
        print(
            f"ROLLBACK {hasil['task_id']}: dikembalikan {hasil['restored']} baris "
            f"(FTS {hasil['fts_restored']}), integrity={hasil['integrity']}"
        )
    return 0


if __name__ == "__main__":  # pragma: no cover - entrypoint CLI
    raise SystemExit(main())
