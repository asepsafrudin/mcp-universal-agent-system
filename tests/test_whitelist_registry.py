import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.agent_framework.channel_router import LegalWhitelistRegistry, MultiChannelRouter, ChannelMessage

def test_whitelist_lookup():
    u1 = LegalWhitelistRegistry.resolve_user("asep_safrudin")
    assert u1 is not None, "Failed: asep_safrudin not resolved"
    assert u1["nip"] == "197809112025211014", f"Wrong NIP for asep_safrudin: {u1.get('nip')}"
    print(f"  ✓ User 1 resolved: {u1['full_name']} ({u1['role']})")

    u2 = LegalWhitelistRegistry.resolve_user("+6281343733332")
    assert u2 is not None, "Failed: +6281343733332 not resolved"
    assert "Faisal" in u2["full_name"], f"Wrong user for phone: {u2.get('full_name')}"
    print(f"  ✓ User 2 resolved by phone: {u2['full_name']} ({u2['role']})")

    u3 = LegalWhitelistRegistry.resolve_user("153309008658561@lid")
    assert u3 is not None, "Failed: LID alias not resolved"
    assert "Faisal" in u3["full_name"], f"Wrong user for LID alias: {u3.get('full_name')}"
    print(f"  ✓ User 3 resolved by LID alias: {u3['full_name']}")

    u4 = LegalWhitelistRegistry.resolve_user("+6281284631983")
    assert u4 is not None, "Failed: Lady Diana not resolved"
    assert "Lady Diana" in u4["full_name"], f"Wrong user for Lady: {u4.get('full_name')}"
    print(f"  ✓ User 4 resolved: {u4['full_name']} ({u4['role']})")

    print("\n🎉 ALL WHITELIST REGISTRY TESTS PASSED!")

@pytest.mark.asyncio
async def test_dispatch_with_whitelist():
    import asyncio
    from core.agent_framework.session_store import PersistentSessionStore
    from unittest.mock import MagicMock, AsyncMock

    router = MultiChannelRouter()
    # Message from Faisal Baharuddin (+6281343733332) asking about drafting
    msg = ChannelMessage(
        channel="whatsapp",
        user_id="+6281343733332",
        text="Buatkan draf pasal sanksi denda keterlambatan retribusi daerah",
    )
    
    # We test classification and profile resolution without calling real external LLM
    whitelist_user = LegalWhitelistRegistry.resolve_user(msg.user_id)
    assert whitelist_user is not None
    assert whitelist_user["role"] == "LEGAL_DRAFTER_LEAD"
    print(f"  ✓ Dispatch input correctly mapped to: {whitelist_user['full_name']}")

if __name__ == "__main__":
    test_whitelist_lookup()
    import asyncio
    asyncio.run(test_dispatch_with_whitelist())

