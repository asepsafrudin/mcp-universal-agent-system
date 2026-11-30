"""
services/ai-orchestrator/memory/hooks.py
TASK-116 Epic 3 (116-J): MAF Workflow Hooks untuk MemForge Native Integration.

Dua hook utama:
1. recall_context_hook  → dipanggil di AWAL sesi (sebelum LLM call)
                          Mengambil konteks memori relevan dari namespace agen
                          dan meng-inject ke system prompt.

2. remember_result_hook → dipanggil di AKHIR sesi (setelah response final)
                          Menyimpan hasil interaksi ke memori persisten dengan
                          kuantisasi otomatis dan skor kepentingan.

Desain:
- Non-blocking: semua error diabaikan (fire-and-forget di remember)
- Graceful degradation: jika MCP Unified tidak tersedia, hook return "" / None
- Thread-safe: menggunakan asyncio.create_task() untuk background save
- Namespace-aware: domain diresolusi dari tool_domain state MAF Workflow
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Optional, Dict, Any

from .native_memory_client import NativeMemoryClient
from .namespace_map import NAMESPACE_MAP

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# §1. DOMAIN → AGENT MAPPING
# Memetakan `tool_domain` MAF Workflow ke nama agen MemForge.
# ─────────────────────────────────────────────────────────────────────────────

DOMAIN_TO_AGENT: Dict[str, str] = {
    "regulation":   "pencari",
    "regulasi":     "pencari",
    "document":     "verifikator",
    "dokumen":      "verifikator",
    "drafting":     "penyusun",
    "naskah":       "penyusun",
    "surat":        "koordinator",
    "korespondensi":"koordinator",
    "legal":        "legal",
    "general":      "orchestrator",
    "contact":      "orchestrator",
    "kantor":       "orchestrator",
    "keluarga":     "orchestrator",
    "ghs":          "hasanah",
    "hasanah":      "hasanah",
    "":             "orchestrator",
}

# Token budget untuk inject ke prompt (karakter, bukan token)
_RECALL_TOKEN_BUDGET = 600   # ≈ 150 token
_IMPORTANCE_THRESHOLD = 0.4  # Hanya simpan jika relevansi cukup tinggi

# Singleton NativeMemoryClient — dibuat satu kali untuk seluruh modul
_memory_client: Optional[NativeMemoryClient] = None


def _get_client() -> NativeMemoryClient:
    """Lazy init singleton NativeMemoryClient."""
    global _memory_client
    if _memory_client is None:
        _memory_client = NativeMemoryClient(caller_agent_id="orchestrator")
    return _memory_client


def _resolve_agent(tool_domain: str) -> str:
    """Resolusi nama agen dari domain state MAF Workflow."""
    return DOMAIN_TO_AGENT.get(tool_domain.lower(), "orchestrator")


def _compute_importance(
    tool_domain: str,
    final_response: str,
    user_message: str,
) -> float:
    """
    Hitung skor kepentingan observasi (0.0–1.0) secara heuristik.

    Faktor:
    - Domain: regulasi/legal/dokumen lebih penting dari general
    - Response length: respons panjang = lebih banyak informasi
    - Error markers: respons error dapat skor rendah
    """
    base_scores = {
        "regulation": 0.85, "regulasi": 0.85,
        "legal": 0.85,
        "document": 0.75, "dokumen": 0.75,
        "drafting": 0.80, "naskah": 0.80,
        "surat": 0.70, "korespondensi": 0.70,
        "general": 0.45,
        "contact": 0.40,
        "kantor": 0.50,
        "keluarga": 0.35,
        "ghs": 0.55,
        "hasanah": 0.55,
    }

    score = base_scores.get(tool_domain.lower(), 0.5)

    # Bonus untuk respons substantif (lebih dari 200 char)
    if final_response and len(final_response) > 200:
        score = min(1.0, score + 0.05)

    # Penalti untuk respons error
    if final_response and (
        final_response.startswith("❌")
        or "Error" in final_response[:50]
        or "Maaf" in final_response[:50]
    ):
        score = max(0.1, score - 0.2)

    # Penalti untuk kueri sangat pendek (mungkin greeting)
    if user_message and len(user_message.split()) <= 3:
        score = max(0.1, score - 0.15)

    return round(score, 2)


# ─────────────────────────────────────────────────────────────────────────────
# §2. HOOK: recall_context_hook (Awal Sesi — 116-J)
# ─────────────────────────────────────────────────────────────────────────────

async def recall_context_hook(
    user_message: str,
    tool_domain: str = "general",
    user_id: str = "unknown",
    top_k: int = 4,
) -> str:
    """
    Hook AWAL sesi: ambil konteks memori relevan untuk diinject ke prompt LLM.

    Dipanggil sebelum LLM call di complex_task_node dan general_chat_node.
    Hasil dikembalikan sebagai string siap inject ke SystemMessage prompt.

    Args:
        user_message: Pesan user saat ini (digunakan sebagai query recall)
        tool_domain : Domain aktif (dari state['tool_domain']) — untuk resolusi namespace
        user_id     : ID user (untuk logging)
        top_k       : Jumlah kandidat memori teratas

    Returns:
        String konteks memori (kosong jika tidak ada / MCP tidak tersedia)

    Example:
        context = await recall_context_hook("Apa isi Pasal 5 UU 23/2014?", "regulasi")
        # Returns: "## Konteks Memori Agen [puu:regulasi:pencari]\n### Episodic\n- [0.85] ..."
    """
    if not user_message or not user_message.strip():
        # Kueri kosong tidak perlu memanggil LTM (hemat biaya & sesuai kontrak hook).
        return ""
    try:
        agent_name = _resolve_agent(tool_domain)
        client = _get_client()

        context = await client.recall(
            query=user_message,
            agent_name=agent_name,
            token_budget=_RECALL_TOKEN_BUDGET,
            top_k=top_k,
        )

        if context and context.strip():
            logger.info(
                f"[recall_hook] domain={tool_domain} agent={agent_name} "
                f"user={user_id} chars={len(context)}"
            )

        return context

    except Exception as e:
        logger.warning(f"[recall_hook] Non-fatal error: {e}")
        return ""


# ─────────────────────────────────────────────────────────────────────────────
# §3. HOOK: remember_result_hook (Akhir Sesi — 116-J)
# ─────────────────────────────────────────────────────────────────────────────

async def remember_result_hook(
    user_message: str,
    final_response: str,
    tool_domain: str = "general",
    user_id: str = "unknown",
    sender_name: str = "",
    conversation_id: str = "",
) -> Optional[Dict[str, Any]]:
    """
    Hook AKHIR sesi: simpan ringkasan interaksi ke memori persisten.

    Dipanggil di context_memory_node setelah response final diperoleh.
    Menggunakan kuantisasi otomatis dan importance scoring.

    Args:
        user_message    : Pertanyaan/pesan asli user
        final_response  : Respons final AI
        tool_domain     : Domain aktif MAF Workflow
        user_id         : ID user
        sender_name     : Nama pengirim (untuk konteks)
        conversation_id : ID percakapan (untuk deduplikasi)

    Returns:
        Dict hasil remember {status, memory_id} atau None jika skip/error.
    """
    try:
        # Skip domain yang tidak substantif
        if tool_domain in ("general", "") and not final_response:
            return None

        # Skip response sangat pendek (kemungkinan greeting)
        if not final_response or len(final_response) < 50:
            return None

        importance = _compute_importance(tool_domain, final_response, user_message)

        # Skip jika importance terlalu rendah
        if importance < _IMPORTANCE_THRESHOLD:
            logger.debug(f"[remember_hook] Skip (importance={importance} < {_IMPORTANCE_THRESHOLD})")
            return None

        # Format konten yang akan dikuantisasi
        content = (
            f"[{tool_domain.upper()}] "
            f"User {sender_name or user_id} bertanya: {user_message[:300]}. "
            f"AI menjawab: {final_response[:500]}."
        )

        agent_name = _resolve_agent(tool_domain)
        client = _get_client()

        result = await client.remember(
            content=content,
            agent_name=agent_name,
            importance=importance,
            memory_type="episodic",
        )

        if result.get("status") == "stored":
            logger.info(
                f"[remember_hook] Stored: domain={tool_domain} agent={agent_name} "
                f"importance={importance} memory_id={result.get('memory_id', 'N/A')[:12]}..."
            )

        return result

    except Exception as e:
        logger.warning(f"[remember_hook] Non-fatal error: {e}")
        return None


# ─────────────────────────────────────────────────────────────────────────────
# §4. SYNCHRONOUS WRAPPER (untuk node workflow sinkron)
# ─────────────────────────────────────────────────────────────────────────────

def recall_context_sync(
    user_message: str,
    tool_domain: str = "general",
    user_id: str = "unknown",
) -> str:
    """
    Synchronous wrapper untuk recall_context_hook.
    Digunakan HANYA di node workflow sinkron (di luar event loop).

    Catatan penting: fungsi ini dilarang dipanggil dari dalam event loop yang
    sedang berjalan. Sebelumnya jalur tersebut memakai `future.result(timeout=5)`
    pada loop yang sama sehingga loop terblokir 5 detik dan recall selalu gagal
    (head-of-line blocking). Kini jalur tersebut dijeda dan mengembalikan ""
    agar aman; untuk konteks async gunakan `await recall_context_hook()`.
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        pass
    else:
        logger.warning(
            "[recall_sync] Dipanggil di dalam event loop; recall dilewati. "
            "Gunakan `await recall_context_hook(...)` atau recall_async()."
        )
        return ""

    try:
        return asyncio.run(
            recall_context_hook(user_message, tool_domain, user_id)
        )
    except Exception as e:
        logger.warning(f"[recall_sync] Non-fatal: {e}")
        return ""


def remember_result_background(
    user_message: str,
    final_response: str,
    tool_domain: str = "general",
    user_id: str = "unknown",
    sender_name: str = "",
    conversation_id: str = "",
) -> None:
    """
    Fire-and-forget background memory save.
    Dipanggil dari context_memory_node — tidak blocking, tidak raise exception.

    Strategi: gunakan asyncio.create_task() jika ada running loop,
    jika tidak, buat thread terpisah.
    """
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # Async context: jadwalkan sebagai task background
            asyncio.create_task(
                remember_result_hook(
                    user_message, final_response, tool_domain,
                    user_id, sender_name, conversation_id
                )
            )
        else:
            import threading
            def _run():
                asyncio.run(
                    remember_result_hook(
                        user_message, final_response, tool_domain,
                        user_id, sender_name, conversation_id
                    )
                )
            threading.Thread(target=_run, daemon=True).start()
    except Exception as e:
        logger.warning(f"[remember_bg] Non-fatal: {e}")
