"""Uji job indeksasi knowledge malam + laporan WhatsApp (TASK-344)."""
import importlib.util
import json
from datetime import datetime
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parents[1]
SCRIPT = BASE / "scripts" / "ops" / "nightly_knowledge_index_wa.py"


@pytest.fixture(scope="module")
def job():
    spec = importlib.util.spec_from_file_location("nightly_knowledge_index_wa", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --- Normalisasi nomor ------------------------------------------------------

def test_jid_menerima_nomor_lokal_dan_internasional(job):
    assert job._jid("085717223889") == "6285717223889@s.whatsapp.net"
    assert job._jid("+62 857-1722-3889") == "6285717223889@s.whatsapp.net"


@pytest.mark.parametrize("nomor", ["0857172233889", "12345", "+62857172238890000"])
def test_jid_menolak_nomor_tidak_valid(job, nomor):
    with pytest.raises(ValueError):
        job._jid(nomor)


# --- Jendela kirim ----------------------------------------------------------

def test_within_send_window(job, monkeypatch):
    monkeypatch.setattr(job, "DEFAULT_WINDOW", "07:00-21:00")

    assert job.within_send_window(datetime(2026, 12, 3, 7, 0)) is True
    assert job.within_send_window(datetime(2026, 12, 3, 20, 59)) is True
    assert job.within_send_window(datetime(2026, 12, 3, 21, 0)) is False
    assert job.within_send_window(datetime(2026, 12, 3, 22, 30)) is False
    assert job.within_send_window(datetime(2026, 12, 3, 6, 59)) is False


# --- Penyusunan pesan -------------------------------------------------------

def test_build_message_pass(job):
    report = {
        "totals": {
            "files_indexed": 325, "chunks": 7332, "embedded_chunks": 7332,
            "files_errors": 0, "seconds": 1164.7,
        },
        "failed": [],
        "results": [
            {"namespace": "shared_docs_platform", "gate": "PASS", "chunk_count": 3527, "files_errors": 0},
        ],
    }

    pesan = job.build_message(report)

    assert "PASS semua" in pesan
    assert "shared_docs_platform — PASS · 3527 chunk" in pesan
    assert "19 menit" in pesan


def test_build_message_gagal(job):
    report = {
        "totals": {"files_indexed": 0, "chunks": 0, "embedded_chunks": 0, "files_errors": 2, "seconds": 60},
        "failed": ["shared_tech_scripts"],
        "results": [
            {"namespace": "shared_tech_scripts", "gate": "FAIL", "chunk_count": 0, "files_errors": 2},
        ],
    }

    pesan = job.build_message(report)

    assert "GAGAL: shared_tech_scripts" in pesan
    assert "Error berkas: 2" in pesan


def test_build_message_dipotong_di_batas_aman(job):
    report = {
        "totals": {"seconds": 1},
        "failed": [],
        "results": [
            {"namespace": f"test_korpus_{i}", "gate": "PASS", "chunk_count": i, "files_errors": 0}
            for i in range(400)
        ],
    }

    assert len(job.build_message(report)) <= job.MAX_WA_CHARS


# --- Report v2: delta & anomali (TASK-352 Fase A/D) -------------------------

def test_build_message_report_v2_menampilkan_delta_dan_anomali(job):
    report = {
        "report_version": 2,
        "totals": {
            "files_indexed": 3, "chunks": 900, "embedded_chunks": 900,
            "files_errors": 0, "seconds": 120, "chunk_delta": 120,
            "corpora_with_changes": 2,
        },
        "failed": [],
        "anomalies": [
            {"namespace": "puu:sipdades:app", "chunk_delta": 8554, "reason": "uji"},
        ],
        "results": [
            {"namespace": "puu:sipdades:app", "gate": "PASS", "chunk_count": 9942, "files_errors": 0},
        ],
    }

    pesan = job.build_message(report)

    assert "Δ chunk: +120 (2 korpus berubah)" in pesan
    assert "Anomali chunk: puu:sipdades:app (+8554)" in pesan
    assert "PASS semua" in pesan


def test_build_message_report_v1_tetap_kompatibel(job):
    report = {
        "totals": {"files_indexed": 1, "chunks": 10, "embedded_chunks": 10, "files_errors": 0, "seconds": 60},
        "failed": [],
        "results": [
            {"namespace": "shared_docs_platform", "gate": "PASS", "chunk_count": 10, "files_errors": 0},
        ],
    }

    pesan = job.build_message(report)

    assert "Δ chunk" not in pesan
    assert "Anomali" not in pesan
    assert "shared_docs_platform — PASS · 10 chunk" in pesan


# --- Antrean laporan tertunda ----------------------------------------------

def test_save_dan_send_pending(job, tmp_path, monkeypatch):
    pending = tmp_path / "pending.json"
    monkeypatch.setattr(job, "PENDING_PATH", pending)
    monkeypatch.setattr(job, "within_send_window", lambda now=None: True)
    terkirim = {}
    monkeypatch.setattr(
        job, "send_whatsapp",
        lambda message, recipient, attempts=3: terkirim.update({"msg": message, "to": recipient}) or True,
    )

    path = job.save_pending("laporan uji", "6285717223889@s.whatsapp.net")
    assert path.exists()
    assert json.loads(path.read_text())["message"] == "laporan uji"

    assert job.send_pending("6285717223889@s.whatsapp.net") == 0
    assert terkirim["msg"] == "laporan uji"
    assert not pending.exists(), "antrean harus dibersihkan setelah terkirim"


def test_send_pending_di_luar_jendela_tidak_mengirim(job, tmp_path, monkeypatch):
    pending = tmp_path / "pending.json"
    monkeypatch.setattr(job, "PENDING_PATH", pending)
    monkeypatch.setattr(job, "within_send_window", lambda now=None: False)
    dipanggil = {"count": 0}
    monkeypatch.setattr(
        job, "send_whatsapp",
        lambda *a, **k: dipanggil.update(count=dipanggil["count"] + 1) or True,
    )
    job.save_pending("laporan uji", "6285717223889@s.whatsapp.net")

    assert job.send_pending("6285717223889@s.whatsapp.net") == 1
    assert dipanggil["count"] == 0
    assert pending.exists(), "antrean harus dipertahankan"


def test_save_pending_tidak_menimpa_laporan_sebelumnya(job, tmp_path, monkeypatch):
    """Dua malam gagal kirim tidak boleh menghilangkan laporan pertama."""
    pending = tmp_path / "pending.json"
    monkeypatch.setattr(job, "PENDING_PATH", pending)

    job.save_pending("LAPORAN MALAM 1", "6285717223889@s.whatsapp.net")
    job.save_pending("LAPORAN MALAM 2", "6285717223889@s.whatsapp.net")

    payload = json.loads(pending.read_text())
    assert payload["pending_count"] == 2
    assert payload["messages"] == ["LAPORAN MALAM 1", "LAPORAN MALAM 2"]
    assert "LAPORAN MALAM 2" in payload["message"]
    assert "1 laporan sebelumnya belum terkirim" in payload["message"]


def test_select_nightly_corpora_mengikuti_manifest_ssot(job):
    corpora = job.select_nightly_corpora()

    assert "shared_docs_platform" in corpora
    assert "shared_tech_servers" in corpora
    assert "shared_tech_rust_crawler" in corpora
    assert "shared_tech_task_manager" in corpora
    assert "shared_config_contracts" not in corpora
    assert "shared_archive_legacy" not in corpora
    assert "shared_deploy_platform" not in corpora


def test_select_nightly_corpora_lewati_root_yang_tidak_ada_di_disk(job, tmp_path, monkeypatch):
    from shared import knowledge_namespace as kb_namespace

    existing_dir = tmp_path / "ada"
    existing_dir.mkdir()
    missing_dir = tmp_path / "tidak_ada"

    fake_registry = {
        "korpus_ada": {"root": str(existing_dir), "scope": "shared", "status": "aktif-kanonik"},
        "korpus_hilang": {"root": str(missing_dir), "scope": "app", "status": "aktif-terintegrasi-eksternal"},
        "korpus_arsip": {"root": str(existing_dir), "scope": "archive", "status": "aktif-kanonik"},
    }
    monkeypatch.setattr(kb_namespace, "registry", lambda force=False: fake_registry)

    corpora = job.select_nightly_corpora()
    assert corpora == ["korpus_ada"]


def test_build_message_menampilkan_files_deleted(job):
    msg = job.build_message(
        {
            "totals": {
                "files_indexed": 2,
                "chunks": 100,
                "embedded_chunks": 100,
                "files_errors": 0,
                "seconds": 60,
                "files_deleted": 5,
            },
            "failed": [],
            "results": [
                {"namespace": "shared_tasks_registry", "gate": "PASS", "chunk_count": 100, "files_errors": 0}
            ],
        }
    )
    assert "Berkas terhapus terdeteksi: 5" in msg
