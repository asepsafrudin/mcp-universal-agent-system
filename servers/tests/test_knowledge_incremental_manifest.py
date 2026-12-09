"""Uji manifest incremental + prune fail-closed (TASK-352 Fase B).

Cakupan:
- ``unchanged`` -> ``skipped/unchanged``; isi berubah -> re-index ``change=changed``;
- konfigurasi chunking berubah -> re-index walau isi sama;
- kolisi path lintas korpus tidak membajak ``project`` pemilik;
- berkas hilang terdeteksi dan prune **dry-run default** menulis manifest
  tanpa mengubah DB; ``apply=True`` menghapus + verifikasi jumlah non-kosong;
- daftar target kosong / target masih ada -> abort (fail-closed).
"""
import json
import sqlite3

import pytest

from servers.knowledge.tools import database


@pytest.fixture
def knowledge_db(tmp_path, monkeypatch):
    path = tmp_path / "knowledge.sqlite"
    monkeypatch.setattr(database, "DB_PATH", str(path))
    database.init_database()
    return path


def _berkas(tmp_path, name="a.md", isi=None):
    path = tmp_path / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(isi or ("# Dokumen\n\n" + "isi uji. " * 200), encoding="utf-8")
    return path


def test_berkas_tak_berubah_dilewati(knowledge_db, tmp_path):
    path = _berkas(tmp_path)

    pertama = database.index_file(project="test_manifest", file_path=str(path))
    kedua = database.index_file(project="test_manifest", file_path=str(path))

    assert pertama["status"] == "indexed"
    assert pertama["change"] == "new"
    assert kedua["status"] == "skipped"
    assert kedua["reason"] == "unchanged"


def test_isi_berubah_di_reindex(knowledge_db, tmp_path):
    path = _berkas(tmp_path)
    database.index_file(project="test_manifest", file_path=str(path))

    path.write_text("# Dokumen\n\n" + "isi uji berubah total. " * 200, encoding="utf-8")
    hasil = database.index_file(project="test_manifest", file_path=str(path))

    assert hasil["status"] == "indexed"
    assert hasil["change"] == "changed"


def test_konfigurasi_chunk_berubah_memicu_reindex(knowledge_db, tmp_path):
    path = _berkas(tmp_path)
    awal = database.index_file(project="test_manifest", file_path=str(path))
    assert awal["chunk_config_hash"] == database.chunk_config_hash()

    # Ukuran chunk berbeda -> sidik konfigurasi berbeda -> wajib re-index.
    hasil = database.index_file(
        project="test_manifest", file_path=str(path), chunk_size=400
    )

    assert hasil["status"] == "indexed"
    assert hasil["change"] == "forced"
    assert hasil["chunk_config_hash"] != awal["chunk_config_hash"]


def test_kolisi_path_tidak_membajak_project_lain(knowledge_db, tmp_path):
    path = _berkas(tmp_path)
    database.index_file(project="test_pemilik", file_path=str(path))

    hasil = database.index_file(project="test_penyusup", file_path=str(path))

    assert hasil["status"] == "skipped"
    assert hasil["reason"] == "path_collision"
    assert hasil["owner"] == "test_pemilik"

    with sqlite3.connect(knowledge_db) as conn:
        project = conn.execute(
            "SELECT project FROM indexed_files WHERE file_path = ?", (str(path),)
        ).fetchone()[0]
    assert project == "test_pemilik"


def test_scan_manifest_mengklasifikasi_new_changed_deleted(knowledge_db, tmp_path):
    root = tmp_path / "korpus"
    root.mkdir()
    stabil = _berkas(root, "stabil.md")
    berubah = _berkas(root, "berubah.md")
    hilang = _berkas(root, "hilang.md")
    for path in (stabil, berubah, hilang):
        database.index_file(project="test_scan", file_path=str(path))

    berubah.write_text("# Berubah\n\n" + "isi baru. " * 100, encoding="utf-8")
    _berkas(root, "baru.md")
    hilang.unlink()

    hasil = database.scan_manifest("test_scan", str(root))

    assert hasil["counts"]["unchanged"] == 1
    assert hasil["counts"]["changed"] == 1
    assert hasil["counts"]["new"] == 1
    assert hasil["counts"]["deleted"] == 1
    assert str(hilang.resolve()) in hasil["deleted_files"]


def test_prune_dry_run_menulis_manifest_tanpa_mutasi(knowledge_db, tmp_path):
    root = tmp_path / "korpus"
    root.mkdir()
    path = _berkas(root, "akan-hilang.md")
    database.index_file(project="test_prune", file_path=str(path))
    path.unlink()

    deleted = database.find_deleted_files("test_prune", str(root), [])
    assert deleted == [str(path.resolve())]

    hasil = database.prune_deleted_files(
        "test_prune", deleted, apply=False, manifest_dir=tmp_path / "manifest"
    )

    assert hasil["success"] is True
    assert hasil["dry_run"] is True
    assert hasil["deleted_chunks"] == 0
    manifest = json.loads(open(hasil["manifest_path"], encoding="utf-8").read())
    assert manifest["expected_chunks"] > 0
    assert manifest["targets"][0]["file_path"] == str(path.resolve())

    with sqlite3.connect(knowledge_db) as conn:
        sisa = conn.execute(
            "SELECT COUNT(*) FROM knowledge_chunks WHERE project = ?", ("test_prune",)
        ).fetchone()[0]
    assert sisa > 0, "dry-run tidak boleh mengubah DB"


