"""
Memory Manager — Layer 5 (Orchestration & Cognitive State)
Satria Cognitive Assistant

Mengelola retensi memori jangka panjang (LTM) percakapan per pengguna WhatsApp
menggunakan standar MemForge Native (`agent_remember`, `agent_recall`) di MCP Unified Hub.

Namespace: puu:satria:memory (kanonik; lihat servers/memory/namespace.py)
Kebijakan: Zero-Leakage Policy — isolasi riwayat percakapan berbasis sender_id / nomor HP.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
import uuid
from typing import Any

# Bootstrap path terpusat (audit P0-2): memastikan MCP_ROOT & core/mcp-unified
# selalu ada di sys.path apa pun CWD proses — lihat src/_bootstrap_path.py.
from _bootstrap_path import ensure_env, ensure_paths

ensure_paths()

from servers.memory.namespace import BOT_SATRIA as DEFAULT_BOT_NAMESPACE  # noqa: E402

try:
    from core.secrets import load_runtime_secrets  # noqa: E402
except ImportError:
    load_runtime_secrets = ensure_env

logger = logging.getLogger("satria_memory_manager")


class SatriaMemoryManager:
    """
    Pengelola Long-Term Memory (LTM) untuk Satria Cognitive Assistant.
    Menggunakan suite modular servers/memory (SQLite WAL + MemForge Native).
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
        self._save_fn = None
        self._search_fn = None
        self._delete_fn = None
        self._stats_fn = None
        self._initialized = False
        self._last_fail_at = 0.0  # cache negatif inisialisasi (audit P0-1)

    def _ensure_functions(self) -> bool:
        """Lazy-import modul memori dari suite modular servers.memory."""
        if self._initialized:
            return True

        # Cache negatif 30 detik (audit P0-1): jangan ulangi percobaan impor
        # yang gagal pada setiap panggilan /health.
        if self._last_fail_at and (time.time() - self._last_fail_at) < 30:
            return False

        try:
            load_runtime_secrets()
            from servers.memory.tools.database import (
                delete_memory,
                get_memory_stats,
                init_database,
                save_memory,
                search_memories,
            )
            init_database()
            self._save_fn = save_memory
            self._search_fn = search_memories
            self._delete_fn = delete_memory
            self._stats_fn = get_memory_stats
            self._initialized = True
            logger.info(f"SatriaMemoryManager terhubung ke MemForge Native (Namespace: {self.namespace})")
            return True
        except ImportError as e:
            self._last_fail_at = time.time()
            logger.error(f"Gagal mengimpor memory tools dari servers.memory: {e}")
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
        dan disimpan ke metadata SQLite.
        """
        if not self._ensure_functions():
            return {"status": "unavailable", "reason": "MemForge Native tools tidak tersedia"}

        clean_sender = self.sanitize_sender_id(sender_id)
        if importance is None:
            importance = self.calculate_importance(user_message, role="user")

        turn_summary = (
            f"[User:{clean_sender}] Pesan: {user_message.strip()[:600]} | "
            f"Jawaban: {assistant_reply.strip()[:600]}"
        )
        if metadata:
            extra = " ".join(f"{k}={v}" for k, v in sorted(metadata.items()))
            turn_summary += f" | meta: {extra[:200]}"

        meta = {"sender_id": clean_sender}
        if metadata:
            meta.update(metadata)

        key = f"turn_{clean_sender}_{int(time.time()*1000)}_{uuid.uuid4().hex[:6]}"
        importance_int = min(max(int(round(importance * 10)), 1), 10)

        try:
            start_t = time.time()
            result = await asyncio.to_thread(
                self._save_fn,
                key=key,
                content=turn_summary,
                namespace=self.namespace,
                metadata=meta,
                importance=importance_int,
                category="episodic",
                memory_type="episodic",
            )
            duration = time.time() - start_t
            mem_id = str(result.get("id", key))
            logger.info(
                f"[LTM Remember] User: {clean_sender} | "
                f"MemoryID: {mem_id[:12]} | "
                f"Importance: {importance:.2f} ({duration:.3f}s)"
            )
            return {
                "success": True,
                "sender_id": clean_sender,
                "memory_id": mem_id,
                "key": key,
                "status": result.get("action", "created"),
                "duration": duration,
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
        Memfilter hasil memori agar tidak bocor dari pengguna lain (Zero-Leakage).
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
        marker = f"[User:{clean_sender}]"

        try:
            start_t = time.time()
            # Kueri utama memakai token kepemilikan persis (dengan kurung tutup),
            # sehingga `[User:6281111]` tidak pernah cocok dengan `[User:62811112]`.
            res = await asyncio.to_thread(
                self._search_fn,
                query=marker,
                namespace=self.namespace,
                limit=max(k * 2, k + 5),
                min_importance=1,
            )
            raw_memories = list(res.get("results", []))

            # Fallback untuk baris legacy tanpa marker: kueri luas, tetap difilter eksak.
            if len(raw_memories) < k:
                fallback = await asyncio.to_thread(
                    self._search_fn,
                    query=clean_sender,
                    namespace=self.namespace,
                    limit=k * 3,
                    min_importance=1,
                )
                raw_memories.extend(fallback.get("results", []))

            duration = time.time() - start_t
            user_memories: list[dict[str, Any]] = []
            seen_ids: set[str] = set()

            # Filter Zero-Leakage: kepemilikan harus PERSIS sama (bukan substring).
            for m in raw_memories:
                if not isinstance(m, dict):
                    continue
                mem_key = str(m.get("id") or m.get("key") or "")
                if mem_key and mem_key in seen_ids:
                    continue
                m_content = str(m.get("content") or "")
                m_meta = m.get("metadata", {})
                if isinstance(m_meta, str):
                    try:
                        m_meta = json.loads(m_meta)
                    except Exception:
                        m_meta = {}
                owner = str((m_meta or {}).get("sender_id") or "").strip()

                if owner:
                    if owner != clean_sender:
                        continue
                elif marker not in m_content:
                    continue

                if mem_key:
                    seen_ids.add(mem_key)
                user_memories.append(m)

            # Jika ada current_query spesifik, urutkan berdasarkan kecocokan kata kunci
            query_words = [w.lower() for w in re.findall(r"\w+", current_query) if len(w) > 3]
            if query_words:
                def _score(item: dict[str, Any]) -> int:
                    text = f"{item.get('content') or ''} {item.get('summary') or ''}".lower()
                    return sum(1 for w in query_words if w in text)
                user_memories.sort(key=_score, reverse=True)

            filtered_memories = user_memories[:k]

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
                "duration": duration,
            }

        except Exception as e:
            logger.warning(f"[LTM Recall Error] User: {clean_sender} gagal recall memori (non-fatal): {e}")
            return {
                "success": False,
                "sender_id": clean_sender,
                "context": "",
                "memories": [],
                "error": str(e),
            }

    async def get_stats(self) -> dict[str, Any]:
        """Statistik penyimpanan memori di namespace Satria."""
        if not self._ensure_functions():
            return {"status": "unavailable"}

        try:
            return await asyncio.to_thread(self._stats_fn, namespace=self.namespace)
        except Exception as e:
            logger.error(f"[LTM Stats Error] {e}")
            return {"status": "error", "error": str(e)}

    async def forget_memory(self, memory_id: str) -> dict[str, Any]:
        """Hapus memori spesifik berdasarkan memory_id / key."""
        if not self._ensure_functions():
            return {"status": "unavailable"}

        try:
            return await asyncio.to_thread(self._delete_fn, key=memory_id, namespace=self.namespace)
        except Exception as e:
            logger.error(f"[LTM Forget Error] {e}")
            return {"status": "error", "error": str(e)}


# Singleton instance untuk kemudahan pemanggilan di main.py / handler
satria_memory = SatriaMemoryManager()
