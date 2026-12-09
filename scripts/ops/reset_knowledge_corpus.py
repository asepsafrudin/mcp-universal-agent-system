#!/usr/bin/env python3
"""Reset satu korpus knowledge dengan pengaman fail-closed (TASK-353 Fase B).

Dipakai ketika chunk lama **tidak mungkin** dimurnikan lewat
``prune_deleted_files()`` karena berkasnya masih ada di disk (mis. artefak build
``.next`` yang kini dikecualikan pemindaian). Alur resmi: snapshot -> reset ->
reindex lewat runner ops.

Kontrak keselamatan (.clinerules §2.8):
- **dry-run default** (``--apply`` wajib untuk mutasi);
- **wajib snapshot** SQLite segar dengan ``integrity == "ok"`` dan ``sha256`` yang
  cocok (dibuktikan sebelum aksi);
- manifest ditulis **lebih dulu** ke ``storage/reports/``;
- abort bila korpus kosong (``EMPTY_TARGET``) atau namespace tidak terdaftar;
- verifikasi pasca-aksi: sisa chunk == 0 **dan** jumlah terhapus == jumlah di manifest.

Pemakaian:
    python3 scripts/ops/reset_knowledge_corpus.py --project puu:sipdades:app
    python3 scripts/ops/reset_knowledge_corpus.py --project puu:sipdades:app --apply
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import sys

BASE = Path(__file__).resolve().parents[2]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from servers.knowledge import namespace as kb_namespace  # noqa: E402
from servers.knowledge.tools.database import (  # noqa: E402
    DB_PATH,
    forget_project,
    get_stats,
)

REPORT_DIR = BASE / "storage" / "reports"
DEFAULT_SNAPSHOT_DIR = BASE / "storage" / "backups" / "sqlite" / "knowledge_v2"
DEFAULT_MAX_SNAPSHOT_AGE_HOURS = 6.0


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def latest_snapshot(
    snapshot_dir: Path,
    db_path: str,
    max_age_hours: float,
    verify_sha: bool = True,
) -> Dict[str, Any]:
    """Snapshot terbaru yang lolos verifikasi, atau ``{error_code, ...}``."""
    directory = Path(snapshot_dir)
    if not directory.is_dir():
        return {"error_code": "SNAPSHOT_REQUIRED", "error": f"direktori snapshot tidak ada: {directory}"}

    kandidat: List[Path] = sorted(
        directory.glob("*.db.gz"), key=lambda p: p.stat().st_mtime, reverse=True
    )
    if not kandidat:
        return {"error_code": "SNAPSHOT_REQUIRED", "error": "belum ada snapshot .db.gz"}

    snapshot = kandidat[0]
    manifest_path = snapshot.with_suffix("").with_suffix(".json")
    if not manifest_path.exists():
        return {
            "error_code": "SNAPSHOT_MANIFEST_MISSING",
            "error": f"manifest snapshot tidak ada: {manifest_path.name}",
        }
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"error_code": "SNAPSHOT_MANIFEST_INVALID", "error": str(exc)}

    if str(manifest.get("integrity", "")).lower() != "ok":
        return {
            "error_code": "SNAPSHOT_INTEGRITY_FAILED",
            "error": f"integritas snapshot bukan 'ok': {manifest.get('integrity')!r}",
        }

    source = str(manifest.get("source") or "")
    if source and str(Path(source).resolve()) != str(Path(db_path).resolve()):
        return {
            "error_code": "SNAPSHOT_SOURCE_MISMATCH",
            "error": f"snapshot berasal dari {source}, bukan {db_path}",
        }

    chunks = int((manifest.get("rows") or {}).get("knowledge_chunks") or 0)
    if chunks <= 0:
        return {
            "error_code": "SNAPSHOT_EMPTY",
            "error": "snapshot tidak memuat chunk (tidak layak jadi dasar reset)",
        }

    age_hours = (_now().timestamp() - snapshot.stat().st_mtime) / 3600
    if age_hours > max_age_hours:
        return {
            "error_code": "SNAPSHOT_STALE",
            "error": f"snapshot berumur {age_hours:.1f} jam (> {max_age_hours:g} jam)",
        }

    expected_sha = str(manifest.get("sha256") or "")
    actual_sha = _sha256(snapshot) if verify_sha else None
    if verify_sha and expected_sha and actual_sha != expected_sha:
        return {
            "error_code": "SNAPSHOT_SHA_MISMATCH",
            "error": "sha256 snapshot tidak cocok dengan manifest",
        }

    return {
        "snapshot": str(snapshot),
        "manifest": str(manifest_path),
        "integrity": "ok",
        "sha256": actual_sha or expected_sha,
        "chunks_di_snapshot": chunks,
        "age_hours": round(age_hours, 2),
    }


def reset_corpus(
    project: str,
    apply: bool = False,
    snapshot_dir: Optional[Path] = None,
    manifest_dir: Optional[Path] = None,
    db_path: Optional[str] = None,
    run_id: Optional[str] = None,
    max_snapshot_age_hours: float = DEFAULT_MAX_SNAPSHOT_AGE_HOURS,
    verify_sha: bool = True,
) -> Dict[str, Any]:
    """Hapus seluruh chunk satu korpus, dengan pengaman berlapis."""
    base: Dict[str, Any] = {
        "project": project,
        "apply": bool(apply),
        "run_id": run_id or time.strftime("%Y%m%d-%H%M%S"),
        "database": db_path or DB_PATH,
    }

    try:
        clean = kb_namespace.validate_project(project)
    except kb_namespace.NamespaceError as exc:
        return {**base, "success": False, "error": str(exc), "error_code": exc.code}

    if not (kb_namespace.is_registered(clean) or kb_namespace.is_test(clean)):
        return {
            **base,
            "success": False,
            "error": "namespace tidak terdaftar di manifest",
            "error_code": "UNREGISTERED_PROJECT",
        }

    # Fail-closed: korpus kosong tidak boleh "direset" (tidak ada dasar pembanding).
    stats = get_stats(clean)
    expected_chunks = int(stats.get("chunk_count") or 0)
    expected_files = int(stats.get("file_count") or 0)
    if expected_chunks <= 0:
        return {
            **base,
            "success": False,
            "error": "korpus kosong; reset dibatalkan",
            "error_code": "EMPTY_TARGET",
            "chunk_count": expected_chunks,
        }

    snapshot_info = latest_snapshot(
        Path(snapshot_dir) if snapshot_dir else DEFAULT_SNAPSHOT_DIR,
        base["database"],
        max_snapshot_age_hours,
        verify_sha=verify_sha,
    )
    if snapshot_info.get("error_code"):
        return {**base, "success": False, **snapshot_info}

    manifest: Dict[str, Any] = {
        **base,
        "created_at": _now().isoformat(timespec="seconds"),
        "snapshot": snapshot_info,
        "expected_chunks": expected_chunks,
        "expected_files": expected_files,
        "embedded_chunks": int(stats.get("embedded_chunks") or 0),
    }

    directory = Path(manifest_dir) if manifest_dir else REPORT_DIR
    directory.mkdir(parents=True, exist_ok=True)
    safe_project = re.sub(r"[^A-Za-z0-9._-]+", "_", clean)
    manifest_path = directory / f"knowledge-reset-{manifest['run_id']}-{safe_project}.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path)

    if not apply:
        return {**manifest, "success": True, "dry_run": True, "deleted_chunks": 0}

    result = forget_project(clean)
    after = get_stats(clean)
    remaining_chunks = int(after.get("chunk_count") or 0)
    remaining_files = int(after.get("file_count") or 0)
    deleted_chunks = int(result.get("deleted_chunks") or 0)

    verified = (
        remaining_chunks == 0
        and remaining_files == 0
        and deleted_chunks == expected_chunks
    )
    return {
        **manifest,
        "success": verified,
        "dry_run": False,
        "deleted_chunks": deleted_chunks,
        "deleted_files": int(result.get("deleted_files") or 0),
        "remaining_chunks": remaining_chunks,
        "remaining_files": remaining_files,
        "verified": verified,
        "error_code": None if verified else "VERIFY_MISMATCH",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", action="append", required=True, help="namespace korpus (boleh berulang)")
    parser.add_argument("--apply", action="store_true", help="eksekusi penghapusan (default dry-run)")
    parser.add_argument("--snapshot-dir", default=str(DEFAULT_SNAPSHOT_DIR))
    parser.add_argument("--manifest-dir", default=str(REPORT_DIR))
    parser.add_argument("--db", default=DB_PATH)
    parser.add_argument("--max-snapshot-age-hours", type=float, default=DEFAULT_MAX_SNAPSHOT_AGE_HOURS)
    parser.add_argument("--skip-sha-verify", action="store_true", help="lewati verifikasi sha256 snapshot")
    args = parser.parse_args()

    exit_code = 0
    for project in args.project:
        hasil = reset_corpus(
            project,
            apply=args.apply,
            snapshot_dir=Path(args.snapshot_dir),
            manifest_dir=Path(args.manifest_dir),
            db_path=args.db,
            max_snapshot_age_hours=args.max_snapshot_age_hours,
            verify_sha=not args.skip_sha_verify,
        )
        if hasil.get("success"):
            mode = "APPLY" if hasil.get("dry_run") is False else "dry-run"
            print(
                f"[{mode}] {hasil.get('project')}: expected={hasil.get('expected_chunks')} chunk "
                f"dihapus={hasil.get('deleted_chunks', 0)} sisa={hasil.get('remaining_chunks', '-')} "
                f"manifest={hasil.get('manifest_path')}"
            )
        else:
            exit_code = 1
            print(
                f"[GAGAL] {hasil.get('project')}: {hasil.get('error_code')} — {hasil.get('error')}"
            )
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

