#!/usr/bin/env python3
"""Audit read-only kepemilikan dan siklus hidup data (Roadmap Fase 4).

Skrip ini **tidak menulis ke basis data** dan tidak mengubah konfigurasi. Ia
membaca manifest server, registri storage deklaratif, status pelacakan git,
sebaran namespace, dan log backup; lalu melaporkan temuan sebagai JSON teks.

Registri `STORAGE_REGISTRY` adalah deklarasi eksplisit satu baris per storage:
server pemilik, berkas pemilik skema, path default, env override, tabel/kolom
namespace, cakupan backup, dan retensi. Setiap entri diverifikasi terhadap
kondisi nyata, bukan diasumsikan.

Gerbang (ERROR) — memblokir dengan `--strict`:
    OWNER_NOT_IN_MANIFEST, SCHEMA_OWNER_MISSING (runtime saja),
    DEFAULT_PATH_OUTSIDE_STORAGE, TRACKED_IN_GIT, FORBIDDEN_NAMESPACE,
    NO_BACKUP_COVERAGE, BACKUP_JOB_FAILING

Peringatan (WARN) dan info (INFO) tidak memblokir.

Usage:
    python3 scripts/ops/audit_data_ownership.py
    python3 scripts/ops/audit_data_ownership.py --json
    python3 scripts/ops/audit_data_ownership.py --json --save
    python3 scripts/ops/audit_data_ownership.py --strict
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Mapping, Optional, Sequence, Tuple

ROOT = next(
    (
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "config" / "modular-servers.json").exists()
    ),
    Path(__file__).resolve().parents[2],
)
# Jalankan sebagai skrip (`python3 scripts/ops/...`): pastikan root repo ada di sys.path
# agar `scripts.load_env` dapat diimpor dan DSN/env terbaca dengan benar.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

MANIFEST_REL = "config/modular-servers.json"
BACKUP_LOG_REL = "logs/mcp_db_backup.log"
SNAPSHOT_DIR_REL = "storage/backups/sqlite"
REPORT_DIR_REL = "storage/reports"

SEVERITY_ORDER = {"ERROR": 0, "WARN": 1, "INFO": 2}
FORBIDDEN_NAMESPACES = frozenset({"default"})
# `ghs:` = domain komunitas terisolasi (registry kanonik
# services/ai-orchestrator/memory/namespace_map.py: ghs:komunitas:hasanah).
NAMESPACE_ALLOWED_PREFIXES = ("puu:", "shared_", "ghs:")
ALLOWED_KINDS = frozenset({"runtime", "artifact", "legacy", "archive", "config", "test"})
ALLOWED_ENGINES = frozenset({"sqlite", "postgres", "files"})
ALLOWED_COVERAGE = frozenset({"automated", "procedure", "none"})
_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


@dataclass(frozen=True)
class StorageRecord:
    """Satu baris matriks server -> storage -> pemilik -> backup."""

    storage_id: str
    owner_server: str
    kind: str
    engine: str
    role: str
    default_path: Optional[str] = None
    env_vars: Tuple[str, ...] = ()
    schema_owner: Optional[str] = None
    namespace_table: Optional[str] = None
    namespace_column: Optional[str] = None
    backup_coverage: str = "none"
    retention_days: Optional[int] = None
    activation_env: Optional[str] = None
    namespace_free_form: bool = False
    note: str = ""

STORAGE_REGISTRY: Tuple[StorageRecord, ...] = (
    StorageRecord(
        storage_id="memory_v2",
        owner_server="memory",
        kind="runtime",
        engine="sqlite",
        role="memory-sqlite",
        default_path="storage/admin_data/memory_v2.db",
        env_vars=("MEMORY_DB_PATH",),
        schema_owner="servers/memory/tools/database.py",
        namespace_table="memories",
        namespace_column="namespace",
        backup_coverage="automated",
        retention_days=14,
        note=(
            "MemForge LTM v2; namespace wajib puu:* atau shared_*; "
            "snapshot harian via cron sqlite_snapshot.py."
        ),
    ),
    StorageRecord(
        storage_id="memory_sqlite_legacy",
        owner_server="memory",
        kind="archive",
        engine="sqlite",
        role="memory-sqlite",
        default_path="storage/archive/legacy_data/20261126-orphan-db/memory_legacy_213rows.sqlite",
        schema_owner="servers/memory/tools/database.py",
        namespace_table="memories",
        namespace_column="namespace",
        backup_coverage="automated",
        retention_days=14,
        note=(
            "Path default lama; masih hidup bila MEMORY_DB_PATH tidak diset; "
            "snapshot harian via cron sqlite_snapshot.py."
        ),
    ),
    StorageRecord(
        storage_id="memory_postgres_ltm",
        owner_server="memory",
        kind="runtime",
        engine="postgres",
        role="memory-postgres",
        env_vars=("POSTGRES_URL", "DATABASE_URL"),
        schema_owner="servers/memory/tools/postgres_tools.py",
        namespace_table="memories",
        namespace_column="namespace",
        backup_coverage="automated",
        retention_days=30,
        activation_env="MCP_MEMORY_POSTGRES_ENABLED",
        note=(
            "Tabel public.memories di :5433 mcp_knowledge (namespace shared_tech); "
            "tercakup target backup `knowledge`. Aktif hanya bila gerbang menyala."
        ),
    ),
    StorageRecord(
        storage_id="knowledge_v2",
        owner_server="knowledge",
        kind="runtime",
        engine="sqlite",
        role="knowledge-index",
        default_path="storage/admin_data/knowledge_v2.db",
        env_vars=("KNOWLEDGE_DB_PATH",),
        schema_owner="servers/knowledge/tools/database.py",
        namespace_table="knowledge_chunks",
        namespace_column="project",
        backup_coverage="automated",
        retention_days=14,
        note=(
            "Path efektif klien MCP (KNOWLEDGE_DB_PATH di .mcp.json); "
            "snapshot harian via cron sqlite_snapshot.py."
        ),
    ),
    StorageRecord(
        storage_id="knowledge_sqlite_default",
        owner_server="knowledge",
        kind="archive",
        engine="sqlite",
        role="knowledge-index",
        default_path="storage/archive/legacy_data/20261126-orphan-db/knowledge_empty_legacy.sqlite",
        schema_owner="servers/knowledge/tools/database.py",
        namespace_table="knowledge_chunks",
        namespace_column="project",
        backup_coverage="automated",
        retention_days=14,
        note="Berkas lama di data/ (kosong); default kode kini storage/admin_data/knowledge_v2.db (TASK-324).",
    ),
    StorageRecord(
        storage_id="skills_registry",
        owner_server="skills",
        kind="runtime",
        engine="sqlite",
        role="skills-registry",
        default_path="storage/admin_data/skills.sqlite",
        env_vars=("SKILLS_DB_PATH",),
        schema_owner="servers/skills/tools/database.py",
        namespace_table="skills",
        namespace_column="namespace",
        namespace_free_form=True,
        backup_coverage="automated",
        retention_days=14,
        note="Registri skill prosedural; snapshot harian.",
    ),
    StorageRecord(
        storage_id="decision_router_artifact",
        owner_server="decision",
        kind="artifact",
        engine="files",
        role="decision-model",
        default_path="data/decision/decision_router.joblib",
        schema_owner="servers/decision/ml/trainer.py",
        backup_coverage="none",
        note="Artefak turunan; dapat dibangun ulang via servers.decision.ml.trainer.",
    ),
    StorageRecord(
        storage_id="office_register_pg",
        owner_server="office",
        kind="runtime",
        engine="postgres",
        role="office-register",
        env_vars=("DATABASE_URL", "POSTGRES_URL"),
        schema_owner="servers/office/tools/puu_register_tools.py",
        backup_coverage="automated",
        retention_days=30,
        note=(
            "Tabel public.puu_register_korespondensi (176 baris) berada di "
            "`:5433/mcp_knowledge` menurut DSN aktif; tercakup target backup `knowledge`."
        ),
    ),
    StorageRecord(
        storage_id="ula_discovery",
        owner_server="ula",
        kind="runtime",
        engine="sqlite",
        role="ula-discovery",
        default_path="storage/ula_discovery/ula_discovery.db",
        schema_owner="servers/ula/tools/db.py",
        backup_coverage="automated",
        retention_days=14,
        note="Intake ULA non-SRIKANDI, status SLA, dan audit log; snapshot harian.",
    ),
    StorageRecord(
        storage_id="srikandi_korespondensi",
        owner_server="office",
        kind="runtime",
        engine="sqlite",
        role="korespondensi",
        default_path="storage/admin_data/srikandi_korespondensi.db",
        schema_owner="servers/office/tools/reference_lookup_tools.py",
        backup_coverage="automated",
        retention_days=14,
        note="Surat, lampiran, dan indeks vektor hasil scraping SRIKANDI; snapshot harian.",
    ),
    StorageRecord(
        storage_id="document_index",
        owner_server="document",
        kind="artifact",
        engine="sqlite",
        role="document-index",
        default_path="storage/databases/document_management/unified_index.db",
        schema_owner="docs/05-integrations/specialized/document-management.md",
        backup_coverage="none",
        note=(
            "Salinan otoritatif (156 baris). Dua salinan lain diarsipkan ke "
            "storage/archive/legacy_data/20261126-document-index/ (TASK-321)."
        ),
    ),
    StorageRecord(
        storage_id="graph_memory",
        owner_server="memory",
        kind="archive",
        engine="sqlite",
        role="graph-memory",
        default_path="storage/archive/legacy_data/20261126-orphan-db/graph_memory.db",
        backup_coverage="none",
        note=(
            "Tanpa rujukan kode/dokumentasi; diarsipkan 26 Nov 2026 "
            "(5.460 node, 5.832 edge) di storage/archive/legacy_data/ (TASK-321)."
        ),
    ),
    StorageRecord(
        storage_id="pertumbuhan_ekonomi",
        owner_server="knowledge",
        kind="artifact",
        engine="sqlite",
        role="analytics-dataset",
        default_path="storage/database/pertumbuhan_ekonomi.db",
        schema_owner="scripts/etl/bps_universal_pipeline.py",
        backup_coverage="none",
        note="Dataset ETL BPS untuk RAG; dibangun ulang dari sumber.",
    ),
)


def load_manifest_server_ids(root: Path = ROOT) -> set:
    """Baca daftar id server dari manifest otoritatif; kosong bila gagal."""
    manifest = Path(root) / MANIFEST_REL
    try:
        payload = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    servers = payload.get("servers")
    if not isinstance(servers, list):
        return set()
    return {str(spec.get("id")) for spec in servers if isinstance(spec, dict) and spec.get("id")}


def make_git_tracker(root: Path) -> Callable[[str], bool]:
    """Buat pemeriksa `git ls-files` untuk path relatif terhadap root repo."""

    def tracked(rel_path: str) -> bool:
        try:
            result = subprocess.run(
                ["git", "ls-files", "--error-unmatch", "--", rel_path],
                cwd=str(root),
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return False
        return result.returncode == 0

    return tracked


def _open_readonly(path: Path) -> sqlite3.Connection:
    """Buka SQLite mode baca-saja tanpa membuat/mengubah berkas samping.

    Bila `-wal` tidak ada atau kosong, `immutable=1` dipakai agar SQLite tidak
    membuat `-shm`/`-wal` di direktori sumber. Bila ada WAL berisi data, mode
    `ro` dipakai supaya isi WAL ikut terbaca.
    """
    path = Path(path)
    wal = path.with_name(path.name + "-wal")
    wal_pending = False
    try:
        wal_pending = wal.exists() and wal.stat().st_size > 0
    except OSError:
        wal_pending = False
    if not wal_pending:
        try:
            return sqlite3.connect(
                f"file:{path}?mode=ro&immutable=1", uri=True, timeout=2.0
            )
        except sqlite3.Error:
            pass
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=2.0)


def scan_namespaces(path: Path, table: str, column: str) -> Dict[str, Any]:
    """Hitung baris per namespace tanpa menulis apa pun ke basis data."""
    if not (_IDENT_RE.match(table) and _IDENT_RE.match(column)):
        return {"error": "identifier tidak valid", "counts": {}, "total": 0}
    try:
        conn = _open_readonly(Path(path))
    except sqlite3.Error as exc:
        return {"error": type(exc).__name__, "counts": {}, "total": 0}
    try:
        rows = conn.execute(
            f'SELECT "{column}", COUNT(*) FROM "{table}" GROUP BY 1 ORDER BY 2 DESC'
        ).fetchall()
    except sqlite3.Error as exc:
        return {"error": type(exc).__name__, "counts": {}, "total": 0}
    finally:
        conn.close()
    counts = {str(name): int(count) for name, count in rows}
    return {"error": None, "counts": counts, "total": sum(counts.values())}


def last_backup_status(log_path: Optional[Path]) -> Dict[str, Any]:
    """Ambil status JSON terakhir dari log backup tanpa mencetak isi sensitif."""
    if log_path is None or not Path(log_path).exists():
        return {"present": False, "ok": None, "timestamp": None}
    try:
        lines = Path(log_path).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return {"present": False, "ok": None, "timestamp": None}
    for line in reversed(lines[-400:]):
        stripped = line.strip()
        if not stripped.startswith("{"):
            continue
        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError:
            continue
        ok = payload.get("ok")
        detail = _redact(payload.get("error"))
        if isinstance(ok, bool) and not ok and detail is None:
            detail = _redact(_backup_results_reason(payload))
        return {
            "present": True,
            "ok": bool(ok) if isinstance(ok, bool) else None,
            "timestamp": payload.get("timestamp") or payload.get("generated_at"),
            "error_class": None if ok else detail,
        }
    return {"present": True, "ok": None, "timestamp": None}


def _redact(value: Any) -> Optional[str]:
    """Sederhanakan pesan error agar tidak membawa nilai rahasia."""
    if not isinstance(value, str) or not value:
        return None
    head = value.split(":", 1)[0].strip()
    return head[:120] if head else None


def _backup_results_reason(payload: Mapping[str, Any]) -> Optional[str]:
    """Ambil alasan kegagalan dari format JSON baru (daftar `results`)."""
    results = payload.get("results")
    if not isinstance(results, list):
        return None
    for item in results:
        if not isinstance(item, dict):
            continue
        for key in ("upload_error", "reason", "detail"):
            value = item.get(key)
            if value:
                return str(value)
    return None


def newest_snapshot_dir(root: Path) -> Path:
    return Path(root) / SNAPSHOT_DIR_REL


def newest_snapshot(root: Path, storage_id: str) -> Optional[Path]:
    """Cari snapshot .db.gz terbaru untuk satu storage."""
    directory = newest_snapshot_dir(root) / storage_id
    if not directory.is_dir():
        return None
    candidates = sorted(
        directory.glob("*.db.gz"), key=lambda p: p.stat().st_mtime, reverse=True
    )
    return candidates[0] if candidates else None


def _finding(severity: str, code: str, storage_id: str, message: str) -> Dict[str, Any]:
    return {
        "severity": severity,
        "code": code,
        "storage_id": storage_id,
        "message": message,
    }


def _effective_path(record: StorageRecord, root: Path, environ: Mapping[str, str]):
    """Tentukan path efektif: env override lebih dulu, lalu default deklaratif."""
    for name in record.env_vars:
        value = environ.get(name)
        if not value:
            continue
        candidate = Path(value).expanduser()
        return candidate if candidate.is_absolute() else root / candidate
    if record.default_path:
        return root / record.default_path
    return None


def _relative(root: Path, path: Optional[Path]) -> Optional[str]:
    if path is None:
        return None
    try:
        return str(Path(path).resolve().relative_to(root.resolve()))
    except ValueError:
        return str(path)


def _snapshot_age_days(snapshot: Optional[Path]) -> Optional[int]:
    if snapshot is None:
        return None
    mtime = datetime.fromtimestamp(snapshot.stat().st_mtime, tz=timezone.utc)
    return max(0, int((datetime.now(timezone.utc) - mtime).total_seconds() // 86400))


def evaluate(
    root: Path = ROOT,
    environ: Optional[Mapping[str, str]] = None,
    registry: Optional[Sequence[StorageRecord]] = None,
    tracked: Optional[Callable[[str], bool]] = None,
    backup_log: Optional[Path] = None,
) -> Dict[str, Any]:
    """Bangun laporan audit deterministik tanpa menulis ke basis data mana pun."""
    root = Path(root)
    environ = os.environ if environ is None else environ
    registry = STORAGE_REGISTRY if registry is None else tuple(registry)
    tracked = make_git_tracker(root) if tracked is None else tracked
    if backup_log is None and (root / BACKUP_LOG_REL).exists():
        backup_log = root / BACKUP_LOG_REL

    manifest_ids = load_manifest_server_ids(root)
    findings: list = []
    storages: list = []
    role_counts: Dict[str, int] = {}
    # Peran ganda hanya relevan untuk storage yang benar-benar aktif (runtime);
    # pasangan runtime+legacy justru menandakan belum ada konsolidasi, bukan split-brain.
    for record in registry:
        if record.kind == "runtime":
            role_counts[record.role] = role_counts.get(record.role, 0) + 1

    for record in registry:
        env_configured = {name: bool(environ.get(name)) for name in record.env_vars}
        active = record.activation_env is None or bool(environ.get(record.activation_env))
        if record.engine == "postgres":
            path = None
        else:
            path = _effective_path(record, root, environ)
        rel = _relative(root, path)
        exists = bool(path and path.exists())
        size_bytes = path.stat().st_size if exists else None
        git_tracked = bool(rel) and not str(rel).startswith("..") and tracked(str(rel))

        namespaces: Dict[str, Any] = {}
        if record.namespace_table and record.namespace_column and exists:
            namespaces = scan_namespaces(path, record.namespace_table, record.namespace_column)

        snapshot = newest_snapshot(root, record.storage_id)
        storage_findings: list = []

        if record.owner_server not in manifest_ids:
            storage_findings.append(
                _finding(
                    "ERROR",
                    "OWNER_NOT_IN_MANIFEST",
                    record.storage_id,
                    f"pemilik '{record.owner_server}' tidak terdaftar di {MANIFEST_REL}",
                )
            )
        if not record.schema_owner and record.kind != "archive":
            storage_findings.append(
                _finding(
                    "ERROR" if record.kind == "runtime" else "WARN",
                    "SCHEMA_OWNER_MISSING",
                    record.storage_id,
                    "storage tanpa pemilik skema tertulis",
                )
            )
        elif record.schema_owner and not (root / record.schema_owner).exists():
            storage_findings.append(
                _finding(
                    "ERROR" if record.kind == "runtime" else "WARN",
                    "SCHEMA_OWNER_MISSING",
                    record.storage_id,
                    f"berkas pemilik skema tidak ada: {record.schema_owner}",
                )
            )
        if (
            record.kind == "runtime"
            and record.engine == "sqlite"
            and record.default_path
            and not record.default_path.startswith("storage/")
        ):
            storage_findings.append(
                _finding(
                    "ERROR",
                    "DEFAULT_PATH_OUTSIDE_STORAGE",
                    record.storage_id,
                    f"path default '{record.default_path}' berada di luar storage/",
                )
            )
        if git_tracked and record.kind in {"runtime", "artifact", "legacy"}:
            storage_findings.append(
                _finding(
                    "ERROR",
                    "TRACKED_IN_GIT",
                    record.storage_id,
                    f"berkas data '{rel}' masih di-track git",
                )
            )
        counts = namespaces.get("counts") or {}
        forbidden = sorted(
            name for name in counts if name.strip().lower() in FORBIDDEN_NAMESPACES
        )
        if forbidden:
            storage_findings.append(
                _finding(
                    "ERROR",
                    "FORBIDDEN_NAMESPACE",
                    record.storage_id,
                    "namespace terlarang berisi baris: "
                    + ", ".join(f"{name}={counts[name]}" for name in forbidden),
                )
            )
        legacy = []
        if not record.namespace_free_form:
            legacy = sorted(
                name
                for name in counts
                if name.strip().lower() not in FORBIDDEN_NAMESPACES
                and not name.startswith(NAMESPACE_ALLOWED_PREFIXES)
            )
        if legacy:
            examples = ", ".join(legacy[:5]) + (" ..." if len(legacy) > 5 else "")
            storage_findings.append(
                _finding(
                    "WARN",
                    "LEGACY_NAMESPACE",
                    record.storage_id,
                    f"{len(legacy)} namespace di luar konvensi puu:*/shared_*: {examples}",
                )
            )
        if record.kind == "runtime" and active and record.backup_coverage == "none":
            storage_findings.append(
                _finding(
                    "ERROR",
                    "NO_BACKUP_COVERAGE",
                    record.storage_id,
                    "storage runtime aktif tanpa cakupan backup/restore",
                )
            )
        if record.engine == "sqlite" and record.backup_coverage in {"procedure", "automated"}:
            age = _snapshot_age_days(snapshot)
            limit = record.retention_days or 14
            if age is None or age > limit:
                detail = (
                    "belum ada snapshot"
                    if age is None
                    else f"snapshot terbaru berumur {age} hari"
                )
                storage_findings.append(
                    _finding(
                        "WARN",
                        "SNAPSHOT_STALE",
                        record.storage_id,
                        f"{detail}; jalankan sqlite_snapshot.py (batas {limit} hari)",
                    )
                )
        if record.engine == "postgres" and not any(env_configured.values()):
            storage_findings.append(
                _finding(
                    "WARN",
                    "DSN_UNCONFIGURED",
                    record.storage_id,
                    "tidak ada DSN pada env: " + ", ".join(record.env_vars),
                )
            )
        if record.engine != "postgres" and not exists:
            storage_findings.append(
                _finding(
                    "WARN",
                    "PAYLOAD_ABSENT",
                    record.storage_id,
                    f"berkas belum ada: {rel}",
                )
            )
        if record.kind == "legacy":
            storage_findings.append(
                _finding(
                    "WARN",
                    "LEGACY_STORAGE",
                    record.storage_id,
                    "storage legacy tanpa siklus hidup; perlu arsip atau konsolidasi",
                )
            )
        elif record.kind == "archive":
            storage_findings.append(
                _finding(
                    "INFO",
                    "STORAGE_ARCHIVED",
                    record.storage_id,
                    "data sudah diarsipkan; tidak ada kewajiban backup aktif",
                )
            )
        if not active:
            storage_findings.append(
                _finding(
                    "INFO",
                    "STORAGE_INACTIVE",
                    record.storage_id,
                    f"tidak aktif karena {record.activation_env} tidak diset",
                )
            )
        if record.kind == "runtime" and role_counts.get(record.role, 0) > 1:
            storage_findings.append(
                _finding(
                    "WARN",
                    "DUPLICATE_ROLE",
                    record.storage_id,
                    f"peran '{record.role}' dipakai lebih dari satu storage (split-brain)",
                )
            )

        storages.append(
            {
                "storage_id": record.storage_id,
                "owner_server": record.owner_server,
                "role": record.role,
                "kind": record.kind,
                "engine": record.engine,
                "schema_owner": record.schema_owner,
                "path": str(path) if path else None,
                "relative_path": rel,
                "exists": exists,
                "size_bytes": size_bytes,
                "git_tracked": git_tracked,
                "active": active,
                "env_configured": env_configured,
                "namespaces": namespaces,
                "backup": {
                    "coverage": record.backup_coverage,
                    "retention_days": record.retention_days,
                    "newest_snapshot": _relative(root, snapshot),
                    "age_days": _snapshot_age_days(snapshot),
                },
                "note": record.note,
                "findings": storage_findings,
            }
        )
        findings.extend(storage_findings)

    backup_status = last_backup_status(backup_log)
    if backup_status.get("ok") is False:
        findings.append(
            _finding(
                "ERROR",
                "BACKUP_JOB_FAILING",
                "mcp-db-backup",
                "backup terjadwal gagal: "
                + str(backup_status.get("error_class") or "tanpa detail"),
            )
        )

    findings.sort(
        key=lambda item: (SEVERITY_ORDER.get(item["severity"], 9), item["storage_id"])
    )
    summary = {"errors": 0, "warnings": 0, "infos": 0, "storages": len(storages)}
    for item in findings:
        if item["severity"] == "ERROR":
            summary["errors"] += 1
        elif item["severity"] == "WARN":
            summary["warnings"] += 1
        else:
            summary["infos"] += 1

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "root": str(root),
        "manifest_servers": sorted(manifest_ids),
        "backup_job": backup_status,
        "summary": summary,
        "findings": findings,
        "storages": storages,
    }


def render_text(report: Mapping[str, Any]) -> str:
    """Render ringkas untuk manusia: matriks storage lalu daftar temuan."""
    summary = report["summary"]
    lines = [
        "Audit kepemilikan data — Suite MCP Modular",
        f"root       : {report['root']}",
        f"dibuat     : {report['generated_at']}",
        (
            "ringkasan  : "
            f"{summary['storages']} storage, {summary['errors']} error, "
            f"{summary['warnings']} peringatan, {summary['infos']} info"
        ),
        "",
        f"{'STORAGE':28} {'PEMILIK':10} {'JENIS':8} {'ENGINE':8} {'UKURAN':>9} {'GIT':4} {'BACKUP':10} PATH",
    ]
    for storage in report["storages"]:
        size = storage["size_bytes"]
        human = "-" if size is None else f"{size / 1024:.0f}K"
        lines.append(
            f"{storage['storage_id'][:28]:28} "
            f"{storage['owner_server'][:10]:10} "
            f"{storage['kind'][:8]:8} "
            f"{storage['engine'][:8]:8} "
            f"{human:>9} "
            f"{'ya' if storage['git_tracked'] else 'tidak':4} "
            f"{storage['backup']['coverage'][:10]:10} "
            f"{storage['relative_path'] or '(DSN)'}"
        )
    lines.append("")
    if report["findings"]:
        lines.append("Temuan:")
        for item in report["findings"]:
            lines.append(
                f"  [{item['severity']:5}] {item['code']:26} {item['storage_id']}: "
                f"{item['message']}"
            )
    else:
        lines.append("Temuan: tidak ada.")
    return "\n".join(lines)


def exit_code(report: Mapping[str, Any], strict: bool = False) -> int:
    """Mode strict mengembalikan 1 bila masih ada temuan ERROR."""
    if strict and report["summary"]["errors"] > 0:
        return 1
    return 0


def save_report(report: Mapping[str, Any], root: Path) -> Path:
    """Simpan artefak JSON ke storage/reports (storage isolation)."""
    directory = Path(root) / REPORT_DIR_REL
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = directory / f"data_ownership_audit_{stamp}.json"
    target.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return target


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit read-only kepemilikan dan siklus hidup data (Fase 4)."
    )
    parser.add_argument("--root", default=str(ROOT), help="root repo (default: repo ini)")
    parser.add_argument("--json", action="store_true", help="cetak laporan JSON")
    parser.add_argument("--save", action="store_true", help="simpan JSON ke storage/reports/")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="keluar dengan kode 1 bila masih ada temuan ERROR",
    )
    args = parser.parse_args(argv)

    root = Path(args.root)
    # Muat env resmi agar status DSN/path mencerminkan konfigurasi nyata,
    # bukan hanya variabel shell yang kebetulan diekspor.
    try:
        from scripts.load_env import load_env

        load_env(verbose=False)
    except Exception:  # pragma: no cover - loader opsional
        pass
    report = evaluate(root=root)
    if args.save:
        target = save_report(report, root)
        print(f"laporan disimpan: {target}", file=sys.stderr)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(render_text(report))
    return exit_code(report, strict=args.strict)


if __name__ == "__main__":  # pragma: no cover - entrypoint CLI
    raise SystemExit(main())
