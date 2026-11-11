"""
Test Suite untuk Integrasi Satria Bot ke Microsoft Agent Framework (MAF) Native.
"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
SATRIA_SRC = ROOT / "workspace" / "satria-bot" / "src"
CORE_UNIFIED = ROOT / "core" / "mcp-unified"
MAF_ROOT = ROOT / "core" / "agent-framework"

for p in (SATRIA_SRC, CORE_UNIFIED, MAF_ROOT, ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from maf_dispatcher import SatriaMAFDispatcher, satria_maf_dispatcher  # noqa: E402
from main import app  # noqa: E402


@pytest.fixture
def test_client():
    return TestClient(app)


def test_maf_dispatcher_initialization():
    """Memverifikasi inisialisasi SatriaMAFDispatcher dengan MultiChannelRouter."""
    assert satria_maf_dispatcher.is_maf_active is True
    assert satria_maf_dispatcher.engine_mode == "maf"


@pytest.mark.asyncio
async def test_maf_dispatcher_dispatch_in_process():
    """Memverifikasi dispatch pesan WhatsApp memanggil MAF in-process."""
    dispatcher = SatriaMAFDispatcher(default_engine="maf")

    # Mock router dispatch response
    mock_response = MagicMock()
    mock_response.formatted_text = "*Dasar hukum urusan konkuren adalah Pasal 9-18 UU 23/2014.*"
    mock_response.raw_text = "Dasar hukum urusan konkuren adalah Pasal 9-18 UU 23/2014."
    mock_response.executive_summary = "Ikhtisar: Pembagian urusan konkuren."
    mock_response.track = "TRACK_A_PERANCANG"
    mock_response.intent = "draft_peraturan_perda"
    mock_response.persona_used = "PERANCANG_PUU_AHLI_MADYA"
    mock_response.unified_session_id = "session_whatsapp_test_001"

    dispatcher._router = MagicMock()
    dispatcher._router.dispatch = AsyncMock(return_value=mock_response)

    res = await dispatcher.dispatch(
        user_id="6281234567890@s.whatsapp.net",
        message="Apa dasar hukum urusan konkuren?",
        request_id="req-test-maf-001",
    )

    assert res["status"] == "success"
    assert res["engine"] == "maf_native"
    assert "*Dasar hukum" in res["reply"]
    assert res["track"] == "TRACK_A_PERANCANG"
    assert res["session_id"] == "session_whatsapp_test_001"


@pytest.mark.asyncio
async def test_maf_dispatcher_fallback_to_proxy():
    """Jika engine mode diatur ke proxy atau MAF gagal, dispatcher fallback ke upstream HTTP."""
    dispatcher = SatriaMAFDispatcher(
        fallback_upstream_url="http://mock-upstream:8001/api/v1/chat",
        default_engine="upstream_proxy",
    )

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"reply": "Respon dari proxy lama"}

    mock_http = AsyncMock()
    mock_http.post = AsyncMock(return_value=mock_resp)

    res = await dispatcher.dispatch(
        user_id="6281234567890@s.whatsapp.net",
        message="Tes proxy fallback",
        http_client=mock_http,
    )

    assert res["engine"] == "upstream_proxy"
    assert res["reply"] == "Respon dari proxy lama"


@patch("main.secret_valid", return_value=True)
@patch("main.satria_wa_client.send_message", new_callable=AsyncMock)
@patch("main.satria_maf_dispatcher.dispatch")
def test_webhook_wa_with_maf_native(mock_dispatch, mock_send, mock_secret, test_client):
    """Endpoint /webhook/wa memproses query regulasi langsung via MAF Dispatcher."""
    mock_dispatch.return_value = {
        "status": "success",
        "engine": "maf_native",
        "reply": "*Hasil telaah MAF Native: Urusan konkuren dibagi menjadi wajib dan pilihan.*",
        "track": "TRACK_A_PERANCANG",
        "intent": "draft_peraturan_perda",
    }

    payload = {
        "platform": "whatsapp",
        "user_id": "6289911223344@s.whatsapp.net",
        "message": "Bagaimana pembagian urusan konkuren di UU 23/2014?",
        "request_id": "req-maf-webhook-001",
    }

    res = test_client.post("/webhook/wa", json=payload, headers={"X-Webhook-Secret": "mock-secret"})
    assert res.status_code == 200
    data = res.json()
    assert data["engine"] == "maf_native"
    assert "Urusan konkuren dibagi" in data["reply"]
    mock_dispatch.assert_awaited_once()


def test_health_check_shows_maf_status(test_client):
    """Health check menampilkan status backend_engine dan maf_engine_active."""
    res = test_client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert "maf_engine_active" in data
    assert "backend_engine" in data
    assert data["backend_engine"] == "maf"
