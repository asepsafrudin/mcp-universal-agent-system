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

        Returns:
            Dict berisi:
                - success: bool
                - query: str
                - sources: List[Dict]
                - context: str
                - top_match: Optional[Dict]
        """
        try:
            ok = await self._ensure_initialized()
            if not ok or self._rag_engine is None:
                logger.error("RAGEngine gagal diinisialisasi")
                return {"success": False, "error": "RAGEngine initialization failed", "sources": []}

            k = top_k or self.top_k
            cutoff = self.min_similarity if min_similarity is None else min_similarity
            result = await self._rag_engine.query(
                query=query,
                namespace=self.namespace,
                top_k=k
            )

            raw_sources = result.sources
            sources = [s for s in raw_sources if s.get("similarity", 0) >= cutoff]
            top_match = sources[0] if sources else None

            logger.info(
                f"[RAG] Query: '{query}' -> {len(raw_sources)} hasil (setelah cutoff {cutoff}: {len(sources)}). "
                f"Top match: {top_match.get('id') if top_match else 'None'} "
                f"(score: {top_match.get('similarity', 0):.4f if top_match else 0.0})"
            )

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

        except Exception as e:
            logger.error(f"[RAG] Error saat mencari regulasi: {e}")
            return {"success": False, "error": str(e), "sources": []}
