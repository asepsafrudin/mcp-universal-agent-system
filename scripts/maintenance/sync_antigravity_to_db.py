#!/usr/bin/env python3
"""
Sync Antigravity Knowledge → LTM (PostgreSQL `memories` table, namespace `puu:antigravity:brain`).

Membaca knowledge topic dari filesystem Antigravity:
    ~/.gemini/antigravity/knowledge/<topic>/
        ├── metadata.json          → title, summary, timestamp, references
        ├── timestamps.json        → created, modified, accessed
        └── artifacts/
            └── experience_report.md  → konten utama (disimpan sebagai `content`)

Lalu melakukan UPSERT ke tabel `memories` dengan namespace `puu:antigravity:brain`,
sehingga knowledge Antigravity tersedia untuk dibaca oleh Cline (dan agent lain)
via MCP `memory_search` / `memory_list`.

Fitur:
- De-duplikasi otomatis via UPSERT (namespace, key) — key = nama folder topic.
- Deteksi perubahan via checksum md5 konten + metadata (hanya update jika berubah).
- Hapus entri di DB yang topic foldernya sudah tidak ada di filesystem.
- Embedding via Ollama all-minilm (384 dims); jika gagal, simpan tanpa vector
  (keyword search tetap berfungsi, semantic search tidak).
- Logging ke file `storage/antigravity-sync.log` + stdout.

Usage:
    python3 scripts/maintenance/sync_antigravity_to_db.py [--dry-run]
    python3 scripts/maintenance/sync_antigravity_to_db.py --knowledge-dir /path/to/knowledge

Env vars (di-load dari config/env/.env.core oleh systemd):
    POSTGRES_SERVER, POSTGRES_PORT, POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD
    OLLAMA_URL (default: http://localhost:11434)
"""

import argparse
import hashlib
import json
import logging
import os
import sys
import time
from pathlib import Path

import psycopg2
from psycopg2.extras import Json

# ─────────────────────────────────────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────────────────────────────────────
DEFAULT_KNOWLEDGE_DIR = os.path.expanduser("~/.gemini/antigravity/knowledge")
NAMESPACE = "puu:antigravity:brain"
SOURCE_TAG = "antigravity"
LOG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "storage", "antigravity-sync.log",
)

DB_CONFIG = {
    "host": os.getenv("POSTGRES_SERVER", os.getenv("POSTGRES_HOST", "localhost")),
    "port": os.getenv("POSTGRES_PORT", "5433"),
    "database": os.getenv("POSTGRES_DB", "mcp_knowledge"),
    "user": os.getenv("POSTGRES_USER", "mcp_user"),
    "password": os.getenv("POSTGRES_PASSWORD") or os.getenv("PG_PASSWORD"),
}

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
EMBEDDING_MODEL = "all-minilm"  # 384 dimensions, matches memories table schema


