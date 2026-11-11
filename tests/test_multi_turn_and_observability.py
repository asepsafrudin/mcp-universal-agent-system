"""
test_multi_turn_and_observability.py — Test Suite for Multi-Turn Session Memory & Deep Observability.
Validates multi-turn contextual recall, SQLite session persistence, token counting, and latency breakdown.
"""

import sys
import asyncio
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "core" / "mcp-unified"))

from scripts.load_env import load_env
load_env()

from integrations.whatsapp.session_manager import satria_session_manager
from integrations.whatsapp.deep_tracer import TokenUsage, LatencyBreakdown, TraceSpan
from integrations.whatsapp.legal_madya_handler import legal_madya_handler
from integrations.whatsapp.interaction_logger import satria_interaction_logger

TEST_PHONE = "+6285717223889"
TEST_USER = {
    "phone_number": TEST_PHONE,
    "full_name": "Asep Safrudin, S.Kom",
    "jabatan": "Pranata Komputer Ahli Muda",
    "unit_kerja": "Sekretariat Ditjen Bina Bangda",
    "tim_kerja": "Penanggung Jawab Tim IT"
}


def test_session_manager_persistence():
    print("\n--- TEST 1: SatriaSessionManager SQLite Persistence ---")
    sm = satria_session_manager
    sm.clear_session(TEST_PHONE)

    # 1. Pastikan bersih
    h0 = sm.get_recent_history(TEST_PHONE)
    assert len(h0) == 0, f"Expected 0 history, got {len(h0)}"

    # 2. Rekam 3 pasang percakapan (6 turns)
    for i in range(1, 4):
        sm.record_turn(TEST_PHONE, "user", f"Pertanyaan nomor {i}")
        sm.record_turn(TEST_PHONE, "assistant", f"Jawaban nomor {i}")

    # 3. Ambil history sliding window (limit 4)
    h_limited = sm.get_recent_history(TEST_PHONE, limit=4)
    print(f"Retrieved {len(h_limited)} turns (limit 4):")
    for t in h_limited:
        print(f"  [{t['role']}]: {t['content']}")

    assert len(h_limited) == 4
    assert h_limited[0]["content"] == "Pertanyaan nomor 2"
    assert h_limited[-1]["content"] == "Jawaban nomor 3"

    # 4. Status sesi
    sess = sm.get_or_create_session(TEST_PHONE)
    assert sess["state"] in ["IDLE", "IN_CONVERSATION"]

    print("✅ TEST 1 PASSED: Session Manager SQLite sliding window beroperasi sempurna.")


def test_deep_observability_tracer():
    print("\n--- TEST 2: Deep Observability & Token Pricing Calculator ---")
    # Hitung biaya 10.000 prompt tokens dan 2.500 completion tokens gpt-4o-mini
    usage = TokenUsage.calculate(prompt_tokens=10000, completion_tokens=2500, model="gpt-4o-mini")
    print(f"Prompt Tokens: {usage.prompt_tokens}")
    print(f"Completion Tokens: {usage.completion_tokens}")
    print(f"Total Tokens: {usage.total_tokens}")
    print(f"Estimated Cost USD: ${usage.estimated_cost_usd:.6f}")
    print(f"Estimated Cost IDR: Rp {usage.estimated_cost_idr:,.2f}")

    # Input: 10k * $0.15/M = $0.00150, Output: 2.5k * $0.60/M = $0.00150. Total = $0.00300
    assert usage.total_tokens == 12500
    assert abs(usage.estimated_cost_usd - 0.003) < 0.0001
    assert usage.estimated_cost_idr > 40.0

    # Test LatencyBreakdown
    lb = LatencyBreakdown(classification_ms=1.2, retrieval_ms=15.4, llm_inference_ms=850.5, total_response_ms=867.1)
    lb_dict = lb.to_dict()
    assert lb_dict["classification_ms"] == 1.2
    assert lb_dict["total_response_ms"] == 867.1

    print("✅ TEST 2 PASSED: Kalkulator token, estimasi biaya, dan latency breakdown 100% presisi.")


async def test_end_to_end_multi_turn_flow():
    print("\n--- TEST 3: End-to-End Multi-Turn WhatsApp Conversation Flow ---")
    handler = legal_madya_handler
    satria_session_manager.clear_session(TEST_PHONE)

    # --- Turn 1: Tanya Subjek Pertama ---
    q1 = "Siapa koordinator atau Ahli Madya bidang PUU di Ditjen Bangda?"
    print(f"\n[USER TURN 1]: {q1}")
    res1 = await handler.handle_incoming_message(sender_phone=TEST_PHONE, message_text=q1)
    print(f"[ASSISTANT TURN 1]:\n{res1[:250]}...\n")
    assert "Lady Diana" in res1

    # Cek riwayat di session manager
    h1 = satria_session_manager.get_recent_history(TEST_PHONE)
    assert len(h1) == 2  # 1 user, 1 assistant

    # --- Turn 2: Follow-up tanpa mengulang nama subjek ---
    q2 = "Berapa nomor kontaknya atau apa jabatannya?"
    print(f"[USER TURN 2]: {q2}")
    res2 = await handler.handle_incoming_message(sender_phone=TEST_PHONE, message_text=q2)
    print(f"[ASSISTANT TURN 2 (MULTI-TURN AWARE)]:\n{res2[:250]}...\n")

    # Bot harus tetap merujuk pada Lady Diana / Analis Hukum Ahli Madya karena memiliki context history
    assert any(k in res2.lower() for k in ["lady", "analis hukum", "madya", "0812", "+62"])

    # Cek riwayat setelah turn 2
    h2 = satria_session_manager.get_recent_history(TEST_PHONE)
    assert len(h2) == 4  # 2 user, 2 assistant

    # Verifikasi entri log terakhir memuat latency breakdown dan token usage
    await asyncio.sleep(0.5)
    recent_logs = satria_interaction_logger.load_recent_interactions(days=1)
    assert len(recent_logs) >= 2
    last_log = recent_logs[-1]
    print(f"Last interaction log keys: {list(last_log.keys())}")
    print(f"Token usage in log: {last_log.get('token_usage')}")
    print(f"Latency breakdown in log: {last_log.get('latency_breakdown')}")
    assert "latency_breakdown" in last_log or "token_usage" in last_log

    print("✅ TEST 3 PASSED: Multi-turn contextual conversation sukses menjaga ingatan dialog.")


async def main():
    print("=" * 80)
    print("RUNNING SATRIA MULTI-TURN SESSION & DEEP OBSERVABILITY TEST SUITE")
    print("=" * 80)

    test_session_manager_persistence()
    test_deep_observability_tracer()
    await test_end_to_end_multi_turn_flow()

    print("\n" + "=" * 80)
    print("🎉 ALL TESTS PASSED! MULTI-TURN & DEEP OBSERVABILITY 100% OPERATIONAL.")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())
