#!/usr/bin/env python3
"""
Backfill Missing Embeddings in memories table.

Generates embeddings using Ollama all-minilm (384 dimensions)
for all records in the `memories` table that have NULL embeddings.

Usage:
    python3 backfill_memory_embeddings.py [--dry-run]
"""

import os
import sys
import json
import requests
import psycopg2
from psycopg2.extras import execute_values

# ── Config ──
DB_CONFIG = {
    "host": os.getenv("POSTGRES_SERVER", "localhost"),
    "port": os.getenv("POSTGRES_PORT", "5433"),
    "database": os.getenv("POSTGRES_DB", "mcp_knowledge"),
    "user": os.getenv("POSTGRES_USER", "mcp_user"),
    "password": os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD"),
}

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
EMBEDDING_MODEL = "all-minilm"  # 384 dimensions, matching memories table schema
BATCH_SIZE = 5  # Small batches to avoid overloading Ollama


def get_embedding(text: str) -> list[float] | None:
***REMOVED***Generate embedding via Ollama API."""
    try:
        # Sanitize text: keep only alphanumeric, basic punctuation, and spaces
        # This prevents any strange unicode or control characters from breaking Ollama's parser.
        import re
        sanitized = re.sub(r'[^a-zA-Z0-9\s.,;:!?#()\'\"-]', '', text)
        truncated = sanitized[:1000] if len(sanitized) > 1000 else sanitized
        
        resp = requests.post(
            f"{OLLAMA_URL}/api/embed",
            json={"model": EMBEDDING_MODEL, "input": truncated},
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        
        # Ollama /api/embed returns {"embeddings": [[...]]}
        embeddings = data.get("embeddings", [])
        if embeddings and len(embeddings) > 0:
            vec = embeddings[0]
            if len(vec) != 384:
                print(f"  ⚠️  Unexpected dimension: {len(vec)} (expected 384)")
                return None
            return vec
        
        # Fallback: older API format
        embedding = data.get("embedding", [])
        if embedding and len(embedding) == 384:
            return embedding
            
        print(f"  ⚠️  Empty embedding returned")
        return None
        
    except Exception as e:
        print(f"  ❌ Embedding error: {e}")
        return None


def main():
    dry_run = "--dry-run" in sys.argv
    
    print("=" * 60)
    print("🧠 Backfill Memory Embeddings")
    print(f"   Model: {EMBEDDING_MODEL} (384d)")
    print(f"   Ollama: {OLLAMA_URL}")
    print(f"   Mode: {'DRY RUN' if dry_run else 'LIVE'}")
    print("=" * 60)
    
    # Verify Ollama is running
    try:
        resp = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        resp.raise_for_status()
        models = [m["name"] for m in resp.json().get("models", [])]
        if not any(EMBEDDING_MODEL in m for m in models):
            print(f"❌ Model '{EMBEDDING_MODEL}' not found in Ollama. Available: {models}")
            print(f"   Run: ollama pull {EMBEDDING_MODEL}")
            sys.exit(1)
        print(f"✅ Ollama connected. Model '{EMBEDDING_MODEL}' available.")
    except Exception as e:
        print(f"❌ Cannot connect to Ollama: {e}")
        sys.exit(1)
    
    # Connect to database
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    
    try:
        # Find records without embeddings
        cur.execute("""
            SELECT id, namespace, key, content 
            FROM memories 
            WHERE embedding IS NULL
            ORDER BY namespace, created_at
    ***REMOVED***)
        rows = cur.fetchall()
        
        total = len(rows)
        print(f"\n📊 Found {total} memories without embeddings\n")
        
        if total == 0:
            print("✅ All memories already have embeddings!")
            return
        
        success = 0
        failed = 0
        
        for i, (mem_id, namespace, key, content) in enumerate(rows, 1):
            preview = content[:50].replace("\n", " ")
            print(f"[{i}/{total}] {namespace}/{key}: {preview}...")
            
            if dry_run:
                print(f"  → [DRY RUN] Would generate embedding")
                success += 1
                continue
            
            # Generate embedding
            vec = get_embedding(content)
            
            if vec is None:
                failed += 1
                continue
            
            # Update database
    ***REMOVED***
                vec_str = "[" + ",".join(str(v) for v in vec) + "]"
                cur.execute(
                    "UPDATE memories SET embedding = %s::vector WHERE id = %s",
                    (vec_str, mem_id)
                )
                conn.commit()
                success += 1
                print(f"  ✅ Embedded ({len(vec)}d)")
            except Exception as e:
                conn.rollback()
                print(f"  ❌ DB update failed: {e}")
                failed += 1
        
        print(f"\n{'=' * 60}")
        print(f"📊 Results:")
        print(f"   Total:   {total}")
        print(f"   Success: {success}")
        print(f"   Failed:  {failed}")
        print(f"{'=' * 60}")
        
        # Verify final coverage
        if not dry_run:
            cur.execute("""
                SELECT 
                    COUNT(*) as total,
                    COUNT(CASE WHEN embedding IS NOT NULL THEN 1 END) as with_emb
                FROM memories
        ***REMOVED***)
            total_all, with_emb = cur.fetchone()
            pct = round(100.0 * with_emb / total_all, 1) if total_all > 0 else 0
            print(f"\n✅ Final coverage: {with_emb}/{total_all} ({pct}%)")
        
    except Exception as e:
        print(f"❌ Fatal error: {e}")
        conn.rollback()
        sys.exit(1)
    finally:
        cur.close()
        conn.close()


if __name__ == "__main__":
    main()