# ─────────────────────────────────────────────────────────────────────────────
# Logging
# ─────────────────────────────────────────────────────────────────────────────
def _setup_logging(verbose: bool = False) -> logging.Logger:
    logger = logging.getLogger("sync_antigravity")
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

    # Console
    ch = logging.StreamHandler(sys.stdout)
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    # File (buffer di memory, flush saat selesai — aman untuk systemd oneshot)
    try:
        Path(LOG_PATH).parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(LOG_PATH, mode="a", encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    except OSError as e:
        logger.warning("cannot_open_log_file: %s", e)

    return logger


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────
def get_embedding(text: str) -> list | None:
    """Generate embedding via Ollama /api/embed. Returns None on failure."""
    try:
        import requests

        # Sanitize: keep alphanumeric, basic punctuation, spaces
        import re

        sanitized = re.sub(r"[^a-zA-Z0-9\s.,;:!?#()'\"\-]", "", text)
        truncated = sanitized[:1000]
        resp = requests.post(
            f"{OLLAMA_URL}/api/embed",
            json={"model": EMBEDDING_MODEL, "input": truncated},
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        embeddings = data.get("embeddings", [])
        if embeddings and len(embeddings) > 0:
            vec = embeddings[0]
            if len(vec) == 384:
                return vec
            logging.getLogger("sync_antigravity").warning(
                "unexpected_embedding_dim: %s (expected 384)", len(vec)
            )
            return None
        # Fallback: older API format {"embedding": [...]}
        embedding = data.get("embedding", [])
        if embedding and len(embedding) == 384:
            return embedding
        return None
    except Exception as e:
        logging.getLogger("sync_antigravity").warning(
            "embedding_failed: %s", e
        )
        return None


def slugify_topic(folder_name: str) -> str:
    """Normalize folder name to a stable memory key (lowercase, underscores)."""
    return folder_name.strip().lower().replace(" ", "_").replace("-", "_")


def read_json(path: Path) -> dict:
    """Read a JSON file safely. Returns {} if missing/invalid."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logging.getLogger("sync_antigravity").warning(
            "json_read_failed: %s (%s)", path, e
        )
        return {}


def compute_checksum(topic_dir: Path, metadata: dict, timestamps: dict, content: str) -> str:
    """Compute md5 over content + metadata to detect changes."""
    payload = json.dumps(
        {"content": content, "metadata": metadata, "timestamps": timestamps},
        sort_keys=True, default=str,
    )
    return hashlib.md5(payload.encode("utf-8")).hexdigest()


# ─────────────────────────────────────────────────────────────────────────────
# Discovery
# ─────────────────────────────────────────────────────────────────────────────
def discover_topics(knowledge_dir: Path, logger: logging.Logger) -> list[dict]:
    """
    Scan knowledge dir for topic folders.

    Returns list of dicts:
        {
            "topic_dir": Path,
            "key": str,
            "metadata": dict,
            "timestamps": dict,
            "content": str,
            "checksum": str,
        }
    """
    topics = []
    if not knowledge_dir.exists():
        logger.error("knowledge_dir_not_found: %s", knowledge_dir)
        return topics

    # Setiap subfolder = satu topic. Lewati file non-folder.
    for entry in sorted(knowledge_dir.iterdir()):
        if not entry.is_dir():
            continue
        # Cari file report di dalam artifacts/ — prioritas experience_report.md,
        # lalu fallback ke file .md pertama lainnya.
        artifacts_dir = entry / "artifacts"
        report_path = None
        if artifacts_dir.exists():
            preferred = artifacts_dir / "experience_report.md"
            if preferred.exists():
                report_path = preferred
            else:
                md_files = sorted(artifacts_dir.glob("*.md"))
                if md_files:
                    report_path = md_files[0]
        if report_path is None:
            logger.debug("skip_no_report: %s", entry.name)
            continue

        metadata = read_json(entry / "metadata.json")
        timestamps = read_json(entry / "timestamps.json")
        try:
            content = report_path.read_text(encoding="utf-8")
        except Exception as e:
            logger.warning("report_read_failed: %s (%s)", entry.name, e)
            continue

        key = metadata.get("key") or slugify_topic(entry.name)
        checksum = compute_checksum(entry, metadata, timestamps, content)

        topics.append({
            "topic_dir": entry,
            "key": key,
            "metadata": metadata,
            "timestamps": timestamps,
            "content": content,
            "checksum": checksum,
        })

    logger.info("discovered_topics: %d", len(topics))
    return topics


# ─────────────────────────────────────────────────────────────────────────────
# Database
# ─────────────────────────────────────────────────────────────────────────────
def connect(logger: logging.Logger):
    """Open a psycopg2 connection using DB_CONFIG."""
    try:
        return psycopg2.connect(**DB_CONFIG)
    except Exception as e:
        logger.error("db_connect_failed: %s", e)
        raise


def build_metadata(topic: dict, checksum: str) -> dict:
    """Merge topic metadata + timestamps into the memory metadata dict."""
    meta = dict(topic["metadata"])  # copy
    meta["source"] = SOURCE_TAG
    meta["knowledge_topic"] = topic["key"]
    meta["checksum"] = checksum
    if topic["timestamps"].get("modified"):
        meta["modified_at"] = topic["timestamps"]["modified"]
    if topic["timestamps"].get("created"):
        meta.setdefault("timestamp", topic["timestamps"]["created"])
    return meta


def upsert_topic(cur, topic: dict, logger: logging.Logger) -> str:
    """Upsert a single topic into memories table. Returns 'inserted'|'updated'|'skipped'."""
    key = topic["key"]
    content = topic["content"]
    checksum = topic["checksum"]
    metadata = build_metadata(topic, checksum)

    # Check existing checksum to skip unchanged
    cur.execute(
        "SELECT metadata FROM memories WHERE namespace = %s AND key = %s",
        (NAMESPACE, key),
    )
    row = cur.fetchone()
    if row:
        existing_meta = row[0] if isinstance(row[0], dict) else {}
        if existing_meta.get("checksum") == checksum:
            return "skipped"

    # Generate embedding (best-effort; None di-handle oleh psycopg2 sebagai NULL)
    embedding = get_embedding(content)

    cur.execute(
        """
        INSERT INTO memories (namespace, key, content, metadata, embedding)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (namespace, key) DO UPDATE SET
            content = EXCLUDED.content,
            metadata = EXCLUDED.metadata,
            embedding = EXCLUDED.embedding,
            created_at = CURRENT_TIMESTAMP
        """,
        (NAMESPACE, key, content, Json(metadata), embedding),
    )
    return "updated" if row else "inserted"


def delete_stale(cur, active_keys: set, logger: logging.Logger) -> int:
    """Delete memories in namespace whose key is no longer in filesystem."""
    cur.execute(
        "SELECT key FROM memories WHERE namespace = %s",
        (NAMESPACE,),
    )
    db_keys = {r[0] for r in cur.fetchall()}
    stale = db_keys - active_keys
    for key in stale:
        cur.execute(
            "DELETE FROM memories WHERE namespace = %s AND key = %s",
            (NAMESPACE, key),
        )
        logger.info("deleted_stale: %s", key)
    return len(stale)


# ─────────────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Sync Antigravity knowledge to LTM")
    parser.add_argument("--knowledge-dir", default=DEFAULT_KNOWLEDGE_DIR,
                        help=f"Path ke folder knowledge Antigravity (default: {DEFAULT_KNOWLEDGE_DIR})")
    parser.add_argument("--dry-run", action="store_true",
                        help="Simulasi tanpa menulis ke database")
    parser.add_argument("--verbose", action="store_true", help="Log detail")
    args = parser.parse_args()

    logger = _setup_logging(verbose=args.verbose)
    start = time.time()

    knowledge_dir = Path(args.knowledge_dir).expanduser().resolve()
    logger.info("=== ANTIGRAVITY → LTM SYNC START ===")
    logger.info("knowledge_dir: %s", knowledge_dir)
    logger.info("namespace: %s | dry_run: %s", NAMESPACE, args.dry_run)

    topics = discover_topics(knowledge_dir, logger)
    if not topics:
        logger.warning("no_topics_found — nothing to sync")
        return

    # Koneksi DB
    try:
        conn = connect(logger)
    except Exception:
        logger.error("aborting — cannot connect to database")
        sys.exit(1)

    stats = {"inserted": 0, "updated": 0, "skipped": 0, "deleted": 0}

    try:
        with conn.cursor() as cur:
            # S3-1: RLS memori — namespace sesi untuk upsert/hapus.
            cur.execute("SET app.namespace = %s", (NAMESPACE,))
            active_keys = set()
            for topic in topics:
                active_keys.add(topic["key"])
                if args.dry_run:
                    logger.info("[DRY-RUN] would upsert key=%s", topic["key"])
                    stats["skipped"] += 1
                    continue
                result = upsert_topic(cur, topic, logger)
                stats[result] = stats.get(result, 0) + 1
                logger.info("[%s] key=%s", result.upper(), topic["key"])

            if not args.dry_run:
                stats["deleted"] = delete_stale(cur, active_keys, logger)
                conn.commit()
    except Exception as e:
        conn.rollback()
        logger.error("sync_failed: %s", e)
        sys.exit(1)
    finally:
        conn.close()

    elapsed = time.time() - start
    logger.info("=== SYNC COMPLETE ===")
    logger.info(
        "stats: inserted=%d updated=%d skipped=%d deleted=%d elapsed=%.1fs",
        stats["inserted"], stats["updated"], stats["skipped"], stats["deleted"], elapsed,
    )


if __name__ == "__main__":
    main()