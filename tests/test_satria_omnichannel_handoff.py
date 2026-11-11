"""
Test Suite untuk Omnichannel Handoff & Web Studio (Fase 3 / TASK-303).
Memverifikasi:
1. Pembuatan Magic Link bertenggat waktu (TTL) & isolasi token.
2. Endpoint REST Web Studio (Session Resolver, Content Update).
3. Live streaming SSE MAF chat di Web Canvas.
4. Export-back to WhatsApp feedback loop via satria_wa_client.
5. Injeksi otomatis Magic Link pada balasan komprehensif webhook Satria.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
SATRIA_SRC = REPO_ROOT / "workspace" / "satria-bot" / "src"
CORE_UNIFIED = REPO_ROOT / "core" / "mcp-unified"
MAF_ROOT = REPO_ROOT / "core" / "agent-framework"

for p in (SATRIA_SRC, CORE_UNIFIED, MAF_ROOT, REPO_ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from handoff_manager import SatriaHandoffManager, satria_handoff_manager
from main import app

client = TestClient(app)
VALID_SECRET = "test_webhook_secret_satria"


@pytest.fixture(autouse=True)
def mock_env(monkeypatch):
    monkeypatch.setenv("MCP_WEBHOOK_SECRET", VALID_SECRET)
    monkeypatch.setenv("WEBHOOK_SECRET", VALID_SECRET)
    monkeypatch.setenv("WHATSAPP_WEBHOOK_SECRET", VALID_SECRET)
    monkeypatch.setenv("STUDIO_BASE_URL", "https://uu23.supd2.net")


def test_handoff_manager_create_and_get(tmp_path):
    storage_file = tmp_path / "studio_sessions.json"
    mgr = SatriaHandoffManager(storage_file=storage_file, base_url="https://uu23.supd2.net", default_ttl=10)

    # 1. Buat sesi baru
    created = mgr.create_session(
        user_id="62812345678@s.whatsapp.net",
        content="Isi telaah hukum awal",
        title="Telaah UU 23/2014",
        track="TRACK_A_PERANCANG",
        intent="harmonisasi",
        persona_used="PERANCANG_PUU_AHLI_MADYA",
    )
    assert created["session_id"] is not None
    assert len(created["token"]) >= 24
    assert "https://uu23.supd2.net/studio?s=" in created["url"]
    assert created["token"] in created["url"]

    # 2. Ambil sesi dengan token valid
    fetched = mgr.get_session(created["session_id"], created["token"])
    assert fetched is not None
    assert fetched["content"] == "Isi telaah hukum awal"
    assert fetched["persona_used"] == "PERANCANG_PUU_AHLI_MADYA"

    # 3. Akses dengan token salah ditolak
    invalid = mgr.get_session(created["session_id"], "invalid_token_123")
    assert invalid is None

    # 4. Update konten naskah
    updated = mgr.update_session_content(created["session_id"], created["token"], "Isi revisi baru")
    assert updated is True
    re_fetched = mgr.get_session(created["session_id"], created["token"])
    assert re_fetched["content"] == "Isi revisi baru"


def test_handoff_manager_expired_token(tmp_path):
    storage_file = tmp_path / "studio_sessions.json"
    mgr = SatriaHandoffManager(storage_file=storage_file, default_ttl=1)

    created = mgr.create_session(
        user_id="62812345678@s.whatsapp.net",
        content="Konten singkat",
        ttl_seconds=1,
    )
    time.sleep(1.2)  # Melewati TTL
    expired = mgr.get_session(created["session_id"], created["token"])
    assert expired is None


def test_studio_router_session_endpoints():
    # Buat sesi via singleton
    created = satria_handoff_manager.create_session(
        user_id="628999888777@s.whatsapp.net",
        content="Draf Perwali Ketertiban Umum",
        title="Draf Perwali",
    )
    sid = created["session_id"]
    token = created["token"]

    # GET session valid
    resp = client.get(f"/api/v1/studio/session/{sid}?t={token}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "success"
    assert data["session"]["title"] == "Draf Perwali"

    # GET session invalid token
    bad_resp = client.get(f"/api/v1/studio/session/{sid}?t=wrong_token")
    assert bad_resp.status_code == 403

    # PUT update session
    put_resp = client.put(
        f"/api/v1/studio/session/{sid}",
        json={"token": token, "content": "Draf Perwali Revisi Akhir", "title": "Draf Perwali v2"},
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["status"] == "success"


def test_studio_router_chat_sse_stream():
    created = satria_handoff_manager.create_session(
        user_id="628999888777@s.whatsapp.net",
        content="Naskah draf",
    )
    sid = created["session_id"]
    token = created["token"]

    with patch("maf_dispatcher.satria_maf_dispatcher.dispatch", new_callable=AsyncMock) as mock_dispatch:
        mock_dispatch.return_value = {
            "status": "success",
            "reply": "Respons dari MAF Studio.\n\nParagraf kedua.",
            "raw_text": "Respons dari MAF Studio.\n\nParagraf kedua.",
            "persona_used": "PERANCANG_PUU_AHLI_MADYA",
        }

        resp = client.post(
            "/api/v1/studio/chat",
            json={"session_id": sid, "token": token, "message": "Jelaskan aspek sanksi"},
        )
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers["content-type"]
        assert resp.headers["x-accel-buffering"] == "no"
        body = resp.text
        assert "event: start" in body
        assert "event: token" in body
        assert "event: done" in body
        assert "Respons dari MAF Studio." in body


def test_studio_router_export_to_wa():
    created = satria_handoff_manager.create_session(
        user_id="628999888777@s.whatsapp.net",
        content="Bab I Ketentuan Umum\nPasal 1\nDalam Peraturan ini...",
        title="Draf Perda RTRW",
    )
    sid = created["session_id"]
    token = created["token"]

    with patch("whatsapp_client.satria_wa_client.send_document", new_callable=AsyncMock) as mock_send_doc:
        mock_send_doc.return_value = {"success": True, "status_code": 200}

        resp = client.post(
            "/api/v1/studio/export_to_wa",
            json={"session_id": sid, "token": token, "format": "docx"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "success"
        assert "DOKUMEN TELAAH FINAL" in mock_send_doc.call_args.kwargs["caption"]
        assert mock_send_doc.call_args.kwargs["user_id"] == "628999888777@s.whatsapp.net"


def test_webhook_wa_appends_magic_link():
    """Memverifikasi bahwa respons komprehensif MAF menyematkan Magic Link ke WhatsApp."""
    long_reply = (
        "📋 *RINGKASAN EKSEKUTIF PIMPINAN*\n"
        "• Kluster Layanan: Perancangan Regulasi\n"
        "• Pokok Telaah: Telaah komprehensif mengenai hierarki norma.\n\n"
        + ("Teks telaah yuridis yang mendalam dan tebal. " * 30)
    )

    with patch("maf_dispatcher.satria_maf_dispatcher.dispatch", new_callable=AsyncMock) as mock_dispatch, \
         patch("whatsapp_client.satria_wa_client.send_message", new_callable=AsyncMock) as mock_send_msg:

        mock_dispatch.return_value = {
            "status": "success",
            "engine": "maf_native",
            "reply": long_reply,
            "raw_text": long_reply,
            "session_id": "session_wa_test_999",
            "executive_summary": "Ringkasan eksekutif",
        }
        mock_send_msg.return_value = {"success": True, "status_code": 200}

        payload = {
            "user_id": "6281234567890@s.whatsapp.net",
            "message": "Analisis yuridis UU 23/2014",
            "request_id": "req-handoff-test-01",
        }

        resp = client.post("/webhook/wa", json=payload, headers={"X-Webhook-Secret": VALID_SECRET})
        assert resp.status_code == 200

        # Verifikasi bahwa pesan yang dikirimkan ke WhatsApp memuat Magic Link
        mock_send_msg.assert_awaited_once()
        sent_message = mock_send_msg.call_args.kwargs["message"]
        assert "🔗 *Buka Telaah Lengkap & Tabel Interaktif di Web Studio:*" in sent_message
        assert "https://uu23.supd2.net/studio?s=session_wa_test_999&t=" in sent_message
        assert "(Tautan aman sesi aktif selama 30 menit)" in sent_message

