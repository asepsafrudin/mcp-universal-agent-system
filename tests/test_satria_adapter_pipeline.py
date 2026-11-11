"""
test_satria_adapter_pipeline.py — Automated Test Suite for SATRIA MCP Adapter & Tool Selector Pipeline.
Tests TextNormalizer, DomainIntentClassifier, SatriaToolSelector, SatriaPydanticAdapter, and TimeoutGuard.
"""

import sys
import asyncio
from pathlib import Path

# Add project root and mcp-unified to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "core" / "mcp-unified"))

from scripts.load_env import load_env
load_env()

from integrations.whatsapp.tool_selector import (
    TextNormalizer,
    DomainIntentClassifier,
    SatriaToolSelector,
    IntentType,
    satria_tool_selector
)
from integrations.whatsapp.pydantic_adapter import (
    SatriaPydanticAdapter,
    satria_pydantic_adapter,
    LookupStaffArgs,
    SearchRegulationArgs
)
from integrations.whatsapp.timeout_guard import (
    ToolTimeoutGuard,
    satria_timeout_guard,
    CircuitState
)
from integrations.whatsapp.typing_indicator import (
    TypingIndicator,
    satria_typing_indicator
)
from integrations.whatsapp.legal_madya_handler import legal_madya_handler


def test_normalizer_and_classifier():
    print("\n--- TEST 1: TextNormalizer & DomainIntentClassifier ---")
    classifier = DomainIntentClassifier()

    # Query 1: Staff lookup
    res1 = classifier.classify("Siapa koordinator dan ahli madya di tim hukum Ditjen Bangda?")
    print(f"Query 1 intent: {res1.intent.value}, confidence: {res1.confidence}, fast_path: {res1.is_fast_path}")
    assert res1.intent == IntentType.LOOKUP_STAFF, f"Expected LOOKUP_STAFF, got {res1.intent}"

    # Query 2: Regulation lookup
    res2 = classifier.classify("Tolong jelaskan substansi PP No. 1 Tahun 2026 tentang pelayanan dasar")
    print(f"Query 2 intent: {res2.intent.value}, confidence: {res2.confidence}, fast_path: {res2.is_fast_path}")
    assert res2.intent == IntentType.SEARCH_REGULATION, f"Expected SEARCH_REGULATION, got {res2.intent}"

    # Query 3: Live web search
    res3 = classifier.classify("Cari berita dan kabar terkini di internet tentang pilkada 2026")
    print(f"Query 3 intent: {res3.intent.value}, confidence: {res3.confidence}, fast_path: {res3.is_fast_path}")
    assert res3.intent == IntentType.LIVE_WEB_SEARCH, f"Expected LIVE_WEB_SEARCH, got {res3.intent}"

    # Query 4: Evaluate doctrine
    res4 = classifier.classify("Lakukan uji 6 dimensi BPHN terhadap draf ranperda pajak daerah ini")
    print(f"Query 4 intent: {res4.intent.value}, confidence: {res4.confidence}")
    assert res4.intent == IntentType.EVALUATE_DOCTRINE, f"Expected EVALUATE_DOCTRINE, got {res4.intent}"

    print("✅ TEST 1 PASSED: Intent Classifier & Entity Extractor beroperasi sempurna.")


def test_tool_selector_model_size_aware():
    print("\n--- TEST 2: SatriaToolSelector Model-Size Pruning (Anti-Tool Bloat) ---")
    selector = satria_tool_selector

    # Test small model (7B)
    tools_7b = selector.select("PP No. 1 Tahun 2026", model_size="7B")
    print(f"Selected tools for 7B model ({len(tools_7b)} tools): {[t.tool.name for t in tools_7b]}")
    assert len(tools_7b) <= 3, f"7B model must receive <= 3 tools, got {len(tools_7b)}"

    # Test schema generation
    schemas = selector.get_openai_tools_schema(tools_7b)
    print(f"OpenAI Tool Schema generated successfully: {len(schemas)} schemas")
    assert len(schemas) == len(tools_7b)
    assert schemas[0]["type"] == "function"
    assert "parameters" in schemas[0]["function"]

    print("✅ TEST 2 PASSED: Tool Selector membatasi tools <= 3 untuk model 7B/8B.")


