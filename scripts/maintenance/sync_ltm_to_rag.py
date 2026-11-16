#!/usr/bin/env python3
"""
Sync LTM (memories) → RAG (knowledge_documents) TANPA menghapus LTM asli.

Menyalin entri LTM dari namespace tertentu ke knowledge_documents (RAG)
sehingga konten dapat diakses via `knowledge_search` DAN tetap tersedia
via `memory_search` (LTM asli tidak dihapus).

Perbedaan dengan abstraction_layer2_v1.py:
- abstraction_layer2_v1.py MENGHAPUS entri LTM asli setelah di-abstraksi (reclaim tokens).
- Script ini MENYALIN konten mentah ke RAG dan MEMPERTAHANKAN LTM asli.

Embedding menggunakan nomic-embed-text via Ollama (768 dims) — sesuai schema
knowledge_documents.embedding vector(768).

Usage:
    python3 scripts/maintenance/sync_ltm_to_rag.py [--namespace antigravity] [--dry-run]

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
import uuid
from datetime import datetime

import psycopg2
import requests

# ─────────────────────────────────────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────────────────────────────────────
DEFAULT_NAMESPACE = "antigravity"
RAG_NAMESPACE_PREFIX = "abstraction/"  # knowledge_documents namespace grouping
LOG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "storage", "ltm-to-rag-sync.log",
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
    logger = logging.getLogger("sync_ltm_to_rag")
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


def get_ltm_entries(conn, namespace: str, logger: logging.Logger) -> list[dict]:
    """Ambil semua entri LTM dari namespace tertentu."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT key, content, metadata, created_at FROM memories WHERE namespace = %s ORDER BY created_at",
            (namespace,),
        )
        rows = cur.fetchall()
    entries = []
    for key, content, metadata, created_at in rows:
        meta = metadata if isinstance(metadata, dict) else {}
        entries.append({
            "key": key,
            "content": content,
            "metadata": meta,
            "created_at": created_at,
        })
    logger.info("ltm_entries_found: %d (namespace=%s)", len(entries), namespace)
    return entries


def get_existing_rag_keys(conn, namespace: str, logger: logging.Logger) -> set:
    """Ambil source_key yang sudah ada di knowledge_documents untuk namespace ini."""
    rag_namespace = f"{RAG_NAMESPACE_PREFIX}{namespace}"
    with conn.cursor() as cur:
        cur.execute(
            "SELECT metadata->>'source_key' FROM knowledge_documents WHERE namespace = %s",
            (rag_namespace,),
        )
        keys = {r[0] for r in cur.fetchall() if r[0]}
    logger.info("existing_rag_keys: %d (namespace=%s)", len(keys), rag_namespace)
    return keys


def insert_rag_doc(conn, entry: dict, namespace: str, logger: logging.Logger) -> bool:
    """Insert satu entri LTM ke knowledge_documents. Return True jika berhasil."""
    rag_namespace = f"{RAG_NAMESPACE_PREFIX}{namespace}"
    kd_id = f"ltm_sync_{uuid.uuid4().hex[:12]}"
    metadata = {
        "doc_type": "ltm_copy",
        "source_key": entry["key"],
        "source_namespace": namespace,
        "copied_at": datetime.utcnow().isoformat(),
        "title": entry["metadata"].get("title", entry["key"]),
        "summary": entry["metadata"].get("summary", ""),
    }

    embedding = get_embedding(entry["content"], logger)

    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO knowledge_documents (id, content, namespace, metadata, embedding)
            VALUES (%s, %s, %s, %s::jsonb, %s)
            """,
            (kd_id, entry["content"], rag_namespace, json.dumps(metadata), embedding),
        )
    return True


# ─────────────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Sync LTM → RAG tanpa hapus LTM asli")
    parser.add_argument("--namespace", default=DEFAULT_NAMESPACE,
                        help=f"Namespace LTM sumber (default: {DEFAULT_NAMESPACE})")
    parser.add_argument("--dry-run", action="store_true",
                        help="Simulasi tanpa menulis ke database")
    parser.add_argument("--verbose", action="store_true", help="Log detail")
    args = parser.parse_args()

    logger = _setup_logging(verbose=args.verbose)
    start = time.time()

    logger.info("=== LTM → RAG SYNC START ===")
    logger.info("source_namespace: %s | dry_run: %s", args.namespace, args.dry_run)

    try:
        conn = connect(logger)
    except Exception:
        logger.error("aborting — cannot connect to database")
        sys.exit(1)

    stats = {"copied": 0, "skipped": 0, "failed": 0}

    try:
        entries = get_ltm_entries(conn, args.namespace, logger)
        existing_keys = get_existing_rag_keys(conn, args.namespace, logger)

        for entry in entries:
            if entry["key"] in existing_keys:
                stats["skipped"] += 1
                logger.info("[SKIPPED] key=%s (sudah ada di RAG)", entry["key"])
                continue

            if args.dry_run:
                stats["copied"] += 1
                logger.info("[DRY-RUN] would copy key=%s", entry["key"])
                continue

            try:
                insert_rag_doc(conn, entry, args.namespace, logger)
                conn.commit()
                stats["copied"] += 1
                logger.info("[COPIED] key=%s", entry["key"])
            except Exception as e:
                conn.rollback()
                stats["failed"] += 1
                logger.error("[FAILED] key=%s: %s", entry["key"], e)

    except Exception as e:
        logger.error("sync_failed: %s", e)
        sys.exit(1)
    finally:
        conn.close()

    elapsed = time.time() - start
    logger.info("=== SYNC COMPLETE ===")
    logger.info(
        "stats: copied=%d skipped=%d failed=%d elapsed=%.1fs",
        stats["copied"], stats["skipped"], stats["failed"], elapsed,
    )


if __name__ == "__main__":
    main()