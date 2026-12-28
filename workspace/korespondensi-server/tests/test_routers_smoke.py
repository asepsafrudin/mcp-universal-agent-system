"""Smoke tests untuk 9 router FastAPI, kontrol akses, dan utilitas keamanan."""

import sqlite3
from pathlib import Path
from fastapi.testclient import TestClient
from src.web_app import app
from src.security import scrub_sensitive


client = TestClient(app)


def test_scrub_sensitive_redacts_secrets():
    sample = "Error connecting postgresql://mcp_user:rahasia123@localhost:5433/db Bearer token_abc_123"
    cleaned = scrub_sensitive(sample)
    assert "rahasia123" not in cleaned
    assert "token_abc_123" not in cleaned
    assert "postgresql://[REDACTED]" in cleaned
    assert "Bearer [REDACTED]" in cleaned


def test_webhook_auth_fail_closed_and_success(monkeypatch):
    monkeypatch.setenv("WEBHOOK_SECRET", "Bearer test-secret-xyz")
    resp_no_auth = client.post("/api/webhook/sheets-sync", json={"sheetName": "Test", "row": 1})
    assert resp_no_auth.status_code == 401

    resp_bad = client.post(
        "/api/webhook/sheets-sync",
        json={"sheetName": "Test", "row": 1},
        headers={"Authorization": "Bearer wrong-token"},
    )
    assert resp_bad.status_code == 401

    resp_ok = client.post(
        "/api/webhook/sheets-sync",
        json={"sheetName": "Test", "row": 2},
        headers={"Authorization": "Bearer test-secret-xyz"},
    )
    assert resp_ok.status_code == 200
    assert resp_ok.json()["status"] == "success"


def test_admin_requires_key_when_configured(monkeypatch):
    monkeypatch.setenv("ADMIN_API_KEY", "super-admin-key")
    resp_denied = client.get("/api/admin/puu/tim")
    assert resp_denied.status_code == 403

    monkeypatch.setattr("src.routers.admin.execute_query", lambda *a, **kw: [{"id": 1, "nama_tim": "PUU"}])
    resp_ok = client.get("/api/admin/puu/tim", headers={"X-Admin-Key": "super-admin-key"})
    assert resp_ok.status_code == 200
    assert resp_ok.json()["status"] == "success"


def test_srikandi_download_validates_id_and_blocks_traversal(monkeypatch):
    resp_bad_id = client.get("/api/srikandi/lampiran/abc_invalid/download")
    assert resp_bad_id.status_code == 400

    # Simulasikan DB mengembalikan path di luar storage/
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE srikandi_lampiran (id INTEGER PRIMARY KEY, filename TEXT, local_path TEXT, file_type TEXT)")
    conn.execute("INSERT INTO srikandi_lampiran VALUES (1, 'passwd', '/etc/passwd', 'txt')")
    conn.commit()
    monkeypatch.setattr("src.routers.srikandi.get_db_connection", lambda: conn)

    resp_traversal = client.get("/api/srikandi/lampiran/1/download")
    assert resp_traversal.status_code == 403


def test_core_routers_smoke(monkeypatch):
    monkeypatch.setattr("src.routers.dashboard.execute_query", lambda *a, **kw: [])
    monkeypatch.setattr("src.routers.surat.execute_query", lambda *a, **kw: [])
    monkeypatch.setattr("src.routers.disposisi.execute_query", lambda *a, **kw: [])
    monkeypatch.setattr("src.routers.arsip.execute_query", lambda *a, **kw: [])
    monkeypatch.setattr("src.routers.master_istilah.execute_query", lambda *a, **kw: [])
    monkeypatch.setattr("src.services.cluster_service.ClusterService.get_cluster_overview", lambda: {"clusters": []})

    assert client.get("/api/dashboard/metrics").status_code == 200
    assert client.get("/api/surat-eksternal").status_code == 200
    assert client.get("/api/surat-internal").status_code == 200


def test_surat_sync_cooldown(monkeypatch):
    import src.routers.surat as surat_router

    monkeypatch.setattr(surat_router, "_last_sync_ts", 0.0)
    monkeypatch.setattr(surat_router, "trigger_etl_korespondensi", lambda: True)

    resp_first = client.post("/api/surat/sync")
    assert resp_first.status_code == 200
    assert resp_first.json()["status"] == "success"

    resp_second = client.post("/api/surat/sync")
    assert resp_second.status_code == 429
    assert client.get("/api/disposisi/options").status_code == 200
    assert client.get("/api/arsip/surat-keluar-puu").status_code == 200
    assert client.get("/api/clusters/overview").status_code == 200
    assert client.get("/api/master/istilah").status_code == 200
