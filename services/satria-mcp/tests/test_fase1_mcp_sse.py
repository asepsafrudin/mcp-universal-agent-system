"""Unit & integrasi test Fase 1: protokol MCP SSE, upstream bridge, JEV/MAF, dan Redis job."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from config import SatriaMcpSettings
from mcp_sse import active_sse_user
from rbac import RoleTier, UserContext
from server import create_app
from upstream_bridge import UpstreamBridge


class FakeUpstreamBridge(UpstreamBridge):
    """Pengganti upstream terisolasi untuk memverifikasi payload panggilan ke backend."""

    def __init__(self, settings: SatriaMcpSettings, repo_root: Path) -> None:
        super().__init__(settings, repo_root=repo_root)
        self.calls: list[tuple[str, dict[str, Any]]] = []

    async def call_mcp_unified(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        timeout_seconds: float = 30.0,
    ) -> dict[str, Any]:
        self.calls.append((tool_name, arguments))
        return {"ok": True, "upstream_tool": tool_name, "echo": arguments}

    async def extract_document_via_doctr(self, safe_path: Path) -> dict[str, Any]:
        return {"ok": True, "file": safe_path.name, "text": "Teks hasil OCR uji."}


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


PRO_EMAIL = "pro@satria.test"


def _pro_store():
    """Entitlement PRO untuk email uji (kontrak S1-10)."""
    from entitlement_store import InMemoryEntitlementStore, UserEntitlement

    return InMemoryEntitlementStore(
        {
            PRO_EMAIL: UserEntitlement(
                email=PRO_EMAIL,
                active_tier=RoleTier.PRO,
                ocr_pages_remaining=1000,
                heavy_ops_remaining=1000,
            )
        }
    )


def test_sse_rejects_missing_or_invalid_token() -> None:
    app = create_app(_test_settings())
    client = TestClient(app)

    res_no_auth = client.get("/sse")
    assert res_no_auth.status_code == 401

    res_post_no_auth = client.post("/sse/messages/?session_id=abc", json={})
    assert res_post_no_auth.status_code == 401


@pytest.mark.asyncio
async def test_mcp_server_list_tools_respects_rbac_session(tmp_path: Path) -> None:
    cfg = _test_settings()
    bridge = FakeUpstreamBridge(cfg, repo_root=tmp_path)
    app = create_app(cfg, upstream_bridge=bridge, entitlement_store=_pro_store())
    mcp_server = app.state.mcp_server

    # Simulasi sesi SSE untuk user Free vs Pro melalui ContextVar
    from mcp.types import ListToolsRequest

    handler = mcp_server.request_handlers[ListToolsRequest]

    token_free = active_sse_user.set(UserContext(user_id="u1", tier=RoleTier.FREE))
    try:
        res_free = await handler(ListToolsRequest())
        free_names = {t.name for t in res_free.root.tools}
        assert len(free_names) == 9
        assert "baca_halaman_web" in free_names
        assert "buat_visualisasi" in free_names
        assert "kueri_korpus_terstruktur" in free_names
        assert "lacak_korespondensi" in free_names
        assert "analisis_naskah_hukum" not in free_names
        for tool in res_free.root.tools:
            assert tool.inputSchema["type"] == "object"
    finally:
        active_sse_user.reset(token_free)

    token_pro = active_sse_user.set(
        UserContext(user_id="u2", tier=RoleTier.PRO, email=PRO_EMAIL)
    )
    try:
        res_pro = await handler(ListToolsRequest())
        pro_names = {t.name for t in res_pro.root.tools}
        assert len(pro_names) == 12
        assert "baca_halaman_web" in pro_names
        assert "buat_visualisasi" in pro_names
        assert "analisis_naskah_hukum" in pro_names
    finally:
        active_sse_user.reset(token_pro)


def test_riset_mendalam_blocks_global_kb_write_and_tracks_maf_profile(tmp_path: Path) -> None:
    cfg = _test_settings()
    bridge = FakeUpstreamBridge(cfg, repo_root=tmp_path)
    client = TestClient(create_app(cfg, upstream_bridge=bridge, entitlement_store=_pro_store()))

    # riset_mendalam memaksa save_to_kb=False di upstream agar :5433 aman
    res = client.post(
        "/mcp/call",
        headers={
            "Authorization": "Bearer tok-pro-test",
            "X-User-Id": "u-pro",
            "X-User-Email": PRO_EMAIL,
        },
        json={
            "tool_name": "riset_mendalam",
            "arguments": {"query": "Urusan pemerintahan konkuren bidang lingkungan"},
        },
    )
    assert res.status_code == 200
    assert res.json()["result"]["global_kb_write_blocked"] is True
    assert bridge.calls[-1] == (
        "vane_deep_research",
        {"query": "Urusan pemerintahan konkuren bidang lingkungan", "save_to_kb": False},
    )

    # analisis_naskah_hukum memilih Track A otomatis untuk Raperda & memperkaya profil rekursif
    res_maf = client.post(
        "/mcp/call",
        headers={
            "Authorization": "Bearer tok-pro-test",
            "X-User-Id": "u-pro",
            "X-User-Email": PRO_EMAIL,
        },
        json={
            "tool_name": "analisis_naskah_hukum",
            "arguments": {"text": "Rancangan Pasal 4 Raperda tentang Pajak Daerah."},
        },
    )
    assert res_maf.status_code == 200
    assert res_maf.json()["result"]["track_selected"] == "track_a"

    prof = client.post(
        "/mcp/call",
        headers={
            "Authorization": "Bearer tok-pro-test",
            "X-User-Id": "u-pro",
            "X-User-Email": PRO_EMAIL,
        },
        json={"tool_name": "kelola_profil_saya", "arguments": {"action": "view"}},
    )
    assert prof.json()["result"]["profile"]["preferred_legal_track"] == "track_a_drafting"


@pytest.mark.asyncio
async def test_ekstrak_dokumen_sandbox_and_async_job_queue(tmp_path: Path) -> None:
    upload_dir = tmp_path / "storage" / "librechat" / "uploads"
    upload_dir.mkdir(parents=True)
    sample_doc = upload_dir / "surat_uji.pdf"
    sample_doc.write_bytes(b"%PDF-1.4 sample")

    cfg = _test_settings()
    bridge = FakeUpstreamBridge(cfg, repo_root=tmp_path)
    app = create_app(cfg, upstream_bridge=bridge, entitlement_store=_pro_store())
    dispatcher = app.state.dispatcher
    ctx = UserContext(user_id="u-pro", tier=RoleTier.PRO, email=PRO_EMAIL)

    # Path traversal / path absolut wajib ditolak 422
    from dispatcher import ToolExecutionError

    with pytest.raises(ToolExecutionError) as exc_info:
        await dispatcher.execute_tool(
            ctx,
            "ekstrak_dokumen",
            {"file_path": "../../config/env/.env.core"},
        )
    assert exc_info.value.status_code == 422

    # Path relatif valid di dalam sandbox mengembalikan job_id lalu selesai asinkron
    queued = await dispatcher.execute_tool(
        ctx,
        "ekstrak_dokumen",
        {"file_path": "surat_uji.pdf", "async_mode": True},
    )
    job_id = queued["result"]["job_id"]
    assert queued["result"]["status"] == "queued"

    await asyncio.sleep(0.05)
    checked = await dispatcher.execute_tool(ctx, "cek_status_job", {"job_id": job_id})
    assert checked["result"]["job"]["status"] == "completed"
    assert checked["result"]["job"]["result"]["file"] == "surat_uji.pdf"

    # User lain tidak boleh mengakses job milik u-pro
    other_ctx = UserContext(user_id="u-other", tier=RoleTier.FREE)
    with pytest.raises(ToolExecutionError) as other_exc:
        await dispatcher.execute_tool(other_ctx, "cek_status_job", {"job_id": job_id})
    assert other_exc.value.status_code == 404

