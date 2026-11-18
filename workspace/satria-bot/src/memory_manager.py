"""
Memory Manager — Layer 5 (Orchestration & Cognitive State)
Satria Cognitive Assistant

Mengelola retensi memori jangka panjang (LTM) percakapan per pengguna WhatsApp
menggunakan standar MemForge Native (`agent_remember`, `agent_recall`) di MCP Unified Hub.

Namespace: bot:satria:memory (mematuhi 02-TDD-Satria-Bot.md & AGENTS.md §5)
Kebijakan: Zero-Leakage Policy — isolasi riwayat percakapan berbasis sender_id / nomor HP.
"""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Any

# Bootstrap path terpusat (audit P0-2): memastikan MCP_ROOT & core/mcp-unified
# selalu ada di sys.path apa pun CWD proses — lihat src/_bootstrap_path.py.
from _bootstrap_path import ensure_env, ensure_paths

ensure_paths()

try:
    from core.secrets import load_runtime_secrets  # noqa: E402
except ImportError:
    load_runtime_secrets = ensure_env

logger = logging.getLogger("satria_memory_manager")

DEFAULT_BOT_NAMESPACE = "bot:satria:memory"


class SatriaMemoryManager:
    """
    Pengelola Long-Term Memory (LTM) untuk Satria Cognitive Assistant.
    """

    def __init__(
        self,
        namespace: str = DEFAULT_BOT_NAMESPACE,
        caller_agent_id: str = "satria",
        token_budget: int = 500,
        default_top_k: int = 3
    ):
        self.namespace = namespace
        self.caller_agent_id = caller_agent_id
        self.token_budget = token_budget
        self.default_top_k = default_top_k
        self._remember_fn = None
        self._recall_fn = None
        self._forget_fn = None
        self._stats_fn = None
        self._initialized = False
        self._last_fail_at = 0.0  # cache negatif inisialisasi (audit P0-1)

    def _ensure_functions(self) -> bool:
        """Lazy-import tools agent_memory dari MCP Unified."""
        if self._initialized:
            return True

        # Cache negatif 30 detik (audit P0-1): jangan ulangi percobaan impor
        # yang gagal pada setiap panggilan /health.
        if self._last_fail_at and (time.time() - self._last_fail_at) < 30:
            return False

        try:
            load_runtime_secrets()
            from tools.agent_memory_tools import (
                agent_remember,
                agent_recall,
                agent_forget,
                agent_memory_stats,
            )
            self._remember_fn = agent_remember
            self._recall_fn = agent_recall
            self._forget_fn = agent_forget
            self._stats_fn = agent_memory_stats
            self._initialized = True
            logger.info(f"SatriaMemoryManager terhubung ke MemForge Native (Namespace: {self.namespace})")
            return True
        except ImportError as e:
            self._last_fail_at = time.time()
            logger.error(f"Gagal mengimpor agent_memory_tools dari MCP Unified: {e}")
            return False
        except Exception as e:
            self._last_fail_at = time.time()
            logger.error(f"Inisialisasi SatriaMemoryManager error: {e}")
            return False

    def ensure_ready(self) -> bool:
        """Pemeriksaan nyata untuk endpoint /health (audit P0-1)."""
        return self._ensure_functions()

    @staticmethod
    def sanitize_sender_id(sender_id: str) -> str:
        """
        Normalisasi ID pengirim WhatsApp (misal: '6281234567@s.whatsapp.net' -> '6281234567').
        """
        if not sender_id:
            return "anonymous"
        cleaned = re.sub(r"@.*$", "", str(sender_id).strip())
        cleaned = re.sub(r"[^\w\-]", "_", cleaned)
        return cleaned or "anonymous"

    @staticmethod
    def calculate_importance(message: str, role: str = "user") -> float:
        """
        Heuristik penilaian kepentingan memori (0.0 - 1.0).
        Fakta pengguna, preferensi, unit kerja, atau aturan mendapat skor lebih tinggi.
        """
        score = 0.5
        msg_lower = message.lower()

        # Kalimat identitas / unit kerja
        if any(kw in msg_lower for kw in ["saya dari", "nama saya", "unit kerja", "bagian", "direktorat", "biro"]):
            score += 0.3

        # Preferensi / instruksi penting
        if any(kw in msg_lower for kw in ["ingat", "catat", "tolong selalu", "preferensi", "jangan lupa"]):
            score += 0.2

        # Pertanyaan pendek / sapaan ringan
        if len(message.strip()) < 15 and any(kw in msg_lower for kw in ["halo", "hai", "pagi", "siang", "tes"]):
            score = 0.2

        return min(max(score, 0.1), 0.95)

    async def remember_turn(
        self,
        sender_id: str,
        user_message: str,
        assistant_reply: str,
        metadata: dict[str, Any] | None = None,
        importance: float | None = None
    ) -> dict[str, Any]:
        """
        Menyimpan intisari interaksi percakapan per pengguna ke LTM.
        Zero-Leakage: sender_id disematkan sebagai prefix konten `[User:...]`
        sehingga filtrasi berbasis konten — agent_remember() sendiri tidak
        memiliki parameter metadata (penjelasan P1-3 pada Audit Fase 1).
        """
        if not self._ensure_functions():
            return {"status": "unavailable", "reason": "MemForge Native tools tidak tersedia"}

        clean_sender = self.sanitize_sender_id(sender_id)
        if importance is None:
            importance = self.calculate_importance(user_message, role="user")

        # Struktur teks terpadatkan untuk embedding kuantisasi MemForge.
        # Metadata pemanggil (bila ada) dirangkum ke konten — sebelumnya dict
        # `meta` dibangun tetapi tidak pernah dikirim ke agent_remember
        # (variabel mati, Audit Fase 1, P1-3).
        turn_summary = (
            f"[User:{clean_sender}] Pesan: {user_message.strip()[:600]} | "
            f"Jawaban: {assistant_reply.strip()[:600]}"
        )
        if metadata:
            extra = " ".join(f"{k}={v}" for k, v in sorted(metadata.items()))
            turn_summary += f" | meta: {extra[:200]}"

        try:
            start_t = time.time()
            result = await self._remember_fn(
                namespace=self.namespace,
                content=turn_summary,
                importance=importance,
                agent_id=self.caller_agent_id,
                memory_type="episodic"
            )
            duration = time.time() - start_t
            logger.info(
                f"[LTM Remember] User: {clean_sender} | "
                f"MemoryID: {result.get('memory_id', 'N/A')[:12]} | "
                f"Importance: {importance:.2f} ({duration:.3f}s)"
            )
            return {
                "success": True,
                "sender_id": clean_sender,
                "memory_id": result.get("memory_id"),
                "status": result.get("status"),
                "duration": duration
            }
        except Exception as e:
            logger.warning(f"[LTM Remember Error] User: {clean_sender} gagal simpan memori (non-fatal): {e}")
            return {"success": False, "error": str(e)}

    async def recall_context(
        self,
        sender_id: str,
        current_query: str,
        top_k: int | None = None,
        token_budget: int | None = None
    ) -> dict[str, Any]:
        """
        Mengambil memori relevan masa lalu khusus untuk sender_id yang bersangkutan.
        Memfilter hasil memori agar tidak bocor dari pengguna lain.
        """
        if not self._ensure_functions():
            return {
                "success": False,
                "context": "",
                "memories": [],
                "reason": "MemForge Native tools tidak tersedia"
            }

        clean_sender = self.sanitize_sender_id(sender_id)
        k = top_k or self.default_top_k
        budget = token_budget or self.token_budget

        # Perkaya kueri dengan sender_id untuk memprioritaskan memori pengguna bersangkutan
        search_query = f"[User:{clean_sender}] {current_query.strip()}"

        try:
            start_t = time.time()
            res = await self._recall_fn(
                namespace=self.namespace,
                query=search_query,
                token_budget=budget,
                top_k=k * 2,  # Tarik lebih banyak untuk filter zero-leakage lokal
                strategy="hybrid"
            )
            duration = time.time() - start_t

            raw_grouped = res.get("memories", {})
            raw_memories = []
            if isinstance(raw_grouped, dict):
                for mem_list in raw_grouped.values():
                    if isinstance(mem_list, list):
                        raw_memories.extend(mem_list)
            elif isinstance(raw_grouped, list):
                raw_memories = raw_grouped

            user_memories = []

            # Filter Zero-Leakage: Pastikan memori milik sender_id ini
            for m in raw_memories:
                if not isinstance(m, dict):
                    continue
                m_content = m.get("content", "")
                m_meta = m.get("metadata", {})
                if isinstance(m_meta, str):
                    try:
                        m_meta = json.loads(m_meta)
                    except Exception:
                        m_meta = {}

                # Cek kepemilikan
                if clean_sender in m_content or m_meta.get("sender_id") == clean_sender:
                    user_memories.append(m)

            # Batasi ke top_k setelah difilter
            filtered_memories = user_memories[:k]

            # Format konteks untuk injeksi LLM
            context_lines = []
            for mem in filtered_memories:
                dense = mem.get("content", "").strip()
                if dense:
                    context_lines.append(f"- {dense}")

            context_str = "\n".join(context_lines)

            logger.info(
                f"[LTM Recall] User: {clean_sender} | "
                f"Kueri: '{current_query[:40]}' -> {len(filtered_memories)} memori ditemukan ({duration:.3f}s)"
            )

            return {
                "success": True,
                "sender_id": clean_sender,
                "context": context_str,
                "memories": filtered_memories,
                "raw_count": len(raw_memories),
                "user_count": len(filtered_memories),
                "duration": duration
            }

        except Exception as e:
            logger.warning(f"[LTM Recall Error] User: {clean_sender} gagal recall memori (non-fatal): {e}")
            return {
                "success": False,
                "sender_id": clean_sender,
                "context": "",
                "memories": [],
                "error": str(e)
            }

    async def get_stats(self) -> dict[str, Any]:
        """Statistik penyimpanan memori di namespace Satria."""
        if not self._ensure_functions():
            return {"status": "unavailable"}

        try:
            return await self._stats_fn(namespace=self.namespace)
        except Exception as e:
            logger.error(f"[LTM Stats Error] {e}")
            return {"status": "error", "error": str(e)}

    async def forget_memory(self, memory_id: str) -> dict[str, Any]:
        """Hapus memori spesifik berdasarkan memory_id."""
        if not self._ensure_functions():
            return {"status": "unavailable"}

        try:
            return await self._forget_fn(memory_id=memory_id, namespace=self.namespace)
        except Exception as e:
            logger.error(f"[LTM Forget Error] {e}")
            return {"status": "error", "error": str(e)}


# Singleton instance untuk kemudahan pemanggilan di main.py / handler
satria_memory = SatriaMemoryManager()
