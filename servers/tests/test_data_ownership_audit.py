"""Tes audit kepemilikan dan siklus hidup data (Roadmap Fase 4).

Audit ini adalah gerbang read-only: ia harus membuktikan bahwa setiap storage
runtime punya pemilik yang terdaftar di manifest, punya pemilik skema yang
benar-benar ada, tidak hidup di luar taksonomi `storage/`, tidak di-track git,
tidak menyimpan namespace `default`, dan punya cakupan backup yang dideklarasikan.

Tes memakai root sementara dan registri sintetis agar tidak menyentuh data nyata.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "scripts" / "ops" / "audit_data_ownership.py"


def _load_audit():
    # Impor sebagai paket namespace `scripts.ops` agar modul terdaftar di
    # sys.modules (dibutuhkan resolusi anotasi pada @dataclass).
    from scripts.ops import audit_data_ownership

    return audit_data_ownership


def _make_root(tmp_path: Path) -> Path:
    (tmp_path / "config").mkdir(parents=True)
    (tmp_path / "config" / "modular-servers.json").write_text(
        json.dumps({"servers": [{"id": "memory"}, {"id": "knowledge"}]}),
        encoding="utf-8",
    )
    (tmp_path / "servers" / "memory" / "tools").mkdir(parents=True)
    (tmp_path / "servers" / "memory" / "tools" / "database.py").write_text(
        "", encoding="utf-8"
    )
    (tmp_path / "storage" / "data").mkdir(parents=True)
    return tmp_path


def _make_sqlite(path: Path, namespaces) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as conn:
        conn.execute(
            "CREATE TABLE memories (id TEXT PRIMARY KEY, namespace TEXT NOT NULL)"
        )
        conn.executemany(
            "INSERT INTO memories VALUES (?, ?)",
            [(f"id{index}", namespace) for index, namespace in enumerate(namespaces)],
        )
    return path


def _record(audit, **overrides):
    base = {
        "storage_id": "mem",
        "owner_server": "memory",
        "schema_owner": "servers/memory/tools/database.py",
        "kind": "runtime",
        "engine": "sqlite",
        "role": "memory-sqlite",
        "env_vars": (),
        "default_path": "storage/data/mem.db",
        "namespace_table": "memories",
        "namespace_column": "namespace",
        "backup_coverage": "procedure",
        "retention_days": 14,
        "activation_env": None,
    }
    base.update(overrides)
    return audit.StorageRecord(**base)


def _codes(report):
    return [finding["code"] for finding in report["findings"]]


def test_owner_server_tidak_terdaftar_di_manifest_adalah_error(tmp_path):
    audit = _load_audit()
    root = _make_root(tmp_path)
    _make_sqlite(root / "storage" / "data" / "mem.db", ["puu:naskah:penyusun"])

    report = audit.evaluate(
        root,
        environ={},
        registry=(_record(audit, owner_server="tidak-ada"),),
        tracked=lambda _p: False,
    )

    assert "OWNER_NOT_IN_MANIFEST" in _codes(report)
    assert report["summary"]["errors"] >= 1


def test_pemilik_skema_yang_tidak_ada_adalah_error(tmp_path):
    audit = _load_audit()
    root = _make_root(tmp_path)
    _make_sqlite(root / "storage" / "data" / "mem.db", ["puu:naskah:penyusun"])

    report = audit.evaluate(
        root,
        environ={},
        registry=(_record(audit, schema_owner="servers/memory/tools/hilang.py"),),
        tracked=lambda _p: False,
    )

    assert "SCHEMA_OWNER_MISSING" in _codes(report)


def test_path_default_runtime_di_luar_storage_adalah_error(tmp_path):
    audit = _load_audit()
    root = _make_root(tmp_path)
    (root / "data").mkdir(parents=True)
    _make_sqlite(root / "data" / "mem.sqlite", ["puu:naskah:penyusun"])

    report = audit.evaluate(
        root,
        environ={},
        registry=(_record(audit, default_path="data/mem.sqlite"),),
        tracked=lambda _p: False,
    )

    assert "DEFAULT_PATH_OUTSIDE_STORAGE" in _codes(report)


def test_storage_runtime_yang_di_track_git_adalah_error(tmp_path):
    audit = _load_audit()
    root = _make_root(tmp_path)
    _make_sqlite(root / "storage" / "data" / "mem.db", ["puu:naskah:penyusun"])

    report = audit.evaluate(
        root,
        environ={},
        registry=(_record(audit),),
        tracked=lambda path: path == "storage/data/mem.db",
    )

    assert "TRACKED_IN_GIT" in _codes(report)
    assert report["storages"][0]["git_tracked"] is True


def test_namespace_default_adalah_error(tmp_path):
    audit = _load_audit()
    root = _make_root(tmp_path)
    _make_sqlite(root / "storage" / "data" / "mem.db", ["default", "puu:naskah:penyusun"])

    report = audit.evaluate(
        root, environ={}, registry=(_record(audit),), tracked=lambda _p: False
    )

    assert "FORBIDDEN_NAMESPACE" in _codes(report)
    assert report["storages"][0]["namespaces"]["counts"]["default"] == 1


def test_namespace_legacy_hanya_peringatan(tmp_path):
    audit = _load_audit()
    root = _make_root(tmp_path)
    _make_sqlite(
        root / "storage" / "data" / "mem.db",
        ["puu:naskah:penyusun", "shared_tech", "mcp_unified"],
    )

    report = audit.evaluate(
        root, environ={}, registry=(_record(audit),), tracked=lambda _p: False
    )

    assert "FORBIDDEN_NAMESPACE" not in _codes(report)
    assert "LEGACY_NAMESPACE" in _codes(report)
    assert report["summary"]["errors"] == 0
def test_audit_tidak_membuat_berkas_samping_wal(tmp_path):
    audit = _load_audit()
    root = _make_root(tmp_path)
    basis = root / "storage" / "data" / "mem.db"
    with sqlite3.connect(basis) as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("CREATE TABLE memories (id TEXT PRIMARY KEY, namespace TEXT)")
        conn.execute("INSERT INTO memories VALUES ('id1', 'shared_tech')")
    samping_sebelum = sorted(p.name for p in basis.parent.glob("mem.db-*"))

    audit.evaluate(
        root, environ={}, registry=(_record(audit),), tracked=lambda _p: False
    )

    samping_sesudah = sorted(p.name for p in basis.parent.glob("mem.db-*"))
    assert samping_sesudah == samping_sebelum


def test_namespace_ghs_diakui_sebagai_konvensi(tmp_path):
    """`ghs:*` adalah domain komunitas terisolasi pada registry namespace kanonik."""
    audit = _load_audit()
    root = _make_root(tmp_path)
    _make_sqlite(
        root / "storage" / "data" / "mem.db",
        ["ghs:komunitas:hasanah", "shared_tech"],
    )

    report = audit.evaluate(
        root, environ={}, registry=(_record(audit),), tracked=lambda _p: False
    )

    assert "LEGACY_NAMESPACE" not in _codes(report)


def test_namespace_free_form_tidak_dianggap_legacy(tmp_path):
    """Registri skill memakai namespace bebas (bukan konvensi memori)."""
    audit = _load_audit()
    root = _make_root(tmp_path)
    _make_sqlite(root / "storage" / "data" / "skills.db", ["development", "network"])

    report = audit.evaluate(
        root,
        environ={},
        registry=(_record(audit, namespace_free_form=True, default_path="storage/data/skills.db"),),
        tracked=lambda _p: False,
    )

    assert "LEGACY_NAMESPACE" not in _codes(report)
    assert "FORBIDDEN_NAMESPACE" not in _codes(report)


def test_namespace_free_form_tetap_menolak_default(tmp_path):
    audit = _load_audit()
    root = _make_root(tmp_path)
    _make_sqlite(root / "storage" / "data" / "skills.db", ["development", "default"])

    report = audit.evaluate(
        root,
        environ={},
        registry=(_record(audit, namespace_free_form=True, default_path="storage/data/skills.db"),),
        tracked=lambda _p: False,
    )

    assert "FORBIDDEN_NAMESPACE" in _codes(report)


def test_role_ganda_hanya_diperiksa_pada_storage_runtime(tmp_path):
    audit = _load_audit()
    root = _make_root(tmp_path)
    _make_sqlite(root / "storage" / "data" / "mem.db", ["shared_tech"])

    report = audit.evaluate(
        root,
        environ={},
        registry=(
            _record(audit, storage_id="aktif", kind="runtime"),
            _record(audit, storage_id="lama", kind="legacy", default_path="data/lama.db"),
        ),
        tracked=lambda _p: False,
    )

    assert "DUPLICATE_ROLE" not in _codes(report)


def test_storage_archive_tidak_memunculkan_warning_siklus_hidup(tmp_path):
    audit = _load_audit()
    root = _make_root(tmp_path)
    arsip = root / "storage" / "archive" / "lama.db"
    arsip.parent.mkdir(parents=True, exist_ok=True)
    _make_sqlite(arsip, ["shared_tech"])

    report = audit.evaluate(
        root,
        environ={},
        registry=(
            _record(
                audit,
                kind="archive",
                default_path="storage/archive/lama.db",
                schema_owner=None,
                backup_coverage="none",
            ),
        ),
        tracked=lambda _p: False,
    )

    codes = _codes(report)
    assert "LEGACY_STORAGE" not in codes
    assert "SCHEMA_OWNER_MISSING" not in codes
    assert "NO_BACKUP_COVERAGE" not in codes


def test_storage_runtime_tanpa_cakupan_backup_adalah_error(tmp_path):
    audit = _load_audit()
    root = _make_root(tmp_path)
    _make_sqlite(root / "storage" / "data" / "mem.db", ["puu:naskah:penyusun"])

    report = audit.evaluate(
        root,
        environ={},
        registry=(_record(audit, backup_coverage="none"),),
        tracked=lambda _p: False,
    )

    assert "NO_BACKUP_COVERAGE" in _codes(report)


def test_prosedur_backup_tanpa_snapshot_hanya_peringatan(tmp_path):
    audit = _load_audit()
    root = _make_root(tmp_path)
    _make_sqlite(root / "storage" / "data" / "mem.db", ["puu:naskah:penyusun"])

    report = audit.evaluate(
        root, environ={}, registry=(_record(audit),), tracked=lambda _p: False
    )

    assert "NO_BACKUP_COVERAGE" not in _codes(report)
    assert "SNAPSHOT_STALE" in _codes(report)


def test_cakupan_automated_tanpa_snapshot_hanya_peringatan(tmp_path):
    audit = _load_audit()
    root = _make_root(tmp_path)
    _make_sqlite(root / "storage" / "data" / "mem.db", ["puu:naskah:penyusun"])

    report = audit.evaluate(
        root,
        environ={},
        registry=(_record(audit, backup_coverage="automated", retention_days=14),),
        tracked=lambda _p: False,
    )

    assert "NO_BACKUP_COVERAGE" not in _codes(report)
    assert "SNAPSHOT_STALE" in _codes(report)


def test_postgres_automated_tidak_diperiksa_snapshot_sqlite(tmp_path):
    audit = _load_audit()
    root = _make_root(tmp_path)

    report = audit.evaluate(
        root,
        environ={},
        registry=(
            _record(
                audit,
                storage_id="mem-pg",
                engine="postgres",
                default_path=None,
                namespace_table=None,
                namespace_column=None,
                env_vars=("POSTGRES_URL",),
                backup_coverage="automated",
                role="memory-postgres",
            ),
        ),
        tracked=lambda _p: False,
    )

    assert "SNAPSHOT_STALE" not in _codes(report)


def test_postgres_tanpa_dsn_hanya_peringatan(tmp_path):
    audit = _load_audit()
    root = _make_root(tmp_path)

    report = audit.evaluate(
        root,
        environ={},
        registry=(
            _record(
                audit,
                storage_id="mem-pg",
                engine="postgres",
                default_path=None,
                namespace_table=None,
                namespace_column=None,
                env_vars=("POSTGRES_URL", "DATABASE_URL"),
                backup_coverage="automated",
                role="memory-postgres",
            ),
        ),
        tracked=lambda _p: False,
    )

    assert "DSN_UNCONFIGURED" in _codes(report)
    assert report["storages"][0]["path"] is None


def test_nilai_env_tidak_pernah_dicetak(tmp_path):
    audit = _load_audit()
    root = _make_root(tmp_path)
    _make_sqlite(root / "storage" / "data" / "mem.db", ["puu:naskah:penyusun"])
    rahasia = "postgresql://user:R4HASIA-SEKALI@localhost:5432/mcp"

    report = audit.evaluate(
        root,
        environ={
            "MEMORY_DB_PATH": str(root / "storage" / "data" / "mem.db"),
            "POSTGRES_URL": rahasia,
        },
        registry=(_record(audit, env_vars=("MEMORY_DB_PATH", "POSTGRES_URL")),),
        tracked=lambda _p: False,
    )
    dumped = json.dumps(report)

    assert "R4HASIA-SEKALI" not in dumped
    assert report["storages"][0]["env_configured"]["MEMORY_DB_PATH"] is True
    assert report["storages"][0]["env_configured"]["POSTGRES_URL"] is True


def test_override_env_dipakai_sebagai_path_efektif(tmp_path):
    audit = _load_audit()
    root = _make_root(tmp_path)
    override = root / "storage" / "lain" / "mem.db"
    _make_sqlite(override, ["puu:naskah:penyusun"])

    report = audit.evaluate(
        root,
        environ={"MEMORY_DB_PATH": str(override)},
        registry=(_record(audit, env_vars=("MEMORY_DB_PATH",)),),
        tracked=lambda _p: False,
    )

    assert report["storages"][0]["path"] == str(override)


def test_backup_yang_gagal_terdeteksi_dari_log(tmp_path):
    audit = _load_audit()
    root = _make_root(tmp_path)
    _make_sqlite(root / "storage" / "data" / "mem.db", ["puu:naskah:penyusun"])
    (root / "logs").mkdir(parents=True)
    log = root / "logs" / "mcp_db_backup.log"
    log.write_text(
        "2026-11-25 02:00:02 [INFO] === Memulai Database Backup ===\n"
        '{"ok": false, "error": "GDRIVE_FOLDER_ID tidak ditemukan di .env"}\n',
        encoding="utf-8",
    )

    report = audit.evaluate(
        root,
        environ={},
        registry=(_record(audit),),
        tracked=lambda _p: False,
        backup_log=log,
    )

    assert "BACKUP_JOB_FAILING" in _codes(report)
    assert report["backup_job"]["ok"] is False


def test_backup_gagal_format_baru_membawa_detail(tmp_path):
    audit = _load_audit()
    root = _make_root(tmp_path)
    _make_sqlite(root / "storage" / "data" / "mem.db", ["puu:naskah:penyusun"])
    (root / "logs").mkdir(parents=True)
    log = root / "logs" / "mcp_db_backup.log"
    log.write_text(
        json.dumps(
            {
                "ok": False,
                "generated_at": "2026-11-26T01:05:57+00:00",
                "results": [
                    {"target": "knowledge", "status": "dumped", "upload": "gagal",
                     "upload_error": "ResumableUploadError"}
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )

    report = audit.evaluate(
        root, environ={}, registry=(_record(audit),), tracked=lambda _p: False,
        backup_log=log,
    )

    pesan = [f["message"] for f in report["findings"] if f["code"] == "BACKUP_JOB_FAILING"]
    assert pesan and "ResumableUploadError" in pesan[0]


def test_exit_code_strict_mengikuti_temuan_error(tmp_path):
    audit = _load_audit()
    root = _make_root(tmp_path)
    _make_sqlite(root / "storage" / "data" / "mem.db", ["puu:naskah:penyusun"])

    bersih = audit.evaluate(
        root, environ={}, registry=(_record(audit),), tracked=lambda _p: False
    )
    kotor = audit.evaluate(
        root,
        environ={},
        registry=(_record(audit, owner_server="tidak-ada"),),
        tracked=lambda _p: False,
    )

    assert audit.exit_code(bersih, strict=True) == 0
    assert audit.exit_code(kotor, strict=True) == 1
    assert audit.exit_code(kotor, strict=False) == 0


@pytest.mark.parametrize("field", ["owner_server", "kind", "engine", "role"])
def test_registri_nyata_wajib_lengkap(field):
    audit = _load_audit()
    for record in audit.STORAGE_REGISTRY:
        assert getattr(record, field)


def test_storage_runtime_wajib_punya_pemilik_skema():
    audit = _load_audit()
    for record in audit.STORAGE_REGISTRY:
        if record.kind == "runtime":
            assert record.schema_owner, record.storage_id


def test_registri_nyata_memakai_enum_yang_sah():
    audit = _load_audit()
    for record in audit.STORAGE_REGISTRY:
        assert record.kind in audit.ALLOWED_KINDS, record.storage_id
        assert record.engine in audit.ALLOWED_ENGINES, record.storage_id
        assert record.backup_coverage in audit.ALLOWED_COVERAGE, record.storage_id


def test_semua_pemilik_registri_nyata_ada_di_manifest():
    audit = _load_audit()
    manifest_ids = audit.load_manifest_server_ids(ROOT)

    assert manifest_ids, "manifest modular-servers.json tidak terbaca"
    for record in audit.STORAGE_REGISTRY:
        assert record.owner_server in manifest_ids, record.storage_id


def test_registri_hub_tidak_menunjuk_path_workspace():
    """Registri hub hanya mengelola `storage/` dan `data/`; data proyek milik `workspace/`.

    Proyek di `workspace/<proyek>/` punya atributnya sendiri (PROJECT.md), termasuk basis
    data; mencampurnya ke registri hub akan mengaburkan kepemilikan.
    """
    audit = _load_audit()

    menyimpang = [
        (record.storage_id, record.default_path)
        for record in audit.STORAGE_REGISTRY
        if record.default_path and record.default_path.startswith("workspace/")
    ]

    assert not menyimpang, f"registri hub menunjuk data proyek workspace: {menyimpang}"


def test_registri_nyata_id_unik():
    audit = _load_audit()
    ids = [record.storage_id for record in audit.STORAGE_REGISTRY]

    assert len(ids) == len(set(ids))

