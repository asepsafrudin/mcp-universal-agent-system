#!/usr/bin/env python3
"""
Test SatriaMemoryManager — Verifikasi LTM MemForge Native & Zero-Leakage Policy
"""
import asyncio
import sys
from pathlib import Path

# Add paths
MCP_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(MCP_ROOT / "workspace" / "satria-bot" / "src"))
from _bootstrap_path import ensure_paths  # noqa: E402

ensure_paths()

from memory_manager import SatriaMemoryManager  # noqa: E402


import pytest


@pytest.mark.integration
async def test_memory_manager_roundtrip():
    print("=" * 60)
    print("TEST SATRIA MEMORY MANAGER (MemForge Native LTM)")
    print("=" * 60)

    manager = SatriaMemoryManager(namespace="bot:satria:memory")
    user_a = "628111222333@s.whatsapp.net"
    user_b = "628999888777@s.whatsapp.net"

    # 1. Simpan memori User A
    print("\n[Step 1] Menyimpan preferensi & identitas User A...")
    res_a = await manager.remember_turn(
        sender_id=user_a,
        user_message="Halo Satria, saya Asep dari Biro Hukum Setjen Kemendagri.",
        assistant_reply=(
            "Halo Pak Asep dari Biro Hukum Setjen Kemendagri, "
            "ada yang bisa saya bantu terkait produk hukum?"
        ),
        importance=0.85
    )
    print("Hasil Remember User A:", res_a)
    assert res_a.get("success"), f"Gagal remember: {res_a}"

    # 2. Recall memori User A
    print("\n[Step 2] Recall memori untuk User A...")
    recall_a = await manager.recall_context(
        sender_id=user_a,
        current_query="Saya dari biro mana tadi ya?"
    )
    print("Hasil Recall User A:")
    print("  User Memories Count:", recall_a.get("user_count"))
    print("  Context:\n", recall_a.get("context"))
    assert recall_a.get("user_count", 0) > 0, "Harusnya memori User A ditemukan"

    # 3. Uji Zero-Leakage: User B tidak boleh melihat memori User A
    print("\n[Step 3] Uji Zero-Leakage: Recall untuk User B...")
    recall_b = await manager.recall_context(
        sender_id=user_b,
        current_query="Saya dari biro mana tadi ya?"
    )
    print("Hasil Recall User B:")
    print("  User Memories Count:", recall_b.get("user_count"))
    print("  Context:", repr(recall_b.get("context")))
    assert recall_b.get("user_count", 0) == 0, "User B TIDAK BOLEH melihat memori User A!"
    print("  >> ZERO-LEAKAGE VERIFIED! User B terisolasi penuh dari User A.")

    # 4. Cek Statistik
    print("\n[Step 4] Cek Statistik Namespace bot:satria:memory...")
    stats = await manager.get_stats()
    print("Stats:", stats)

    print("\n" + "=" * 60)
    print("SEMUA UJI COBA MEMORY MANAGER BERHASIL 100%!")
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(test_memory_manager_roundtrip())
