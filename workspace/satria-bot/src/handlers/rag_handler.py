"""
RAG Handler — Layer 3 (Reasoning & Compliance)
Satria Cognitive Architecture

Menghubungkan query bahasa alami pengguna ke pencarian semantik pgvector
pada namespace resmi regulasi operasional Kemendagri (`puu:regulasi:operasional`).
"""

import logging
import time
from typing import Any

# Bootstrap path terpusat (audit P0-2) — lihat src/_bootstrap_path.py.
from _bootstrap_path import ensure_env, ensure_paths

ensure_paths()

try:
    from knowledge.rag_engine import RAGEngine  # noqa: E402
except ImportError:
    RAGEngine = None  # type: ignore[assignment]

try:
    from core.secrets import load_runtime_secrets  # noqa: E402
except ImportError:
    load_runtime_secrets = ensure_env

logger = logging.getLogger("satria_rag_handler")

DEFAULT_NAMESPACE = "puu:regulasi:operasional"


class SatriaRAGHandler:
    """
    Handler pencarian regulasi berbasis RAG untuk Satria Bot.
    """

    def __init__(self, namespace: str = DEFAULT_NAMESPACE, top_k: int = 3, min_similarity: float = 0.60):
        self.namespace = namespace
        self.top_k = top_k
        self.min_similarity = min_similarity
        self._rag_engine: RAGEngine | None = None
        self._initialized = False
        self._last_attempt = 0.0
        self._retry_interval_sec = 30.0

    async def _ensure_initialized(self) -> bool:
        if RAGEngine is None:
            return False
        if self._initialized and self._rag_engine is not None:
            return True

        # Backoff inisialisasi (Audit Fase 1, P1-9): setelah kegagalan, jangan
        # membangun ulang RAGEngine pada setiap pesan selama interval ini.
        now = time.monotonic()
        if self._last_attempt and (now - self._last_attempt) < self._retry_interval_sec:
            return False
        self._last_attempt = now

        load_runtime_secrets()
        self._rag_engine = RAGEngine()
        self._initialized = await self._rag_engine.initialize()
        return self._initialized

    async def search_regulation(
        self,
        query: str,
        top_k: int | None = None,
        min_similarity: float | None = None,
    ) -> dict[str, Any]:
        """
        Mencari regulasi yang relevan berdasarkan query pengguna dengan filter cutoff similarity.
        Mendukung fallback ke Database Regulasi Vane (PostgreSQL nspk_regulasi_master,
        memories, knowledge_documents, dan katalog GOID/BPK) apabila RAGEngine legacy tidak tersedia.
        """
        try:
            k = top_k or self.top_k
            cutoff = self.min_similarity if min_similarity is None else min_similarity
            ok = await self._ensure_initialized()
            if ok and self._rag_engine is not None:
                result = await self._rag_engine.query(
                    query=query,
                    namespace=self.namespace,
                    top_k=k
                )
                raw_sources = result.sources
                sources = [s for s in raw_sources if s.get("similarity", 0) >= cutoff]
                top_match = sources[0] if sources else None
                return {
                    "success": True,
                    "query": query,
                    "sources": sources,
                    "context": result.context if top_match else "",
                    "top_match": top_match,
                    "cutoff": cutoff,
                    "raw_count": len(raw_sources),
                    "namespace": self.namespace
                }

            # Fallback Native: Database Regulasi Vane & Knowledge Base PostgreSQL (:5432)
            import asyncio
            import sys
            from pathlib import Path
            core_path = str(Path("/home/aseps/MCP/core"))
            if core_path not in sys.path:
                sys.path.insert(0, core_path)
            from shared.legal.research.vane_connector import search_local_legal_database

            hits = await asyncio.to_thread(search_local_legal_database, query, k)
            sources = [
                {
                    "id": h.get("url", f"hit_{idx}"),
                    "title": h.get("title", ""),
                    "content": h.get("full_content") or h.get("snippet", ""),
                    "engine": h.get("engine", "vane_local_db"),
                    "similarity": 0.85,
                }
                for idx, h in enumerate(hits, 1)
            ]
            top_match = sources[0] if sources else None
            context_str = "\n\n".join(
                f"[{s['title']}] ({s['id']})\n{s['content']}" for s in sources
            )
            return {
                "success": True,
                "query": query,
                "sources": sources,
                "context": context_str,
                "top_match": top_match,
                "cutoff": cutoff,
                "raw_count": len(sources),
                "namespace": self.namespace,
            }

        except Exception as e:
            logger.error(f"[RAG] Error saat mencari regulasi: {e}")
            return {"success": False, "error": str(e), "sources": []}