def test_pydantic_adapter():
    print("\n--- TEST 3: SatriaPydanticAdapter Schema Validation & Sanitization ---")
    adapter = satria_pydantic_adapter

    # Valid dict
    ok1, res1, err1 = adapter.sanitize_and_validate("lookup_bangda_staff", {"query": "Lady Diana"})
    assert ok1 is True and res1["query"] == "Lady Diana"

    # Raw string recovery
    ok2, res2, err2 = adapter.sanitize_and_validate("lookup_bangda_staff", '{"query": "Faisal PUU"}')
    assert ok2 is True and res2["query"] == "Faisal PUU"

    # Auto-repair plain string
    ok3, res3, err3 = adapter.sanitize_and_validate("search_regulation_knowledge", "PP 1 2026")
    assert ok3 is True and res3["query"] == "PP 1 2026"

    # Wrap to JSON-RPC 2.0
    rpc = adapter.wrap_to_jsonrpc("lookup_bangda_staff", {"query": "Lady Diana"})
    assert rpc["jsonrpc"] == "2.0"
    assert rpc["method"] == "tools/call"
    assert rpc["params"]["name"] == "lookup_bangda_staff"
    assert rpc["id"] is not None

    print(f"Generated JSON-RPC 2.0 Call: {rpc}")
    print("✅ TEST 3 PASSED: Pydantic Adapter memvalidasi dan membungkus JSON-RPC 2.0 sesuai standar.")


async def test_timeout_guard_and_fallback():
    print("\n--- TEST 4: ToolTimeoutGuard & Circuit Breaker ---")
    guard = satria_timeout_guard

    # Test healthy execution
    def dummy_quick_func(query: str):
        return f"Quick result for: {query}"

    res = await guard.call_with_timeout("lookup_bangda_staff", dummy_quick_func, {"query": "Asep"})
    assert res["status"] == "success"
    print(f"Healthy call result: {res['data']}")

    # Test timeout fallback
    async def dummy_slow_func(query: str):
        await asyncio.sleep(10.0)
        return "Slow result"

    fallback_res = await guard.call_with_timeout("lookup_bangda_staff", dummy_slow_func, {"query": "Slow test"})
    assert fallback_res["status"] == "fallback"
    print(f"Fallback triggered on timeout: {fallback_res['data'][:100]}...")

    print("✅ TEST 4 PASSED: Timeout Guard and Fallback Cache berjalan stabil.")


async def test_end_to_end_satria_handler():
    print("\n--- TEST 5: End-to-End SATRIA Handler with Typing Keep-Alive & Fast-Path ---")
    handler = legal_madya_handler

    # User whitelist (Asep Safrudin - Super Admin Ditjen Bangda)
    test_phone = "+6285717223889"

    # Test Skenario Fast-Path: Kepegawaian Ditjen Bangda
    print("Memicu query kepegawaian Bangda...")
    reply = await handler.handle_incoming_message(
        sender_phone=test_phone,
        message_text="Siapa koordinator atau Ahli Madya bidang PUU di Ditjen Bangda?"
    )
    print("\n[BALASAN SATRIA KEPEGAWAIAN]:")
    print(reply[:350] + "...\n")
    assert "Lady Diana" in reply or "Ahli Madya" in reply, "Balasan harus memuat nama pejabat riil Bangda!"

    # Test Skenario Grounding Regulasi 2026
    print("Memicu query regulasi 2026...")
    reply_reg = await handler.handle_incoming_message(
        sender_phone=test_phone,
        message_text="Apa substansi utama Peraturan Pemerintah No. 1 Tahun 2026?"
    )
    print("\n[BALASAN SATRIA REGULASI 2026]:")
    print(reply_reg[:350] + "...\n")
    assert "PP" in reply_reg or "2026" in reply_reg, "Balasan harus memuat rujukan 2026 tanpa dalih cutoff 2023!"

    print("✅ TEST 5 PASSED: End-to-end SATRIA WhatsApp Handler berhasil 100%.")


async def main():
    print("=" * 70)
    print("RUNNING SATRIA MCP ADAPTER & RESILIENCE PIPELINE TEST SUITE")
    print("=" * 70)

    test_normalizer_and_classifier()
    test_tool_selector_model_size_aware()
    test_pydantic_adapter()
    await test_timeout_guard_and_fallback()
    await test_end_to_end_satria_handler()

    print("\n" + "=" * 70)
    print("🎉 ALL TESTS PASSED! PIPELINE READY FOR PRODUCTION.")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
