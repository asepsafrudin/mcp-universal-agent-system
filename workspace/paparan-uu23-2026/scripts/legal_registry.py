#!/usr/bin/env python3
"""Wrapper tipis proyek -> skill `legal-source-registry` (kanonik).

Logika lookup berada di `.commandcode/skills/legal-source-registry/scripts/legal_lookup.py`.
Modul ini hanya menetapkan path registry proyek dan meneruskan API.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import common

SKILL_SCRIPTS = common.ROOT / ".commandcode" / "skills" / "legal-source-registry" / "scripts"
if str(SKILL_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SKILL_SCRIPTS))

import legal_citations as _citations
import legal_lookup as _core
from validate_citations import apply_errata as _apply_errata
from validate_citations import context_for as _context_for

REGISTRY_PATH = common.PROJECT / "storage" / "legal" / "registry.json"
ERRATA_PATH = common.PROJECT / "storage" / "legal" / "errata.json"
CONTEXT_RULES_PATH = common.PROJECT / "storage" / "legal" / "context-rules.json"

REF_RE = _core.REF_RE
PASAL_RE = _core.PASAL_RE
UUD_RE = _core.UUD_RE
JENIS_MAP = _core.JENIS_MAP
normalize_jenis = _core.normalize_jenis
law_id = _core.law_id
law_status = _core.law_status
law_relations = _core.law_relations
pasal_status = _core.pasal_status
constitutional_status = _core.constitutional_status
revoked_articles = _core.revoked_articles
revocation_status = _core.revocation_status
check_text = _core.check_text


def load(path: Path | None = None) -> dict | None:
    return _core.load(path or REGISTRY_PATH)


def _load_entries(path: Path, key: str) -> list[dict]:
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8")).get(key, [])


def check_card_text(registry: dict, text: str, source: str = "",
                    page: int | None = None) -> list[dict]:
    """Verifikasi rujukan teks kartu L3 dengan mesin, errata, dan aturan konteks yang sama."""
    errata = _load_entries(ERRATA_PATH, "entries")
    rules = _load_entries(CONTEXT_RULES_PATH, "rules")
    corrected, errata_findings = _apply_errata(text, source, page, errata)
    default_law, pasal_map = _context_for(source, page, rules)
    return errata_findings + _citations.validate_text(registry, corrected, default_law, pasal_map)
