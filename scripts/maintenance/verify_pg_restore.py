"""Verifikasi restore PostgreSQL pada klaster sementara (Fase 4 lanjutan).

Dump `mcp_knowledge` berasal dari PostgreSQL 16 dan peran aplikasi tidak memiliki
`CREATEDB`, sehingga restore tidak dapat diuji di instance produksi tanpa mengubah
hak akses. Skrip ini membuat klaster PG 16 **terpisah** di `storage/temp/`,
socket-only (tanpa listener TCP), me-restore dump ke sana, menghitung tabel, lalu
menghapus klaster tersebut.

Tidak menyentuh basis data produksi, tidak mengubah peran, tidak membuka port.

Usage:
    python3 scripts/maintenance/verify_pg_restore.py \
        --dump storage/backups/postgres/knowledge/knowledge_mcp_knowledge_<ts>.sql.gz
    python3 scripts/maintenance/verify_pg_restore.py --dump ... --expect-tables 96 --json
    python3 scripts/maintenance/verify_pg_restore.py --dump ... --keep   # simpan klaster
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

ROOT = next(
    (
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "config" / "modular-servers.json").exists()
    ),
    Path(__file__).resolve().parents[2],
)
if str(ROOT) not in sys.path:  # pragma: no cover - import bootstrap
    sys.path.insert(0, str(ROOT))

from scripts.maintenance.backup_mcp_knowledge import extract_sql  # noqa: E402

PG_BIN_DIR = Path("/usr/lib/postgresql/16/bin")
BASE_DIR = ROOT / "storage" / "temp" / "pg_restore_verify"
SOCKET_PORT = 65432  # hanya nama socket unix; tidak ada listener TCP
DB_NAME = "mcp_restore_test"
COUNT_SQL = (
    "select count(*) from information_schema.tables "
    "where table_schema not in ('pg_catalog','information_schema')"
)


def _bin(name: str) -> str:
    kandidat = PG_BIN_DIR / name
    if kandidat.is_file():
        return str(kandidat)
    found = shutil.which(name)
    if not found:
        raise FileNotFoundError(f"biner PostgreSQL tidak ditemukan: {name}")
    return found


def init_cluster(data_dir: Path, runner=subprocess.run) -> Dict[str, Any]:
    """Inisialisasi klaster sekali pakai dengan auth trust (tanpa jaringan)."""
    data_dir.mkdir(parents=True, exist_ok=True)
    argv = [
        _bin("initdb"),
        "-D",
        str(data_dir),
        "-U",
        "postgres",
        "--auth=trust",
        "--no-sync",
        "-E",
        "UTF8",
    ]
    proc = runner(argv, capture_output=True, text=True)
    ok = getattr(proc, "returncode", 1) == 0
    return {"ok": ok, "command": argv[:2], "detail": None if ok else str(getattr(proc, "stderr", ""))[:300]}


def start_cluster(data_dir: Path, socket_dir: Path, runner=subprocess.run) -> Dict[str, Any]:
    """Jalankan klaster dengan socket unix saja (`-h ''` = tanpa TCP)."""
    socket_dir.mkdir(parents=True, exist_ok=True)
    logfile = data_dir.parent / "server.log"
    argv = [
        _bin("pg_ctl"),
        "-D",
        str(data_dir),
        "-l",
        str(logfile),
        "-o",
        f"-k {socket_dir} -h '' -p {SOCKET_PORT}",
        "-w",
        "-t",
        "60",
        "start",
    ]
    proc = runner(argv, capture_output=True, text=True)
    ok = getattr(proc, "returncode", 1) == 0
    return {
        "ok": ok,
        "socket_dir": str(socket_dir),
        "port": SOCKET_PORT,
        "detail": None if ok else str(getattr(proc, "stderr", ""))[:300],
    }


def stop_cluster(data_dir: Path, runner=subprocess.run) -> bool:
    argv = [_bin("pg_ctl"), "-D", str(data_dir), "-m", "fast", "-w", "stop"]
    proc = runner(argv, capture_output=True, text=True)
    return getattr(proc, "returncode", 1) == 0


def _psql_base(socket_dir: Path) -> list:
    return [
        _bin("psql"),
        "-h",
        str(socket_dir),
        "-p",
        str(SOCKET_PORT),
        "-U",
        "postgres",
    ]


def create_database(socket_dir: Path, db_name: str = DB_NAME, runner=subprocess.run) -> bool:
    argv = [
        _bin("createdb"),
        "-h",
        str(socket_dir),
        "-p",
        str(SOCKET_PORT),
        "-U",
        "postgres",
        db_name,
    ]
    proc = runner(argv, capture_output=True, text=True)
    return getattr(proc, "returncode", 1) == 0


def count_tables(
    socket_dir: Path, db_name: str = DB_NAME, runner=subprocess.run
) -> Optional[int]:
    argv = _psql_base(socket_dir) + ["-d", db_name, "-Atc", COUNT_SQL]
    proc = runner(argv, capture_output=True, text=True)
    if getattr(proc, "returncode", 1) != 0:
        return None
    try:
        return int(str(proc.stdout).strip().splitlines()[-1])
    except (ValueError, IndexError):
        return None


def verify(
    dump_file: Path,
    expect_tables: Optional[int] = None,
    keep: bool = False,
    base_dir: Path = BASE_DIR,
    runner=subprocess.run,
) -> Dict[str, Any]:
    """Restore dump ke klaster sementara, hitung tabel, lalu bersihkan."""
    dump_file = Path(dump_file)
    if not dump_file.exists():
        return {"ok": False, "reason": "dump_tidak_ada", "dump": str(dump_file)}
    if shutil.which("initdb") is None and not (PG_BIN_DIR / "initdb").is_file():
        return {"ok": False, "reason": "postgres_tidak_tersedia"}

    base_dir = Path(base_dir)
    data_dir = base_dir / "data"
    socket_dir = base_dir / "sock"
    if base_dir.exists():
        shutil.rmtree(base_dir, ignore_errors=True)

    init = init_cluster(data_dir, runner)
    if not init["ok"]:
        return {"ok": False, "reason": "initdb_gagal", "detail": init.get("detail")}

    start = start_cluster(data_dir, socket_dir, runner)
    if not start["ok"]:
        stop_cluster(data_dir, runner)
        shutil.rmtree(base_dir, ignore_errors=True)
        return {"ok": False, "reason": "start_gagal", "detail": start.get("detail")}

    sql_file = None
    try:
        if not create_database(socket_dir, DB_NAME, runner):
            return {"ok": False, "reason": "createdb_gagal"}
        sql_file = extract_sql(dump_file, base_dir)
        argv = _psql_base(socket_dir) + [
            "-d",
            DB_NAME,
            "-v",
            "ON_ERROR_STOP=1",
            "-q",
            "-f",
            str(sql_file),
        ]
        proc = runner(argv, capture_output=True, text=True)
        if getattr(proc, "returncode", 1) != 0:
            return {
                "ok": False,
                "reason": "restore_gagal",
                "detail": str(getattr(proc, "stderr", ""))[:400],
            }
        tables = count_tables(socket_dir, DB_NAME, runner)
        # `expect_tables` diperlakukan sebagai batas MINIMUM: dump berisi tabel eksplisit,
        # sedangkan restore juga memasang tabel milik ekstensi (mis. PostGIS/vector).
        ok = tables is not None and (expect_tables is None or tables >= expect_tables)
        return {
            "ok": ok,
            "reason": None if ok else "jumlah_tabel_tidak_sesuai",
            "dump": str(dump_file),
            "tables": tables,
            "expected_tables": expect_tables,
            "cluster": str(base_dir),
            "mode": "temporary_pg16_socket_only",
        }
    finally:
        if sql_file and Path(sql_file).exists():
            Path(sql_file).unlink()
        stop_cluster(data_dir, runner)
        if not keep:
            shutil.rmtree(base_dir, ignore_errors=True)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verifikasi restore dump PostgreSQL pada klaster sementara (socket-only)."
    )
    parser.add_argument("--dump", required=True, help="berkas .sql.gz")
    parser.add_argument("--expect-tables", type=int, default=None)
    parser.add_argument("--keep", action="store_true", help="jangan hapus klaster setelah uji")
    parser.add_argument("--base-dir", default=str(BASE_DIR))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    hasil = verify(
        Path(args.dump),
        expect_tables=args.expect_tables,
        keep=args.keep,
        base_dir=Path(args.base_dir),
    )
    if args.json:
        print(json.dumps(hasil, indent=2, ensure_ascii=False))
    else:
        if hasil.get("ok"):
            print(
                f"OK restore ke klaster sementara: {hasil['tables']} tabel "
                f"(mode {hasil['mode']})"
            )
        else:
            print(f"GAGAL: {hasil.get('reason')} {hasil.get('detail') or ''}".strip())
    return 0 if hasil.get("ok") else 1


if __name__ == "__main__":  # pragma: no cover - entrypoint CLI
    raise SystemExit(main())
