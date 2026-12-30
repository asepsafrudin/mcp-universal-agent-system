#!/usr/bin/env python3
"""Backup PostgreSQL suite MCP: mcp_knowledge (:5433) dan mcp (:5432).

Perluasan TASK-318 (Fase 4 / A1 + A2):

- **A1** — memuat konfigurasi lewat loader resmi `scripts.load_env` (bukan
  `load_dotenv(".env")` di root yang tidak ada), sehingga `GDRIVE_FOLDER_ID`
  dan kredensial Drive benar-benar terbaca.
- **A2** — mencakup dua target: `mcp_knowledge` (`:5433`, mode `host`) dan
  `mcp` (`:5432`, mode `docker exec mcp-postgres`, berisi `memories`,
  `ltm_memory`, dan tabel korespondensi).

Berkas dump disimpan lokal di `storage/backups/postgres/<target>/` dengan
retensi eksplisit (storage isolation), lalu diunggah ke Google Drive dengan
retensi berbasis nama-per-target.

Higiene: password tidak pernah masuk argv (hanya `PGPASSWORD`) dan tidak pernah
dicetak/di-log.

Usage:
    python3 scripts/maintenance/backup_mcp_knowledge.py --dry-run
    python3 scripts/maintenance/backup_mcp_knowledge.py --target knowledge --skip-upload
    python3 scripts/maintenance/backup_mcp_knowledge.py --keep 30
    python3 scripts/maintenance/backup_mcp_knowledge.py --list
    python3 scripts/maintenance/backup_mcp_knowledge.py \
        --verify-restore storage/backups/postgres/app/app_<ts>.sql.gz
"""
from __future__ import annotations

import argparse
import gzip
import json
import logging
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

PROJECT_ROOT = next(
    (
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "config" / "modular-servers.json").exists()
    ),
    Path(__file__).resolve().parents[2],
)
if str(PROJECT_ROOT) not in sys.path:  # pragma: no cover - import bootstrap
    sys.path.insert(0, str(PROJECT_ROOT))

DEFAULT_BACKUP_DIR = PROJECT_ROOT / "storage" / "backups" / "postgres"
DEFAULT_KEEP_LOCAL = 30
RETENTION_DAYS = 60
DEFAULT_CONTAINER = "mcp-postgres"
GZIP_MAGIC = b"\x1f\x8b"

logger = logging.getLogger("mcp_db_backup")


@dataclass(frozen=True)
class Target:
    """Satu target backup PostgreSQL."""

    name: str
    mode: str
    database: str
    port: int
    host: str = "localhost"
    user: Optional[str] = None
    password: Optional[str] = None
    container: Optional[str] = None
    retention_days: int = RETENTION_DAYS


def _first(environ: Mapping[str, str], *names: str, default: Optional[str] = None) -> Optional[str]:
    for name in names:
        value = environ.get(name)
        if value:
            return str(value)
    return default


def _as_int(value: Any, fallback: int) -> int:
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return fallback


def load_targets(environ: Optional[Mapping[str, str]] = None) -> Dict[str, Target]:
    """Bangun target backup dari env; `{}` berarti tanpa fallback os.environ."""
    env = os.environ if environ is None else environ

    knowledge = Target(
        name="knowledge",
        mode=_first(env, "BACKUP_PG_KNOWLEDGE_MODE", default="host") or "host",
        host=_first(env, "BACKUP_PG_KNOWLEDGE_HOST") or _first(env, "POSTGRES_HOST", default="localhost") or "localhost",
        port=_as_int(_first(env, "BACKUP_PG_KNOWLEDGE_PORT") or env.get("POSTGRES_PORT"), 5433),
        database=_first(env, "BACKUP_PG_KNOWLEDGE_DB") or _first(env, "POSTGRES_DB", default="mcp_knowledge") or "mcp_knowledge",
        user=_first(env, "BACKUP_PG_KNOWLEDGE_USER") or _first(env, "POSTGRES_USER", default="mcp_user"),
        password=_first(env, "BACKUP_PG_KNOWLEDGE_PASSWORD")
        or _first(env, "PG_PASSWORD", "POSTGRES_PASSWORD"),
        container=None,
        retention_days=_as_int(env.get("BACKUP_RETENTION_DAYS"), RETENTION_DAYS),
    )

    app = Target(
        name="app",
        mode=_first(env, "BACKUP_PG_APP_MODE", default="docker") or "docker",
        host=_first(env, "BACKUP_PG_APP_HOST", default="localhost") or "localhost",
        port=_as_int(_first(env, "BACKUP_PG_APP_PORT"), 5432),
        database=_first(env, "BACKUP_PG_APP_DB", default="mcp") or "mcp",
        user=_first(env, "BACKUP_PG_APP_USER"),
        password=_first(env, "BACKUP_PG_APP_PASSWORD"),
        container=_first(env, "BACKUP_PG_APP_CONTAINER", default=DEFAULT_CONTAINER),
        retention_days=_as_int(env.get("BACKUP_RETENTION_DAYS"), RETENTION_DAYS),
    )

    return {"knowledge": knowledge, "app": app}


