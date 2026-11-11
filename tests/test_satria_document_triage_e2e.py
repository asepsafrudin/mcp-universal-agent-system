"""
Test End-to-End untuk Satria Document Triage (Opsi A) & Decision Guard di /webhook/wa.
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

for p in (SATRIA_SRC, CORE_UNIFIED, ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from main import app  # noqa: E402
from whatsapp_decision_guard import satria_decision_guard  # noqa: E402


@pytest.fixture
def test_client():
    return TestClient(app)


def test_webhook_wa_unauthorized(test_client):
    """Permintaan tanpa secret yang valid ditolak 403."""
    res = test_client.post("/webhook/wa", json={"user_id": "test@s.whatsapp.net"})
    assert res.status_code == 403


@patch("main.secret_valid", return_value=True)
@patch("main.satria_wa_client.send_message", new_callable=AsyncMock)
def test_webhook_wa_document_without_caption_triggers_poll(mock_send, mock_secret, test_client, tmp_path):
    """Pesan berisi lampiran file tanpa caption otomatis memicu Native Poll pilihan dokumen (Opsi A)."""
    user_id = "6281122334455@s.whatsapp.net"
    mock_send.return_value = {"success": True}

    doc_path = tmp_path / "Konsep_Surat_Edaran.pdf"
    doc_path.write_text("dummy isi dokumen surat edaran")

    payload = {
        "platform": "whatsapp",
        "user_id": user_id,
        "message": "",
        "media_path": str(doc_path),
        "file_name": "Konsep_Surat_Edaran.pdf",
        "request_id": "req-doc-triage-001",
    }

    res = test_client.post("/webhook/wa", json=payload, headers={"X-Webhook-Secret": "mock-secret"})
    assert res.status_code == 200
    data = res.json()
    assert data.get("status") == "hitl_prompted"
    assert data.get("is_document_triage") is True

    # Verifikasi pengiriman poll ke WhatsApp
    mock_send.assert_awaited_once()
    call_kwargs = mock_send.await_args.kwargs
    assert call_kwargs["user_id"] == user_id
    assert "poll" in call_kwargs and call_kwargs["poll"] is not None
    assert "Konsep_Surat_Edaran.pdf" in call_kwargs["poll"]["name"]
    assert len(call_kwargs["poll"]["values"]) == 5
    assert satria_decision_guard.has_pending_choice(user_id)


@patch("main.secret_valid", return_value=True)
@patch("main.satria_wa_client.send_message", new_callable=AsyncMock)
@patch("main.get_http_client")
def test_webhook_wa_document_choice_resolution(mock_get_client, mock_send, mock_secret, test_client, tmp_path):
    """Pengguna memilih '1' mengonversi task menjadi Ringkasan Eksekutif dan diteruskan ke orchestrator."""
    user_id = "6289988776655@s.whatsapp.net"
    mock_send.return_value = {"success": True}

    # Setup mock upstream response
    mock_upstream_resp = MagicMock()
    mock_upstream_resp.status_code = 200
    mock_upstream_resp.json.return_value = {"reply": "Berikut adalah ringkasan eksekutif dokumen..."}
    mock_upstream_resp.text = '{"reply": "Berikut adalah ringkasan eksekutif dokumen..."}'
    mock_http = AsyncMock()
    mock_http.post.return_value = mock_upstream_resp
    mock_get_client.return_value = mock_http

    doc_path = tmp_path / "Draf_Laporan_Akhir.docx"
    doc_path.write_text("dummy isi laporan akhir")

    # Step 1: Kirim berkas tanpa teks -> memicu HITL poll
    payload_file = {
        "platform": "whatsapp",
        "user_id": user_id,
        "message": "",
        "media_path": str(doc_path),
        "file_name": "Draf_Laporan_Akhir.docx",
        "request_id": "req-doc-001",
    }
    res_file = test_client.post("/webhook/wa", json=payload_file, headers={"X-Webhook-Secret": "mock-secret"})
    assert res_file.status_code == 200
    assert satria_decision_guard.has_pending_choice(user_id)

    # Step 2: Pengguna membalas '1' (Ringkasan Eksekutif)
    payload_choice = {
        "platform": "whatsapp",
        "user_id": user_id,
        "message": "1",
        "request_id": "req-choice-001",
    }
    res_choice = test_client.post("/webhook/wa", json=payload_choice, headers={"X-Webhook-Secret": "mock-secret"})
    assert res_choice.status_code == 200
    # Verifikasi bahwa pilihan di-resolve dan diteruskan ke upstream dengan prompt baru & media_path terlampir
    mock_http.post.assert_awaited_once()
    forwarded_body = mock_http.post.await_args.kwargs["json"]
    assert "ringkasan eksekutif" in forwarded_body["message"].lower()
    assert forwarded_body["media_path"] == str(doc_path)
    assert not satria_decision_guard.has_pending_choice(user_id)


@patch("main.secret_valid", return_value=True)
@patch("main.satria_wa_client.send_message", new_callable=AsyncMock)
def test_webhook_wa_document_cancellation(mock_send, mock_secret, test_client, tmp_path):
    """Pengguna memilih '0' atau 'batal' membatalkan pengolahan dokumen."""
    user_id = "6285544332211@s.whatsapp.net"
    mock_send.return_value = {"success": True}

    doc_path = tmp_path / "Surat_Batal.pdf"
    doc_path.write_text("dummy")

    # Step 1: Kirim file -> pending state
    payload_file = {
        "platform": "whatsapp",
        "user_id": user_id,
        "message": "",
        "media_path": str(doc_path),
        "file_name": "Surat_Batal.pdf",
    }
    test_client.post("/webhook/wa", json=payload_file, headers={"X-Webhook-Secret": "mock-secret"})
    assert satria_decision_guard.has_pending_choice(user_id)

    # Step 2: Balas 'batal'
    payload_cancel = {
        "platform": "whatsapp",
        "user_id": user_id,
        "message": "batal",
    }
    res_cancel = test_client.post("/webhook/wa", json=payload_cancel, headers={"X-Webhook-Secret": "mock-secret"})
    assert res_cancel.status_code == 200
    assert res_cancel.json().get("status") == "cancelled"
    assert not satria_decision_guard.has_pending_choice(user_id)
    mock_send.assert_awaited()


@patch("main.secret_valid", return_value=True)
@patch("main.satria_wa_client.send_message", new_callable=AsyncMock)
@patch("main.get_http_client")
def test_webhook_wa_multi_turn_document_continuity(mock_get_client, mock_send, mock_secret, test_client, tmp_path):
    """
    Uji kontinuitas dokumen multi-turn:
    Setelah dokumen dipilih, pertanyaan lanjutan tanpa lampiran file otomatis
    mewarisi media_path dari dokumen aktif sebelumnya.
    """
    user_id = "6281234567890@s.whatsapp.net"
    mock_send.return_value = {"success": True}

    mock_upstream_resp = MagicMock()
    mock_upstream_resp.status_code = 200
    mock_upstream_resp.json.return_value = {"reply": "Jawaban dari analisis berkas..."}
    mock_upstream_resp.text = '{"reply": "Jawaban dari analisis berkas..."}'
    mock_http = AsyncMock()
    mock_http.post.return_value = mock_upstream_resp
    mock_get_client.return_value = mock_http

    doc_path = tmp_path / "Permendagri_Nomor_99_Tahun_2026.pdf"
    doc_path.write_text("dummy isi permendagri")

    # Step 1: Upload dokumen tanpa caption
    payload_file = {
        "platform": "whatsapp",
        "user_id": user_id,
        "message": "",
        "media_path": str(doc_path),
        "file_name": "Permendagri_Nomor_99_Tahun_2026.pdf",
    }
    test_client.post("/webhook/wa", json=payload_file, headers={"X-Webhook-Secret": "mock-secret"})

    # Step 2: Konfirmasi pilihan '1' (Ringkasan Eksekutif)
    payload_choice = {
        "platform": "whatsapp",
        "user_id": user_id,
        "message": "1",
    }
    test_client.post("/webhook/wa", json=payload_choice, headers={"X-Webhook-Secret": "mock-secret"})

    # Verifikasi active document tersimpan
    active_doc = satria_decision_guard.get_active_document(user_id)
    assert active_doc is not None
    assert active_doc.media_path == str(doc_path)
    assert active_doc.file_name == "Permendagri_Nomor_99_Tahun_2026.pdf"

    # Step 3: Turn ke-2 (Follow-up) - Pengguna bertanya tentang pasal pada dokumen tanpa re-upload berkas
    mock_http.post.reset_mock()
    payload_followup = {
        "platform": "whatsapp",
        "user_id": user_id,
        "message": "Apa rincian sanksi pada pasal 15 dokumen tadi?",
    }
    res_followup = test_client.post("/webhook/wa", json=payload_followup, headers={"X-Webhook-Secret": "mock-secret"})
    assert res_followup.status_code == 200

    # Verifikasi media_path dokumen sebelumnya otomatis disuntikkan ke payload upstream
    mock_http.post.assert_awaited_once()
    sent_payload = mock_http.post.await_args.kwargs["json"]
    assert sent_payload["media_path"] == str(doc_path)
    assert sent_payload["file_name"] == "Permendagri_Nomor_99_Tahun_2026.pdf"
    assert "pasal 15" in sent_payload["message"]


@patch("main.secret_valid", return_value=True)
@patch("main.satria_wa_client.send_message", new_callable=AsyncMock)
def test_webhook_wa_close_active_document(mock_send, mock_secret, test_client, tmp_path):
    """Pengguna dapat menutup konteks dokumen aktif dengan perintah 'tutup berkas'."""
    user_id = "6287711223344@s.whatsapp.net"
    mock_send.return_value = {"success": True}

    doc_path = tmp_path / "Laporan_Khusus.pdf"
    doc_path.write_text("isi berkas")

    # Set active document manual
    satria_decision_guard.set_active_document(user_id, str(doc_path), "Laporan_Khusus.pdf")
    assert satria_decision_guard.get_active_document(user_id) is not None

    # Step 1: Kirim 'tutup berkas'
    res_close = test_client.post(
        "/webhook/wa",
        json={"platform": "whatsapp", "user_id": user_id, "message": "tutup berkas"},
        headers={"X-Webhook-Secret": "mock-secret"},
    )
    assert res_close.status_code == 200
    assert res_close.json().get("status") == "doc_cleared"
    assert satria_decision_guard.get_active_document(user_id) is None

    # Step 2: Kirim lagi 'tutup berkas' saat sudah tidak ada dokumen aktif
    res_close2 = test_client.post(
        "/webhook/wa",
        json={"platform": "whatsapp", "user_id": user_id, "message": "tutup berkas"},
        headers={"X-Webhook-Secret": "mock-secret"},
    )
    assert res_close2.status_code == 200
    assert "tidak ada dokumen aktif" in res_close2.json().get("message", "").lower()

