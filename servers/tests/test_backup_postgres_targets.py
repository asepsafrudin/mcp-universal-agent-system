"""Tes perluasan backup PostgreSQL (TASK-318 / A1+A2).

Kontrak yang diuji tanpa menyentuh basis data produksi:

1. Dua target default: `mcp_knowledge` (`:5433`, mode host) dan `mcp` (`:5432`,
   mode `docker exec mcp-postgres`) — yang kedua belum pernah tercakup backup.
2. Env override per-target tidak saling bocor (`BACKUP_PG_*`).
3. Password tidak pernah masuk argv (hanya `PGPASSWORD`) — higiene secret.
4. `--dry-run` tidak menjalankan `pg_dump`, tidak menulis berkas, dan tetap
   melaporkan target yang akan diproses.
5. Retensi berkas lokal deterministik.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

# TASK-349 Fase F: `mod.main()` men-dump Postgres nyata; tanpa server lokal,
# langkah prune tak pernah tercapai (returncode 1 / KeyError prune).
def _postgres_tersedia() -> bool:
    import socket

    for port in (5432, 5433):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                return True
        except OSError:
            continue
    return False

_butuh_postgres = pytest.mark.skipif(
    not _postgres_tersedia(),
    reason="butuh Postgres lokal untuk dump nyata — TASK-349 Fase F",
)

ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "scripts" / "maintenance" / "backup_mcp_knowledge.py"


def _backup_module():
    # Impor sebagai paket namespace agar modul terdaftar di sys.modules
    # (dibutuhkan resolusi anotasi pada @dataclass).
    from scripts.maintenance import backup_mcp_knowledge

    return backup_mcp_knowledge


def test_dua_target_default_dengan_mode_berbeda():
    mod = _backup_module()
    targets = mod.load_targets({})

    assert set(targets) == {"knowledge", "app"}
    knowledge = targets["knowledge"]
    assert (knowledge.mode, knowledge.port, knowledge.database) == (
        "host",
        5433,
        "mcp_knowledge",
    )
    app = targets["app"]
    assert (app.mode, app.port, app.database) == ("docker", 5432, "mcp")
    assert app.container == "mcp-postgres"


def test_env_override_hanya_berlaku_pada_target_terkait():
    mod = _backup_module()
    targets = mod.load_targets(
        {
            "BACKUP_PG_KNOWLEDGE_PORT": "6543",
            "BACKUP_PG_KNOWLEDGE_DB": "knowledge_alt",
            "BACKUP_PG_APP_DB": "app_alt",
        }
    )

    assert targets["knowledge"].port == 6543
    assert targets["knowledge"].database == "knowledge_alt"
    assert targets["app"].database == "app_alt"
    assert targets["app"].port == 5432


def test_user_docker_diambil_dari_env_container():
    mod = _backup_module()

    class _Proc:
        returncode = 0
        stdout = "POSTGRES_USER=aseps\nPOSTGRES_DB=mcp\n"
        stderr = ""

    user = mod.container_user("mcp-postgres", runner=lambda *a, **k: _Proc())

    assert user == "aseps"


def test_user_docker_bisa_di_override_env():
    mod = _backup_module()

    targets = mod.load_targets({"BACKUP_PG_APP_USER": "operator_backup"})

    assert targets["app"].user == "operator_backup"


def test_komando_docker_memakai_user_bila_tersedia():
    mod = _backup_module()
    target = mod.load_targets({"BACKUP_PG_APP_USER": "aseps"})["app"]

    argv = mod.build_dump_command(target)

    assert "-U" in argv and "aseps" in argv


def test_komando_host_tidak_membawa_password_di_argv():
    mod = _backup_module()
    target = mod.load_targets({})["knowledge"]

    argv = mod.build_dump_command(target)

    assert argv[0] == "pg_dump"
    assert "-p" in argv and "5433" in argv
    assert all("rahasia" not in part for part in argv)
    assert target.password not in argv


def test_komando_docker_memakai_docker_exec():
    mod = _backup_module()
    target = mod.load_targets({})["app"]

    argv = mod.build_dump_command(target)

    assert argv[:3] == ["docker", "exec", "mcp-postgres"]
    assert "pg_dump" in argv
    assert "-d" in argv and "mcp" in argv


def _jalankan_cli(arahkan, *args):
    """Jalankan CLI pada proses terpisah agar tidak terpengaruh state in-process."""
    import subprocess
    import sys

    return subprocess.run(
        [sys.executable, str(MODULE_PATH), *args],
        capture_output=True,
        text=True,
        timeout=120,
        cwd=str(ROOT),
    )


def test_dry_run_tidak_menulis_berkas_dan_tetap_melaporkan_target(tmp_path):
    backup_dir = tmp_path / "postgres"

    hasil = _jalankan_cli(
        tmp_path,
        "--dry-run",
        "--json",
        "--backup-dir",
        str(backup_dir),
        "--skip-upload",
    )

    assert hasil.returncode == 0, hasil.stderr[-400:]
    payload = json.loads(hasil.stdout)
    assert {item["target"] for item in payload["results"]} == {"knowledge", "app"}
    assert all(item["status"] == "dry_run" for item in payload["results"])
    assert not list(backup_dir.rglob("*.gz"))


def test_verdict_mesin_ditulis_ke_stderr_untuk_log_unit(tmp_path):
    hasil = _jalankan_cli(tmp_path, "--dry-run", "--backup-dir", str(tmp_path / "pb"))

    assert hasil.returncode == 0, hasil.stderr[-400:]
    baris = [line for line in hasil.stderr.splitlines() if line.startswith("{")]
    assert baris, "verdict JSON harus tersedia di stderr agar terbaca dari log unit"
    verdict = json.loads(baris[-1])
    assert verdict["ok"] is True
    assert {item["target"] for item in verdict["results"]} == {"knowledge", "app"}


def test_nama_berkas_memuat_target_agar_retensi_drive_tidak_tumpang_tindih(tmp_path):
    mod = _backup_module()
    targets = mod.load_targets({})

    app = mod.dump_path(tmp_path, targets["app"], "20260101T000000Z")
    knowledge = mod.dump_path(tmp_path, targets["knowledge"], "20260101T000000Z")

    assert app.name.startswith("app_")
    assert knowledge.name.startswith("knowledge_")
    assert app.parent.name == "app" and knowledge.parent.name == "knowledge"


def test_service_account_dipakai_bila_tersedia(tmp_path):
    mod = _backup_module()
    sa = tmp_path / "sa.json"
    sa.write_text("{}", encoding="utf-8")

    found = mod.find_service_account_file(
        {"GDRIVE_SERVICE_ACCOUNT_FILE": str(sa)}, candidates=()
    )

    assert found == sa


def test_service_account_env_yang_tidak_ada_dilewati(tmp_path):
    mod = _backup_module()
    ada = tmp_path / "fallback.json"
    ada.write_text("{}", encoding="utf-8")

    found = mod.find_service_account_file(
        {"GDRIVE_SERVICE_ACCOUNT_FILE": str(tmp_path / "hilang.json")},
        candidates=(ada,),
    )

    assert found == ada


def test_tanpa_service_account_tidak_ada_yang_ditemukan(tmp_path):
    mod = _backup_module()

    assert mod.find_service_account_file({}, candidates=(tmp_path / "x.json",)) is None


def test_backend_rclone_dipilih_bila_tersedia():
    mod = _backup_module()

    assert mod.upload_backend({}, which=lambda name: "/usr/bin/rclone") == "rclone"


def test_backend_google_bila_rclone_tidak_ada():
    mod = _backup_module()

    assert mod.upload_backend({}, which=lambda name: None) == "google"


def test_backend_bisa_dipaksa_lewat_env():
    mod = _backup_module()

    assert mod.upload_backend(
        {"BACKUP_UPLOAD_BACKEND": "google"}, which=lambda name: "/usr/bin/rclone"
    ) == "google"
    assert mod.upload_backend(
        {"BACKUP_UPLOAD_BACKEND": "rclone"}, which=lambda name: None
    ) == "rclone"


def test_remote_spec_default_dan_override():
    mod = _backup_module()

    assert mod.rclone_remote_spec({}) == "gdrive:MCP-Backups/postgres"
    assert mod.rclone_remote_spec(
        {"BACKUP_RCLONE_REMOTE": "remote2:", "BACKUP_RCLONE_PATH": "arsip/db"}
    ) == "remote2:arsip/db"


def test_upload_rclone_memakai_copyto(tmp_path):
    mod = _backup_module()
    lokal = tmp_path / "app_mcp_20260101T000000Z.sql.gz"
    lokal.write_bytes(b"x")
    terpanggil = {}

    class _Proc:
        returncode = 0
        stdout = ""
        stderr = ""

    def runner(argv, **kwargs):
        terpanggil["argv"] = argv
        return _Proc()

    hasil = mod.upload_via_rclone(lokal, "gdrive:Arsip/db", runner=runner)

    assert hasil["ok"] is True
    argv = terpanggil["argv"]
    assert argv[:2] == ["rclone", "copyto"]
    assert argv[2] == str(lokal)
    assert argv[3] == "gdrive:Arsip/db/" + lokal.name


def test_prune_rclone_memakai_min_age_dan_include(tmp_path):
    mod = _backup_module()
    argv_dipakai = []

    class _Proc:
        returncode = 0
        stderr = ""

    def runner(argv, **kwargs):
        argv_dipakai.append(argv)
        stdout = (
            "app_mcp_lama.sql.gz\napp_mcp_lama2.sql.gz\n" if argv[1] == "lsf" else ""
        )
        return type("_P", (), {"returncode": 0, "stdout": stdout, "stderr": ""})()

    hasil = mod.prune_via_rclone(
        "gdrive:Arsip/db", ("app_",), retention_days=30, dry_run=True, runner=runner
    )

    lsf = argv_dipakai[0]
    assert lsf[:2] == ["rclone", "lsf"]
    assert "--min-age" in lsf and "30d" in lsf
    assert "app_*" in lsf
    assert hasil["candidates"] == 2
    assert hasil["dry_run"] is True
    assert all("--dry-run" in argv for argv in argv_dipakai[1:])


def test_retensi_default_60_hari():
    mod = _backup_module()

    targets = mod.load_targets({})

    assert targets["app"].retention_days == 60
    assert targets["knowledge"].retention_days == 60
    assert mod.RETENTION_DAYS == 60


def _siapkan_uji_main(monkeypatch, tmp_path, catatan):
    mod = _backup_module()
    monkeypatch.setattr(mod, "load_environment", lambda: None)
    monkeypatch.setattr(mod, "container_user", lambda *a, **k: None)
    monkeypatch.setattr(
        mod,
        "dump_target",
        lambda target, out_path, runner=None: {
            "ok": True,
            "path": str(out_path),
            "bytes": 1024,
        },
    )
    monkeypatch.setattr(
        mod,
        "upload_via_rclone",
        lambda local, remote, runner=None: {"ok": True, "remote": f"{remote}/{local.name}"},
    )

    def _prune(remote, prefixes, retention_days, dry_run=True, runner=None):
        catatan.setdefault("prune", []).append((retention_days, dry_run))
        return {"ok": True, "candidates": 0, "deleted": 0, "dry_run": dry_run}

    monkeypatch.setattr(mod, "prune_via_rclone", _prune)
    return mod


@_butuh_postgres
def test_prune_otomatis_setelah_upload_berhasil(monkeypatch, tmp_path):
    catatan = {}
    mod = _siapkan_uji_main(monkeypatch, tmp_path, catatan)

    kode = mod.main(["--backup-dir", str(tmp_path / "pb"), "--json"])

    assert kode == 0
    assert catatan["prune"] == [(60, False), (60, False)]


@_butuh_postgres
def test_no_prune_remote_mematikan_prune(monkeypatch, tmp_path):
    catatan = {}
    mod = _siapkan_uji_main(monkeypatch, tmp_path, catatan)

    kode = mod.main(["--no-prune-remote", "--backup-dir", str(tmp_path / "pb"), "--json"])

    assert kode == 0
    assert "prune" not in catatan


@_butuh_postgres
def test_prune_preview_tidak_menghapus(monkeypatch, tmp_path):
    catatan = {}
    mod = _siapkan_uji_main(monkeypatch, tmp_path, catatan)

    kode = mod.main(["--prune-preview", "--skip-upload", "--backup-dir", str(tmp_path / "pb"), "--json"])

    assert kode == 0
    assert catatan["prune"] == [(60, True), (60, True)]


def test_status_target_tidak_memuat_password():
    mod = _backup_module()
    target = mod.load_targets({})["knowledge"]

    ringkas = mod.describe_target(target)
    teks = json.dumps(ringkas)

    assert ringkas["database"] == "mcp_knowledge"
    assert "password" not in ringkas
    if target.password:
        assert target.password not in teks


def test_inspect_dump_mendeteksi_kelengkapan_dan_objek(tmp_path):
    import gzip as gz

    mod = _backup_module()
    dump = tmp_path / "mcp_knowledge_20260101T000000Z.sql.gz"
    isi = (
        b"SET statement_timeout = 0;\n"
        b"CREATE TABLE public.memories (id uuid);\n"
        b"CREATE TABLE public.ltm_memory (id uuid);\n"
        b"COPY public.memories (id) FROM stdin;\n"
        b"\\N\n"
        b"\\.\n"
        b"-- PostgreSQL database dump complete\n"
    )
    with gz.open(dump, "wb") as handle:
        handle.write(isi)

    ringkas = mod.inspect_dump(dump)

    assert ringkas["ok"] is True
    assert ringkas["complete"] is True
    assert ringkas["create_table"] == 2
    assert ringkas["copy_blocks"] == 1
    assert ringkas["bytes"] > 0


def test_inspect_dump_menandai_gzip_rusak(tmp_path):
    mod = _backup_module()
    rusak = tmp_path / "rusak.sql.gz"
    rusak.write_bytes(b"bukan gzip sama sekali")

    ringkas = mod.inspect_dump(rusak)

    assert ringkas["ok"] is False
    assert ringkas["reason"] == "gzip_rusak"


def test_ekstraksi_gzip_menghasilkan_sql_teks(tmp_path):
    import gzip as gz

    mod = _backup_module()
    dump = tmp_path / "mcp.sql.gz"
    with gz.open(dump, "wb") as handle:
        handle.write(b"SET statement_timeout = 0;\nCREATE TABLE t (id int);\n")

    hasil = mod.extract_sql(dump, tmp_path / "restore")

    isi = hasil.read_bytes()
    assert isi.startswith(b"SET statement_timeout")
    assert not isi.startswith(b"\x1f\x8b")
    assert hasil.parent.name == "restore"


def test_retensi_lokal_menyisakan_n_terbaru(tmp_path):
    mod = _backup_module()
    direktori = tmp_path / "postgres" / "knowledge"
    direktori.mkdir(parents=True)
    for hari in range(1, 6):
        (direktori / f"mcp_knowledge_2026010{hari}T000000Z.sql.gz").write_bytes(b"x")

    dihapus = mod.prune_local(direktori, keep=2)

    tersisa = sorted(p.name for p in direktori.glob("*.sql.gz"))
    assert len(tersisa) == 2
    assert tersisa[-1].startswith("mcp_knowledge_20260105")
    assert len(dihapus) == 3


@pytest.mark.parametrize("keep", [0, -3])
def test_retensi_keep_tidak_valid_ditolak(tmp_path, keep):
    mod = _backup_module()

    with pytest.raises(ValueError):
        mod.prune_local(tmp_path, keep=keep)


def test_target_tidak_dikenal_ditolak(tmp_path, capsys):
    mod = _backup_module()

    kode = mod.main(
        [
            "--dry-run",
            "--target",
            "tidak-ada",
            "--backup-dir",
            str(tmp_path / "postgres"),
        ]
    )

    assert kode == 2


def test_loader_resmi_dipakai_bukan_dotenv_root():
    """A1: skrip tidak boleh bergantung pada `.env` di root repo yang tidak ada."""
    isi = MODULE_PATH.read_text(encoding="utf-8")

    assert "scripts.load_env" in isi or "from scripts.load_env import" in isi
    assert 'load_dotenv(os.path.join(PROJECT_ROOT, ".env"))' not in isi