def container_user(
    container: str,
    runner: Callable[..., Any] = subprocess.run,
) -> Optional[str]:
    """Ambil POSTGRES_USER dari env container (bukan rahasia, hanya nama user).

    `pg_dump` di dalam container default ke user OS (mis. `root`), sehingga
    `-U` harus eksplisit agar peran yang benar dipakai.
    """
    try:
        proc = runner(
            [
                "docker",
                "inspect",
                container,
                "--format",
                "{{range .Config.Env}}{{println .}}{{end}}",
            ],
            capture_output=True,
            text=True,
        )
    except OSError:
        return None
    if getattr(proc, "returncode", 1) != 0:
        return None
    for line in str(getattr(proc, "stdout", "")).splitlines():
        if line.startswith("POSTGRES_USER="):
            value = line.split("=", 1)[1].strip()
            return value or None
    return None


def build_dump_command(target: Target) -> List[str]:
    """Bangun argv pg_dump tanpa pernah menyertakan password."""
    base = ["pg_dump", "--no-owner", "--no-privileges", "--compress=9"]
    if target.mode == "docker":
        argv = ["docker", "exec", target.container or DEFAULT_CONTAINER, *base]
        if target.user:
            argv += ["-U", target.user]
        argv += ["-d", target.database]
        return argv
    argv = list(base)
    argv += ["-h", target.host, "-p", str(target.port)]
    if target.user:
        argv += ["-U", target.user]
    argv += ["-d", target.database]
    return argv


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def dump_path(backup_dir: Path, target: Target, timestamp: Optional[str] = None) -> Path:
    stamp = timestamp or _stamp()
    return Path(backup_dir) / target.name / f"{target.name}_{target.database}_{stamp}.sql.gz"


