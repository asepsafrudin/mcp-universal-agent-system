"""Tes prosedur backup/restore SQLite (Roadmap Fase 4).

Prosedur ini harus dapat diuji tanpa menyentuh produksi: snapshot memakai API
`Connection.backup` (konsisten tanpa menghentikan layanan), retensi dijaga
eksplisit, dan uji restore selalu menulis ke berkas sementara `*_restore_test`.
"""
from __future__ import annotations

import gzip
import json
import sqlite3
from pathlib import Path

import pytest


def _snapshot_module():
    from scripts.maintenance import sqlite_snapshot

    return sqlite_snapshot


def _make_db(path: Path, rows: int = 3) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE memories (id TEXT PRIMARY KEY, namespace TEXT)")
        conn.executemany(
            "INSERT INTO memories VALUES (?, ?)",
            [(f"id{index}", "puu:naskah:penyusun") for index in range(rows)],
        )
    return path


def test_snapshot_menghasilkan_gzip_dan_manifest(tmp_path):
    module = _snapshot_module()
    source = _make_db(tmp_path / "data" / "memory.db")

    result = module.snapshot_storage(source, "memory_v2", tmp_path / "backups")

    assert result["status"] == "created"
    snapshot = Path(result["snapshot"])
    manifest = Path(result["manifest"])
    assert snapshot.exists() and snapshot.suffixes[-2:] == [".db", ".gz"]
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    assert len(payload["sha256"]) == 64
    assert payload["tables"] == 1
    assert payload["rows"] == {"memories": 3}
    assert payload["source_bytes"] > 0


def test_snapshot_tidak_mengubah_sumber(tmp_path):
    module = _snapshot_module()
    source = _make_db(tmp_path / "data" / "memory.db")
    sebelum = source.read_bytes()

    module.snapshot_storage(source, "memory_v2", tmp_path / "backups")

    assert source.read_bytes() == sebelum


def test_database_kosong_dilewati(tmp_path):
    module = _snapshot_module()
    kosong = tmp_path / "data" / "kosong.db"
    kosong.parent.mkdir(parents=True)
    kosong.write_bytes(b"")

    result = module.snapshot_storage(kosong, "empty", tmp_path / "backups")

    assert result["status"] == "skipped"
    assert result["reason"] == "berkas kosong"
    assert not list((tmp_path / "backups").rglob("*.gz"))


def test_sumber_hilang_dilaporkan_gagal_tanpa_exception(tmp_path):
    module = _snapshot_module()

    result = module.snapshot_storage(
        tmp_path / "tidak-ada.db", "hilang", tmp_path / "backups"
    )

    assert result["status"] == "missing"
    assert result["ok"] is False


def test_retensi_menyisakan_n_snapshot_terbaru(tmp_path):
    module = _snapshot_module()
    directory = tmp_path / "backups" / "memory_v2"
    directory.mkdir(parents=True)
    for index in range(5):
        (directory / f"memory_v2_2026010{index + 1}T000000Z.db.gz").write_bytes(b"x")

    dihapus = module.prune_snapshots(directory, keep=2)

    tersisa = sorted(path.name for path in directory.glob("*.db.gz"))
    assert len(tersisa) == 2
    assert tersisa == [
        "memory_v2_20260104T000000Z.db.gz",
        "memory_v2_20260105T000000Z.db.gz",
    ]
    assert len(dihapus) == 3


def test_restore_verify_menulis_berkas_restore_test(tmp_path):
    module = _snapshot_module()
    source = _make_db(tmp_path / "data" / "memory.db", rows=7)
    snapshot = module.snapshot_storage(source, "memory_v2", tmp_path / "backups")

    hasil = module.restore_verify(
        Path(snapshot["snapshot"]), tmp_path / "restore_test"
    )

    assert hasil["ok"] is True
    assert hasil["integrity"] == "ok"
    assert Path(hasil["restored"]).name.endswith("_restore_test.db")
    assert Path(hasil["restored"]).parent == tmp_path / "restore_test"
    assert hasil["rows"] == {"memories": 7}


def test_restore_verify_menolak_gzip_rusak(tmp_path):
    module = _snapshot_module()
    rusak = tmp_path / "rusak.db.gz"
    rusak.write_bytes(b"bukan gzip")

    hasil = module.restore_verify(rusak, tmp_path / "restore_test")

    assert hasil["ok"] is False
    assert hasil["reason"] == "gzip_atau_io_gagal"


def test_restore_verify_menolak_berkas_bukan_sqlite(tmp_path):
    module = _snapshot_module()
    palsu = tmp_path / "palsu.db.gz"
    with gzip.open(palsu, "wb") as handle:
        handle.write(b"ini bukan basis data sqlite" * 10)

    hasil = module.restore_verify(palsu, tmp_path / "restore_test")

    assert hasil["ok"] is False
    assert hasil["reason"] in {"integrity_gagal", "sqlite_tidak_terbaca"}


def test_restore_verify_menolak_snapshot_tidak_ada(tmp_path):
    module = _snapshot_module()

    hasil = module.restore_verify(tmp_path / "hilang.db.gz", tmp_path / "restore_test")

    assert hasil["ok"] is False
    assert hasil["reason"] == "snapshot_tidak_ada"


def test_seleksi_default_hanya_storage_runtime_sqlite():
    from scripts.ops import audit_data_ownership

    module = _snapshot_module()
    terpilih = module.select_targets(audit_data_ownership.STORAGE_REGISTRY)

    ids = {record.storage_id for record in terpilih}
    assert "memory_v2" in ids
    assert "memory_postgres_ltm" not in ids
    assert "decision_router_artifact" not in ids
    assert all(record.engine == "sqlite" for record in terpilih)
    assert all(record.kind == "runtime" for record in terpilih)


def test_seleksi_menyertakan_artefak_bila_diminta():
    from scripts.ops import audit_data_ownership

    module = _snapshot_module()
    terpilih = module.select_targets(
        audit_data_ownership.STORAGE_REGISTRY, include_artifacts=True
    )

    ids = {record.storage_id for record in terpilih}
    assert "decision_router_artifact" in ids or "document_index_active" in ids


@pytest.mark.parametrize("keep", [0, -1])
def test_keep_tidak_valid_ditolak(tmp_path, keep):
    module = _snapshot_module()

    with pytest.raises(ValueError):
        module.prune_snapshots(tmp_path, keep=keep)
