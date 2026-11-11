import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Append core/mcp-unified
mcp_unified_path = REPO_ROOT / "core" / "mcp-unified"
if str(mcp_unified_path) not in sys.path:
    sys.path.append(str(mcp_unified_path))

from integrations.whatsapp.tool_selector import satria_tool_selector, IntentType

def test_satria_intent_classification():
    cases = [
        ("Verifikasi modalitas norma dan diksi ambigu pasal 236 kaidah ini", IntentType.DEONTIC_VERIFY),
        ("Tolong susun 6 bab naskah akademik raperda persampahan", IntentType.NASKAH_AKADEMIK),
        ("Buatkan matriks 5 kolom e-harmonisasi raperda tata ruang", IntentType.HARMONIZATION_MATRIX),
        ("Mohon pendapat hukum legal opinion terkait permohonan diskresi", IntentType.LEGAL_OPINION),
        ("Vetting klausul kontrak PBJ pengadaan server dan denda keterlambatan", IntentType.CONTRACT_VETTING),
        ("Susun eksepsi gugatan sengketa PTUN dan alat bukti", IntentType.LITIGATION_ADVOCACY),
    ]

    for text, expected in cases:
        result = satria_tool_selector.classify_intent(text)
        print(f"Text: '{text[:40]}...' -> Detected: {result.intent.value} (Expected: {expected.value})")
        assert result.intent == expected, f"Failed for '{text}': got {result.intent}, expected {expected}"
        print(f"  ✓ Tool Arguments: {result.tool_arguments}")

    print("\n🎉 ALL SATRIA TOOL SELECTOR LEGAL INTENT TESTS PASSED!")

async def test_legal_madya_handler_dispatch():
    from integrations.whatsapp.legal_madya_handler import _execute_satria_tool
    # Test direct execution of legal_deontic_verify
    res = await _execute_satria_tool(
        tool_name="legal_deontic_verify",
        arguments={"clause_text": "Pemerintah Daerah berwenang menetapkan besaran retribusi sampah."},
        recipient_jid="test_recipient"
    )
    assert res is not None
    assert "DeonticAnalysisResult" in str(res) or "primary_modality" in str(res) or "KEWENANGAN" in str(res) or "wewenang" in str(res).lower()
    print(f"  ✓ _execute_satria_tool successfully executed legal_deontic_verify: {str(res)[:100]}...")

if __name__ == "__main__":
    test_satria_intent_classification()
    import asyncio
    asyncio.run(test_legal_madya_handler_dispatch())
