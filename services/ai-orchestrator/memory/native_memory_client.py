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
import re
import sys
import json
import hashlib
import asyncio
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import time
import httpx
from .namespace_map import get_namespace, is_access_allowed, NAMESPACE_MAP
from .metrics import memforge_metrics

logger = logging.getLogger(__name__)

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

try:
    from scripts.load_env import load_env
    load_env(verbose=False)
except Exception:
    pass

# Path ke core/mcp-unified (legacy fallback jika masih dimock di unit test)
_MCP_UNIFIED_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../../../../core/mcp-unified")
)


def _ensure_mcp_path():
    """Pastikan core/mcp-unified ada di sys.path bila direktori ada."""
    if os.path.isdir(_MCP_UNIFIED_PATH) and _MCP_UNIFIED_PATH not in sys.path:
        sys.path.insert(0, _MCP_UNIFIED_PATH)


# ─────────────────────────────────────────────────────────────────────────────
# Native PostgreSQL (pgvector 384-dim) & SQLite MemForge Backend
# ─────────────────────────────────────────────────────────────────────────────

_NAMESPACE_PATTERN = re.compile(
    r"^(puu:[a-z0-9_]+:[a-z0-9_]+|ghs:[a-z0-9_]+:[a-z0-9_]+|shared_[a-z0-9_]+|bot:[a-z0-9_]+:[a-z0-9_]+)$"
)
_MAX_CONTENT_CHARS = 2000


def _validate_namespace(namespace: str) -> None:
    if not namespace or namespace.strip().lower() == "default":
        raise ValueError("Namespace 'default' dilarang keras (Zero-Leakage Policy).")
    if not _NAMESPACE_PATTERN.match(namespace):
        raise ValueError(
            f"Namespace '{namespace}' tidak valid. Gunakan pola 'puu:{{domain}}:{{agent}}', "
            f"'shared_{{domain}}', atau 'bot:{{bot_id}}:{{category}}'."
        )


def _sanitize_text(text: str) -> str:
    sanitized = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text or "")
    return sanitized[:_MAX_CONTENT_CHARS]


def _quantize_memory_local(content: str, importance: float) -> Dict[str, Any]:
    sentences = [s.strip() for s in re.split(r"[.!?\n]", content) if len(s.strip()) > 20]
    facts = sentences[:5]
    entity_candidates = re.findall(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b", content)
    entities = list(dict.fromkeys(entity_candidates))[:10]
    dense = sentences[0] if sentences else content[:200]
    return {
        "dense_content": dense,
        "entities": entities,
        "facts": facts,
        "importance": importance,
        "outcome": "success" if importance >= 0.5 else "low_priority",
        "quantized_at": datetime.now(timezone.utc).isoformat(),
        "method": "local_heuristic",
    }


def _get_pg_dsn() -> str:
    dsn = os.getenv("POSTGRES_URL") or os.getenv("DATABASE_URL") or ""
    if not dsn:
        try:
            from scripts.load_env import load_env
            load_env(verbose=False)
            dsn = os.getenv("POSTGRES_URL") or os.getenv("DATABASE_URL") or ""
        except Exception:
            pass
    return dsn


def _get_pg_conn():
    import psycopg2
    dsn = _get_pg_dsn()
    if not dsn:
        raise RuntimeError("POSTGRES_URL / DATABASE_URL tidak ditemukan di environment.")
    return psycopg2.connect(dsn)


async def _fetch_embedding_384(text: str) -> Optional[str]:
    """Generate embedding 384-dim via Ollama all-minilm dan format sebagai pgvector literal."""
    ollama_url = (os.getenv("OLLAMA_URL") or "http://127.0.0.1:11434").rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(
                f"{ollama_url}/api/embeddings",
                json={"model": "all-minilm", "prompt": text[:1500]},
            )
            if resp.status_code == 200:
                vec = resp.json().get("embedding")
                if isinstance(vec, list) and len(vec) == 384:
                    return "[" + ",".join(str(float(x)) for x in vec) + "]"
    except Exception as e:
        logger.debug(f"[MemForge] Ollama all-minilm embedding unavailable: {e}")
    return None


async def agent_remember(
    namespace: str,
    content: str,
    importance: float = 0.5,
    agent_id: str = "orchestrator",
    memory_type: str = "episodic",
    use_llm_quantize: bool = False,
) -> Dict[str, Any]:
    """
    Simpan memori agen ke PostgreSQL `public.memories` (pgvector 384-dim)
    dan cerminkan ke SQLite `servers/memory/tools/database.py`.
    """
    try:
        _validate_namespace(namespace)
        clean_content = _sanitize_text(content)
        importance = max(0.0, min(1.0, float(importance)))
        quantized = _quantize_memory_local(clean_content, importance)
        dense_text = quantized.get("dense_content", clean_content[:100])
        content_hash = hashlib.md5(clean_content.encode("utf-8")).hexdigest()[:12]
        key = f"{namespace.replace(':', '_')}_{content_hash}"

        embedding_str = await _fetch_embedding_384(dense_text)

        metadata_payload = {
            "quantized": quantized,
            "agent_id": agent_id,
            "original_content_length": len(clean_content),
        }

        def _pg_write() -> str:
            import psycopg2
            conn = psycopg2.connect(_get_pg_dsn())
            try:
                with conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            "SELECT set_config('app.namespace', %s, true)", (namespace,)
                        )
                        cur.execute(
                            """
                            INSERT INTO public.memories
                                (namespace, key, content, metadata, embedding, importance, memory_type, agent_id, updated_at)
                            VALUES (%s, %s, %s, %s::jsonb, %s::vector, %s, %s, %s, NOW())
                            ON CONFLICT (namespace, key) DO UPDATE SET
                                content    = EXCLUDED.content,
                                metadata   = EXCLUDED.metadata,
                                embedding  = COALESCE(EXCLUDED.embedding, public.memories.embedding),
                                importance = EXCLUDED.importance,
                                updated_at = NOW()
                            RETURNING id;
                            """,
                            (
                                namespace,
                                key,
                                clean_content,
                                json.dumps(metadata_payload, ensure_ascii=False),
                                embedding_str,
                                importance,
                                memory_type,
                                agent_id,
                            ),
                        )
                        row = cur.fetchone()
                        mem_id = str(row[0])

                        # Audit log (non-fatal)
                        try:
                            cur.execute(
                                """
                                INSERT INTO public.puu_agent_audit_log
                                    (action, namespace, agent_id, memory_id, memory_key, metadata)
                                VALUES (%s, %s, %s, %s::uuid, %s, %s::jsonb);
                                """,
                                ("remember", namespace, agent_id, mem_id, key, json.dumps({})),
                            )
                        except Exception:
                            pass
                        return mem_id
            finally:
                conn.close()

        memory_id = await asyncio.to_thread(_pg_write)

        # Mirror ke SQLite servers/memory (non-fatal)
        try:
            from servers.memory.tools.database import save_memory
            await asyncio.to_thread(
                save_memory,
                key=key,
                content=clean_content,
                namespace=namespace,
                metadata=metadata_payload,
                category="general",
                memory_type=memory_type,
                importance=max(1, min(10, int(round(importance * 10)))),
                summary=dense_text[:200],
                source=agent_id,
            )
        except Exception as sq_err:
            logger.debug(f"[MemForge] SQLite mirror skipped: {sq_err}")

        return {
            "status": "stored",
            "memory_id": memory_id,
            "key": key,
            "namespace": namespace,
            "importance": importance,
            "quantized_content": quantized,
            "entities_extracted": len(quantized.get("entities", [])),
        }
    except Exception as e:
        logger.error(f"[MemForge] agent_remember failed ({namespace}): {e}")
        return {"status": "error", "error": str(e)}


