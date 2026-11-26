#!/usr/bin/env python3
"""
Sync Antigravity Brain → LTM (PostgreSQL `memories` table, namespace `puu:antigravity:brain`).

Membaca folder percakapan dari Antigravity IDE:
    ~/.gemini/antigravity-ide/brain/<conversation_id>/
        ├── task.md                    → judul, status, ringkasan tugas
        ├── implementation_plan.md     → rencana kerja
        ├── task.md.metadata.json      → metadata (judul, timestamp)
        └── .system_generated/
            ├── logs/transcript.jsonl  → transcript percakapan (untuk ekstrak keputusan)
            └── tasks/task-*.log       → log eksekusi perintah

Lalu melakukan UPSERT ke tabel `memories` dengan namespace `puu:antigravity:brain`,
sehingga riwayat percakapan Antigravity tersedia untuk dibaca oleh Cline (dan agent lain)
via MCP `memory_search` / `memory_list`.

Fitur:
- De-duplikasi otomatis via UPSERT (namespace, key) — key = conversation_id.
- Deteksi perubahan via checksum md5 konten + metadata (hanya update jika berubah).
- Hapus entri di DB yang folder percakapannya sudah tidak ada di filesystem.
- Embedding via Ollama all-minilm (384 dims); jika gagal, simpan tanpa vector
  (keyword search tetap berfungsi, semantic search tidak).
- Logging ke file `storage/antigravity-brain-sync.log` + stdout.

Usage:
    python3 scripts/maintenance/sync_antigravity_brain_to_db.py [--dry-run]
    python3 scripts/maintenance/sync_antigravity_brain_to_db.py --force
    python3 scripts/maintenance/sync_antigravity_brain_to_db.py --brain-dir /path/to/brain

Env vars (di-load dari config/env/.env.core oleh systemd):
    POSTGRES_SERVER, POSTGRES_PORT, POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD
    OLLAMA_URL (default: http://localhost:11434)
"""

import argparse
import hashlib
import json
import logging
import os
import re
import sys
import time
from pathlib import Path

import psycopg2
from psycopg2.extras import Json

# ─────────────────────────────────────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────────────────────────────────────
DEFAULT_BRAIN_DIR = os.path.expanduser("~/.gemini/antigravity-ide/brain")
NAMESPACE = "puu:antigravity:brain"
SOURCE_TAG = "antigravity_brain"
LOG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "storage", "antigravity-brain-sync.log",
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

# Batas ukuran transcript yang diproses (dalam bytes) — hindari file raksasa
MAX_TRANSCRIPT_BYTES = 2 * 1024 * 1024  # 2 MB


# ─────────────────────────────────────────────────────────────────────────────
# Logging
# ─────────────────────────────────────────────────────────────────────────────
def _setup_logging(verbose: bool = False) -> logging.Logger:
    logger = logging.getLogger("sync_antigravity_brain")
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
            logging.getLogger("sync_antigravity_brain").warning(
                "unexpected_embedding_dim: %s (expected 384)", len(vec)
            )
            return None
        # Fallback: older API format {"embedding": [...]}
        embedding = data.get("embedding", [])
        if embedding and len(embedding) == 384:
            return embedding
        return None
    except Exception as e:
        logging.getLogger("sync_antigravity_brain").warning(
            "embedding_failed: %s", e
        )
        return None


def read_text(path: Path, required: bool = True) -> str:
    """Read a text file safely. Returns '' if missing/unreadable.

    Args:
        path: File path.
        required: If False, missing file is normal (log at DEBUG not WARNING).
    """
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        if required:
            logging.getLogger("sync_antigravity_brain").warning(
                "text_not_found: %s", path
            )
        else:
            logging.getLogger("sync_antigravity_brain").debug(
                "text_not_found (optional): %s", path
            )
        return ""
    except Exception as e:
        logging.getLogger("sync_antigravity_brain").warning(
            "text_read_failed: %s (%s)", path, e
        )
        return ""


def read_json(path: Path, required: bool = True) -> dict:
    """Read a JSON file safely. Returns {} if missing/invalid.

    Args:
        path: File path.
        required: If False, missing file is normal (log at DEBUG not WARNING).
    """
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        if required:
            logging.getLogger("sync_antigravity_brain").warning(
                "json_not_found: %s", path
            )
        else:
            logging.getLogger("sync_antigravity_brain").debug(
                "json_not_found (optional): %s", path
            )
        return {}
    except Exception as e:
        logging.getLogger("sync_antigravity_brain").warning(
            "json_read_failed: %s (%s)", path, e
        )
        return {}


def compute_checksum(content: str, metadata: dict) -> str:
    """Compute md5 over content + metadata to detect changes."""
    payload = json.dumps(
        {"content": content, "metadata": metadata},
        sort_keys=True, default=str,
    )
    return hashlib.md5(payload.encode("utf-8")).hexdigest()


