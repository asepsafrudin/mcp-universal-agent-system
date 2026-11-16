#!/usr/bin/env python3
"""
Backfill missing embeddings di knowledge_documents (RAG).

Mengisi kolom `embedding` yang NULL pada dokumen di namespace tertentu
menggunakan model nomic-embed-text via Ollama (768 dims) — sesuai schema
knowledge_documents.embedding vector(768).

Usage:
    python3 scripts/maintenance/backfill_rag_embeddings.py [--namespace abstraction/antigravity] [--dry-run]

Env vars (di-load dari config/env/.env.core oleh systemd):
    POSTGRES_SERVER, POSTGRES_PORT, POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD
    OLLAMA_URL (default: http://localhost:11434)
"""

import argparse
import json
import logging
import os
import sys
import time

import psycopg2
import requests

# ─────────────────────────────────────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────────────────────────────────────
DEFAULT_NAMESPACE = "abstraction/antigravity"
LOG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "storage", "backfill-rag-embeddings.log",
)

DB_CONFIG = {
    "host": os.getenv("POSTGRES_SERVER", os.getenv("POSTGRES_HOST", "localhost")),
    "port": os.getenv("POSTGRES_PORT", "5433"),
    "database": os.getenv("POSTGRES_DB", "mcp_knowledge"),
    "user": os.getenv("POSTGRES_USER", "mcp_user"),
    "password": os.getenv("POSTGRES_PASSWORD") or os.getenv("PG_PASSWORD"),
}

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
EMBEDDING_MODEL = "nomic-embed-text"  # 768 dimensions, matches knowledge_documents schema


# ─────────────────────────────────────────────────────────────────────────────
# Logging
# ─────────────────────────────────────────────────────────────────────────────
def _setup_logging(verbose: bool = False) -> logging.Logger:
    logger = logging.getLogger("backfill_rag_embeddings")
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

    ch = logging.StreamHandler(sys.stdout)
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    try:
        os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
        fh = logging.FileHandler(LOG_PATH, mode="a", encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    except OSError as e:
        logger.warning("cannot_open_log_file: %s", e)

    return logger


# ─────────────────────────────────────────────────────────────────────────────
# Embedding
# ─────────────────────────────────────────────────────────────────────────────
def get_embedding(text: str, logger: logging.Logger) -> list | None:
    """Generate embedding via Ollama /api/embeddings (nomic-embed-text, 768 dims)."""
    try:
        payload = json.dumps({"model": EMBEDDING_MODEL, "prompt": text[:2000]})
        resp = requests.post(
            f"{OLLAMA_URL}/api/embeddings",
            headers={"Content-Type": "application/json"},
            data=payload,
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        embedding = data.get("embedding", [])
        if embedding and len(embedding) == 768:
            return embedding
        logger.warning("unexpected_embedding_dim: %s (expected 768)", len(embedding))
        return None
    except Exception as e:
        logger.warning("embedding_failed: %s", e)
        return None


# ─────────────────────────────────────────────────────────────────────────────
# Database
# ─────────────────────────────────────────────────────────────────────────────
def connect(logger: logging.Logger):
    try:
        return psycopg2.connect(**DB_CONFIG)
    except Exception as e:
        logger.error("db_connect_failed: %s", e)
        raise


def get_missing_embedding_docs(conn, namespace: str, logger: logging.Logger) -> list[dict]:
    """Ambil dokumen di namespace yang embedding-nya NULL."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, content, metadata FROM knowledge_documents WHERE namespace = %s AND embedding IS NULL",
            (namespace,),
        )
        rows = cur.fetchall()
    docs = []
    for doc_id, content, metadata in rows:
        meta = metadata if isinstance(metadata, dict) else {}
        docs.append({
            "id": doc_id,
            "content": content,
            "metadata": meta,
        })
    logger.info("missing_embedding_docs: %d (namespace=%s)", len(docs), namespace)
    return docs


def update_embedding(conn, doc_id: str, namespace: str, embedding: list, logger: logging.Logger) -> bool:
    """Update embedding untuk satu dokumen."""
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE knowledge_documents SET embedding = %s WHERE id = %s AND namespace = %s",
            (embedding, doc_id, namespace),
        )
    return True


# ─────────────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Backfill missing RAG embeddings")
    parser.add_argument("--namespace", default=DEFAULT_NAMESPACE,
                        help=f"Namespace knowledge_documents (default: {DEFAULT_NAMESPACE})")
    parser.add_argument("--dry-run", action="store_true",
                        help="Simulasi tanpa menulis ke database")
    parser.add_argument("--verbose", action="store_true", help="Log detail")
    args = parser.parse_args()

    logger = _setup_logging(verbose=args.verbose)
    start = time.time()

    logger.info("=== BACKFILL RAG EMBEDDINGS START ===")
    logger.info("namespace: %s | dry_run: %s", args.namespace, args.dry_run)

    try:
        conn = connect(logger)
    except Exception:
        logger.error("aborting — cannot connect to database")
        sys.exit(1)

    stats = {"backfilled": 0, "failed": 0, "skipped": 0}

    try:
        docs = get_missing_embedding_docs(conn, args.namespace, logger)
        if not docs:
            logger.info("no_missing_embeddings — nothing to backfill")
            return

        for doc in docs:
            if args.dry_run:
                stats["backfilled"] += 1
                logger.info("[DRY-RUN] would backfill id=%s", doc["id"])
                continue

            embedding = get_embedding(doc["content"], logger)
            if embedding is None:
                stats["failed"] += 1
                logger.error("[FAILED] id=%s (embedding generation failed)", doc["id"])
                continue

            try:
                update_embedding(conn, doc["id"], args.namespace, embedding, logger)
                conn.commit()
                stats["backfilled"] += 1
                logger.info("[BACKFILLED] id=%s", doc["id"])
            except Exception as e:
                conn.rollback()
                stats["failed"] += 1
                logger.error("[FAILED] id=%s: %s", doc["id"], e)

    except Exception as e:
        logger.error("backfill_failed: %s", e)
        sys.exit(1)
    finally:
        conn.close()

    elapsed = time.time() - start
    logger.info("=== BACKFILL COMPLETE ===")
    logger.info(
        "stats: backfilled=%d failed=%d skipped=%d elapsed=%.1fs",
        stats["backfilled"], stats["failed"], stats["skipped"], elapsed,
    )


if __name__ == "__main__":
    main()