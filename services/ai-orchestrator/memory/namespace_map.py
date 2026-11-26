"""
services/ai-orchestrator/memory/namespace_map.py
TASK-116 Epic 2 (116-G): Pemetaan agen ke namespace MemForge.

Konvensi namespace: puu:{domain}:{agent_name}
- Tiap agen memiliki namespace UNIK dan TERISOLASI.
- Orchestrator utama memiliki akses ke semua namespace via 'shared_'.
- Namespace 'default' DILARANG (sesuai AGENTS.md Rule #5).
"""

from __future__ import annotations
from typing import Dict, Optional

from servers.memory.namespace import BOT_SATRIA


# ─────────────────────────────────────────────────────────────────────────────
# Registry namespace per agen PUU
# Format: {agent_internal_name: namespace}
# ─────────────────────────────────────────────────────────────────────────────
NAMESPACE_MAP: Dict[str, str] = {
    # ── Domain Regulasi ─────────────────────────────────────────────────────
    "pencari":              "puu:regulasi:pencari",
    "search_regulation":    "puu:regulasi:pencari",       # alias
    "pencari_regulasi":     "puu:regulasi:pencari",       # alias
    "satria":               BOT_SATRIA,                     # Satria Cognitive Assistant
    "satria_bot":           BOT_SATRIA,                     # alias
    "satria_regulasi":      "puu:regulasi:pencari",       # alias regulasi search

    # ── Domain Evaluasi Regulasi (A4-3, 26 Nov 2026) ─────────────────────────
    "evaluasi":             "puu:regulasi:evaluasi",
    "evaluator":            "puu:regulasi:evaluasi",       # alias

    # ── Domain Saran Masukan (Sarmak) ────────────────────────────────────────
    "kurator":              "puu:sarmak:kurator",
    "sarmak":               "puu:sarmak:kurator",          # alias

    # ── Domain Analisis Ekonomi ──────────────────────────────────────────────
    "analis_ekonomi":       "puu:ekonomi:analis",

    # ── Domain Dokumen ───────────────────────────────────────────────────────
    "verifikator":          "puu:dokumen:verifikator",
    "document_verifier":    "puu:dokumen:verifikator",    # alias

    # ── Domain Naskah / Drafting ─────────────────────────────────────────────
    "penyusun":             "puu:naskah:penyusun",
    "drafter":              "puu:naskah:penyusun",        # alias

    # ── Domain Surat / Korespondensi ─────────────────────────────────────────
    "koordinator":          "puu:surat:koordinator",
    "korespondensi":        "puu:surat:koordinator",      # alias
    "srikandi":             "puu:surat:koordinator",      # alias

    # ── Orchestrator Utama ───────────────────────────────────────────────────
    "orchestrator":         "puu:orchestrator:main",
    "main":                 "puu:orchestrator:main",      # alias
    "orchestrator_main":    "puu:orchestrator:main",      # alias

    # ── Domain Legal (Telaah Hukum) ─────────────────────────────────────────
    "legal":                "puu:legal:analyst",
    "legal_analyst":        "puu:legal:analyst",          # alias
    "legal_ahli":           "puu:legal:analyst",          # alias

    # ── Domain Komunitas GHS (Hasanah Bot — Terisolasi dari PUU) ────────────
    "hasanah":              "ghs:komunitas:hasanah",
    "hasanah_bot":          "ghs:komunitas:hasanah",      # alias
    "ghs":                  "ghs:komunitas:hasanah",      # alias

    # ── Shared Namespaces (multi-agen read-only) ─────────────────────────────
    # Digunakan untuk pengetahuan lintas domain yang tidak sensitif.
    # Agen individual TIDAK BOLEH write ke shared_*, hanya orchestrator.
    "_shared_legal":        "shared_legal",
    "_shared_admin":        "shared_admin",
    "_shared_tech":         "shared_tech",
}

# Namespace yang boleh diakses oleh SEMUA agen (read-only dari agen individual)
SHARED_NAMESPACES = {"shared_legal", "shared_admin", "shared_tech", "shared_general"}

# Agen yang boleh mengakses semua namespace (hanya Orchestrator Utama)
SUPER_AGENTS = {"orchestrator", "main", "orchestrator_main"}


def get_namespace(agent_name: str) -> Optional[str]:
    """
    Kembalikan namespace yang benar untuk agen tertentu.

    Args:
        agent_name: Nama internal agen (contoh: 'pencari', 'verifikator')

    Returns:
        Namespace string (contoh: 'puu:regulasi:pencari') atau None jika tidak dikenal.

    Examples:
        >>> get_namespace('pencari')
        'puu:regulasi:pencari'
        >>> get_namespace('unknown')
        None
    """
    return NAMESPACE_MAP.get(agent_name.lower().strip())


def get_agent_from_namespace(namespace: str) -> Optional[str]:
    """
    Reverse lookup: kembalikan nama agen dari namespace-nya.

    Args:
        namespace: Namespace string (contoh: 'puu:regulasi:pencari')

    Returns:
        Nama agen canonical (bukan alias) atau None.
    """
    # Invert map, ambil entry pertama yang cocok (canonical name)
    for agent, ns in NAMESPACE_MAP.items():
        if ns == namespace and not agent.startswith("_"):
            return agent
    return None


def is_access_allowed(agent_name: str, target_namespace: str) -> bool:
    """
    Verifikasi apakah agen diizinkan mengakses namespace target.

    Rules:
    - Agen hanya boleh akses namespace-nya sendiri.
    - Agen SUPER boleh akses semua namespace.
    - Semua agen boleh READ shared_* namespace.
    - Cross-namespace dilarang (zero leakage).

    Args:
        agent_name     : Nama agen yang meminta akses
        target_namespace: Namespace yang ingin diakses

    Returns:
        True jika diizinkan, False jika diblokir.
    """
    agent_name = agent_name.lower().strip()

    # Super agen boleh akses semua
    if agent_name in SUPER_AGENTS:
        return True

    # Semua agen boleh akses shared namespace
    if target_namespace in SHARED_NAMESPACES:
        return True

    # Agen hanya boleh akses namespace-nya sendiri
    own_namespace = NAMESPACE_MAP.get(agent_name)
    return own_namespace == target_namespace


def list_all_namespaces() -> list:
    """Kembalikan daftar semua namespace unik yang terdaftar."""
    return sorted(set(NAMESPACE_MAP.values()))


def list_registered_agents() -> list:
    """Kembalikan daftar semua agen yang terdaftar."""
    return sorted(list(NAMESPACE_MAP.keys()))
