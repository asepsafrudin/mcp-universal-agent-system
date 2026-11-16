#!/usr/bin/env python3
"""Unit test integrasi terisolasi hook ULA Discovery pada Satria Webhook (/webhook/wa)."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORKSPACE_DIR / "src"))
from _bootstrap_path import MCP_ROOT, ensure_paths

ensure_paths()

ULA_SRC = MCP_ROOT / "workspace" / "ula-sop-discovery" / "src"
if str(ULA_SRC) not in sys.path:
    sys.path.insert(0, str(ULA_SRC))

from main import app  # noqa: E402
from ula_discovery.interview_engine import ULAInterviewEngine  # noqa: E402
from ula_discovery.schemas import RespondentProfile  # noqa: E402
from ula_discovery.store import ULADiscoveryStore  # noqa: E402


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.mark.unit
def test_webhook_skips_ula_when_feature_flag_off(client: TestClient, tmp_path: Path, monkeypatch) -> None:
    """Saat SATRIA_ULA_DISCOVERY=0, webhook harus meneruskan ke upstream seperti produksi."""
    monkeypatch.setenv("SATRIA_ULA_DISCOVERY", "0")
    monkeypatch.setenv("ULA_DISCOVERY_STORAGE_DIR", str(tmp_path))
    monkeypatch.setenv("MCP_WEBHOOK_SECRET", "test_secret_ula")

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"status": "upstream_ok"}
    mock_http = AsyncMock()
    mock_http.post = AsyncMock(return_value=mock_resp)

    with (
        patch("main.get_http_client", return_value=mock_http),
        patch("main.shadow_observe"),
    ):
        resp = client.post(
            "/webhook/wa",
            headers={"X-Webhook-Secret": "test_secret_ula"},
            json={
                "user_id": "6281111222233@s.whatsapp.net",
                "message": "Halo",
                "request_id": "req_off_1",
            },
        )

    assert resp.status_code == 200
    assert resp.json() == {"status": "upstream_ok"}
    mock_http.post.assert_awaited_once()


@pytest.mark.unit
def test_webhook_intercepts_active_ula_respondent_when_flag_on(
    client: TestClient,
    tmp_path: Path,
    monkeypatch,
) -> None:
    """Saat SATRIA_ULA_DISCOVERY=1 dan pengirim punya sesi aktif, Satria membalas via Baileys tanpa ke upstream."""
    monkeypatch.setenv("SATRIA_ULA_DISCOVERY", "1")
    monkeypatch.setenv("ULA_DISCOVERY_STORAGE_DIR", str(tmp_path))
    monkeypatch.setenv("MCP_WEBHOOK_SECRET", "test_secret_ula")

    store = ULADiscoveryStore(storage_dir=tmp_path)
    store.upsert_respondent(
        RespondentProfile(
            whatsapp_jid="081233445566",
            phone_display="0812-3344-5566",
            full_name="Hendra Wijaya",
            role_title="Pengelola Disposisi ULA",
            is_test_account=True,
        )
    )
    engine = ULAInterviewEngine(store)
    session, _ = engine.start_session("081233445566")

    mock_http = AsyncMock()
    mock_send = AsyncMock(return_value={"success": True, "status_code": 200})

    with (
        patch("main.get_http_client", return_value=mock_http),
        patch("main.satria_wa_client.send_message", mock_send),
    ):
        resp = client.post(
            "/webhook/wa",
            headers={"X-Webhook-Secret": "test_secret_ula"},
            json={
                "user_id": "6281233445566@s.whatsapp.net",
                "message": "Surat masuk kami terima dari SRIKANDI dan sebagian lewat loket fisik lalu kami pindai.",
                "request_id": "req_ula_active_1",
            },
        )

    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ula_discovery_handled"
    assert body["session_id"] == session.session_id
    assert body["outbound_sent"] is True
    mock_http.post.assert_not_called()
    mock_send.assert_awaited_once()
    assert mock_send.call_args.kwargs["request_id"] == "req_ula_active_1"
    assert "Topik 2/6" in mock_send.call_args.kwargs["message"]


@pytest.mark.unit
def test_webhook_forwards_non_respondent_even_when_flag_on(
    client: TestClient,
    tmp_path: Path,
    monkeypatch,
) -> None:
    """Pengguna umum yang bukan responden ULA tetap diteruskan ke upstream meski flag aktif."""
    monkeypatch.setenv("SATRIA_ULA_DISCOVERY", "1")
    monkeypatch.setenv("ULA_DISCOVERY_STORAGE_DIR", str(tmp_path))
    monkeypatch.setenv("MCP_WEBHOOK_SECRET", "test_secret_ula")

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"status": "forwarded_to_satria"}
    mock_http = AsyncMock()
    mock_http.post = AsyncMock(return_value=mock_resp)

    with (
        patch("main.get_http_client", return_value=mock_http),
        patch("main.shadow_observe"),
    ):
        resp = client.post(
            "/webhook/wa",
            headers={"X-Webhook-Secret": "test_secret_ula"},
            json={
                "user_id": "6289998887776@s.whatsapp.net",
                "message": "Tolong cek aturan Permendagri terbaru",
                "request_id": "req_non_ula_1",
            },
        )

    assert resp.status_code == 200
    assert resp.json() == {"status": "forwarded_to_satria"}
    mock_http.post.assert_awaited_once()
    assert os.getenv("SATRIA_ULA_DISCOVERY") == "1"


@pytest.mark.unit
def test_webhook_intercepts_lid_alias_for_active_respondent(
    client: TestClient,
    tmp_path: Path,
    monkeypatch,
) -> None:
    """Balasan webhook dari @lid milik responden ULA harus tetap diintersep dan dibalas ke @lid tersebut."""
    monkeypatch.setenv("SATRIA_ULA_DISCOVERY", "1")
    monkeypatch.setenv("ULA_DISCOVERY_STORAGE_DIR", str(tmp_path))
    monkeypatch.setenv("MCP_WEBHOOK_SECRET", "test_secret_ula")

    store = ULADiscoveryStore(storage_dir=tmp_path)
    store.upsert_respondent(
        RespondentProfile(
            whatsapp_jid="087871393744",
            phone_display="0878-7139-3744",
            full_name="Ahmad Haidir Al-Fadlil, S.E.Sy",
            role_title="Penata Layanan Operasional",
            is_test_account=True,
        )
    )
    store.register_alias("6287871393744@s.whatsapp.net", "210578085830727@lid")
    engine = ULAInterviewEngine(store)
    session, _ = engine.start_session("087871393744")

    mock_http = AsyncMock()
    mock_send = AsyncMock(return_value={"success": True, "status_code": 200})

    with (
        patch("main.get_http_client", return_value=mock_http),
        patch("main.satria_wa_client.send_message", mock_send),
    ):
        resp = client.post(
            "/webhook/wa",
            headers={"X-Webhook-Secret": "test_secret_ula"},
            json={
                "user_id": "210578085830727@lid",
                "message": "Surat masuk kami terima dari SRIKANDI dan loket fisik tata usaha setiap pagi.",
                "request_id": "req_ula_lid_1",
            },
        )

    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ula_discovery_handled"
    assert body["session_id"] == session.session_id
    mock_http.post.assert_not_called()
    mock_send.assert_awaited_once()
    assert mock_send.call_args.kwargs["user_id"] == "210578085830727@lid"
    assert mock_send.call_args.kwargs["request_id"] == "req_ula_lid_1"

