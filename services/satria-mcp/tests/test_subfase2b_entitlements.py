"""Unit test Sub-fase 2B: sinkronisasi entitlement berbayar & kuota per-user."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_fase1_mcp_sse import FakeUpstreamBridge

from config import SatriaMcpSettings
from entitlement_store import InMemoryEntitlementStore, UserEntitlement
from rbac import RoleTier
from server import create_app


def _test_settings() -> SatriaMcpSettings:
    return SatriaMcpSettings(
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


def test_unpaid_user_with_email_header_downgraded_to_free_even_on_pro_token(tmp_path: Path) -> None:
    cfg = _test_settings()
    ent_store = InMemoryEntitlementStore()
    bridge = FakeUpstreamBridge(cfg, repo_root=tmp_path)
    client = TestClient(create_app(cfg, upstream_bridge=bridge, entitlement_store=ent_store))

    # S1-10: tanpa email terverifikasi, tier diturunkan ke FREE (8 tool).
    # Sesi inspeksi startup tidak lagi otomatis mendapat seluruh schema PRO.
    startup_res = client.get("/mcp/tools", headers={"Authorization": "Bearer tok-pro-test"})
    assert startup_res.status_code == 200
    assert startup_res.json()["tier"] == "free"
    assert len(startup_res.json()["tools"]) == 8

    # User nyata yang belum top-up -> tier turun ke 'free' (8 tool) & ditolak 403 di tool Pro
    free_user_tools = client.get(
        "/mcp/tools",
        headers={
            "Authorization": "Bearer tok-pro-test",
            "X-User-Id": "u-1",
            "X-User-Email": "belum_bayar@satria.local",
        },
    )
    assert free_user_tools.status_code == 200
    assert free_user_tools.json()["tier"] == "free"
    assert len(free_user_tools.json()["tools"]) == 8

    blocked = client.post(
        "/mcp/call",
        headers={
            "Authorization": "Bearer tok-pro-test",
            "X-User-Id": "u-1",
            "X-User-Email": "belum_bayar@satria.local",
        },
        json={"tool_name": "analisis_naskah_hukum", "arguments": {"text": "Pasal 1 Raperda."}},
    )
    assert blocked.status_code == 403


def test_paid_user_entitlement_allows_pro_tools_and_consumes_quota(tmp_path: Path) -> None:
    upload_dir = tmp_path / "storage" / "librechat" / "uploads"
    upload_dir.mkdir(parents=True)
    (upload_dir / "dok.pdf").write_bytes(b"%PDF-1.4")

    cfg = _test_settings()
    ent_store = InMemoryEntitlementStore(
        {
            "pro@satria.local": UserEntitlement(
                email="pro@satria.local",
                active_tier=RoleTier.PRO,
                ocr_pages_remaining=1,
                heavy_ops_remaining=1,
            )
        }
    )
    bridge = FakeUpstreamBridge(cfg, repo_root=tmp_path)
    client = TestClient(create_app(cfg, upstream_bridge=bridge, entitlement_store=ent_store))
    headers = {
        "Authorization": "Bearer tok-pro-test",
        "X-User-Id": "u-pro",
        "X-User-Email": "pro@satria.local",
    }

    tools_res = client.get("/mcp/tools", headers=headers)
    assert tools_res.json()["tier"] == "pro"
    assert len(tools_res.json()["tools"]) == 11

    # Panggilan ke-1 analisis_naskah_hukum berhasil (heavy_ops_remaining: 1 -> 0)
    ok_heavy = client.post(
        "/mcp/call",
        headers=headers,
        json={"tool_name": "analisis_naskah_hukum", "arguments": {"text": "Pasal 2 Raperda."}},
    )
    assert ok_heavy.status_code == 200
    assert ok_heavy.json()["quota"]["limit"] == 0

    # Panggilan ke-2 ditolak 429 karena kuota heavy_monthly habis
    exhausted_heavy = client.post(
        "/mcp/call",
        headers=headers,
        json={"tool_name": "analisis_naskah_hukum", "arguments": {"text": "Pasal 3 Raperda."}},
    )
    assert exhausted_heavy.status_code == 429

    # Panggilan ke-1 ekstrak_dokumen berhasil (ocr_pages_remaining: 1 -> 0), ke-2 ditolak 429
    ok_ocr = client.post(
        "/mcp/call",
        headers=headers,
        json={"tool_name": "ekstrak_dokumen", "arguments": {"file_path": "dok.pdf"}},
    )
    assert ok_ocr.status_code == 200
    exhausted_ocr = client.post(
        "/mcp/call",
        headers=headers,
        json={"tool_name": "ekstrak_dokumen", "arguments": {"file_path": "dok.pdf"}},
    )
    assert exhausted_ocr.status_code == 429


@pytest.mark.asyncio
async def test_placeholder_headers_from_librechat_cleaned() -> None:
    # Memastikan X-User-Email kosong tidak melempar exception pada get_user_context
    cfg = _test_settings()
    client = TestClient(create_app(cfg))
    res = client.get(
        "/mcp/tools",
        headers={"Authorization": "Bearer tok-pro-test", "X-User-Email": "   ", "X-User-Id": ""},
    )
    assert res.status_code == 200
    # S2-1: namespace kanonik; S1-10: tanpa email -> tier FREE.
    assert res.json()["namespace"] == "puu:satria:retail-anonymous-session"
    assert res.json()["tier"] == "free"
