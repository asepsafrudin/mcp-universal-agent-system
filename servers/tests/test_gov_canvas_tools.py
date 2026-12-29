"""
Unit dan integration test untuk wrapper MCP `gov_canvas_tools`
(`render_visual_block`, `compose_briefing_canvas`, `mutate_visual_canvas`).
"""
from __future__ import annotations

from fastapi.testclient import TestClient
import pytest

from servers.office.main import app
from servers.office.tools import gov_canvas_tools


@pytest.fixture(autouse=True)
def _isolate_diagram_storage(monkeypatch, tmp_path):
    """Isolasi direktori state/exports ke tmp_path agar tes tidak mengotori storage/."""
    monkeypatch.setattr(gov_canvas_tools, "_STATE_DIR", tmp_path / "state")
    monkeypatch.setattr(gov_canvas_tools, "_EXPORT_DIR", tmp_path / "exports")


def test_compose_mutate_and_png_export_end_to_end():
    """Menguji compose_briefing_canvas (PNG export) lalu mutate_visual_canvas."""
    with TestClient(app) as client:
        compose_resp = client.post(
            "/tools/call",
            json={
                "tool": "compose_briefing_canvas",
                "payload": {
                    "mode": "doc_attachment",
                    "title": "Ringkasan Nota Dinas",
                    "export_png": True,
                    "blocks": [
                        {
                            "block_id": "kpi",
                            "col_span": 12,
                            "type": "callout_summary",
                            "data": {"cards": [{"label": "Total", "value": "8 Berkas"}]},
                        },
                        {
                            "block_id": "alur",
                            "col_span": 12,
                            "type": "flow_network",
                            "data": {"mermaid": "flowchart LR\n  A[\"ULA\"] --> B[\"PUU\"]"},
                        },
                    ],
                },
            },
        )
        assert compose_resp.status_code == 200
        body = compose_resp.json()
        assert body["success"] is True, body
        canvas_id = body["data"]["canvas_id"]
        assert body["data"]["png_path"].endswith(".png")
        assert "<svg" in body["data"]["svg"]

        mutate_resp = client.post(
            "/tools/call",
            json={
                "tool": "mutate_visual_canvas",
                "payload": {
                    "canvas_id": canvas_id,
                    "operations": [
                        {"op": "remove_block", "block_id": "alur"},
                        {"op": "update_meta", "title": "Judul Baru"},
                    ],
                },
            },
        )
        assert mutate_resp.status_code == 200
        m_body = mutate_resp.json()
        assert m_body["success"] is True, m_body
        assert "Judul Baru" in m_body["data"]["svg"]


def test_mutate_rejects_path_traversal_canvas_id():
    """Memastikan canvas_id tidak valid/path traversal ditolak."""
    with TestClient(app) as client:
        resp = client.post(
            "/tools/call",
            json={
                "tool": "mutate_visual_canvas",
                "payload": {
                    "canvas_id": "../etc/passwd",
                    "operations": [{"op": "remove_block", "block_id": "x"}],
                },
            },
        )
        assert resp.status_code == 200
        assert resp.json()["success"] is False


def test_render_structured_graph_via_mcp():
    """Menguji primitif structured_graph (graphlay) melalui render_visual_block."""
    with TestClient(app) as client:
        resp = client.post(
            "/tools/call",
            json={
                "tool": "render_visual_block",
                "payload": {
                    "mode": "chatbot_canvas",
                    "title": "Uji Structured Graph",
                    "block": {
                        "block_id": "sg_mcp",
                        "col_span": 12,
                        "type": "structured_graph",
                        "data": {
                            "direction": "LR",
                            "groups": [{"id": "g1", "label": "Tim Teknis", "tone": "info"}],
                            "nodes": [
                                {"id": "a", "label": "Input", "group_id": "g1"},
                                {"id": "b", "label": "Validasi", "group_id": "g1", "tone": "success"},
                            ],
                            "edges": [{"from": "a", "to": "b", "label": "Proses"}],
                        },
                    },
                },
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["success"] is True, body
        assert "Tim Teknis" in body["data"]["svg"]
        assert "Validasi" in body["data"]["svg"]
