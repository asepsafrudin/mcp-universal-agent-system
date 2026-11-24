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
    "vane_scrape_url",
    "vane_7pillars_analyze",
    "legal_verify_jurisdiction",
    "legal_verify_hierarchy",
    "legal_harmonization_matrix",
    "legal_opinion_irac",
    "legal_audit_dim_docx",
    "legal_compare_dim_versions",
    "legal_evaluate_bphn_6d",
}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_health_and_tools_discovery(client):
    """Memastikan server legal menemukan seluruh 12 tools kanonik."""
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["server"] == "legal"
    assert body["port"] == 8019
    assert set(body["tools"]) == EXPECTED_LEGAL_TOOLS

    tools_resp = client.get("/tools")
    assert tools_resp.status_code == 200
    assert tools_resp.json()["count"] == 12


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


def test_legal_audit_dim_docx_and_compare_versions(client, tmp_path):
    """Memastikan tool legal_audit_dim_docx dan legal_compare_dim_versions mem-parsing multi-subdit, anomali, dan diff."""
    import docx

    def _build_sample_dim(path, col3_row2: str):
        d = docx.Document()
        t = d.add_table(rows=4, cols=6)
        headers = ["NO. DIM", "NASKAH RUU", "TANGGAPAN PEMERINTAH", "USUL PERUBAHAN", "KETERANGAN", "KONFIRMASI"]
        for i, h in enumerate(headers):
            t.rows[0].cells[i].text = h
        for i in range(6):
            t.rows[1].cells[i].text = f"({i+1})"

        # Row 2: Multi-subdit + inkonsistensi diksi berciri
        r2 = ["1", "BAB I\nPasal 1\nDaerah Kepulauan adalah daerah...", col3_row2,
              "KP:\nDaerah Berciri Kepulauan adalah...\n\nPerkim:\nDaerah Kepulauan adalah...",
              "KP:\nMenambahkan kata Berciri\n\nPerkim:\nPenyesuaian kriteria", "BAPPENAS"]
        for i, val in enumerate(r2):
            t.rows[2].cells[i].text = val

        # Row 3: Anomali TETAP tapi ada usulan berbeda
        r3 = ["2", "Pasal 2\nDana Perimbangan...", "TETAP",
              "KP:\nTransfer ke Daerah sesuai UU 1/2022", "KP:\nPenyesuaian UU HKPD", "KEMENKEU"]
        for i, val in enumerate(r3):
            t.rows[3].cells[i].text = val

        d.save(str(path))

    f_v1 = tmp_path / "dim_v1.docx"
    f_v2 = tmp_path / "dim_v2.docx"
    _build_sample_dim(f_v1, "DIUBAH")
    _build_sample_dim(f_v2, "PERUBAHAN REDAKSIONAL")

    # 1. Test legal_audit_dim_docx
    audit_resp = client.post(
        "/tools/call",
        json={"tool": "legal_audit_dim_docx", "payload": {"file_path": str(f_v2), "include_rows": True}},
    )
    assert audit_resp.status_code == 200
    audit_body = audit_resp.json()
    assert audit_body["success"] is True
    adata = audit_body["data"]
    assert adata["active_rows_count"] == 2
    assert adata["multi_subdit_rows_count"] == 1
    assert "INKONSISTENSI_DIKSI_BERCIRI" in adata["anomaly_distribution"]
    assert "TETAP_TAPI_ADA_USUL_BEDA" in adata["anomaly_distribution"]
    assert adata["subdit_contribution"]["usul_perubahan_col4"]["KP"] == 2
    assert adata["subdit_contribution"]["usul_perubahan_col4"]["PERKIM"] == 1
    assert adata["_security_context"]["untrusted_external_data"] is True

    # 2. Test legal_compare_dim_versions
    cmp_resp = client.post(
        "/tools/call",
        json={
            "tool": "legal_compare_dim_versions",
            "payload": {"file_path_a": str(f_v1), "file_path_b": str(f_v2)},
        },
    )
    assert cmp_resp.status_code == 200
    cmp_body = cmp_resp.json()
    assert cmp_body["success"] is True
    cdata = cmp_body["data"]
    assert cdata["identical_sha256"] is False
    assert cdata["summary"]["aligned_rows_with_cell_diffs"] == 1
    assert cdata["cell_diffs"][0]["changes"][0]["column_name"] == "TANGGAPAN"
    assert cdata["cell_diffs"][0]["changes"][0]["before"] == "DIUBAH"
    assert cdata["cell_diffs"][0]["changes"][0]["after"] == "PERUBAHAN REDAKSIONAL"


def test_legal_evaluate_bphn_6d_execution(client, monkeypatch):
    """Memastikan tool legal_evaluate_bphn_6d memanggil sintesis 6 dimensi BPHN dengan sukses."""
    from shared.legal.research.vane_connector import VaneConnector

    async def _mock_synthesize(self, *args, **kwargs):
        return {
            "success": True,
            "title": kwargs.get("title", "Evaluasi BPHN"),
            "provider": "openrouter",
            "model": "google/gemini-2.5-flash",
            "analysis": "# Laporan Evaluasi 6 Dimensi BPHN\n\n### Rekomendasi: PERTAHANKAN",
            "analysis_version": "6D-v2.0-BPHN-PHN.01.03-07",
        }

    monkeypatch.setattr(VaneConnector, "synthesize_6_dimensions_async", _mock_synthesize)

    payload = {
        "tool": "legal_evaluate_bphn_6d",
        "payload": {
            "text": "Pasal 1\nDalam Undang-Undang ini yang dimaksud dengan Daerah Berciri Kepulauan adalah...",
            "title": "RUU Daerah Kepulauan",
            "context_notes": "Sinkronisasi dengan UU HKPD dan UU 23/2014",
        },
    }
    resp = client.post("/tools/call", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    res_data = data["data"]
    assert res_data["title"] == "RUU Daerah Kepulauan"
    assert res_data["analysis_version"] == "6D-v2.0-BPHN-PHN.01.03-07"
    assert "PERTAHANKAN" in res_data["analysis_markdown"]
    assert "canvas_artifact" in res_data