async def agent_recall(
    namespace: str,
    query: str,
    token_budget: int = 500,
    top_k: int = 5,
    strategy: str = "hybrid",
) -> Dict[str, Any]:
    """Ambil memori relevan dari PostgreSQL `public.memories`."""
    try:
        _validate_namespace(namespace)
        query_sanitized = _sanitize_text(query)
        query_emb = await _fetch_embedding_384(query_sanitized) if strategy != "keyword" else None
        top_k = min(int(top_k), 10)

        def _pg_read():
            import psycopg2
            conn = psycopg2.connect(_get_pg_dsn())
            try:
                with conn.cursor() as cur:
                    cur.execute("SET app.namespace = %s", (namespace,))
                    if query_emb:
                        cur.execute(
                            """
                            SELECT id, key, content, metadata, importance, memory_type,
                                   (0.6 * (1 - (embedding <=> %s::vector)) + 0.4 * COALESCE(importance, 0.5)) AS score
                            FROM public.memories
                            WHERE namespace = %s
                              AND (embedding IS NOT NULL OR content ILIKE %s)
                            ORDER BY score DESC
                            LIMIT %s;
                            """,
                            (query_emb, namespace, f"%{query_sanitized[:50]}%", top_k),
                        )
                    else:
                        cur.execute(
                            """
                            SELECT id, key, content, metadata, importance, memory_type,
                                   COALESCE(importance, 0.5) AS score
                            FROM public.memories
                            WHERE namespace = %s
                              AND content ILIKE %s
                            ORDER BY importance DESC, updated_at DESC
                            LIMIT %s;
                            """,
                            (namespace, f"%{query_sanitized[:50]}%", top_k),
                        )
                    return cur.fetchall()
            finally:
                conn.close()

        rows = await asyncio.to_thread(_pg_read)
        if not rows:
            return {
                "status": "ok",
                "namespace": namespace,
                "strategy": strategy,
                "total_retrieved": 0,
                "memories": {},
                "context_document": "",
            }

        grouped: Dict[str, List[Dict[str, Any]]] = {}
        for row in rows:
            mem_id, key, content, _meta, importance, mem_type, score = row
            mem_type = mem_type or "episodic"
            grouped.setdefault(mem_type, []).append({
                "id": str(mem_id),
                "key": key,
                "content": content,
                "importance": float(importance or 0.5),
                "score": round(float(score or 0.0), 3),
            })

        context_lines = [f"## Konteks Memori Agen [{namespace}]\n"]
        char_used = len(context_lines[0])
        for mem_type, mems in grouped.items():
            header = f"\n### {mem_type.capitalize()}\n"
            context_lines.append(header)
            char_used += len(header)
            for m in mems:
                line = f"- [{round(m['importance'], 2)}] {m['content']}\n"
                if char_used + len(line) > token_budget * 4:
                    break
                context_lines.append(line)
                char_used += len(line)

        return {
            "status": "ok",
            "namespace": namespace,
            "context_document": "".join(context_lines),
            "memories": grouped,
            "total_retrieved": sum(len(v) for v in grouped.values()),
            "token_used_approx": char_used // 4,
        }
    except Exception as e:
        logger.error(f"[MemForge] agent_recall failed ({namespace}): {e}")
        return {"status": "error", "error": str(e), "context_document": "", "total_retrieved": 0}


