# -*- coding: utf-8 -*-
"""
test_pgvector_filtered_retrieval.py — Regression Test Hardening Retrieval pgvector (TASK-234).

Memverifikasi:
  1. Higiene Index: Hanya 4 index kanonik pada knowledge_documents (duplikat tidak muncul).
  2. Zero-Result Prevention: Query namespace puu:regulasi:pencari mengembalikan >= 1 baris.
  3. Recall Stability: Hasil HNSW ef_search=200 memiliki overlap tinggi vs exact scan.
  4. Transaction Isolation: SET LOCAL tidak bocor antar-transaksi.
  5. Consumer Runtime: PGVectorStore.search_similar benar-benar dapat dipanggil.
"""

import os
import sys
import pytest
import psycopg
from pathlib import Path
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def get_dsn():
    load_dotenv(REPO_ROOT / "config" / "env" / ".env.core")
    host = os.getenv("PG_HOST", "127.0.0.1")
    if host == "localhost":
        host = "127.0.0.1"
    port = os.getenv("PG_PORT", "5433")
    dbname = os.getenv("PG_DATABASE", "mcp_knowledge")
    user = os.getenv("PG_USER", "mcp_user")
    password = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")
    if not password:
        pytest.skip("Kredensial database tidak tersedia di environment.")
    return f"postgresql://{user}:{password}@{host}:{port}/{dbname}"


def get_db_connection():
    load_dotenv(REPO_ROOT / "config" / "env" / ".env.core")
    host = os.getenv("PG_HOST", "127.0.0.1")
    if host == "localhost":
        host = "127.0.0.1"
    port = int(os.getenv("PG_PORT", "5433"))
    dbname = os.getenv("PG_DATABASE", "mcp_knowledge")
    user = os.getenv("PG_USER", "mcp_user")
    password = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")
    if not password:
        pytest.skip("Kredensial database tidak tersedia di environment.")
    return psycopg.connect(
        host=host, port=port, dbname=dbname, user=user, password=password, connect_timeout=5
    )


def test_knowledge_documents_index_hygiene():
    """Memastikan index duplikat idx_knowledge_embedding dan idx_knowledge_namespace tidak ada."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT indexname
                FROM pg_indexes
                WHERE tablename = 'knowledge_documents';
            """)
            indexes = [r[0] for r in cur.fetchall()]

    # Index kanonik yang wajib ada
    assert "idx_knowledge_documents_hnsw" in indexes, "idx_knowledge_documents_hnsw wajib ada"
    assert "idx_knowledge_documents_namespace" in indexes, "idx_knowledge_documents_namespace wajib ada"
    assert "knowledge_documents_pkey" in indexes, "knowledge_documents_pkey wajib ada"

    # Index duplikat yang dilarang ada
    assert "idx_knowledge_embedding" not in indexes, "idx_knowledge_embedding harus sudah di-drop"
    assert "idx_knowledge_namespace" not in indexes, "idx_knowledge_namespace harus sudah di-drop"


def _embedding_or_skip(text: str):
    try:
        try:
            from scripts.archive.tasks.benchmark_pgvector_filtered import get_embedding
        except ImportError:
            from scripts.benchmark_pgvector_filtered import get_embedding
        return get_embedding(text)
    except Exception as exc:  # Ollama tidak tersedia di lingkungan CI / offline
        pytest.skip(f"Embedding service tidak tersedia: {exc}")


def test_reproduction_query_zero_result_fixed():
    """Query reproduksi Sulsel perindustrian pada namespace puu:regulasi:pencari harus mengembalikan hasil."""
    query_text = "usulan Sulawesi Selatan pembagian urusan perindustrian"
    emb = _embedding_or_skip(query_text)
    emb_str = "[" + ",".join(str(x) for x in emb) + "]"
    ns = "puu:regulasi:pencari"

    with get_db_connection() as conn:
        with conn.transaction():
            with conn.cursor() as cur:
                cur.execute("SET LOCAL hnsw.ef_search = 200;")
                cur.execute("""
                    SELECT id, 1 - (embedding <=> %s::vector) AS sim
                    FROM knowledge_documents
                    WHERE namespace = %s
                      AND 1 - (embedding <=> %s::vector) >= 0.5
                    ORDER BY embedding <=> %s::vector
                    LIMIT 10;
                """, (emb_str, ns, emb_str, emb_str))
                rows = cur.fetchall()

    assert len(rows) > 0, f"Query '{query_text}' pada {ns} tidak boleh mengembalikan 0 baris!"
    assert rows[0][1] >= 0.5, "Top similarity harus >= 0.5"


