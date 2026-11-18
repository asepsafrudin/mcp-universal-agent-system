"""
services/ai-orchestrator/memory/native_memory_client.py
TASK-116 Epic 2 (116-H): Wrapper AsyncClient untuk MemForge Native Tools.

Berkomunikasi langsung ke tools agent_remember / agent_recall / agent_forget
yang sudah terdaftar di MCP Unified Hub (core/mcp-unified).
Tidak memerlukan HTTP request — dipanggil via import langsung dari sys.path.

Graceful degradation: jika MCP Unified tidak tersedia, log warning
dan kembalikan empty result (orchestrator tetap berjalan).
"""

from __future__ import annotations

import os
import sys
import asyncio
import logging
from typing import Any, Dict, List, Optional

import time
from .namespace_map import get_namespace, is_access_allowed, NAMESPACE_MAP
from .metrics import memforge_metrics

logger = logging.getLogger(__name__)

# Path ke core/mcp-unified — agar tool dapat diimport langsung
_MCP_UNIFIED_PATH = os.path.join(
    os.path.dirname(__file__), "../../../../core/mcp-unified"
)
_MCP_UNIFIED_PATH = os.path.abspath(_MCP_UNIFIED_PATH)


def _ensure_mcp_path():
    """Pastikan core/mcp-unified ada di sys.path."""
    if _MCP_UNIFIED_PATH not in sys.path:
        sys.path.insert(0, _MCP_UNIFIED_PATH)


# ─────────────────────────────────────────────────────────────────────────────
# Lazy import helpers — handle ImportError dengan graceful fallback
# ─────────────────────────────────────────────────────────────────────────────

def _get_remember_fn():
    """Lazy-load agent_remember dari mcp-unified tools."""
    try:
        _ensure_mcp_path()
        from tools.agent_memory_tools import agent_remember
        return agent_remember
    except ImportError as e:
        logger.warning(f"[NativeMemoryClient] agent_remember tidak tersedia: {e}")
        return None


def _get_recall_fn():
    try:
        _ensure_mcp_path()
        from tools.agent_memory_tools import agent_recall
        return agent_recall
    except ImportError as e:
        logger.warning(f"[NativeMemoryClient] agent_recall tidak tersedia: {e}")
        return None


def _get_forget_fn():
    try:
        _ensure_mcp_path()
        from tools.agent_memory_tools import agent_forget
        return agent_forget
    except ImportError as e:
        logger.warning(f"[NativeMemoryClient] agent_forget tidak tersedia: {e}")
        return None


def _get_stats_fn():
    try:
        _ensure_mcp_path()
        from tools.agent_memory_tools import agent_memory_stats
        return agent_memory_stats
    except ImportError as e:
        logger.warning(f"[NativeMemoryClient] agent_memory_stats tidak tersedia: {e}")
        return None


# ─────────────────────────────────────────────────────────────────────────────
# NativeMemoryClient
# ─────────────────────────────────────────────────────────────────────────────

