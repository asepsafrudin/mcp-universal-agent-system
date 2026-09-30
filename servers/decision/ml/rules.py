"""
Deterministic fallback rules for the Decision Server.

Used only when the ML artifact cannot be loaded. Every caller is told the
result is degraded (`degraded: True` + `degraded_reason`) — the server never
silently substitutes rules for model output.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

from servers.decision.ml.labels import (
    RISK_ESCALATORS, SERVER_RISK_FLOOR, SERVER_TARGETS, risk_rank,
)

# Keyword evidence per target server. Weighted: a hit contributes its weight to
# the server's score; the highest score wins, ties break by weight then name.
KEYWORD_RULES: Dict[str, Dict[str, int]] = {
    "core": {
        "file": 3, "berkas": 3, "folder": 3, "direktori": 3, "directory": 3,
        "read": 2, "baca": 2, "write": 2, "tulis": 2, "copy": 3, "salin": 3,
        "move": 3, "pindah": 3, "delete": 3, "hapus": 3, "grep": 4, "cari teks": 3,
        "shell": 4, "perintah": 3, "terminal": 4, "bash": 3, "ls ": 3, "chmod": 3,
        "path": 3, "hash": 3, "http request": 4, "url": 2, "permission": 3,
    },
    "memory": {
        "memory": 4, "memori": 4, "ingat": 4, "remember": 4, "recall": 4,
        "lupakan": 4, "forget": 4, "preference": 3, "preferensi": 3,
        "long term memory": 5, "ltm": 4, "namespace memori": 4, "quantize": 3,
    },
    "knowledge": {
        "index": 4, "indeks": 4, "rag": 5, "knowledge": 4, "pengetahuan": 4,
        "retrieval": 4, "semantic search": 5, "chunk": 3, "corpus": 4,
        "reindex": 5, "dokumen internal": 3, "basis pengetahuan": 5, "embedding": 3,
    },
    "skills": {
        "skill": 5, "procedural": 4, "prosedur": 4, "prompt template": 4,
        "reusable": 3, "pakai ulang": 3, "registry skill": 4, "pola prosedur": 4,
        "workflow template": 3,
    },
    "document": {
        "ocr": 6, "scan": 4, "pindai": 4, "pdf": 5, "gambar dokumen": 4,
        "image": 2, "foto": 3, "layer teks": 3, "ekstrak teks": 4,
        "disposisi": 4, "formulir": 3, "handwriting": 4, "tulisan tangan": 4,
        "structure": 2, "tabel": 3, "struktur dokumen": 4,
    },
    "bridge": {
        "email": 5, "gmail": 5, "surat elektronik": 3, "telegram": 5,
        "chat": 3, "whatsapp": 4, "kirim pesan": 4, "notify": 3,
        "gemini": 6, "llm": 4, "language model": 4, "model bahasa": 4,
        "vision api": 5, "mikrotik": 6, "router": 5, "routeros": 6,
        "interface": 4, "ssh": 4, "rest call": 3, "tunnel": 3,
    },
}

# Minimum score for the rule engine to route at all
MIN_RULE_SCORE = 3


def rule_scores(text: str) -> Dict[str, int]:
    """Weighted keyword score per target server (deterministic)."""
    haystack = text.lower()
    scores: Dict[str, int] = {server: 0 for server in SERVER_TARGETS}
    for server, keywords in KEYWORD_RULES.items():
        for kw, weight in keywords.items():
            if kw in haystack:
                scores[server] += weight
    return scores


def rule_predict(text: str) -> Tuple[str, float, List[str]]:
    """
    Deterministic keyword routing.

    Returns (target_or_empty, normalised_confidence, matched_evidence).
    """
    scores = rule_scores(text)
    haystack = text.lower()
    best_server = max(scores, key=lambda s: (scores[s], s))
    best = scores[best_server]

    if best < MIN_RULE_SCORE:
        return "", 0.0, []

    total = sum(scores.values()) or 1
    confidence = round(best / total, 4)

    evidence: List[str] = []
    for kw in KEYWORD_RULES[best_server]:
        if kw in haystack:
            evidence.append(kw)
    return best_server, confidence, evidence[:8]


# --------------------------------------------------------------------------- #
# Risk assessment (deterministic, independent of the ML model)
# --------------------------------------------------------------------------- #
def assess_risk(text: str, target: str) -> Tuple[str, List[str]]:
    """
    Combine the target server's risk floor with risky verb escalation.

    Returns (level, reasons).
    """
    level = SERVER_RISK_FLOOR.get(target, "medium")
    reasons: List[str] = []
    haystack = f" {text.lower()} "

    for token, implied in RISK_ESCALATORS.items():
        needle = token if token.endswith(" ") else f" {token}"
        if needle in haystack or token in haystack:
            if risk_rank(implied) > risk_rank(level):
                level = implied
                reasons.append(f"'{token.strip()}' implies {implied} risk")

    if not reasons:
        reasons.append(f"baseline risk for '{target}' is {level}")

    return level, reasons[:5]


# --------------------------------------------------------------------------- #
# Fallback chain
# --------------------------------------------------------------------------- #
# If a target server cannot serve a request, these are the next-best servers.
FALLBACK_CHAIN: Dict[str, List[str]] = {
    "core": ["core", "knowledge"],
    "memory": ["memory", "knowledge"],
    "knowledge": ["knowledge", "memory"],
    "skills": ["skills", "knowledge"],
    "document": ["document", "core"],
    "bridge": ["bridge", "core"],
}


def fallback_chain(target: str) -> List[str]:
    """Ordered fallback targets, primary first."""
    return FALLBACK_CHAIN.get(target, [target, "core"])


# --------------------------------------------------------------------------- #
# Priority scoring (deterministic, 0-100)
# --------------------------------------------------------------------------- #
URGENCY_KEYWORDS = {
    "urgent": 30, "segera": 30, "critical": 35, "kritis": 35, "asap": 30,
    "minggu ini": 20, "deadline": 25, "tenggat": 25, "hari ini": 25,
    "immediately": 30, "secepatnya": 25, "prioritas": 20, "priority": 20,
}

IMPACT_KEYWORDS = {
    "production": 30, "produksi": 30, "semua pengguna": 25, "all users": 25,
    "keamanan": 25, "security": 25, "kredensial": 20, "credential": 20,
    "backup": 15, "migrasi": 20, "migration": 20, "audit": 20,
    "laporan": 15, "report": 15, "rahasia": 20, "secret": 20,
}


def score_priority(text: str, target: str, risk: str) -> Tuple[int, List[str]]:
    """
    Deterministic priority score in 0-100.

    priority = 20 (base) + urgency + impact + risk weight, clamped to 100.
    """
    haystack = text.lower()
    score = 20
    reasons: List[str] = []

    for kw, weight in URGENCY_KEYWORDS.items():
        if kw in haystack:
            score += weight
            reasons.append(f"urgency:'{kw}' +{weight}")
            break

    for kw, weight in IMPACT_KEYWORDS.items():
        if kw in haystack:
            score += weight
            reasons.append(f"impact:'{kw}' +{weight}")
            break

    risk_bonus = {"low": 0, "medium": 5, "high": 15, "critical": 25}.get(risk, 0)
    if risk_bonus:
        score += risk_bonus
        reasons.append(f"risk:{risk} +{risk_bonus}")

    score = max(0, min(100, score))
    if not reasons:
        reasons.append("baseline priority")
    return score, reasons[:5]
