#!/usr/bin/env python3
"""scripts/test_tor_router.py — Unit Test Router KAK/TOR & Intent Routing (doc 07, Fase 2).

Menguji secara mandiri & deterministik:
1. IntentRouter klasifikasi tor_drafting dengan regex word boundary.
2. Endpoint POST /api/v1/tor/session (smart pre-fill, magic link, token).
3. Endpoint GET /api/v1/tor/session/{id} (validasi token 200, tolak token 403, sesi tak ada 404).
4. Endpoint PUT /api/v1/tor/session/{id} (update payload tervalidasi).
5. Endpoint POST /api/v1/tor/export (ekspor berkas ke outbox terisolasi).
6. Penanganan kedaluwarsa sesi (HTTP 410).
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORKSPACE_DIR / "src"))
from _bootstrap_path import ensure_paths

ensure_paths()

from intent_router import IntentRouter
from main import app
from memory_manager import satria_memory
from routers.tor import TOR_SESSIONS, rag_handler


@pytest.fixture
def client():
    """TestClient in-process untuk FastAPI app dengan mock RAG & LTM agar unit test mandiri."""
    mock_rag = AsyncMock(
        return_value={
            "success": True,
            "sources": [
                {
                    "metadata": {
                        "number": "Permendagri Nomor 70 Tahun 2019",
                        "title": "Sistem Informasi Pemerintahan Daerah",
                    }
                }
            ],
        }
    )
    mock_ltm = AsyncMock(return_value={"success": True, "memory_id": "test_mem"})

    with patch.object(rag_handler, "search_regulation", mock_rag), patch.object(
        satria_memory, "remember_turn", mock_ltm
    ):
        yield TestClient(app)


@pytest.mark.unit
@pytest.mark.parametrize(
    "message,expected",
    [
        ("Satria, tolong buatkan KAK Bimtek SIPD 2027", "tor_drafting"),
        ("susun tor evaluasi ranperda", "tor_drafting"),
        ("siapkan kerangka acuan kerja penguatan walidata", "tor_drafting"),
        ("rancangan kegiatan bimbingan teknis sipd", "tor_drafting"),
        ("rapat koordinasi di kantor gubernur", "general_conversation"),
        ("apa saja faktor penghambat realisasi", "general_conversation"),
        ("bagaimana aturan permendagri tentang sipd", "legal_rag_search"),
    ],
)
async def test_intent_router_tor_detection(message: str, expected: str):
    intent = await IntentRouter.route(message, has_media=False)
    assert intent == expected


@pytest.mark.unit
def test_create_tor_session_flow(client: TestClient):
    payload = {
        "activity": "Bimbingan Teknis SIPD 2027",
        "sender_id": "62812345678@s.whatsapp.net",
        "sender_name": "Pak Budi",
        "initial_notes": "Fokus pada integrasi e-database.",
    }
    resp = client.post("/api/v1/tor/session", json=payload)
    assert resp.status_code == 200
    body = resp.json()

    assert body["success"] is True
    assert body["session_id"].startswith("TOR-")
    assert len(body["token"]) >= 24
    assert "/studio/tor?session=" in body["magic_link"]
    assert "Pak Budi" in body["whatsapp_message"]
    assert body["data"]["activity"] == "Bimbingan Teknis SIPD 2027"
    assert body["data"]["fiscal_year"] == 2027
    assert len(body["data"]["components"]) >= 1

    session_id = body["session_id"]
    token = body["token"]

    # 1. GET dengan token valid
    get_resp = client.get(f"/api/v1/tor/session/{session_id}?token={token}")
    assert get_resp.status_code == 200
    assert get_resp.json()["data"]["activity"] == "Bimbingan Teknis SIPD 2027"

    # 2. GET dengan token salah -> 403
    get_bad = client.get(f"/api/v1/tor/session/{session_id}?token=invalid_token")
    assert get_bad.status_code == 403

    # 3. GET sesi tak dikenal -> 404
    get_notfound = client.get("/api/v1/tor/session/TOR-NONEXISTENT?token=anything")
    assert get_notfound.status_code == 404


@pytest.mark.unit
def test_update_and_export_tor_session(client: TestClient):
    # Buat sesi awal
    init_res = client.post(
        "/api/v1/tor/session",
        json={"activity": "Sosialisasi Standar Pelayanan Minimal", "sender_id": "628999999"},
    ).json()

    session_id = init_res["session_id"]
    token = init_res["token"]
    tor_data = init_res["data"]

    # Perbarui total anggaran & volume
    tor_data["total_budget"] = 650_000_000
    tor_data["output_volume"] = 15.0
    tor_data["output_unit"] = "Kabupaten/Kota"

    put_resp = client.put(
        f"/api/v1/tor/session/{session_id}?token={token}",
        json={"data": tor_data},
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["data"]["total_budget"] == 650_000_000

    # Ekspor dokumen
    export_payload = {
        "session_id": session_id,
        "token": token,
        "formats": ["docx", "json"],
        "send_to_whatsapp": False,
    }
    exp_resp = client.post("/api/v1/tor/export", json=export_payload)
    assert exp_resp.status_code == 200
    exp_data = exp_resp.json()
    assert exp_data["success"] is True
    assert "docx" in exp_data["files"]
    assert "json" in exp_data["files"]

    # Verifikasi file ada di outbox
    docx_path = Path(exp_data["files"]["docx"])
    assert docx_path.exists()
    assert docx_path.stat().st_size > 0
    # Bersihkan file uji
    docx_path.unlink(missing_ok=True)
    Path(exp_data["files"]["json"]).unlink(missing_ok=True)


@pytest.mark.unit
def test_expired_session_returns_410(client: TestClient):
    session_id = "TOR-TEST-EXPIRED"
    token = "secret123"
    TOR_SESSIONS[session_id] = {
        "session_id": session_id,
        "token": token,
        "sender_id": "user1",
        "created_at": time.time() - 3600,
        "expires_at": time.time() - 100,  # sudah expired
        "status": "draft",
        "data": {},
    }

    resp = client.get(f"/api/v1/tor/session/{session_id}?token={token}")
    assert resp.status_code == 410
    assert session_id not in TOR_SESSIONS
