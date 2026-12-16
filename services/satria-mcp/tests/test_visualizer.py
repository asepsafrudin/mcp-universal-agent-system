"""Unit tests untuk tool `buat_visualisasi` pada Satria MCP."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from config import SatriaMcpSettings
from server import create_app
from visualizer import VisualizationInputError, generate_visualization


def _make_client() -> TestClient:
    cfg = SatriaMcpSettings(
        host="127.0.0.1",
        port=8107,
        deployment_mode="retail",
        free_token="tok-free-test",
        pro_token="tok-pro-test",
        instansi_token="tok-instansi-test",
        pg_dsn="",
        redis_url="",
        mcp_unified_url="http://127.0.0.1:8000",
        jev_url="http://127.0.0.1:8009",
        maf_url="http://127.0.0.1:8010",
        vane_searxng_url="http://127.0.0.1:8091",
        doctr_ocr_url="http://127.0.0.1:8090",
    )
    return TestClient(create_app(cfg))


def test_generate_bar_and_pie_chart_escapes_html() -> None:
    res_bar = generate_visualization(
        {
            "kind": "chart",
            "chart_type": "bar",
            "title": "Realisasi <Anggaran>",
            "labels": ["Q1", "Q2", "Q3"],
            "series": [{"name": "APBD <2026>", "values": [100, 250, 180]}],
            "artifact_id": "chart anggaran 2026!",
        }
    )
    assert res_bar["artifact_mime"] == "text/html"
    assert res_bar["artifact_identifier"] == "chart-anggaran-2026"
    assert "<svg" in res_bar["code"]
    assert "<script>alert" not in res_bar["code"]
    assert "&lt;Anggaran&gt;" in res_bar["code"]

    res_pie = generate_visualization(
        {
            "kind": "chart",
            "chart_type": "doughnut",
            "title": "Komposisi Urusan",
            "labels": ["Wajib Dasar", "Wajib Non-Dasar", "Pilihan"],
            "series": [{"name": "Porsi", "values": [60, 25, 15]}],
        }
    )
    assert res_pie["artifact_mime"] == "text/html"
    assert "<path " in res_pie["code"]


def test_generate_interactive_table_and_mermaid_diagram() -> None:
    res_tbl = generate_visualization(
        {
            "kind": "table",
            "title": "Daftar Raperda",
            "labels": ["Kab/Kota", "Status", "Skor"],
            "rows": [
                ["Kab. Bandung", "Harmonisasi", 92],
                ["Kota Bekasi", "Evaluasi", 88],
            ],
        }
    )
    assert res_tbl["artifact_mime"] == "text/html"
    assert "filterRows()" in res_tbl["code"]
    assert "Kab. Bandung" in res_tbl["code"]

    res_diag = generate_visualization(
        {
            "kind": "diagram",
            "diagram_type": "flowchart",
            "direction": "LR",
            "title": "Alur Evaluasi Raperda",
            "nodes": [
                {"id": "1-masuk", "label": 'Usulan [Pemda] "Baru"'},
                {"id": "2-uji", "label": "Uji Kewenangan (UU 23/2014)"},
            ],
            "edges": [{"from": "1-masuk", "to": "2-uji", "label": "verifikasi"}],
        }
    )
    assert res_diag["artifact_mime"] == "application/vnd.mermaid"
    assert res_diag["code"].startswith("flowchart LR")
    assert 'N1_1_masuk["Usulan (Pemda)' in res_diag["code"]
    assert '-->|"verifikasi"|' in res_diag["code"]


def test_generate_visualization_rejects_invalid_input() -> None:
    with pytest.raises(VisualizationInputError):
        generate_visualization({"kind": "unknown"})
    with pytest.raises(VisualizationInputError):
        generate_visualization(
            {
                "kind": "chart",
                "labels": ["A", "B"],
                "series": [{"name": "S1", "values": [1]}],
            }
        )


def test_mcp_call_buat_visualisasi_free_tier() -> None:
    client = _make_client()
    res = client.post(
        "/mcp/call",
        headers={"Authorization": "Bearer tok-free-test", "X-User-Id": "u-vis"},
        json={
            "tool_name": "buat_visualisasi",
            "arguments": {
                "kind": "chart",
                "chart_type": "line",
                "title": "Tren Permohonan",
                "labels": ["Jan", "Feb", "Mar"],
                "series": [{"name": "Masuk", "values": [12, 19, 15]}],
            },
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["tool"] == "buat_visualisasi"
    assert body["tier"] == "free"
    assert body["result"]["artifact_mime"] == "text/html"
    assert "<polyline" in body["result"]["code"]
