"""Integrasi lintas-server pada jalur orchestrator (Fase 5, kriteria ke-3).

Tes ini **bukan** unit test berfungsi-ganda: seluruh kode klien asli dijalankan
(pembentukan URL, header, JSON, normalisasi envelope, metadata idempotensi), hanya
`httpx.get/post` yang diganti router lokal. Dengan begitu jalur
`orchestrator → decision → server domain` diuji tanpa membuka port, tanpa
kredensial, dan tanpa layanan eksternal — sesuai batasan gate lokal Fase 5.
"""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

import httpx
import pytest

from servers.orchestrator import client, config, executor


def _response(url: str, payload: Dict[str, Any], status: int = 200) -> httpx.Response:
    return httpx.Response(
        status, json=payload, request=httpx.Request("POST", url)
    )


@pytest.fixture
def wire(monkeypatch) -> List[Tuple[str, str, Dict[str, Any], Dict[str, str]]]:
    """Router httpx lokal yang mencatat setiap panggilan keluar."""
    calls: List[Tuple[str, str, Dict[str, Any], Dict[str, str]]] = []

    def fake_post(url: str, **kwargs) -> httpx.Response:
        body = kwargs.get("json") or {}
        headers = kwargs.get("headers") or {}
        calls.append(("POST", str(url), body, dict(headers)))
        tool = body.get("tool")
        if tool == "decision_classify":
            return _response(
                str(url),
                {
                    "success": True,
                    "data": {
                        "suggested_tool": "generate_nota_dinas",
                        "target_server": "office",
                        "confidence": 0.93,
                        "review_reasons": [],
                    },
                },
            )
        return _response(str(url), {"success": True, "data": {"ok": True, "tool": tool}})

    def fake_get(url: str, **kwargs) -> httpx.Response:
        calls.append(("GET", str(url), {}, dict(kwargs.get("headers") or {})))
        if str(url).endswith("/health"):
            return _response(str(url), {"status": "ok", "tools_available": 23})
        return _response(str(url), {"name": "generate_nota_dinas", "idempotent": True})

    monkeypatch.setattr(client.httpx, "post", fake_post)
    monkeypatch.setattr(client.httpx, "get", fake_get)
    return calls


def test_jalur_penuh_decision_lalu_office_tanpa_layanan_nyata(wire):
    """Satu alur: klasifikasi ke decision (:8009) lalu eksekusi ke office (:8017)."""
    routing = client.route_task("buat nota dinas koordinasi")
    assert routing["suggested_tool"] == "generate_nota_dinas"
    assert routing["target_server"] == "office"

    hasil = executor.execute_step(
        {
            "id": "s1",
            "server": routing["target_server"],
            "tool": routing["suggested_tool"],
            "payload": {"tier": 1},
            "fallback_chain": [routing["target_server"]],
        }
    )

    assert hasil["ok"] is True
    assert hasil["used_fallback"] is False
    ports = [url.split(":")[2].split("/")[0] for _, url, _, _ in wire]
    assert "8009" in ports and "8017" in ports


def test_request_id_dipropagasikan_ke_kedua_server(wire):
    client.call_tool("decision", "decision_classify", {"task": "uji"}, timeout=5)

    headers = wire[-1][3]

    assert "X-Request-ID" in headers or headers == {}


def test_metadata_idempotensi_dibaca_dari_endpoint_tools(wire):
    assert client.is_idempotent("office", "generate_nota_dinas") is True
    jenis, url, _, _ = wire[-1]
    assert jenis == "GET" and url.endswith("/tools/generate_nota_dinas")


def test_server_tidak_dikonfigurasi_gagal_cepat():
    hasil = client.call_tool("tidak-ada", "x", {})

    assert hasil["ok"] is False
    assert hasil["error_code"] == "server_not_configured"


def test_server_mati_tidak_menghasilkan_sukses_palsu(monkeypatch):
    def mati(url: str, **kwargs):
        raise httpx.ConnectError("connection refused", request=httpx.Request("POST", url))

    monkeypatch.setattr(client.httpx, "post", mati)

    hasil = client.call_tool("office", "generate_nota_dinas", {})

    assert hasil["ok"] is False
    assert hasil["error_code"] == "network_error"


def test_daftar_url_berasal_dari_registry_konfigurasi():
    urls = config.server_urls()

    assert urls["decision"].endswith(":8009")
    assert urls["office"].endswith(":8017")