class NativeMemoryClient:
    """
    Wrapper async untuk tools MemForge Native di MCP Unified Hub.

    Digunakan oleh ai-orchestrator (MAF v1.19.0) untuk:
    - `remember`: Menyimpan observasi/hasil agen setelah sesi
    - `recall`: Mengambil konteks memori sebelum LLM call
    - `forget`: Menghapus memori tertentu (operator/admin)
    - `stats`: Melihat statistik memori per namespace

    Desain: stateless, bisa diinisialisasi tanpa koneksi DB.
    Koneksi DB dibuka secara lazy saat tool pertama kali dipanggil.
    """

    def __init__(self, caller_agent_id: str = "orchestrator"):
        """
        Args:
            caller_agent_id: Identitas agen pemanggil (untuk audit log & isolasi).
                             Default: 'orchestrator' (punya akses super).
        """
        self.caller_agent_id = caller_agent_id
        self._available = None  # None = belum dicek

    def _check_availability(self) -> bool:
        """Cek apakah tools MCP Unified tersedia (lazy check)."""
        if self._available is None:
            self._available = _get_remember_fn() is not None
            if not self._available:
                logger.warning(
                    "[NativeMemoryClient] MCP Unified tools tidak tersedia — "
                    "mode degraded (tanpa memori persisten)"
                )
        return self._available

    def _resolve_namespace(self, agent_name: str, explicit_namespace: Optional[str] = None) -> Optional[str]:
        """
        Resolusi namespace: gunakan explicit jika diberikan, fallback ke namespace_map.
        Validasi akses sebelum mengembalikan.
        """
        if explicit_namespace:
            ns = explicit_namespace
        else:
            ns = get_namespace(agent_name)
            if not ns:
                logger.warning(f"[NativeMemoryClient] Agen '{agent_name}' tidak dikenal, skip memory op")
                return None

        # Verifikasi akses (zero-leakage policy)
        if not is_access_allowed(self.caller_agent_id, ns):
            logger.error(
                f"[NativeMemoryClient] AKSES DITOLAK: agen '{self.caller_agent_id}' "
                f"mencoba akses namespace '{ns}'"
            )
            return None

        return ns

    # ── remember ──────────────────────────────────────────────────────────────

    async def remember(
        self,
        content: str,
        agent_name: str = "orchestrator",
        importance: float = 0.5,
        memory_type: str = "episodic",
        namespace: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Simpan observasi agen ke memori persisten.

        Args:
            content     : Teks observasi (maks 2000 karakter, dikuantisasi otomatis)
            agent_name  : Nama agen pemilik memori (untuk resolusi namespace)
            importance  : Skor kepentingan 0.0–1.0
            memory_type : 'episodic' | 'semantic' | 'procedural'
            namespace   : Override namespace (opsional)

        Returns:
            {status, memory_id, namespace} atau {status: 'unavailable'} jika degraded.
        """
        if not self._check_availability():
            return {"status": "unavailable", "reason": "MCP Unified tidak tersedia"}

        ns = self._resolve_namespace(agent_name, namespace)
        if not ns:
            return {"status": "skipped", "reason": "namespace tidak valid atau akses ditolak"}

        fn = _get_remember_fn()
        if not fn:
            memforge_metrics.record_operation("remember", agent_name, "unavailable", 0.0)
            return {"status": "unavailable"}

        start_time = time.time()
        try:
            result = await fn(
                namespace=ns,
                content=content,
                importance=importance,
                agent_id=self.caller_agent_id,
                memory_type=memory_type,
            )
            duration = time.time() - start_time
            status_str = result.get("status", "success")
            memforge_metrics.record_operation("remember", agent_name, status_str, duration)
            logger.info(f"[remember] {ns} → {result.get('memory_id', 'N/A')[:12]}... ({duration:.3f}s)")
            return result
        except Exception as e:
            duration = time.time() - start_time
            memforge_metrics.record_operation("remember", agent_name, "error", duration)
            logger.warning(f"[NativeMemoryClient] remember gagal (non-fatal): {e}")
            return {"status": "error", "error": str(e)}

    # ── recall ────────────────────────────────────────────────────────────────

    async def recall(
        self,
        query: str,
        agent_name: str = "orchestrator",
        token_budget: int = 500,
        top_k: int = 5,
        namespace: Optional[str] = None,
    ) -> str:
        """
        Ambil konteks memori untuk agen berdasarkan kueri sesi saat ini.

        Args:
            query       : Konteks/pertanyaan sesi ini
            agent_name  : Nama agen pemilik memori
            token_budget: Perkiraan batas karakter output (1 token ≈ 4 chars)
            top_k       : Jumlah kandidat memori teratas
            namespace   : Override namespace (opsional)

        Returns:
            String context_document (siap di-inject ke prompt LLM),
            atau string kosong jika tidak ada memori / degraded.
        """
        if not self._check_availability():
            return ""

        ns = self._resolve_namespace(agent_name, namespace)
        if not ns:
            return ""

        fn = _get_recall_fn()
        if not fn:
            memforge_metrics.record_operation("recall", agent_name, "unavailable", 0.0)
            return ""

        start_time = time.time()
        try:
            result = await fn(
                namespace=ns,
                query=query,
                token_budget=token_budget,
                top_k=top_k,
            )
            duration = time.time() - start_time
            context = result.get("context_document", "")
            total = result.get("total_retrieved", 0)
            status_str = result.get("status", "success")
            memforge_metrics.record_operation("recall", agent_name, status_str, duration)
            logger.info(f"[recall] {ns} → {total} memories, {len(context)} chars ({duration:.3f}s)")
            return context
        except Exception as e:
            duration = time.time() - start_time
            memforge_metrics.record_operation("recall", agent_name, "error", duration)
            logger.warning(f"[NativeMemoryClient] recall gagal (non-fatal): {e}")
            return ""

    # ── forget ────────────────────────────────────────────────────────────────

    async def forget(
        self,
        memory_id: str,
        agent_name: str = "orchestrator",
        namespace: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Hapus memori spesifik berdasarkan memory_id.

        Args:
            memory_id  : UUID memori yang akan dihapus
            agent_name : Agen pemilik namespace
            namespace  : Override namespace (opsional)

        Returns:
            {status, memory_id, edges_removed} atau error dict.
        """
        if not self._check_availability():
            return {"status": "unavailable"}

        ns = self._resolve_namespace(agent_name, namespace)
        if not ns:
            return {"status": "skipped", "reason": "namespace tidak valid"}

        fn = _get_forget_fn()
        if not fn:
            memforge_metrics.record_operation("forget", agent_name, "unavailable", 0.0)
            return {"status": "unavailable"}

        start_time = time.time()
        try:
            result = await fn(
                memory_id=memory_id,
                namespace=ns,
                agent_id=self.caller_agent_id,
            )
            duration = time.time() - start_time
            status_str = result.get("status", "success")
            memforge_metrics.record_operation("forget", agent_name, status_str, duration)
            logger.info(f"[forget] {memory_id[:12]}... from {ns} → {result.get('status')} ({duration:.3f}s)")
            return result
        except Exception as e:
            duration = time.time() - start_time
            memforge_metrics.record_operation("forget", agent_name, "error", duration)
            logger.warning(f"[NativeMemoryClient] forget gagal (non-fatal): {e}")
            return {"status": "error", "error": str(e)}

    # ── stats ─────────────────────────────────────────────────────────────────

    async def stats(
        self,
        agent_name: str = "orchestrator",
        namespace: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Ambil statistik memori untuk namespace agen.

        Returns:
            {total_memories, avg_importance, last_written, by_type}
        """
        if not self._check_availability():
            return {"status": "unavailable"}

        ns = self._resolve_namespace(agent_name, namespace)
        if not ns:
            return {"status": "skipped"}

        fn = _get_stats_fn()
        if not fn:
            return {"status": "unavailable"}

        try:
            return await fn(namespace=ns)
        except Exception as e:
            logger.warning(f"[NativeMemoryClient] stats gagal: {e}")
            return {"status": "error", "error": str(e)}

    # ── Sync wrappers (untuk konteks non-async) ───────────────────────────────

    def remember_sync(self, content: str, agent_name: str = "orchestrator",
                      importance: float = 0.5, **kwargs) -> Dict[str, Any]:
        """Synchronous wrapper untuk remember (menggunakan new event loop)."""
        try:
            loop = asyncio.new_event_loop()
            return loop.run_until_complete(
                self.remember(content, agent_name, importance, **kwargs)
            )
        except Exception as e:
            logger.warning(f"[NativeMemoryClient] remember_sync error: {e}")
            return {"status": "error", "error": str(e)}
        finally:
            loop.close()

    def recall_sync(self, query: str, agent_name: str = "orchestrator",
                    token_budget: int = 500) -> str:
        """Synchronous wrapper untuk recall."""
        try:
            loop = asyncio.new_event_loop()
            return loop.run_until_complete(
                self.recall(query, agent_name, token_budget)
            )
        except Exception as e:
            logger.warning(f"[NativeMemoryClient] recall_sync error: {e}")
            return ""
        finally:
            loop.close()


# ── Singleton default instance ─────────────────────────────────────────────────
# Orchestrator dapat mengimport langsung tanpa inisialisasi baru setiap kali.
memory_client = NativeMemoryClient(caller_agent_id="orchestrator")
