#!/usr/bin/env python3
"""
Test SatriaWhatsAppClient — Verifikasi Outbound WhatsApp Client ke Baileys Gateway
"""
import asyncio
import sys
from pathlib import Path

MCP_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(MCP_ROOT / "workspace" / "satria-bot" / "src"))
from _bootstrap_path import ensure_paths  # noqa: E402

ensure_paths()

from whatsapp_client import SatriaWhatsAppClient  # noqa: E402


import pytest


@pytest.mark.integration
async def test_whatsapp_client_outbound():
    print("=" * 60)
    print("TEST SATRIA WHATSAPP CLIENT (Outbound Gateway :3001)")
    print("=" * 60)

    client = SatriaWhatsAppClient()
    print(f"Target Gateway URL: {client.gateway_url}")
    print(f"Secret Present: {bool(client.webhook_secret)}")

    # 1. Uji Health Check Gateway
    print("\n[Step 1] Cek Health Baileys Gateway...")
    health = await client.check_gateway_health()
    print("  Gateway Health:", health)

    # 2. Uji Payload Konstruksi & Simulasi Kirim Pesan
    print("\n[Step 2] Uji Pengiriman Pesan Outbound...")
    test_user = "628111222333@s.whatsapp.net"
    test_msg = "Tes pesan balasan dari Satria Cognitive Outbound Client."

    # Catatan: Jika Baileys aktif dan terhubung, ini akan masuk ke sendQueue Baileys
    res = await client.send_message(
        user_id=test_user,
        message=test_msg,
        request_id="test_wa_client_001"
    )
    print("  Hasil Kirim Pesan:")
    print("    Success:", res.get("success"))
    print("    Status Code:", res.get("status_code"))
    print("    Duration:", res.get("duration_ms"), "ms")
    print("    Data / Error:", res.get("data") or res.get("error"))

    # 3. Uji Validasi Parameter Kosong
    print("\n[Step 3] Uji Guardrails Validasi Input...")
    invalid_res = await client.send_message(user_id="", message="Halo")
    assert not invalid_res.get("success"), "Pengiriman tanpa user_id harus ditolak!"
    print("  >> Guardrails Sukses: pengiriman tanpa user_id ditolak dengan aman.")

    await client.close()
    print("\n" + "=" * 60)
    print("UJI COBA SATRIA WHATSAPP CLIENT SELESAI!")
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(test_whatsapp_client_outbound())
