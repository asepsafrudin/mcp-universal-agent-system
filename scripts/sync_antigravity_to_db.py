#!/usr/bin/env python3
"""
Level 1 — Sync Antigravity Knowledge → PostgreSQL

Membaca semua knowledge topics dari ~/.gemini/antigravity/knowledge/
dan menulisnya ke tabel `memories` di database PostgreSQL (namespace: 'antigravity')
agar bisa di-search via MCP tools (memory_search).

Run:
    python3 sync_antigravity_to_db.py

Requirements:
    - PostgreSQL connection via .env vars (POSTGRES_*)
    - psycopg (psycopg 3)
"""

import sys
import os
import json
import logging
from pathlib import Path

# ── Path setup ──────────────────────────────────────────────────────────────
# Tambahkan core/mcp-unified ke path agar bisa import memory.longterm
CORE_DIR = Path(__file__).resolve().parent.parent / "core" / "mcp-unified"
sys.path.insert(0, str(CORE_DIR))

# Load .env dari root project
ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
if ENV_PATH.exists():
    with open(ENV_PATH) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("sync-antigravity")

# ── Konfigurasi path ────────────────────────────────────────────────────────
ANTIGRAVITY_KNOWLEDGE = Path.home() / ".gemini" / "antigravity" / "knowledge"
NAMESPACE = "antigravity"


def collect_knowledge_entries() -> list[dict]:
***REMOVED***
    Membaca semua folder knowledge dari antigravity.

    Setiap folder berisi:
        - timestamps.json  → created, modified
        - metadata.json    → optional metadata
        - artifacts/experience_report.md  → konten utama

    Returns:
        List of dict: {key, content, metadata, created_at}
***REMOVED***
    entries = []

    if not ANTIGRAVITY_KNOWLEDGE.exists():
        logger.warning(f"Path antigravity knowledge tidak ditemukan: {ANTIGRAVITY_KNOWLEDGE}")
        return entries

    for folder in sorted(ANTIGRAVITY_KNOWLEDGE.iterdir()):
        if not folder.is_dir() or folder.name.startswith("."):
            continue

        key = folder.name
        logger.info(f"Membaca: {key}")

        # Baca timestamps
        created_at = None
        modified_at = None
        ts_path = folder / "timestamps.json"
        if ts_path.exists():
    ***REMOVED***
                ts = json.loads(ts_path.read_text())
                created_at = ts.get("created", "")
                modified_at = ts.get("modified", "")
            except (json.JSONDecodeError, Exception) as e:
                logger.warning(f"  Gagal parse timestamps.json: {e}")

        # Baca metadata
        metadata = {}
        meta_path = folder / "metadata.json"
        if meta_path.exists():
    ***REMOVED***
                metadata = json.loads(meta_path.read_text())
            except (json.JSONDecodeError, Exception) as e:
                logger.warning(f"  Gagal parse metadata.json: {e}")

        metadata["source"] = "antigravity"
        metadata["knowledge_topic"] = key
        if modified_at:
            metadata["modified_at"] = modified_at

        # Baca konten (experience_report.md) + file lain
        content_parts = []

        artifacts_dir = folder / "artifacts"
        if artifacts_dir.exists():
            for artifact_file in sorted(artifacts_dir.iterdir()):
                if artifact_file.is_file() and not artifact_file.name.startswith("."):
            ***REMOVED***
                        text = artifact_file.read_text(encoding="utf-8", errors="replace")
                        if text.strip():
                            content_parts.append(f"=== {artifact_file.name} ===\n{text.strip()}")
                    except Exception as e:
                        logger.warning(f"  Gagal baca {artifact_file.name}: {e}")

        # Juga baca file lain di root folder (metadata.json, timestamps.json sudah)
        for f in folder.iterdir():
            if f.is_file() and f.suffix in (".md", ".txt", ".json", ".yaml", ".yml"):
                if f.name in ("timestamps.json", "metadata.json"):
                    continue
                if f.name not in content_parts:  # hindari duplikasi
            ***REMOVED***
                        text = f.read_text(encoding="utf-8", errors="replace")
                        if text.strip():
                            content_parts.append(f"=== {f.name} ===\n{text.strip()}")
                    except Exception as e:
                        logger.warning(f"  Gagal baca {f.name}: {e}")

        content = "\n\n".join(content_parts) if content_parts else f"(Knowledge topic: {key})"

        entries.append({
            "key": key,
            "content": content,
            "metadata": json.dumps(metadata),
            "created_at": created_at,
        })

    return entries


async def sync_to_postgres(entries: list[dict]):
***REMOVED***
    Menulis entries ke PostgreSQL via memory.longterm.
***REMOVED***
    try:
        from memory.longterm import ensure_pool_open, pool
        from memory.longterm import initialize_db
    except ImportError as e:
        logger.error(f"Gagal import memory.longterm: {e}")
        logger.error("Pastikan PYTHONPATH=/home/aseps/MCP/core/mcp-unified")
        return False

    try:
        # Inisialisasi pool & schema
        await initialize_db()
        logger.info("Database pool & schema siap")

        success_count = 0
        fail_count = 0

        async with pool.connection() as conn:
            async with conn.cursor() as cur:
                for entry in entries:
            ***REMOVED***
                        # Upsert — insert atau update jika key sudah ada
                        await cur.execute("""
                        INSERT INTO memories (namespace, key, content, metadata)
                        VALUES (%s, %s, %s, %s::jsonb)
                        ON CONFLICT (namespace, key) DO UPDATE SET
                            content = EXCLUDED.content,
                            metadata = memories.metadata || EXCLUDED.metadata,
                            created_at = LEAST(memories.created_at, EXCLUDED.created_at)
                    ***REMOVED***, (
                            NAMESPACE,
                            entry["key"],
                            entry["content"],
                            entry["metadata"],
                        ))
                        success_count += 1
                    except Exception as e:
                        logger.error(f"  Gagal sync {entry['key']}: {e}")
                        fail_count += 1

        logger.info(f"Sync selesai: {success_count} success, {fail_count} failed")
        return True

    except Exception as e:
        logger.error(f"Sync gagal total: {e}")
        return False


def main():
    logger.info("=" * 60)
    logger.info("Sync Antigravity Knowledge → PostgreSQL (Level 1)")
    logger.info(f"Sumber: {ANTIGRAVITY_KNOWLEDGE}")
    logger.info(f"Namespace: {NAMESPACE}")
    logger.info("=" * 60)

    # Kumpulkan entries
    entries = collect_knowledge_entries()
    logger.info(f"Ditemukan {len(entries)} knowledge topic(s)")

    if not entries:
        logger.warning("Tidak ada data untuk di-sync.")
        return

    # Tampilkan preview
    for e in entries:
        content_preview = e["content"][:80].replace("\n", " ")
        logger.info(f"  [{e['key']}] {content_preview}...")

    # Sync ke PostgreSQL
    import asyncio
    success = asyncio.run(sync_to_postgres(entries))

    if success:
        logger.info("✅ Sync berhasil! Gunakan memory_search(namespace='antigravity') untuk mencari.")
    else:
        logger.error("❌ Sync gagal.")
        sys.exit(1)


if __name__ == "__main__":
    main()