def test_recall_stability_vs_exact_scan():
    """Recall@10 HNSW ef_search=200 harus stabil terhadap exact scan pada 3 namespace."""
    cases = [
        ("legal_regulations", "kewenangan urusan konkuren kehutanan"),
        ("puu:regulasi:pencari", "usulan Sulawesi Selatan pembagian urusan perindustrian"),
        ("shared_legal", "doktrin uji kewenangan ultra vires perundang-undangan"),
    ]
    recalls = []
    with get_db_connection() as conn:
        for namespace, query_text in cases:
            emb = _embedding_or_skip(query_text)
            emb_str = "[" + ",".join(str(x) for x in emb) + "]"

            with conn.transaction():
                with conn.cursor() as cur:
                    cur.execute("SET LOCAL enable_indexscan = off; SET LOCAL enable_bitmapscan = off;")
                    cur.execute("""
                        SELECT id FROM knowledge_documents
                        WHERE namespace = %s
                          AND 1 - (embedding <=> %s::vector) >= 0.5
                        ORDER BY embedding <=> %s::vector
                        LIMIT 10;
                    """, (namespace, emb_str, emb_str))
                    exact_ids = [r[0] for r in cur.fetchall()]

            with conn.transaction():
                with conn.cursor() as cur:
                    cur.execute("SET LOCAL hnsw.ef_search = 200;")
                    cur.execute("""
                        SELECT id FROM knowledge_documents
                        WHERE namespace = %s
                          AND 1 - (embedding <=> %s::vector) >= 0.5
                        ORDER BY embedding <=> %s::vector
                        LIMIT 10;
                    """, (namespace, emb_str, emb_str))
                    hnsw_ids = [r[0] for r in cur.fetchall()]

            if exact_ids:
                recalls.append(len(set(hnsw_ids) & set(exact_ids)) / len(exact_ids))
            else:
                recalls.append(1.0 if not hnsw_ids else 0.0)

    assert recalls, "Tidak ada query yang dapat dievaluasi"
    aggregate = sum(recalls) / len(recalls)
    assert aggregate >= 0.90, f"Recall@10 aggregate turun di bawah 0.90: {recalls}"


def test_pgvector_store_search_similar_runtime():
    """PGVectorStore.search_similar harus benar-benar dapat dipanggil (bukan hanya SQL mentah)."""
    import asyncio
    import sys
    import pytest

    sys.path.insert(0, str(REPO_ROOT / "core" / "mcp-unified"))
    try:
        from knowledge.stores.pgvector import PGVectorStore
    except ImportError:
        pytest.skip("monolithic knowledge.stores.pgvector retired; modular suite uses servers/knowledge")

    emb = _embedding_or_skip("usulan Sulawesi Selatan pembagian urusan perindustrian")

    async def run():
        store = PGVectorStore(connection_string=get_dsn())
        try:
            assert await store.initialize() is True
            return await store.search_similar(
                emb, top_k=5, namespace="puu:regulasi:pencari", min_similarity=0.5
            )
        finally:
            await store.close()

    results = asyncio.run(run())
    assert len(results) > 0, "PGVectorStore.search_similar mengembalikan 0 hasil"
    assert results[0].similarity >= 0.5


def test_transaction_isolation_preservation():
    """Memastikan SET LOCAL hnsw.ef_search dan enable_indexscan tidak bocor ke transaksi berikutnya."""
    with get_db_connection() as conn:
        with conn.transaction():
            with conn.cursor() as cur:
                cur.execute("SET LOCAL hnsw.ef_search = 350;")
                cur.execute("SHOW hnsw.ef_search;")
                val = cur.fetchone()[0]
                assert val == "350"

        # Transaksi baru: ef_search harus kembali ke default (bukan 350)
        with conn.transaction():
            with conn.cursor() as cur:
                cur.execute("SHOW hnsw.ef_search;")
                val_after = cur.fetchone()[0]
                assert val_after != "350", f"ef_search bocor antar transaksi: {val_after}"
