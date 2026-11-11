"""Tes menu aksi cepat WhatsApp (Fase 1b)."""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
for p in (ROOT / "workspace" / "satria-bot" / "src", ROOT / "core" / "mcp-unified", ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from quick_actions import (  # noqa: E402
    QUICK_ACTION_TTL_SEC,
    STUDIO_SERVER,
    build_quick_actions,
    should_offer_quick_actions,
)
from whatsapp_decision_guard import WhatsAppDecisionGuard  # noqa: E402

UID = "628111@s.whatsapp.net"
LONG = "x" * 300


def _guard_with_qa(include_studio=True):
    g = WhatsAppDecisionGuard()
    qa = build_quick_actions(LONG, include_studio)
    assert g.register_quick_actions(UID, qa["choices"], qa["poll"]["values"], QUICK_ACTION_TTL_SEC)
    return g, qa


def test_build_with_and_without_studio():
    assert [c["label"] for c in build_quick_actions(LONG, True)["choices"]][0] == "Buka Web Studio"
    qa = build_quick_actions(LONG, False)
    assert [c["label"] for c in qa["choices"]] == ["Buat Nota Dinas", "Cek Asas AUPB"]
    assert "*1.* Buat Nota Dinas" in qa["footer"]


def test_should_offer_rules(monkeypatch):
    assert should_offer_quick_actions(LONG, False, False)
    assert not should_offer_quick_actions("pendek", False, False)
    assert not should_offer_quick_actions(LONG, True, False)
    assert not should_offer_quick_actions(LONG, False, True)
    monkeypatch.setenv("SATRIA_WA_QUICK_ACTIONS", "0")
    assert not should_offer_quick_actions(LONG, False, False)


def test_digit_resolves_studio_with_content():
    g, _ = _guard_with_qa()
    r = g.resolve_user_reply(UID, "1")
    assert r["action"] == "CONFIRMED" and r["target_server"] == STUDIO_SERVER
    assert r["handoff_content"] == LONG
    assert not g.has_pending_choice(UID)


def test_digit_resolves_action_prompt():
    g, _ = _guard_with_qa()
    r = g.resolve_user_reply(UID, "3")
    assert "AUPB" in r["action_prompt"]


def test_poll_label_resolves():
    g, _ = _guard_with_qa()
    assert g.resolve_user_reply(UID, "2. Buat Nota Dinas")["target_label"] == "Buat Nota Dinas"


def test_normal_messages_not_hijacked():
    g, _ = _guard_with_qa()
    for msg in ("nota", "a", "1 pasal apa saja", "batal", "0", "9", "tolong jelaskan"):
        assert g.resolve_user_reply(UID, msg) is None, msg
    assert g.has_pending_choice(UID)  # menu tetap hidup


def test_does_not_override_existing_pending():
    g = WhatsAppDecisionGuard()
    g.create_document_triage_poll(UID, media_path="/tmp/none.pdf", file_name="a.pdf")
    qa = build_quick_actions(LONG, True)
    assert not g.register_quick_actions(UID, qa["choices"], qa["poll"]["values"], 600)


def test_short_ttl_expires():
    g, _ = _guard_with_qa()
    g._pending_states[UID].created_at = time.time() - QUICK_ACTION_TTL_SEC - 1
    assert not g.has_pending_choice(UID)


# --- Integrasi webhook (dispatcher & klien WA di-mock) ---
def test_webhook_flow_footer_then_studio_link(monkeypatch):
    from fastapi.testclient import TestClient

    import main as satria_main

    sent: list[dict] = []

    async def fake_send(**kw):
        sent.append(kw)
        return {"success": True}

    async def fake_dispatch(**kw):
        return {"engine": "maf_native", "reply": LONG, "raw_text": LONG, "status": "ok"}

    monkeypatch.setattr(satria_main.satria_wa_client, "send_message", fake_send)
    monkeypatch.setattr(satria_main.satria_maf_dispatcher, "dispatch", fake_dispatch)
    monkeypatch.setattr(satria_main, "secret_valid", lambda _s: True)
    monkeypatch.delenv("SATRIA_WA_QUICK_ACTIONS", raising=False)
    satria_main.satria_decision_guard.cancel_pending_choice("qa-user")

    created = {}

    def fake_create(**kw):
        created.update(kw)
        return {"url": "https://x/studio?s=1&t=2", "session_id": "1"}

    monkeypatch.setattr(satria_main.satria_handoff_manager, "create_session", fake_create)
    client = TestClient(satria_main.app)

    r1 = client.post("/webhook/wa", json={"user_id": "qa-user", "message": "telaah pasal 10", "request_id": "r1"})
    assert r1.status_code == 200
    assert "Aksi cepat" in sent[-1]["message"]
    assert satria_main.satria_decision_guard.has_pending_choice("qa-user")

    # balasan "1" → Magic Link tanpa memanggil MAF
    n = len(sent)
    r2 = client.post("/webhook/wa", json={"user_id": "qa-user", "message": "1", "request_id": "r2"})
    assert r2.json()["status"] == "quick_action_studio"
    assert "https://x/studio" in sent[n]["message"]
    assert created["content"] == LONG