async def agent_forget(
    memory_id: str,
    namespace: str,
    agent_id: str = "orchestrator",
) -> Dict[str, Any]:
    """Hapus memori spesifik dari PostgreSQL `public.memories`."""
    try:
        _validate_namespace(namespace)

        def _pg_delete():
            import psycopg2
            conn = psycopg2.connect(_get_pg_dsn())
            try:
                with conn:
                    with conn.cursor() as cur:
                        cur.execute("SET app.namespace = %s", (namespace,))
                        cur.execute(
                            "SELECT id, key, namespace FROM public.memories WHERE id = %s::uuid;",
                            (memory_id,),
                        )
                        row = cur.fetchone()
                        if not row:
                            return {"status": "not_found", "memory_id": memory_id}
                        _, mem_key, mem_ns = row
                        if mem_ns != namespace:
                            return {"status": "forbidden", "error": f"Namespace mismatch ({mem_ns} != {namespace})"}
                        cur.execute(
                            "DELETE FROM public.memories WHERE id = %s::uuid;",
                            (memory_id,),
                        )
                        return {"status": "deleted", "memory_id": memory_id, "namespace": namespace, "edges_removed": 0}
            finally:
                conn.close()

        return await asyncio.to_thread(_pg_delete)
    except Exception as e:
        logger.error(f"[MemForge] agent_forget failed ({memory_id}): {e}")
        return {"status": "error", "error": str(e)}


async def agent_memory_stats(namespace: str) -> Dict[str, Any]:
    """Ambil statistik memori untuk namespace tertentu dari PostgreSQL `public.memories`."""
    try:
        _validate_namespace(namespace)

        def _pg_stats():
            import psycopg2
            conn = psycopg2.connect(_get_pg_dsn())
            try:
                with conn.cursor() as cur:
                    cur.execute("SET app.namespace = %s", (namespace,))
                    cur.execute(
                        """
                        SELECT COUNT(*), AVG(importance), MAX(updated_at)
                        FROM public.memories
                        WHERE namespace = %s;
                        """,
                        (namespace,),
                    )
                    total, avg_imp, last_written = cur.fetchone()
                    cur.execute(
                        """
                        SELECT memory_type, COUNT(*)
                        FROM public.memories
                        WHERE namespace = %s
                        GROUP BY memory_type;
                        """,
                        (namespace,),
                    )
                    by_type = {r[0] or "unknown": r[1] for r in cur.fetchall()}
                    return {
                        "status": "ok",
                        "namespace": namespace,
                        "total_memories": int(total or 0),
                        "avg_importance": round(float(avg_imp or 0.0), 3),
                        "last_written": last_written.isoformat() if last_written else None,
                        "by_type": by_type,
                    }
            finally:
                conn.close()

        return await asyncio.to_thread(_pg_stats)
    except Exception as e:
        logger.error(f"[MemForge] agent_memory_stats failed ({namespace}): {e}")
        return {"status": "error", "error": str(e)}


# ─────────────────────────────────────────────────────────────────────────────
# Lazy import helpers — gunakan legacy tools.agent_memory_tools bila dimock,
# atau gunakan implementasi native PostgreSQL di atas secara langsung.
# ─────────────────────────────────────────────────────────────────────────────

def _get_remember_fn():
    try:
        _ensure_mcp_path()
        from tools.agent_memory_tools import agent_remember as _legacy_remember
        return _legacy_remember
    except ImportError:
        return agent_remember


def _get_recall_fn():
    try:
        _ensure_mcp_path()
        from tools.agent_memory_tools import agent_recall as _legacy_recall
        return _legacy_recall
    except ImportError:
        return agent_recall


def _get_forget_fn():
    try:
        _ensure_mcp_path()
        from tools.agent_memory_tools import agent_forget as _legacy_forget
        return _legacy_forget
    except ImportError:
        return agent_forget


def _get_stats_fn():
    try:
        _ensure_mcp_path()
        from tools.agent_memory_tools import agent_memory_stats as _legacy_stats
        return _legacy_stats
    except ImportError:
        return agent_memory_stats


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
