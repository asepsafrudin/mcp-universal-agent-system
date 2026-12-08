#!/usr/bin/env python3
"""scripts/test_staging_endpoints.py — Verifikasi HTTP Staging Endpoint Satria Bot.

Memvalidasi fungsionalitas live di http://127.0.0.1:8105:
1. GET  /health (Status sandbox_active & tiers)
2. POST /api/v1/sandbox/exec (Eksekusi aman vs pencegatan pola sudo)
3. POST /api/v1/sandbox/exec (Deteksi HITL untuk perintah sensitif)
4. POST /api/v1/sandbox/confirm (Approval / Rejection gate HITL)
5. POST /api/v1/chat/completions (OpenAI SSE Streaming output real-time)
"""

import sys
from pathlib import Path

import httpx
import pytest

# Bootstrap paths & environment
WORKSPACE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORKSPACE_DIR / "src"))
from _bootstrap_path import MCP_ROOT, ensure_paths

ensure_paths()

from routers.common import admin_secrets

BASE_URL = "http://127.0.0.1:8105"
# S0-5: jalur admin memakai SATRIA_ADMIN_SECRET, bukan secret webhook gateway.
SECRET = (admin_secrets() or [""])[0]
HEADERS = {
    "Authorization": f"Bearer {SECRET}",
    "Content-Type": "application/json",
}


@pytest.mark.integration
def test_live_health():
    print("📡 [Test 1] Pengujian GET /health...")
    with httpx.Client(timeout=5.0) as client:
        r = client.get(f"{BASE_URL}/health")
        assert r.status_code == 200, f"Health status bukan 200: {r.status_code}"
        data = r.json()
        assert data.get("sandbox_active") is True, "sandbox_active bernilai False"
        assert "tier1_virtualenv" in data.get("sandbox_tiers", []), "Tier 1 sandbox tidak terdaftar"
        print("   ✅ GET /health: OK (Layanan aktif dengan dukungan sandbox)")


@pytest.mark.integration
def test_sandbox_exec():
    print("📡 [Test 2] Pengujian POST /api/v1/sandbox/exec...")
    with httpx.Client(timeout=10.0) as client:
        # Perintah aman
        payload_safe = {
            "command": "python3 --version",
            "cwd": str(MCP_ROOT),
            "timeout_seconds": 10,
            "user_id": "191022999048285@lid",
        }
        r = client.post(f"{BASE_URL}/api/v1/sandbox/exec", json=payload_safe, headers=HEADERS)
        assert r.status_code == 200, f"Status bukan 200: {r.status_code} ({r.text})"
        res = r.json()
        assert res.get("success") is True, "Eksekusi python3 --version gagal"
        assert "Python" in res.get("stdout", ""), "Output python3 tidak ditemukan"
        print(f"   ✅ Safe Command Exec: OK (Output: {res.get('stdout').strip()})")

        # Perintah terlarang: sudo
        payload_sudo = {
            "command": "sudo whoami",
            "user_id": "191022999048285@lid",
        }
        r_sudo = client.post(f"{BASE_URL}/api/v1/sandbox/exec", json=payload_sudo, headers=HEADERS)
        assert r_sudo.status_code == 400, f"Harusnya 400 tapi mendapat: {r_sudo.status_code}"
        assert "Pelanggaran Keamanan" in r_sudo.json().get("detail", ""), "Pesan larangan sudo tidak sesuai"
        print("   ✅ Sudo Blocking: OK (Perintah sudo berhasil dicegat dengan status 400)")


@pytest.mark.integration
def test_hitl_workflow():
    print("📡 [Test 3] Pengujian Alur Human-in-the-Loop (HITL)...")
    with httpx.Client(timeout=10.0) as client:
        # Perintah sensitif: systemctl status
        payload_hitl = {
            "command": "systemctl restart satria-cognitive-webhook",
            "user_id": "191022999048285@lid",
        }
        r = client.post(f"{BASE_URL}/api/v1/sandbox/exec", json=payload_hitl, headers=HEADERS)
        assert r.status_code == 202, f"Harusnya 202 (Accepted) tapi mendapat: {r.status_code}"
        data = r.json()
        assert data.get("status") == "pending_approval", "Status bukan pending_approval"
        ticket_id = data.get("action_ticket_id")
        assert ticket_id and ticket_id.startswith("ACT-"), "Format ticket ID tidak valid"
        print(f"   ✅ HITL Interceptor: OK (Tiket Dihasilkan: {ticket_id})")

        # Uji pembatalan (reject)
        confirm_payload = {
            "action_ticket_id": ticket_id,
            "command": payload_hitl["command"],
            "decision": "reject",
            "user_id": "191022999048285@lid",
        }
        r_conf = client.post(f"{BASE_URL}/api/v1/sandbox/confirm", json=confirm_payload, headers=HEADERS)
        assert r_conf.status_code == 200, f"Confirm reject gagal: {r_conf.status_code}"
        assert r_conf.json().get("status") == "cancelled", "Status bukan cancelled"
        print("   ✅ HITL Rejection Gate: OK (Tindakan berisiko tinggi berhasil dibatalkan)")


@pytest.mark.integration
def test_chat_completions_streaming():
    print("📡 [Test 4] Pengujian Streaming SSE POST /api/v1/chat/completions...")
    with httpx.Client(timeout=15.0) as client:
        payload = {
            "model": "satria-admin-agent",
            "messages": [
                {"role": "user", "content": "!cli echo 'STREAM_TEST_OK'"}
            ],
            "stream": True,
            "user_id": "191022999048285@lid",
        }
        with client.stream("POST", f"{BASE_URL}/api/v1/chat/completions", json=payload, headers=HEADERS) as response:
            assert response.status_code == 200, f"SSE streaming bukan 200: {response.status_code}"
            content_type = response.headers.get("content-type", "")
            assert "text/event-stream" in content_type, "Content-type bukan text/event-stream"

            lines = []
            for line in response.iter_lines():
                if line:
                    lines.append(line)

            assert any("STREAM_TEST_OK" in line for line in lines), "Data streaming stdout tidak diterima"
            assert any("[DONE]" in line for line in lines), "Marker [DONE] SSE tidak ditemukan"
            print(f"   ✅ SSE Streaming: OK ({len(lines)} event chunks diterima secara real-time)")


def main():
    print("=" * 60)
    print("🚀 MEMULAI UJI INTEGRASI STAGING ENDPOINTS SATRIA (:8105)")
    print("=" * 60)

    test_live_health()
    test_sandbox_exec()
    test_hitl_workflow()
    test_chat_completions_streaming()

    print("=" * 60)
    print("🎉 SEMUA PENGUJIAN STAGING TAHAP 4 LULUS DENGAN SEMPURNA (100% OK)")
    print("=" * 60)


if __name__ == "__main__":
    main()
