#!/usr/bin/env python3
"""
scripts/export_ltm_snapshots.py — TASK-116 Epic 3 (116-L)
Rutinitas ekspor file memori ke storage/admin_data/ltm_snapshots/.

Mengikuti prinsip Storage Isolation (AGENTS.md §4):
- Code is Code, Data is Storage
- File LTM WAJIB di ltm_snapshots/, bukan di root / src

Fungsi:
1. Export semua memori dari PostgreSQL (mcp_knowledge.memories)
   per namespace ke file JSON terkompresi.
2. Bisa dijalankan manual atau via cron scheduler.
3. Rotasi otomatis: file lebih dari N hari dihapus.

Jalankan:
    cd /home/aseps/MCP
    /home/aseps/MCP/.venv/bin/python scripts/export_ltm_snapshots.py
    /home/aseps/MCP/.venv/bin/python scripts/export_ltm_snapshots.py --namespace puu:regulasi:pencari
    /home/aseps/MCP/.venv/bin/python scripts/export_ltm_snapshots.py --dry-run
"""

from __future__ import annotations

import os
import sys
import json
import gzip
import argparse
import asyncio
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import List, Optional

# Setup path
_MCP_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(_MCP_ROOT / "core" / "mcp-unified"))

from dotenv import load_dotenv
load_dotenv(str(_MCP_ROOT / "config" / "env" / ".env.core"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# ── Konfigurasi ──────────────────────────────────────────────────────────────
SNAPSHOT_DIR = _MCP_ROOT / "storage" / "admin_data" / "ltm_snapshots"
RETENTION_DAYS = int(os.getenv("LTM_SNAPSHOT_RETENTION_DAYS", "30"))
BATCH_SIZE = 500  # Baris per batch query


# ── Koneksi DB ────────────────────────────────────────────────────────────────

async def _get_conn():
    """Buka koneksi PostgreSQL menggunakan env vars."""
    import psycopg
    conn_str = (
        f"host={os.environ['POSTGRES_SERVER']} "
        f"port={os.environ.get('POSTGRES_PORT', '5433')} "
        f"dbname={os.environ['POSTGRES_DB']} "
        f"user={os.environ['POSTGRES_USER']} "
        f"password={os.environ['POSTGRES_PASSWORD']}"
    )
    return await psycopg.AsyncConnection.connect(conn_str)


# ── Export Functions ─────────────────────────────────────────────────────────

async def list_active_namespaces(conn) -> List[str]:
    """Ambil semua namespace aktif di tabel memories."""
    async with conn.cursor() as cur:
        await cur.execute(
            "SELECT DISTINCT namespace FROM memories ORDER BY namespace"
        )
        return [r[0] for r in await cur.fetchall()]


async def export_namespace(
    conn,
    namespace: str,
    dry_run: bool = False,
) -> Optional[Path]:
    """
    Export semua memori dari namespace tertentu ke file JSON.gz.

    File naming: {namespace_slug}_{timestamp}.json.gz
    Format file: JSONL (satu JSON per baris) untuk kemudahan streaming.

    Returns: Path ke file yang dibuat, atau None jika dry_run.
    """
    logger.info(f"[export] Namespace: {namespace}")

    async with conn.cursor() as cur:
        await cur.execute(
            """
            SELECT
                id::text, key, content, importance, memory_type,
                agent_id, metadata, created_at, updated_at
            FROM memories
            WHERE namespace = %s
            ORDER BY importance DESC, updated_at DESC
            """,
            (namespace,),
        )
        rows = await cur.fetchall()

    count = len(rows)
    logger.info(f"[export] {namespace}: {count} memories ditemukan")

    if dry_run:
        logger.info(f"[export] DRY RUN — skip write untuk {namespace}")
        return None

    if count == 0:
        logger.info(f"[export] Skip {namespace} (kosong)")
        return None

    # Buat file output
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    ns_slug = namespace.replace(":", "_").replace("/", "_")
    out_file = SNAPSHOT_DIR / f"{ns_slug}_{timestamp}.json.gz"

    # Tulis sebagai JSONL terkompresi
    export_meta = {
        "_meta": {
            "namespace": namespace,
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "total_records": count,
            "schema_version": "1.0",
            "task": "TASK-116-L",
        }
    }

    with gzip.open(out_file, "wt", encoding="utf-8") as f:
        # Tulis metadata header
        f.write(json.dumps(export_meta) + "\n")

        # Tulis setiap record
        for row in rows:
            meta_val = row[6]
            if isinstance(meta_val, dict):
                parsed_meta = meta_val
            elif isinstance(meta_val, str) and meta_val.strip():
                try:
                    parsed_meta = json.loads(meta_val)
                except Exception:
                    parsed_meta = {"raw": meta_val}
            else:
                parsed_meta = {}

            rec = {
                "id": row[0],
                "key": row[1],
                "content": row[2],
                "importance": float(row[3]) if row[3] else 0.5,
                "memory_type": row[4],
                "agent_id": row[5],
                "metadata": parsed_meta,
                "created_at": row[7].isoformat() if row[7] else None,
                "updated_at": row[8].isoformat() if row[8] else None,
            }
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    size_kb = out_file.stat().st_size / 1024
    logger.info(f"[export] ✅ {out_file.name} ({count} records, {size_kb:.1f} KB)")
    return out_file


def rotate_old_snapshots(retention_days: int = RETENTION_DAYS, dry_run: bool = False) -> int:
    """
    Hapus snapshot yang lebih tua dari `retention_days` hari.

    Returns: Jumlah file yang dihapus.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)
    deleted = 0

    for f in SNAPSHOT_DIR.glob("*.json.gz"):
        mtime = datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc)
        if mtime < cutoff:
            if dry_run:
                logger.info(f"[rotate] DRY RUN — would delete: {f.name}")
            else:
                f.unlink()
                logger.info(f"[rotate] Deleted: {f.name}")
            deleted += 1

    return deleted


async def generate_snapshot_index() -> Path:
    """
    Buat file index JSON yang merangkum semua snapshot yang tersedia.
    Berguna untuk dashboard monitoring.
    """
    index = {"generated_at": datetime.now(timezone.utc).isoformat(), "snapshots": []}

    for f in sorted(SNAPSHOT_DIR.glob("*.json.gz"), reverse=True):
        # Baca hanya baris pertama (metadata)
        try:
            with gzip.open(f, "rt", encoding="utf-8") as gz:
                first_line = gz.readline()
                meta = json.loads(first_line).get("_meta", {})
        except Exception:
            meta = {}

        index["snapshots"].append({
            "filename": f.name,
            "size_bytes": f.stat().st_size,
            "modified_at": datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc).isoformat(),
            "namespace": meta.get("namespace", "unknown"),
            "total_records": meta.get("total_records", 0),
        })

    index_file = SNAPSHOT_DIR / "snapshot_index.json"
    index_file.write_text(json.dumps(index, indent=2, ensure_ascii=False))
    logger.info(f"[index] {index_file.name} diperbarui ({len(index['snapshots'])} snapshots)")
    return index_file


# ── Main Entry Point ──────────────────────────────────────────────────────────

async def main(target_namespace: Optional[str] = None, dry_run: bool = False):
    """Jalankan rutinitas export lengkap."""
    logger.info("=" * 60)
    logger.info("TASK-116-L: LTM Snapshot Export")
    logger.info(f"  Snapshot dir: {SNAPSHOT_DIR}")
    logger.info(f"  Retention: {RETENTION_DAYS} hari")
    logger.info(f"  Dry run: {dry_run}")
    logger.info("=" * 60)

    conn = await _get_conn()
    try:
        # 1. Tentukan namespace yang akan di-export
        if target_namespace:
            namespaces = [target_namespace]
        else:
            namespaces = await list_active_namespaces(conn)

        # 2. Export per namespace
        exported_files = []
        for ns in namespaces:
            out = await export_namespace(conn, ns, dry_run=dry_run)
            if out:
                exported_files.append(out)

        # 3. Rotasi file lama
        deleted = rotate_old_snapshots(dry_run=dry_run)

        # 4. Update index
        if not dry_run:
            await generate_snapshot_index()

        logger.info("=" * 60)
        logger.info(f"[summary] Exported: {len(exported_files)}, Deleted (rotated): {deleted}")
        logger.info("=" * 60)

    finally:
        await conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="TASK-116-L: Export LTM snapshots")
    parser.add_argument("--namespace", "-n", help="Export namespace tertentu saja")
    parser.add_argument("--dry-run", action="store_true", help="Simulasi tanpa menulis file")
    args = parser.parse_args()

    asyncio.run(main(target_namespace=args.namespace, dry_run=args.dry_run))
