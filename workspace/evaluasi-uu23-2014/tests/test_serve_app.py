# -*- coding: utf-8 -*-
"""test_serve_app.py — Unit & Integration tests untuk FastAPI server kanal baca UU 23."""

from __future__ import annotations

import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from serve.serve_reports import app


@pytest.fixture(scope="module")
def client():
    return TestClient(app, raise_server_exceptions=False)


def test_health_endpoint(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data.get("status") == "ok"


def test_robots_txt(client):
    resp = client.get("/robots.txt")
    assert resp.status_code == 200
    assert "Disallow: /" in resp.text


def test_landing_page(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "Evaluasi" in resp.text or "Undang-Undang" in resp.text or "DATA" in resp.text


def test_api_usulan_list(client):
    resp = client.get("/api/usulan?objek=bab&id=VII")
    assert resp.status_code == 200
    data = resp.json()
    assert data.get("objek") == "bab"
    assert "items" in data
    assert isinstance(data["items"], list)


def test_api_usulan_detail(client):
    resp = client.get("/api/usulan/SARM-DAERAH-01-001")
    assert resp.status_code in (200, 404)
    if resp.status_code == 200:
        data = resp.json()
        assert data.get("id") == "SARM-DAERAH-01-001"
        assert "instansi" in data


def test_api_usulan_invalid_objek(client):
    resp = client.get("/api/usulan?objek=non_existent&id=123")
    assert resp.status_code == 400


def test_canvas_preview_bot_guard(client):
    resp = client.get(
        "/preview/canvas/SARM_KL_01",
        headers={"User-Agent": "WhatsApp/2.21.12.21 A"},
    )
    assert resp.status_code == 200
    assert "Pratinjau Naskah Terproteksi" in resp.text


def test_canvas_preview_internal_page(client):
    resp = client.get("/preview/canvas/SARM_KL_01")
    # In internal mode, returns 200 or 404 if pdf file not generated yet
    assert resp.status_code in (200, 403, 404)