def dump_target(
    target: Target,
    out_path: Path,
    runner: Callable[..., Any] = subprocess.run,
) -> Dict[str, Any]:
    """Jalankan pg_dump ke berkas .sql.gz (tervalidasi magic gzip)."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    partial = out_path.with_name(out_path.name + ".partial")
    env = dict(os.environ)
    if target.mode == "host" and target.password:
        env["PGPASSWORD"] = target.password

    argv = build_dump_command(target)
    try:
        with open(partial, "wb") as handle:
            proc = runner(argv, stdout=handle, stderr=subprocess.PIPE, env=env)
    except OSError as exc:
        partial.unlink(missing_ok=True)
        return {"ok": False, "reason": "pg_dump_tidak_dapat_dijalankan", "detail": type(exc).__name__}

    if getattr(proc, "returncode", 1) != 0:
        partial.unlink(missing_ok=True)
        detail = (getattr(proc, "stderr", b"") or b"")[:800]
        detail_text = detail.decode("utf-8", "replace") if isinstance(detail, bytes) else str(detail)
        # Klasifikasi agar audit/alert menunjuk akar masalah, bukan "pg_dump_gagal" generik.
        reason = "pg_dump_gagal"
        lowered = detail_text.lower()
        if "permission denied for schema" in lowered:
            reason = "schema_tanpa_privilege"
        elif "row-level security policy" in lowered:
            reason = "rls_memblokir_dump"
        return {
            "ok": False,
            "reason": reason,
            "detail": detail_text,
        }

    size = partial.stat().st_size
    with open(partial, "rb") as handle:
        magic = handle.read(2)
    if size == 0 or magic != GZIP_MAGIC:
        partial.unlink(missing_ok=True)
        return {"ok": False, "reason": "keluaran_bukan_gzip", "bytes": size}

    partial.replace(out_path)
    return {"ok": True, "path": str(out_path), "bytes": size}


def prune_local(directory: Path, keep: int = DEFAULT_KEEP_LOCAL) -> List[Path]:
    """Sisakan `keep` dump terbaru pada direktori target."""
    if keep <= 0:
        raise ValueError("keep harus bilangan bulat positif")
    directory = Path(directory)
    if not directory.is_dir():
        return []
    dumps = sorted(directory.glob("*.sql.gz"), key=lambda path: path.name, reverse=True)
    removed: List[Path] = []
    for stale in dumps[keep:]:
        stale.unlink()
        removed.append(stale)
    return removed


def load_environment() -> None:
    """A1: muat env lewat loader resmi (bukan `.env` root yang tidak ada)."""
    try:
        from scripts.load_env import load_env

        backup_env = PROJECT_ROOT / "config" / "env" / ".env.backup"
        extra = [backup_env] if backup_env.is_file() else None
        load_env(extra_files=extra, verbose=False)
    except Exception as exc:  # pragma: no cover - loader opsional saat diuji
        logger.warning("loader env resmi tidak tersedia: %s", type(exc).__name__)


def credentials_dir(environ: Optional[Mapping[str, str]] = None) -> Path:
    env = os.environ if environ is None else environ
    base = env.get("GDRIVE_CREDENTIALS_PATH") or str(PROJECT_ROOT / "config" / "credentials" / "google")
    path = Path(base)
    nested = path / "puubangda"
    return nested if nested.is_dir() else path


def describe_target(target: Target) -> Dict[str, Any]:
    """Ringkasan target tanpa nilai rahasia (hanya boolean)."""
    return {
        "target": target.name,
        "mode": target.mode,
        "host": target.host,
        "port": target.port,
        "database": target.database,
        "user_set": bool(target.user),
        "password_set": bool(target.password),
        "container": target.container,
        "retention_days": target.retention_days,
    }


DEFAULT_SERVICE_ACCOUNT_CANDIDATES = (
    PROJECT_ROOT / "config" / "credentials" / "google" / "asepsafrudin" / "sa-new-mcp-unified.json",
)


def find_service_account_file(
    environ: Optional[Mapping[str, str]] = None,
    candidates: Sequence[Path] = DEFAULT_SERVICE_ACCOUNT_CANDIDATES,
) -> Optional[Path]:
    """Cari kredensial service account yang benar-benar ada (A1)."""
    env = os.environ if environ is None else environ
    ordered: List[Path] = []
    override = env.get("GDRIVE_SERVICE_ACCOUNT_FILE")
    if override:
        ordered.append(Path(override).expanduser())
    ordered.extend(Path(item) for item in candidates)
    for candidate in ordered:
        if candidate.is_file():
            return candidate
    return None


LEGACY_DRIVE_PREFIXES = {"knowledge": ("mcp_knowledge_backup_",)}


def _drive_prefixes(target: Target) -> tuple:
    """Awalan nama berkas di Drive: pola baru + pola legacy bila ada."""
    return (f"{target.name}_",) + LEGACY_DRIVE_PREFIXES.get(target.name, ())


DEFAULT_RCLONE_REMOTE = "gdrive:"
DEFAULT_RCLONE_PATH = "MCP-Backups/postgres"


def rclone_remote_spec(environ: Optional[Mapping[str, str]] = None) -> str:
    """Tujuan remote rclone: `<remote>:<path>` (default gdrive:MCP-Backups/postgres)."""
    env = os.environ if environ is None else environ
    remote = env.get("BACKUP_RCLONE_REMOTE") or DEFAULT_RCLONE_REMOTE
    if not remote.endswith(":"):
        remote = remote + ":"
    raw_path = env.get("BACKUP_RCLONE_PATH")
    path = DEFAULT_RCLONE_PATH if raw_path is None else raw_path
    path = path.strip("/")
    return f"{remote}{path}" if path else remote


def upload_backend(
    environ: Optional[Mapping[str, str]] = None,
    which: Callable[[str], Optional[str]] = shutil.which,
) -> str:
    """Pilih backend unggah: `rclone` (bila tersedia/dipaksa) atau `google`."""
    env = os.environ if environ is None else environ
    pilihan = (env.get("BACKUP_UPLOAD_BACKEND") or "auto").strip().lower()
    if pilihan in {"rclone", "google"}:
        return pilihan
    return "rclone" if which("rclone") else "google"


def upload_via_rclone(
    local_path: Path,
    remote_spec: str,
    runner: Callable[..., Any] = subprocess.run,
) -> Dict[str, Any]:
    """Unggah satu berkas memakai `rclone copyto` (kredensial dipegang rclone)."""
    local_path = Path(local_path)
    target = f"{remote_spec.rstrip('/')}/{local_path.name}"
    argv = [
        "rclone",
        "copyto",
        str(local_path),
        target,
        "--stats",
        "0",
        "--log-level",
        "ERROR",
    ]
    proc = runner(argv, capture_output=True, text=True)
    ok = getattr(proc, "returncode", 1) == 0
    return {
        "ok": ok,
        "remote": target,
        "detail": None if ok else str(getattr(proc, "stderr", ""))[:200],
    }


def prune_via_rclone(
    remote_spec: str,
    prefixes: Sequence[str],
    retention_days: int,
    dry_run: bool = True,
    runner: Callable[..., Any] = subprocess.run,
) -> Dict[str, Any]:
    """Hitung (dan bila tidak dry-run, hapus) objek lama di remote per awalan."""
    include: List[str] = []
    for prefix in prefixes:
        include += ["--include", f"{prefix}*"]
    lsf = [
        "rclone",
        "lsf",
        remote_spec,
        "--files-only",
        *include,
        "--min-age",
        f"{retention_days}d",
        "--log-level",
        "ERROR",
    ]
    proc = runner(lsf, capture_output=True, text=True)
    names = [line for line in str(getattr(proc, "stdout", "")).splitlines() if line.strip()]
    hasil: Dict[str, Any] = {
        "ok": getattr(proc, "returncode", 1) == 0,
        "candidates": len(names),
        "sample": names[:3],
        "dry_run": dry_run,
        "deleted": 0,
    }
    delete = [
        "rclone",
        "delete",
        remote_spec,
        *include,
        "--min-age",
        f"{retention_days}d",
        "--drive-use-trash=false",
        "--log-level",
        "ERROR",
    ]
    if dry_run:
        delete.append("--dry-run")
    dproc = runner(delete, capture_output=True, text=True)
    berhasil = getattr(dproc, "returncode", 1) == 0
    hasil["ok"] = hasil["ok"] and berhasil
    if berhasil and not dry_run:
        hasil["deleted"] = len(names)
    if not berhasil:
        hasil["detail"] = str(getattr(dproc, "stderr", ""))[:200]
    return hasil


def get_drive_service(creds_dir: Optional[Path] = None):
    """Buat Drive service dari OAuth2 user credentials (directory terkonfigurasi)."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    service_account = find_service_account_file()
    if service_account is not None:
        from google.oauth2 import service_account as sa_module

        creds = sa_module.Credentials.from_service_account_file(
            str(service_account),
            scopes=["https://www.googleapis.com/auth/drive"],
        )
        logger.info("Drive auth: service account (%s)", service_account.name)
        return build("drive", "v3", credentials=creds, cache_discovery=False)

    directory = Path(creds_dir) if creds_dir else credentials_dir()
    token_file = directory / "token.json"
    client_file = directory / "client_secret.json"
    if not token_file.exists():
        raise FileNotFoundError(f"Token file tidak ditemukan di {directory}")

    with open(token_file, encoding="utf-8") as handle:
        token = json.load(handle)
    client = {}
    if client_file.exists():
        with open(client_file, encoding="utf-8") as handle:
            raw = json.load(handle)
        client = raw.get("web") or raw.get("installed", {})

    creds = Credentials(
        token=token.get("token"),
        refresh_token=token.get("refresh_token"),
        token_uri=token.get("token_uri", "https://oauth2.googleapis.com/token"),
        client_id=client.get("client_id", token.get("client_id")),
        client_secret=client.get("client_secret", token.get("client_secret")),
        scopes=token.get("scopes", ["https://www.googleapis.com/auth/drive"]),
    )
    if creds.expired and creds.refresh_token:
        logger.info("Menyegarkan token OAuth2...")
        creds.refresh(Request())
        refreshed = {**token, "token": creds.token}
        refreshed.setdefault("client_id", client.get("client_id"))
        refreshed.setdefault("client_secret", client.get("client_secret"))
        with open(token_file, "w", encoding="utf-8") as handle:
            json.dump(refreshed, handle, indent=2)

    return build("drive", "v3", credentials=creds, cache_discovery=False)


