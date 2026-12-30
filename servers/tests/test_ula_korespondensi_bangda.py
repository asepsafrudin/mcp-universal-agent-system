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


def test_search_korespondensi_internal_sort_date_and_pagination(monkeypatch):
    """Pencarian surat masuk internal Bangda mendukung sort, rentang tanggal, unit regex, dan offset."""
    sample_rows = [
        {
            "total_count": 42,
            "raw_pool_id": 2001,
            "unique_id": "uid-int-2001",
            "nomor_nd": "400.10.2/123/SUPD I/2026",
            "tanggal": datetime.date(2026, 12, 15),
            "dari": "Direktur SUPD I",
            "hal": "Nota Dinas Koordinasi",
            "owner_unit": "SUPD I",
            "data_group": "INTERNAL",
        }
    ]
    fake_conn = _FakeConnection(sample_rows)
    monkeypatch.setattr(korespondensi_pg, "_get_pg_connection", lambda: fake_conn)

    res = korespondensi_pg.search_korespondensi_bangda(
        query="400.10.2 123",
        unit="SUPD I",
        jenis="internal",
        tanggal_dari="2026-12-01",
        tanggal_sampai="2026-12-31",
        sort_by="tanggal",
        sort_order="asc",
        limit=10,
        offset=20,
    )

    assert res["count"] == 1
    assert res["total_count"] == 42
    assert res["offset"] == 20
    assert res["sort"] == {"sort_by": "tanggal", "sort_order": "asc"}
    assert "total_count" not in res["items"][0]

    sql = fake_conn.cursor_obj.executed_sql
    params = fake_conn.cursor_obj.executed_params
    assert "UPPER(COALESCE(r.data_group, '')) = 'INTERNAL'" in sql
    assert "ORDER BY r.tanggal ASC NULLS LAST, r.id ASC" in sql
    assert "LIMIT %s OFFSET %s" in sql
    assert r"\mSUPD\ I\M" in params
    assert "%400%10%2%123%" in params
    assert datetime.date(2026, 12, 1) in params
    assert datetime.date(2026, 12, 31) in params
    assert params[-2:] == (10, 20)


def test_search_korespondensi_dynamic_order_fragments_are_allowlisted(monkeypatch):
    fake_conn = _FakeConnection([])
    monkeypatch.setattr(korespondensi_pg, "_get_pg_connection", lambda: fake_conn)

    with pytest.raises(ValueError):
        korespondensi_pg.search_korespondensi_bangda(sort_by="tanggal; DROP TABLE x")
    with pytest.raises(ValueError):
        korespondensi_pg.search_korespondensi_bangda(sort_order="asc; DROP TABLE x")

    assert "DROP TABLE" not in (fake_conn.cursor_obj.executed_sql or "")


def test_search_korespondensi_keluar_excludes_internal_sekretariat(monkeypatch):
    """Filter jenis='keluar' tidak boleh salah menangkap sheet INTERNAL SEKRETARIAT."""
    fake_conn = _FakeConnection([])
    monkeypatch.setattr(korespondensi_pg, "_get_pg_connection", lambda: fake_conn)

    korespondensi_pg.search_korespondensi_bangda(jenis="keluar")
    assert "sekretariat" not in fake_conn.cursor_obj.executed_sql.lower()


def test_search_korespondensi_invalid_sort_or_date_returns_invalid_parameter(monkeypatch):
    """Endpoint /tools/call mengembalikan INVALID_PARAMETER untuk sort/tanggal tidak valid."""
    with TestClient(app) as client:
        r1 = client.post(
            "/tools/call",
            json={
                "tool": "ula_search_korespondensi_bangda",
                "payload": {"sort_by": "kolom_ilegal; DROP TABLE"},
            },
        )
        assert r1.status_code == 200
        assert r1.json()["success"] is False
        assert r1.json()["error_code"] == "INVALID_PARAMETER"

        r2 = client.post(
            "/tools/call",
            json={
                "tool": "ula_search_korespondensi_bangda",
                "payload": {"sort_order": "random"},
            },
        )
        assert r2.status_code == 200
        assert r2.json()["success"] is False
        assert r2.json()["error_code"] == "INVALID_PARAMETER"

        r3 = client.post(
            "/tools/call",
            json={
                "tool": "ula_search_korespondensi_bangda",
                "payload": {"tanggal_dari": "22-12-2026"},
            },
        )
        assert r3.status_code == 200
        assert r3.json()["success"] is False
        assert r3.json()["error_code"] == "INVALID_PARAMETER"
