"""Tes parser Suggestion Chips Web Studio (Fase 1a)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SATRIA_SRC = ROOT / "workspace" / "satria-bot" / "src"
if str(SATRIA_SRC) not in sys.path:
    sys.path.insert(0, str(SATRIA_SRC))

from suggestions import (  # noqa: E402
    MAX_CHIP_LEN,
    extract_suggestions,
    fallback_suggestions,
    studio_suggestions_enabled,
)


def test_extract_valid_block():
    text = 'Jawaban.\n<suggestions>["A satu","B dua","C tiga","D empat"]</suggestions>'
    clean, sug = extract_suggestions(text)
    assert clean == "Jawaban."
    assert sug == ["A satu", "B dua", "C tiga"]


def test_extract_malformed_json_strips_block():
    clean, sug = extract_suggestions("Isi\n<suggestions>[bukan json</suggestions>")
    assert clean == "Isi" and sug == []


def test_extract_unclosed_block_removed():
    clean, sug = extract_suggestions('Isi\n<suggestions>["x",')
    assert "<suggestions" not in clean and sug == []


def test_extract_empty_and_none_safe():
    assert extract_suggestions("") == ("", [])
    assert extract_suggestions("tanpa blok") == ("tanpa blok", [])


def test_clean_dedup_truncate_nonstring():
    long = "x" * 200
    _, sug = extract_suggestions(f'<suggestions>["a","a",1,"{long}"]</suggestions>')
    assert sug[0] == "a" and len(sug) == 2
    assert len(sug[1]) <= MAX_CHIP_LEN


def test_fallback_per_track():
    assert fallback_suggestions("A") != fallback_suggestions("B")
    assert len(fallback_suggestions(None)) == 3


def test_flag(monkeypatch):
    monkeypatch.setenv("SATRIA_STUDIO_SUGGESTIONS", "0")
    assert studio_suggestions_enabled() is False
    monkeypatch.delenv("SATRIA_STUDIO_SUGGESTIONS")
    assert studio_suggestions_enabled() is True