def upload_to_gdrive(drive_svc, filepath: Path, folder_id: str) -> str:
    from googleapiclient.http import MediaFileUpload

    filepath = Path(filepath)
    media = MediaFileUpload(str(filepath), mimetype="application/gzip", resumable=True)
    created = (
        drive_svc.files()
        .create(
            body={"name": filepath.name, "parents": [folder_id]},
            media_body=media,
            fields="id,webViewLink",
        )
        .execute()
    )
    logger.info("Terunggah: %s", created.get("webViewLink"))
    return str(created.get("id"))


def cleanup_gdrive_old_backups(
    drive_svc,
    folder_id: str,
    prefixes: Sequence[str],
    retention_days: int,
) -> int:
    """Hapus backup lama di Drive untuk satu atau beberapa awalan nama."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=retention_days)).isoformat()
    if isinstance(prefixes, str):
        prefixes = (prefixes,)
    removed = 0
    for prefix in prefixes:
        query = (
            f"'{folder_id}' in parents and name contains '{prefix}' "
            f"and createdTime < '{cutoff}' and trashed = false"
        )
        try:
            files = (
                drive_svc.files()
                .list(q=query, fields="files(id,name,createdTime)")
                .execute()
                .get("files", [])
            )
            for item in files:
                drive_svc.files().delete(fileId=item["id"]).execute()
                removed += 1
                logger.info("Dihapus dari Drive: %s", item.get("name"))
        except Exception as exc:  # pragma: no cover - jaringan/izin
            logger.error("Gagal membersihkan Drive: %s", type(exc).__name__)
    return removed


def _exec_base(target: Target, *, stdin: bool = False) -> List[str]:
    if target.mode == "docker":
        argv = ["docker", "exec"]
        if stdin:
            argv.append("-i")
        argv.append(target.container or DEFAULT_CONTAINER)
        return argv
    return []


def _create_test_db(target: Target, testdb: str, runner) -> None:
    if target.mode == "docker":
        argv = _exec_base(target) + ["createdb"]
        if target.user:
            argv += ["-U", target.user]
        argv.append(testdb)
        proc = runner(argv, capture_output=True, text=True)
        if getattr(proc, "returncode", 1) != 0:
            raise RuntimeError("createdb gagal")
        return
    import psycopg2

    conn = psycopg2.connect(
        host=target.host,
        port=target.port,
        dbname="postgres",
        user=target.user,
        password=target.password,
        connect_timeout=5,
    )
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute(f'CREATE DATABASE "{testdb}"')
    finally:
        conn.close()


def _drop_test_db(target: Target, testdb: str, runner) -> None:
    if target.mode == "docker":
        argv = _exec_base(target) + ["dropdb", "--if-exists"]
        if target.user:
            argv += ["-U", target.user]
        argv.append(testdb)
        runner(argv, capture_output=True, text=True)
        return
    import psycopg2

    conn = psycopg2.connect(
        host=target.host,
        port=target.port,
        dbname="postgres",
        user=target.user,
        password=target.password,
        connect_timeout=5,
    )
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute(f'DROP DATABASE IF EXISTS "{testdb}"')
    finally:
        conn.close()


def _count_tables(target: Target, testdb: str, runner) -> Optional[int]:
    sql = (
        "select count(*) from information_schema.tables "
        "where table_schema not in ('pg_catalog','information_schema')"
    )
    if target.mode == "docker":
        argv = _exec_base(target) + ["psql"]
        if target.user:
            argv += ["-U", target.user]
        argv += ["-d", testdb, "-Atc", sql]
        proc = runner(argv, capture_output=True, text=True)
        if getattr(proc, "returncode", 1) != 0:
            return None
        try:
            return int(str(proc.stdout).strip().splitlines()[-1])
        except (ValueError, IndexError):
            return None
    import psycopg2

    conn = psycopg2.connect(
        host=target.host,
        port=target.port,
        dbname=testdb,
        user=target.user,
        password=target.password,
        connect_timeout=5,
    )
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
            return int(cur.fetchone()[0])
    finally:
        conn.close()


RESTORE_TEMP_REL = "storage/temp/postgres_restore_test"


def inspect_dump(dump_file: Path) -> Dict[str, Any]:
    """Periksa integritas dump tanpa basis data (gzip + penanda + jumlah objek).

    Berguna ketika peran DB tidak punya hak CREATEDB sehingga uji restore penuh
    tidak dapat dijalankan; minimal dump terbukti utuh dan lengkap.
    """
    dump_file = Path(dump_file)
    if not dump_file.exists():
        return {"ok": False, "reason": "dump_tidak_ada", "dump": str(dump_file)}
    create_table = 0
    copy_blocks = 0
    complete = False
    try:
        with gzip.open(dump_file, "rt", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                if line.startswith("CREATE TABLE"):
                    create_table += 1
                elif line.startswith("COPY "):
                    copy_blocks += 1
                elif line.startswith("-- PostgreSQL database dump complete"):
                    complete = True
    except (OSError, EOFError):
        return {"ok": False, "reason": "gzip_rusak", "dump": str(dump_file)}
    return {
        "ok": complete,
        "reason": None if complete else "penanda_lengkap_tidak_ditemukan",
        "dump": str(dump_file),
        "bytes": dump_file.stat().st_size,
        "create_table": create_table,
        "copy_blocks": copy_blocks,
        "complete": complete,
    }


def extract_sql(dump_file: Path, target_dir: Optional[Path] = None) -> Path:
    """Ekstrak dump .sql.gz ke berkas .sql nyata untuk piping ke psql.

    `subprocess` memakai `fileno()` sehingga objek GzipFile akan mengirim byte
    terkompresi; karena itu dekompresi dilakukan ke berkas sementara dahulu.
    """
    dump_file = Path(dump_file)
    directory = Path(target_dir) if target_dir else PROJECT_ROOT / RESTORE_TEMP_REL
    directory.mkdir(parents=True, exist_ok=True)
    out_path = directory / (dump_file.name[: -len(".gz")] if dump_file.name.endswith(".gz") else dump_file.name + ".sql")
    with gzip.open(dump_file, "rb") as reader, open(out_path, "wb") as writer:
        shutil.copyfileobj(reader, writer)
    return out_path


def verify_restore(
    dump_file: Path,
    target: Target,
    runner: Callable[..., Any] = subprocess.run,
) -> Dict[str, Any]:
    """Uji restore ke database sementara `<db>_restore_test` (bukan produksi)."""
    dump_file = Path(dump_file)
    if not dump_file.exists():
        return {"ok": False, "reason": "dump_tidak_ada", "dump": str(dump_file)}

    testdb = f"{target.database}_restore_test"
    if target.mode == "host" and shutil.which("psql") is None:
        return {"ok": False, "reason": "psql_tidak_tersedia", "dump": str(dump_file)}

    try:
        _create_test_db(target, testdb, runner)
    except Exception as exc:
        return {
            "ok": False,
            "reason": "gagal_membuat_db_uji",
            "detail": type(exc).__name__,
            "dump": str(dump_file),
        }

    try:
        if target.mode == "docker":
            argv = _exec_base(target, stdin=True) + ["psql"]
            if target.user:
                argv += ["-U", target.user]
            argv += ["-d", testdb, "-v", "ON_ERROR_STOP=1", "-q"]
            env = dict(os.environ)
        else:
            argv = ["psql", "-h", target.host, "-p", str(target.port)]
            if target.user:
                argv += ["-U", target.user]
            argv += ["-d", testdb, "-v", "ON_ERROR_STOP=1", "-q"]
            env = dict(os.environ)
            if target.password:
                env["PGPASSWORD"] = target.password

        sql_file = extract_sql(dump_file)
        try:
            with open(sql_file, "rb") as handle:
                proc = runner(argv, stdin=handle, capture_output=True, text=True, env=env)
        finally:
            sql_file.unlink(missing_ok=True)
        if getattr(proc, "returncode", 1) != 0:
            return {
                "ok": False,
                "reason": "restore_gagal",
                "detail": str(getattr(proc, "stderr", ""))[:200],
                "dump": str(dump_file),
            }
        tables = _count_tables(target, testdb, runner)
        return {
            "ok": tables is not None,
            "reason": None if tables is not None else "hitung_tabel_gagal",
            "dump": str(dump_file),
            "test_database": testdb,
            "tables": tables,
            "integrity": "restored_into_temp_db",
        }
    finally:
        _drop_test_db(target, testdb, runner)


def _configure_logging() -> None:
    """Log ke stderr agar keluaran `--json` di stdout tetap dapat di-parse."""
    root = logging.getLogger()
    for handler in list(root.handlers):
        if isinstance(handler, logging.StreamHandler) and getattr(handler, "stream", None) is sys.stderr:
            return
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.StreamHandler(sys.stderr)],
    )


def _emit(payload: Any, as_json: bool, teks: Optional[str] = None) -> None:
    if as_json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    elif teks:
        print(teks)


def main(argv: Optional[Sequence[str]] = None) -> int:
    _configure_logging()
    parser = argparse.ArgumentParser(
        description="Backup PostgreSQL suite MCP (mcp_knowledge :5433 dan mcp :5432)."
    )
    parser.add_argument("--target", action="append", default=[], metavar="NAMA",
                        help="target backup: knowledge | app (boleh berulang)")
    parser.add_argument("--list", action="store_true", help="tampilkan target terkonfigurasi")
    parser.add_argument("--dry-run", action="store_true",
                        help="laporkan rencana tanpa menjalankan pg_dump atau unggah")
    parser.add_argument("--json", action="store_true", help="keluarkan JSON")
    parser.add_argument("--skip-upload", action="store_true", help="simpan lokal saja")
    parser.add_argument(
        "--upload-backend",
        choices=("auto", "rclone", "google"),
        default="auto",
        help="backend unggah (default auto: rclone bila tersedia)",
    )
    parser.add_argument(
        "--prune-remote",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="hapus objek remote lebih tua dari retensi setelah unggah berhasil (default: aktif)",
    )
    parser.add_argument(
        "--prune-preview",
        action="store_true",
        help="tampilkan kandidat penghapusan remote tanpa menghapus apa pun",
    )
    parser.add_argument("--backup-dir", default=str(DEFAULT_BACKUP_DIR))
    parser.add_argument("--keep", type=int, default=DEFAULT_KEEP_LOCAL,
                        help="jumlah dump lokal yang disimpan per target")
    parser.add_argument("--verify-restore", metavar="DUMP",
                        help="uji restore dump ke database sementara *_restore_test")
    parser.add_argument("--inspect", metavar="DUMP",
                        help="periksa integritas dump tanpa basis data")
    args = parser.parse_args(argv)

    load_environment()
    targets = load_targets()
    resolved: Dict[str, Target] = {}
    for name, target in targets.items():
        if target.mode == "docker" and not target.user:
            user = container_user(target.container or DEFAULT_CONTAINER)
            if user:
                target = replace(target, user=user)
        resolved[name] = target
    targets = resolved
    if args.target:
        unknown = [name for name in args.target if name not in targets]
        if unknown:
            print("target tidak dikenal: " + ", ".join(unknown), file=sys.stderr)
            return 2
        targets = {name: targets[name] for name in args.target}

    if args.list:
        rows = [describe_target(target) for target in targets.values()]
        teks = "\n".join(
            f"{row['target']:10} mode={row['mode']:7} {row['database']:16} "
            f":{row['port']} user_set={row['user_set']} password_set={row['password_set']}"
            for row in rows
        )
        _emit(rows, args.json, teks)
        return 0

    if args.inspect:
        hasil = inspect_dump(Path(args.inspect))
        teks = (
            f"inspect: {'OK' if hasil.get('ok') else 'GAGAL'} "
            f"create_table={hasil.get('create_table')} copy={hasil.get('copy_blocks')} "
            f"bytes={hasil.get('bytes')} alasan={hasil.get('reason')}"
        )
        _emit(hasil, args.json, teks)
        return 0 if hasil.get("ok") else 1

    if args.verify_restore:
        dump_file = Path(args.verify_restore)
        name = dump_file.parent.name
        target = targets.get(name) or next(iter(targets.values()))
        result = verify_restore(dump_file, target)
        teks = (
            f"restore-verify {target.database}: {'OK' if result.get('ok') else 'GAGAL'} "
            f"tabel={result.get('tables')} alasan={result.get('reason')}"
        )
        _emit(result, args.json, teks)
        return 0 if result.get("ok") else 1

    folder_id = os.environ.get("GDRIVE_FOLDER_ID")
    backend = upload_backend()
    if args.upload_backend != "auto":
        backend = args.upload_backend
    logger.info("Backend unggah: %s (retensi %s hari)", backend, RETENTION_DAYS)
    remote_spec = rclone_remote_spec() if backend == "rclone" else None
    drive_svc = None
    results: List[Dict[str, Any]] = []
    for target in targets.values():
        entry: Dict[str, Any] = describe_target(target)
        if args.dry_run:
            entry.update(
                {
                    "status": "dry_run",
                    "command": build_dump_command(target),
                    "path": str(dump_path(Path(args.backup_dir), target)),
                    "upload": not args.skip_upload
                    and (backend == "rclone" or bool(folder_id)),
                }
            )
            if args.prune_preview and remote_spec:
                entry["remote_prune"] = prune_via_rclone(
                    remote_spec,
                    _drive_prefixes(target),
                    target.retention_days,
                    dry_run=True,
                )
            results.append(entry)
            continue

        out_path = dump_path(Path(args.backup_dir), target)
        dump = dump_target(target, out_path)
        if not dump.get("ok"):
            entry.update({"status": "dump_gagal", "reason": dump.get("reason"),
                          "detail": dump.get("detail")})
            results.append(entry)
            continue

        entry.update(
            {
                "status": "dumped",
                "path": dump.get("path"),
                "bytes": dump.get("bytes"),
                "pruned": [p.name for p in prune_local(out_path.parent, keep=args.keep)],
            }
        )

        if args.skip_upload:
            entry["upload"] = "skipped"
            if args.prune_preview and remote_spec:
                entry["remote_prune"] = prune_via_rclone(
                    remote_spec,
                    _drive_prefixes(target),
                    target.retention_days,
                    dry_run=True,
                )
        elif backend == "rclone" and remote_spec:
            hasil = upload_via_rclone(out_path, remote_spec)
            entry["upload_backend"] = "rclone"
            entry["remote"] = hasil.get("remote")
            entry["upload"] = "ok" if hasil.get("ok") else "gagal"
            if not hasil.get("ok"):
                entry["upload_error"] = "rclone_gagal"
                entry["upload_detail"] = hasil.get("detail")
            elif args.prune_remote:
                entry["remote_prune"] = prune_via_rclone(
                    remote_spec,
                    _drive_prefixes(target),
                    target.retention_days,
                    dry_run=False,
                )
        elif not folder_id:
            entry["upload"] = "folder_tidak_dikonfigurasi"
        else:
            entry["upload_backend"] = "google"
            try:
                if drive_svc is None:
                    drive_svc = get_drive_service(credentials_dir())
                upload_to_gdrive(drive_svc, out_path, folder_id)
                entry["upload"] = "ok"
                entry["gdrive_deleted"] = cleanup_gdrive_old_backups(
                    drive_svc, folder_id, _drive_prefixes(target),
                    target.retention_days,
                )
            except Exception as exc:
                entry["upload"] = "gagal"
                entry["upload_error"] = type(exc).__name__
        results.append(entry)

    ok = all(
        item.get("status") == "dry_run"
        or (item.get("status") == "dumped" and item.get("upload") in {"ok", "skipped"})
        for item in results
    )
    payload = {
        "ok": ok,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "backup_dir": args.backup_dir,
        "results": results,
    }
    teks = "\n".join(
        f"{item['target']:10} status={item.get('status'):12} upload={item.get('upload', '-')}"
        for item in results
    )
    _emit(payload, args.json, teks)
    # Verdict ringkas tanpa rahasia ke stderr agar terbaca dari log unit
    # (`mcp_health_check`/audit mencari baris JSON terakhir).
    print(
        json.dumps(
            {
                "ok": ok,
                "generated_at": payload["generated_at"],
                "results": [
                    {
                        "target": item["target"],
                        "status": item.get("status"),
                        "upload": item.get("upload"),
                        "upload_error": item.get("upload_error"),
                        "reason": item.get("reason"),
                    }
                    for item in results
                ],
            },
            ensure_ascii=False,
        ),
        file=sys.stderr,
    )
    return 0 if ok else 1


if __name__ == "__main__":  # pragma: no cover - entrypoint CLI
    raise SystemExit(main())