def test_prune_apply_menghapus_dan_terverifikasi(knowledge_db, tmp_path):
    root = tmp_path / "korpus"
    root.mkdir()
    path = _berkas(root, "hilang.md")
    tetap = _berkas(root, "tetap.md")
    database.index_file(project="test_prune", file_path=str(path))
    database.index_file(project="test_prune", file_path=str(tetap))
    path.unlink()

    deleted = database.find_deleted_files("test_prune", str(root), [str(tetap)])
    hasil = database.prune_deleted_files(
        "test_prune", deleted, apply=True, manifest_dir=tmp_path / "manifest"
    )

    assert hasil["success"] is True
    assert hasil["verified"] is True
    assert hasil["deleted_chunks"] == hasil["expected_chunks"] > 0
    assert hasil["remaining_chunks"] == 0

    with sqlite3.connect(knowledge_db) as conn:
        sisa = conn.execute(
            "SELECT COUNT(*) FROM knowledge_chunks WHERE file_path = ?", (str(path),)
        ).fetchone()[0]
        tetap_chunk = conn.execute(
            "SELECT COUNT(*) FROM knowledge_chunks WHERE file_path = ?", (str(tetap),)
        ).fetchone()[0]
    assert sisa == 0
    assert tetap_chunk > 0, "berkas lain tidak boleh ikut terhapus"


def test_prune_abort_bila_daftar_kosong(knowledge_db, tmp_path):
    hasil = database.prune_deleted_files(
        "test_prune", [], apply=True, manifest_dir=tmp_path
    )

    assert hasil["success"] is False
    assert hasil["error_code"] == "EMPTY_MANIFEST"


def test_prune_abort_bila_target_masih_ada(knowledge_db, tmp_path):
    path = _berkas(tmp_path, "masih-ada.md")
    database.index_file(project="test_prune", file_path=str(path))

    hasil = database.prune_deleted_files(
        "test_prune", [str(path)], apply=True, manifest_dir=tmp_path
    )

    assert hasil["success"] is False
    assert hasil["error_code"] == "TARGET_STILL_EXISTS"


# --- Sidik konfigurasi & kompatibilitas (TASK-354) --------------------------

def test_sidik_tidak_berubah_saat_daftar_ekstensi_berubah(monkeypatch):
    awal = database.chunk_config_hash()
    monkeypatch.setattr(
        database, "TEXT_EXTENSIONS", frozenset({".md", ".tsx", ".jsx", ".vue"})
    )

    assert database.chunk_config_hash() == awal


def test_sidik_lama_format_ext_dianggap_kompatibel():
    lama = database._legacy_config_hash(
        database.DEFAULT_CHUNK_SIZE, database.DEFAULT_CHUNK_OVERLAP
    )

    assert lama != database.chunk_config_hash()
    assert database.is_config_compatible(lama) is True


def test_baris_legacy_tidak_di_reindex(knowledge_db, tmp_path):
    """Baris dengan sidik format lama (ext=) tetap dilewati setelah ekstensi ditambah."""
    path = _berkas(tmp_path)
    database.index_file(project="test_manifest", file_path=str(path))

    lama = database._legacy_config_hash(
        database.DEFAULT_CHUNK_SIZE, database.DEFAULT_CHUNK_OVERLAP
    )
    with sqlite3.connect(knowledge_db) as conn:
        conn.execute(
            "UPDATE indexed_files SET chunk_config_hash = ? WHERE file_path = ?",
            (lama, str(path)),
        )

    hasil = database.index_file(project="test_manifest", file_path=str(path))

    assert hasil["status"] == "skipped"
    assert hasil["reason"] == "unchanged"


def test_baris_tanpa_sidik_dianggap_default(knowledge_db, tmp_path):
    """Baris pra-TASK-352 (hash NULL) dilewati bila parameter = default 1000/200."""
    path = _berkas(tmp_path)
    database.index_file(project="test_manifest", file_path=str(path))

    with sqlite3.connect(knowledge_db) as conn:
        conn.execute(
            "UPDATE indexed_files SET chunk_config_hash = NULL WHERE file_path = ?",
            (str(path),),
        )

    default = database.index_file(project="test_manifest", file_path=str(path))
    assert default["status"] == "skipped"
    assert default["reason"] == "unchanged"

    # Parameter non-default tidak boleh diasumsikan -> wajib re-index.
    lain = database.index_file(
        project="test_manifest", file_path=str(path), chunk_size=400
    )
    assert lain["status"] == "indexed"
    assert lain["change"] == "forced"


def test_berkas_tsx_dan_jsx_terindeks(knowledge_db, tmp_path):
    hasil = {}
    for nama, isi in {
        "page.tsx": "export default function Page() {\n  return <div>halo</div>;\n}\n",
        "Card.jsx": "export const Card = () => <span>kartu</span>;\n",
    }.items():
        path = _berkas(tmp_path, nama, isi)
        hasil[nama] = database.index_file(project="test_manifest", file_path=str(path))

    assert hasil["page.tsx"]["status"] == "indexed"
    assert hasil["Card.jsx"]["status"] == "indexed"


