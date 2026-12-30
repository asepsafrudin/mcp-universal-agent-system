"""Regression tests for ULA security finding classification and input handling."""
from __future__ import annotations

import sqlite3

import pytest

from servers.ula.tools import db, korespondensi_pg, pdf_extractor, srikandi_archive


def test_orientation_detection_uses_resolved_tesseract_path(monkeypatch):
    captured = {}

    class Process:
        pid = 1

        def communicate(self, input, timeout):
            captured["input"] = input
            captured["timeout"] = timeout
            return b"Rotate: 0\\nOrientation confidence: 20\\n", b""

    def fake_popen(argv, **kwargs):
        captured["argv"] = argv
        captured["kwargs"] = kwargs
        return Process()

    monkeypatch.setattr(pdf_extractor.shutil, "which", lambda name: "/usr/bin/tesseract")
    monkeypatch.setattr(pdf_extractor.subprocess, "Popen", fake_popen)

    assert pdf_extractor._detect_orientation_osd(b"image-bytes") == 0
    assert captured["argv"][0] == "/usr/bin/tesseract"
    assert captured["input"] == b"image-bytes"


def test_orientation_detection_falls_back_if_tesseract_missing(monkeypatch):
    monkeypatch.setattr(pdf_extractor.shutil, "which", lambda _name: None)
    assert pdf_extractor._detect_orientation_osd(b"image-bytes") == 0


def test_query_intake_records_parameterizes_untrusted_filter_values(monkeypatch, tmp_path):
    db_file = tmp_path / "ula.db"
    monkeypatch.setattr(db, "DB_PATH", db_file)
    db.init_ula_db_schema()
    attack = "%' OR 1=1 --"
    result = db.query_intake_records(search=attack)

    assert result["total"] == 0
    assert result["items"] == []


def test_update_intake_status_uses_known_update_columns_and_parameter_values(monkeypatch, tmp_path):
    db_file = tmp_path / "ula.db"
    monkeypatch.setattr(db, "DB_PATH", db_file)
    db.init_ula_db_schema()
    intake_id = "ULA-TEST-SECURITY"
    with db.get_ula_db() as conn:
        conn.execute(
            "INSERT INTO ula_intake_records "
            "(intake_id, nomor_resi_sementara, waktu_registrasi_utc, kanal_asal, pengirim, "
            "perihal, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (intake_id, "RESI-TEST-SECURITY", "2026-01-01T00:00:00+00:00", "INTERNAL", "Pengirim", "Perihal", "now"),
        )

    malicious_value = "x', status_sync_srikandi = 'COMPROMISED' --"
    updated = db.update_intake_status(intake_id, catatan_loket=malicious_value)

    assert updated is not None
    assert updated["catatan_loket"] == malicious_value
    with sqlite3.connect(db_file) as conn:
        assert conn.execute(
            "SELECT status_sync_srikandi FROM ula_intake_records WHERE intake_id = ?", (intake_id,)
        ).fetchone()[0] == "PENDING_SRIKANDI_UPLOAD"


def test_track_surat_detail_keeps_identifier_as_parameter(monkeypatch):
    class Cursor:
        executed_sql = ""
        executed_params = ()

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def execute(self, sql, params):
            self.executed_sql = sql
            self.executed_params = params

        def fetchall(self):
            return []

    class Connection:
        def __init__(self):
            self.cursor_obj = Cursor()

        def cursor(self, **_kwargs):
            return self.cursor_obj

        def close(self):
            pass

    conn = Connection()
    monkeypatch.setattr(korespondensi_pg, "_get_pg_connection", lambda: conn)
    attack = "1 OR 1=1; DROP TABLE korespondensi_raw_pool"

    result = korespondensi_pg.track_surat_detail(attack)

    assert result["found"] is False
    assert "DROP TABLE" not in conn.cursor_obj.executed_sql
    assert conn.cursor_obj.executed_params[:5] == (attack,) * 5


def test_srikandi_archive_filters_are_parameterized_and_results_work(tmp_path):
    db_file = tmp_path / "srikandi.db"
    with sqlite3.connect(db_file) as conn:
        conn.executescript(
            """
            CREATE TABLE srikandi_surat (
                id INTEGER PRIMARY KEY, profile_id TEXT, module_source TEXT,
                nomor_naskah TEXT, tanggal_naskah TEXT, tanggal_diterima TEXT,
                tanggal_surat TEXT, pengirim TEXT, penerima TEXT, perihal TEXT,
                sifat_naskah TEXT, status_disposisi TEXT, isi_ringkas TEXT,
                local_file_path TEXT, detail_url TEXT, detail_metadata TEXT,
                verifikator_json TEXT, penandatangan_json TEXT, linimasa_json TEXT,
                lampiran_urls TEXT, raw_text TEXT, scraped_at TEXT
            );
            CREATE TABLE srikandi_lampiran (
                id INTEGER PRIMARY KEY, nomor_naskah TEXT, filename TEXT,
                file_type TEXT, file_size INTEGER, local_path TEXT,
                download_url TEXT, downloaded_at TEXT
            );
            CREATE TABLE srikandi_vector_index (
                id INTEGER PRIMARY KEY, nomor_naskah TEXT, perihal TEXT,
                tanggal_naskah TEXT, pengirim TEXT, filename TEXT,
                local_path TEXT, chunk_index INTEGER, chunk_text TEXT
            );
            INSERT INTO srikandi_surat (id, nomor_naskah, perihal) VALUES (1, 'A-1', 'valid');
            """
        )

    attack = "%' OR 1=1 --"
    result = srikandi_archive._search_srikandi_sync(query=attack, db_path=db_file)
    assert result["success"] is True
    assert result["total"] == 0

    result = srikandi_archive._search_srikandi_sync(query="valid", db_path=db_file)
    assert result["success"] is True
    assert result["total"] == 1
    assert result["items"][0]["perihal"] == "valid"
