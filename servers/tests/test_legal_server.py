"""
Unit dan integration tests untuk MCP Legal Server (port 8019).
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from servers.legal.main import app

EXPECTED_LEGAL_TOOLS = {
    "vane_search",
    "vane_legal_search",
    "vane_deep_research",
    "legal_verify_jurisdiction",
    "legal_verify_hierarchy",
    "legal_harmonization_matrix",
    "legal_opinion_irac",
}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_health_and_tools_discovery(client):
    """Memastikan server legal menemukan seluruh 7 tools kanonik."""
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["server"] == "legal"
    assert body["port"] == 8019
    assert set(body["tools"]) == EXPECTED_LEGAL_TOOLS

    tools_resp = client.get("/tools")
    assert tools_resp.status_code == 200
    assert tools_resp.json()["count"] == 7


def test_legal_verify_jurisdiction_execution(client):
    """Memastikan tool legal_verify_jurisdiction mengevaluasi kewenangan UU 23/2014."""
    payload = {
        "tool": "legal_verify_jurisdiction",
        "payload": {
            "text": "Pemerintah Daerah Kabupaten menyelenggarakan pelayanan kesehatan dan pengelolaan retribusi pasar.",
            "primary_kl": "KEMENDAGRI",
            "instrument_type": "PERDA_KABKOTA",
        },
    }
    resp = client.post("/tools/call", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "portfolio_analysis" in data["data"]


def test_legal_verify_hierarchy_execution(client):
    """Memastikan tool legal_verify_hierarchy memvalidasi kepatuhan UU 12/2011."""
    payload = {
        "tool": "legal_verify_hierarchy",
        "payload": {
            "text": "Pasal 1\nDalam Peraturan ini diatur kewenangan daerah.\nPasal 2\nKetentuan lebih lanjut diatur dalam Perbup.",
            "jenis_peraturan": "PERDA",
        },
    }
    resp = client.post("/tools/call", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "hierarchy_audit" in data["data"]


def test_legal_harmonization_matrix_execution(client):
    """Memastikan tool legal_harmonization_matrix menyusun matriks e-harmonisasi."""
    payload = {
        "tool": "legal_harmonization_matrix",
        "payload": {
            "rancangan_text": "Pasal 1\nKetentuan Umum terkait penyelenggaraan tata ruang.\nPasal 2\nRencana Detail Tata Ruang disusun oleh bupati.",
            "jenis_peraturan": "PERDA",
        },
    }
    resp = client.post("/tools/call", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "markdown_report" in data["data"]
    assert "status_harmonisasi" in data["data"]


def test_legal_opinion_irac_execution(client):
    """Memastikan tool legal_opinion_irac menghasilkan telaah hukum IRAC."""
    payload = {
        "tool": "legal_opinion_irac",
        "payload": {
            "case_summary": "Permohonan penyerahan aset fasilitas umum perumahan kepada pemerintah daerah yang belum diserahkan oleh pengembang pailit.",
            "judul_kasus": "Sengketa Fasos Fasum Pengembang Pailit",
        },
    }
    resp = client.post("/tools/call", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "markdown_document" in data["data"]
    assert "kesimpulan" in data["data"]


def test_mcp_jsonrpc_protocol_flow(client):
    """Memastikan endpoint /messages mendukung handshake MCP JSON-RPC 2.0 resmi."""
    # 1. Initialize
    init_req = {
        "jsonrpc": "2.0",
        "id": "init-1",
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "test-client", "version": "1.0.0"},
        },
    }
    resp = client.post("/messages", json=init_req)
    assert resp.status_code == 200
    init_data = resp.json()
    assert init_data["result"]["serverInfo"]["name"] == "mcp-legal-server"

    # 2. tools/list
    list_req = {
        "jsonrpc": "2.0",
        "id": "list-1",
        "method": "tools/list",
    }
    resp = client.post("/messages", json=list_req)
    assert resp.status_code == 200
    tools_list = resp.json()["result"]["tools"]
    tool_names = {t["name"] for t in tools_list}
    assert tool_names == EXPECTED_LEGAL_TOOLS
