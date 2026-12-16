"""
RAG Handler — Layer 3 (Reasoning & Compliance)
Satria Cognitive Architecture

Menghubungkan query bahasa alami pengguna ke pencarian semantik pgvector
pada namespace resmi regulasi operasional Kemendagri (`puu:regulasi:operasional`).
"""

import json
import logging
import re
import time
from pathlib import Path
from typing import Any

# Bootstrap path terpusat (audit P0-2) — lihat src/_bootstrap_path.py.
from _bootstrap_path import MCP_ROOT, ensure_env, ensure_paths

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
DEFAULT_JDIH_STATE_PATH = MCP_ROOT / "storage" / "admin_data" / "jdih_kemendagri_state.json"


def search_jdih_local_catalog(
    query: str,
    top_k: int = 5,
    state_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Mencari regulasi pada katalog lokal JDIH Kemendagri (`storage/admin_data/jdih_kemendagri_state.json`)."""
    target = state_path or DEFAULT_JDIH_STATE_PATH
    if not target.is_file():
        return []
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
        items = list((raw.get("items") or {}).values())
    except (OSError, ValueError):
        return []

    tokens = [t for t in re.findall(r"[a-z0-9]+", query.lower()) if len(t) >= 2]
    if not tokens:
        return []

    scored: list[tuple[int, dict[str, Any]]] = []
    for it in items:
        hay = (
            f"{it.get('title', '')} {it.get('tentang', '')} "
            f"{it.get('subjek', '')} {it.get('nomor', '')} {it.get('tahun', '')}"
        ).lower()
        score = sum(1 for tok in tokens if tok in hay)
        if score > 0:
            scored.append((score, it))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    results: list[dict[str, Any]] = []
    for _score, it in scored[:top_k]:
        url = str(it.get("url_sumber") or "")
        pdf_url = str(it.get("url_pdf") or "")
        content = (
            f"{it.get('judul', '')}\n"
            f"Status: {it.get('status_keberlakuan', 'BERLAKU')} | "
            f"Subjek: {it.get('subjek') or '-'}\n"
            f"URL: {url}"
        )
        if pdf_url:
            content += f"\nPDF: {pdf_url}"
        results.append(
            {
                "id": url or f"jdih_{it.get('id', 0)}",
                "title": f"[JDIH-KEMENDAGRI] {it.get('title', '')}",
                "content": content,
                "engine": "local_catalog:jdih_kemendagri",
                "similarity": 0.88,
            }
        )
    return results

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

            core_path = str(MCP_ROOT / "core")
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
            seen_ids = {s["id"] for s in sources}
            for jhit in search_jdih_local_catalog(query, top_k=k):
                if jhit["id"] not in seen_ids:
                    sources.append(jhit)
                    seen_ids.add(jhit["id"])
            sources = sources[:k]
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