# ─────────────────────────────────────────────────────────────────────────────
# Transcript Parsing
# ─────────────────────────────────────────────────────────────────────────────
def extract_transcript_summary(transcript_path: Path, logger: logging.Logger) -> dict:
    """
    Parse transcript.jsonl untuk mengekstrak ringkasan percakapan.

    Returns dict:
        {
            "user_requests": [str, ...],   # daftar permintaan user (USER_INPUT)
            "key_decisions": [str, ...],    # ringkasan keputusan (dari MODEL_RESPONSE)
            "files_touched": [str, ...],    # file yang disentuh (dari tool_calls)
            "conversation_count": int,      # jumlah step
        }
    """
    result = {
        "user_requests": [],
        "key_decisions": [],
        "files_touched": [],
        "conversation_count": 0,
    }

    if not transcript_path.exists():
        return result

    # Skip file terlalu besar
    try:
        if transcript_path.stat().st_size > MAX_TRANSCRIPT_BYTES:
            logger.debug("transcript_too_large: %s", transcript_path.name)
            return result
    except OSError:
        return result

    seen_files = set()
    try:
        with open(transcript_path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue

                result["conversation_count"] += 1
                source = entry.get("source", "")
                etype = entry.get("type", "")
                content = entry.get("content", "")

                # 1. User requests (USER_INPUT)
                if source == "USER_EXPLICIT" and etype == "USER_INPUT":
                    # Ekstrak teks dari <USER_REQUEST>...</USER_REQUEST>
                    m = re.search(r"<USER_REQUEST>(.*?)</USER_REQUEST>", content, re.DOTALL)
                    if m:
                        req = m.group(1).strip()
                        # Ambil 300 karakter pertama saja
                        if len(req) > 300:
                            req = req[:300] + "..."
                        if req and req not in result["user_requests"]:
                            result["user_requests"].append(req)

                # 2. Key decisions (dari MODEL_RESPONSE yang punya content panjang)
                elif source == "MODEL" and etype in ("PLANNER_RESPONSE", "MODEL_RESPONSE"):
                    # Ambil content yang bukan tool_calls (teks jawaban model)
                    if content and len(content) > 50 and not content.startswith("{"):
                        # Ambil 500 karakter pertama sebagai ringkasan keputusan
                        snippet = content.strip()[:500]
                        if snippet and snippet not in result["key_decisions"]:
                            result["key_decisions"].append(snippet)

                # 3. Files touched (dari tool_calls)
                tool_calls = entry.get("tool_calls", [])
                if tool_calls:
                    for tc in tool_calls:
                        args = tc.get("args", {})
                        # Cari path file di args
                        for key in ("AbsolutePath", "FilePath", "SearchPath", "DirectoryPath"):
                            val = args.get(key, "")
                            if val and val not in seen_files:
                                seen_files.add(val)
                                result["files_touched"].append(val)
    except Exception as e:
        logger.warning("transcript_parse_failed: %s (%s)", transcript_path.name, e)

    # Batasi jumlah item agar tidak terlalu besar
    result["user_requests"] = result["user_requests"][:10]
    result["key_decisions"] = result["key_decisions"][:5]
    result["files_touched"] = result["files_touched"][:20]

    return result


# ─────────────────────────────────────────────────────────────────────────────
# Discovery
# ─────────────────────────────────────────────────────────────────────────────
def discover_conversations(brain_dir: Path, logger: logging.Logger) -> list[dict]:
    """
    Scan brain dir untuk folder percakapan.

    Returns list of dicts:
        {
            "conversation_dir": Path,
            "conversation_id": str,
            "key": str,
            "metadata": dict,
            "content": str,
            "checksum": str,
        }
    """
    conversations = []
    if not brain_dir.exists():
        logger.error("brain_dir_not_found: %s", brain_dir)
        return conversations

    # Setiap subfolder = satu percakapan. Lewati file non-folder.
    for entry in sorted(brain_dir.iterdir()):
        if not entry.is_dir():
            continue

        conversation_id = entry.name
        # Validasi: folder harus berisi task.md atau .system_generated
        task_md = entry / "task.md"
        impl_plan = entry / "implementation_plan.md"
        sys_gen = entry / ".system_generated"

        if not task_md.exists() and not impl_plan.exists() and not sys_gen.exists():
            logger.debug("skip_not_conversation: %s", conversation_id)
            continue

        # ── 1. Metadata ──
        metadata = {}
        task_meta = read_json(entry / "task.md.metadata.json", required=False)
        if task_meta:
            metadata.update(task_meta)
        impl_meta = read_json(entry / "implementation_plan.md.metadata.json", required=False)
        if impl_meta:
            metadata.update(impl_meta)

        # ── 2. Konten utama (ringkasan terstruktur) ──
        parts = []

        # 2a. Task.md — judul & status
        task_content = read_text(task_md, required=False)
        if task_content:
            parts.append("## TASK\n" + task_content.strip())

        # 2b. Implementation plan — rencana kerja
        impl_content = read_text(impl_plan, required=False)
        if impl_content:
            # Batasi ke 3000 karakter pertama
            parts.append("## IMPLEMENTATION PLAN\n" + impl_content.strip()[:3000])

        # 2c. Transcript summary — keputusan & file yang disentuh
        transcript_path = sys_gen / "logs" / "transcript.jsonl"
        transcript_summary = extract_transcript_summary(transcript_path, logger)
        if transcript_summary["user_requests"]:
            parts.append("## USER REQUESTS\n" + "\n".join(
                f"- {r}" for r in transcript_summary["user_requests"]
            ))
        if transcript_summary["key_decisions"]:
            parts.append("## KEY DECISIONS\n" + "\n".join(
                f"- {d}" for d in transcript_summary["key_decisions"]
            ))
        if transcript_summary["files_touched"]:
            parts.append("## FILES TOUCHED\n" + "\n".join(
                f"- {f}" for f in transcript_summary["files_touched"]
            ))

        content = "\n\n".join(parts)
        if not content.strip():
            logger.debug("skip_empty_content: %s", conversation_id)
            continue

        # ── 3. Metadata tambahan ──
        metadata.setdefault("conversation_id", conversation_id)
        metadata.setdefault("source", SOURCE_TAG)
        metadata.setdefault("title", task_meta.get("title") or f"Conversation {conversation_id[:8]}")
        metadata.setdefault("conversation_count", transcript_summary["conversation_count"])
        metadata.setdefault("user_requests_count", len(transcript_summary["user_requests"]))
        metadata.setdefault("files_touched_count", len(transcript_summary["files_touched"]))

        # ── 4. Checksum ──
        checksum = compute_checksum(content, metadata)

        conversations.append({
            "conversation_dir": entry,
            "conversation_id": conversation_id,
            "key": conversation_id,
            "metadata": metadata,
            "content": content,
            "checksum": checksum,
        })

    logger.info("discovered_conversations: %d", len(conversations))
    return conversations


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


def build_metadata(conversation: dict, checksum: str) -> dict:
    """Merge conversation metadata into the memory metadata dict."""
    meta = dict(conversation["metadata"])  # copy
    meta["source"] = SOURCE_TAG
    meta["conversation_id"] = conversation["conversation_id"]
    meta["checksum"] = checksum
    return meta


def upsert_conversation(cur, conversation: dict, logger: logging.Logger, force: bool = False) -> str:
    """Upsert a single conversation into memories table. Returns 'inserted'|'updated'|'skipped'."""
    key = conversation["key"]
    content = conversation["content"]
    checksum = conversation["checksum"]
    metadata = build_metadata(conversation, checksum)

    # Check existing checksum to skip unchanged
    cur.execute(
        "SELECT metadata FROM memories WHERE namespace = %s AND key = %s",
        (NAMESPACE, key),
    )
    row = cur.fetchone()
    if row and not force:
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
    parser = argparse.ArgumentParser(description="Sync Antigravity brain to LTM")
    parser.add_argument("--brain-dir", default=DEFAULT_BRAIN_DIR,
                        help=f"Path ke folder brain Antigravity (default: {DEFAULT_BRAIN_DIR})")
    parser.add_argument("--dry-run", action="store_true",
                        help="Simulasi tanpa menulis ke database")
    parser.add_argument("--force", action="store_true",
                        help="Paksa re-sync semua percakapan (abaikan checksum)")
    parser.add_argument("--verbose", action="store_true", help="Log detail")
    args = parser.parse_args()

    logger = _setup_logging(verbose=args.verbose)
    start = time.time()

    brain_dir = Path(args.brain_dir).expanduser().resolve()
    logger.info("=== ANTIGRAVITY BRAIN → LTM SYNC START ===")
    logger.info("brain_dir: %s", brain_dir)
    logger.info("namespace: %s | dry_run: %s | force: %s", NAMESPACE, args.dry_run, args.force)

    conversations = discover_conversations(brain_dir, logger)
    if not conversations:
        logger.warning("no_conversations_found — nothing to sync")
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
            for conversation in conversations:
                active_keys.add(conversation["key"])
                if args.dry_run:
                    logger.info("[DRY-RUN] would upsert key=%s", conversation["key"])
                    stats["skipped"] += 1
                    continue
                result = upsert_conversation(cur, conversation, logger, force=args.force)
                stats[result] = stats.get(result, 0) + 1
                logger.info("[%s] key=%s", result.upper(), conversation["key"])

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