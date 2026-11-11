"""Tes protokol patch Web Studio (Fase 4)."""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
for p in (ROOT / "workspace" / "satria-bot" / "src", ROOT / "core" / "mcp-unified", ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from patch_protocol import (  # noqa: E402
    MAX_PATCHES,
    extract_patches,
    find_unique_span,
    studio_patches_enabled,
)

DOC = "# Telaah\n\n**Pasal 10**\nPemerintah daerah berwenang mengatur urusan *konkuren*.\n\nPasal 11\nPemerintah daerah wajib melapor."


def _blk(original, replacement, why="alasan"):
    return "<patch>" + json.dumps({"original": original, "replacement": replacement, "rationale": why}) + "</patch>"


def test_span_exact_tolerant_ambiguous_missing():
    assert find_unique_span("berwenang mengatur", DOC)["status"] == "ok"
    r = find_unique_span("urusan konkuren", DOC)
    assert r["status"] == "ok" and DOC[r["start"]:r["end"]] == "urusan *konkuren*"  # penanda penutup ikut
    r = find_unique_span("Pasal 10", DOC)  # di dalam **bold**: penanda tidak ikut
    assert DOC[r["start"]:r["end"]] == "Pasal 10"
    d2 = "x *urusan* konkuren y"  # sorotan memotong teks miring → span diperluas ke pasangan penanda
    r = find_unique_span("urusan konkuren", d2)
    assert d2[r["start"]:r["end"]] == "*urusan* konkuren"
    assert find_unique_span("Pemerintah daerah", DOC)["status"] == "ambiguous"
    assert find_unique_span("tidak ada", DOC)["status"] == "not_found"
    assert find_unique_span("", DOC)["status"] == "not_found"


def test_extract_valid_patch_and_strip():
    sel = "berwenang mengatur urusan *konkuren*"
    text = "Saya usulkan.\n" + _blk("berwenang mengatur", "berwenang menyelenggarakan")
    clean, patches = extract_patches(text, DOC, sel)
    assert clean == "Saya usulkan."
    assert len(patches) == 1 and patches[0]["status"] == "ok" and patches[0]["id"] == "p1"


def test_out_of_selection_flagged():
    _, patches = extract_patches(_blk("wajib melapor", "wajib melaporkan"), DOC, "berwenang mengatur")
    assert patches[0]["status"] == "out_of_selection"


def test_invalid_blocks_dropped_and_tail_removed():
    text = "x<patch>{bukan json}</patch><patch>[1]</patch>" + _blk("a", "a") + _blk("", "b") + '<patch>{"original":"'
    clean, patches = extract_patches(text, DOC, None)
    assert patches == [] and "<patch" not in clean and clean == "x"


def test_limit_and_empty():
    text = "".join(_blk(f"kata{i}", "baru") for i in range(6))
    _, patches = extract_patches(text, DOC + " kata0 kata1 kata2 kata3 kata4 kata5", None)
    assert len(patches) == MAX_PATCHES
    assert extract_patches("", DOC) == ("", [])


def test_flag(monkeypatch):
    monkeypatch.setenv("SATRIA_STUDIO_PATCHES", "0")
    assert not studio_patches_enabled()


def _run_chat(monkeypatch, reply, selection):
    from routers import studio
    from selection_context import SelectionPayload

    import maf_dispatcher

    captured = {}

    async def fake_dispatch(**kw):
        captured.update(kw)
        return {"reply": reply}

    monkeypatch.setattr(maf_dispatcher.satria_maf_dispatcher, "dispatch", fake_dispatch)
    monkeypatch.setattr(
        studio.satria_handoff_manager, "get_session",
        lambda session_id, token: {"user_id": "u", "content": DOC, "metadata": {}},
    )
    payload = studio.StudioChatPayload(
        session_id="s", token="t", message="Rumuskan ulang",
        selection=SelectionPayload(text=selection) if selection else None,
    )

    async def run():
        resp = await studio.studio_chat_stream(payload)
        return [c async for c in resp.body_iterator]

    return asyncio.run(run()), captured


def test_chat_emits_patches_event_when_selection(monkeypatch):
    sel = "berwenang mengatur urusan konkuren"
    chunks, cap = _run_chat(monkeypatch, "Ini usulan.\n" + _blk("berwenang mengatur", "berwenang menyelenggarakan"), sel)
    assert "INSTRUKSI PATCH" in cap["message"]
    ev = [c for c in chunks if c.startswith("event: patches")]
    assert ev and '"status": "ok"' in ev[0]
    assert not any("<patch>" in c for c in chunks)


def test_chat_without_selection_has_no_patch_flow(monkeypatch):
    chunks, cap = _run_chat(monkeypatch, "Jawaban " + _blk("a b", "c"), None)
    assert "INSTRUKSI PATCH" not in cap["message"]
    assert not any(c.startswith("event: patches") for c in chunks)
