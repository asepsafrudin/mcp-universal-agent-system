"""Tes HITL disambiguasi Track A vs B (Fase 3)."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
for p in (ROOT / "workspace" / "satria-bot" / "src", ROOT / "core" / "mcp-unified", ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from track_hitl import (  # noqa: E402
    TRACK_A,
    TRACK_B,
    build_track_choices,
    detect_track_ambiguity,
    override_for_track,
    track_hitl_enabled,
)
from whatsapp_decision_guard import WhatsAppDecisionGuard  # noqa: E402

UID = "628222@s.whatsapp.net"
AMBIG = "Tolong harmonisasi aturan pengadaan barang jasa daerah"  # A: harmonisasi(1) vs B: pengadaan(1)


def test_detect_ambiguous_and_clear_cases():
    d = detect_track_ambiguity(AMBIG)
    assert d and d["scores"] == {"A": 1, "B": 1}
    assert detect_track_ambiguity("Tolong buatkan draf pasal sanksi untuk Raperda Penyelenggaraan Jalan") is None
    assert detect_track_ambiguity("Siapkan eksepsi dan kronologi fakta untuk gugatan sengketa KTUN di PTUN") is None
    assert detect_track_ambiguity("halo apa kabar hari ini") is None
    assert detect_track_ambiguity("pendek") is None


def test_flag(monkeypatch):
    monkeypatch.setenv("SATRIA_WA_TRACK_HITL", "off")
    assert not track_hitl_enabled()


def _guard():
    g = WhatsAppDecisionGuard()
    tc = build_track_choices(AMBIG)
    assert g.register_track_choice(UID, tc["choices"], tc["poll_values"], AMBIG, 300)
    return g


def test_choice_resolves_to_track_and_original_message():
    r = _guard().resolve_user_reply(UID, "2")
    assert r["action"] == "CONFIRMED" and r["track"] == TRACK_B and r["action_prompt"] == AMBIG
    r = _guard().resolve_user_reply(UID, "1. Track A — Perancang PUU")
    assert r["track"] == TRACK_A


def test_cancel_and_topic_switch():
    g = _guard()
    assert g.resolve_user_reply(UID, "batal")["action"] == "CANCELLED"
    assert not g.has_pending_choice(UID)
    g = _guard()
    assert g.resolve_user_reply(UID, "tolong buatkan ringkasan lain") is None
    assert not g.has_pending_choice(UID)  # beralih topik → dialog dibuang


def test_override_mapping():
    assert override_for_track(TRACK_A)["persona"].startswith("PERANCANG_PUU")
    assert override_for_track(TRACK_B)["persona"].startswith("ANALIS_HUKUM")
    assert override_for_track(None) is None


def test_dispatcher_forwards_forced_track():
    from maf_dispatcher import SatriaMAFDispatcher

    seen = {}

    class FakeRes:
        formatted_text = raw_text = "jawaban"
        executive_summary = None
        track = TRACK_B
        intent = "legal_opinion_irac"
        persona_used = "x"
        unified_session_id = "s"

    class FakeRouter:
        async def dispatch(self, msg, **kw):
            seen["kw"], seen["meta"] = kw, msg.metadata
            return FakeRes()

    d = SatriaMAFDispatcher()
    d._router = FakeRouter()
    res = asyncio.run(d.dispatch(user_id=UID, message=AMBIG, forced_track=TRACK_B))
    if res.get("engine") == "maf_native":
        assert seen["kw"]["track"] == TRACK_B
        assert seen["kw"]["persona_key"] == "ANALIS_HUKUM_AHLI_MADYA"
        assert seen["meta"]["intent_type"] == "legal_opinion_irac"


def test_webhook_ambiguity_then_choice(monkeypatch):
    from fastapi.testclient import TestClient

    import main as m

    sent, dispatched = [], []

    async def fake_send(**kw):
        sent.append(kw)
        return {"success": True}

    async def fake_dispatch(**kw):
        dispatched.append(kw)
        return {"engine": "maf_native", "reply": "ok", "raw_text": "ok", "status": "ok"}

    monkeypatch.setattr(m.satria_wa_client, "send_message", fake_send)
    monkeypatch.setattr(m.satria_maf_dispatcher, "dispatch", fake_dispatch)
    monkeypatch.setattr(m, "secret_valid", lambda _s: True)
    m.satria_decision_guard.cancel_pending_choice("trk-user")
    c = TestClient(m.app)

    r1 = c.post("/webhook/wa", json={"user_id": "trk-user", "message": AMBIG, "request_id": "t1"})
    assert r1.json().get("track_choice") is True
    assert not dispatched
    assert "Pilih Jalur" in sent[0]["message"] and sent[1]["poll"]["values"][-1] == "0. Batal"

    r2 = c.post("/webhook/wa", json={"user_id": "trk-user", "message": "2", "request_id": "t2"})
    assert r2.status_code == 200
    assert dispatched[0]["forced_track"] == TRACK_B
    assert dispatched[0]["message"] == AMBIG
