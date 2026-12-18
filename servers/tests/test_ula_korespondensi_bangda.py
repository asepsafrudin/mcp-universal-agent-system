"""
Unit test untuk tool read-only korespondensi lintas-unit Ditjen Bangda
pada MCP ULA Server (``ula_search_korespondensi_bangda`` & ``ula_track_surat_detail``).
"""
from __future__ import annotations

import datetime
import uuid

from fastapi.testclient import TestClient
import pytest

from servers.ula import main as ula_main
from servers.ula.main import app
from servers.ula.tools import korespondensi_pg


class _FakeCursor:
    def __init__(self, rows):
        self._rows = rows
        self.executed_sql = None
        self.executed_params = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, sql, params=()):
        self.executed_sql = sql
        self.executed_params = params

    def fetchall(self):
        return self._rows


class _FakeConnection:
    def __init__(self, rows):
        self.rows = rows
        self.cursor_obj = _FakeCursor(rows)
        self.readonly = None
        self.autocommit = None
        self.closed = False

    def set_session(self, readonly=False, autocommit=False):
        self.readonly = readonly
        self.autocommit = autocommit

    def cursor(self, cursor_factory=None):
        return self.cursor_obj

    def close(self):
        self.closed = True


@pytest.fixture(autouse=True)
def _allow_ula_tools(monkeypatch):
    monkeypatch.setattr(ula_main, "_enforce_tool_access", lambda _t, _e: None)


def test_search_korespondensi_bangda_lintas_unit(monkeypatch):
    """Pencarian default tidak mengunci ke PUU dan menserialisasi date/UUID."""
    sample_rows = [
        {
            "raw_pool_id": 101,
            "unique_id": "uid-set-1",
            "nomor_nd": "100.4.2/0673/Set/bangda",
            "tanggal": datetime.date(2026, 6, 24),
            "dari": "Sekretariat Ditjen Bangda",
            "hal": "Undangan Rapat Koordinasi",
            "owner_unit": "SET",
            "diteruskan_kepada": "SUPD I",
            "ocr_uuid": uuid.UUID("12345678-1234-5678-1234-567812345678"),
        }
    ]
    fake_conn = _FakeConnection(sample_rows)
    monkeypatch.setattr(korespondensi_pg, "_get_pg_connection", lambda: fake_conn)

    res = korespondensi_pg.search_korespondensi_bangda(
        query="Rapat Koordinasi",
        unit=None,
        jenis="keluar",
        tahun=2026,
        limit=100,
    )

    assert res["count"] == 1
    assert res["limit"] == 50
    assert res["items"][0]["nomor_nd"] == "100.4.2/0673/Set/bangda"
    assert res["items"][0]["tanggal"] == "2026-06-24"
    assert "12345678-1234-5678-1234-567812345678" == res["items"][0]["ocr_uuid"]
    assert "ILIKE '%PUU%'" not in fake_conn.cursor_obj.executed_sql
    assert fake_conn.closed is True


def test_track_surat_detail_by_nomor_and_endpoint(monkeypatch):
    """Endpoint /tools/call untuk ula_track_surat_detail & validasi identifier."""
    sample_rows = [
        {
            "raw_pool_id": 5707,
            "unique_id": "uid-nd-5707",
            "nomor_nd": "004-06/SD.II/TU.SUPD.II/I/2026",
            "posisi": "SUPD II",
            "tanggal": datetime.date(2026, 1, 6),
        }
    ]
    fake_conn = _FakeConnection(sample_rows)
    monkeypatch.setattr(korespondensi_pg, "_get_pg_connection", lambda: fake_conn)

    with TestClient(app) as client:
        resp = client.post(
            "/tools/call",
            json={
                "tool": "ula_track_surat_detail",
                "payload": {"identifier": "004-06/SD.II/TU.SUPD.II/I/2026"},
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["success"] is True
        assert body["data"]["found"] is True
        assert body["data"]["matches"][0]["posisi"] == "SUPD II"

        bad_resp = client.post(
            "/tools/call",
            json={"tool": "ula_track_surat_detail", "payload": {"identifier": "  "}},
        )
        assert bad_resp.status_code == 200
        assert bad_resp.json()["success"] is False
        assert bad_resp.json()["error_code"] == "MISSING_PARAMETER"
