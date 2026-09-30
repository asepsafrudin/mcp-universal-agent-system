"""
Memory Server Database Module

SQLite + sqlite-vec with WAL mode for vector embeddings.
"""
import sqlite3
import json
import logging
import os
from pathlib import Path
from typing import Dict, Any, List, Optional
from contextlib import contextmanager

logger = logging.getLogger(__name__)

# Database path
DB_PATH = os.environ.get("MEMORY_DB_PATH", "/home/aseps/MCP/data/memory.sqlite")

# Ensure data directory exists
Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)


def get_connection() -> sqlite3.Connection:
    """Get a database connection with WAL mode and optimizations."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    
    # Enable WAL mode for better concurrency
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute("PRAGMA cache_size=-32768")  # 32MB cache
    conn.execute("PRAGMA temp_store=MEMORY")
    conn.execute("PRAGMA mmap_size=268435456")  # 256MB mmap
    
    return conn


@contextmanager
def db_connection():
    """Context manager for database connections."""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_database() -> None:
    """Initialize database with memories table and vector index."""
    with db_connection() as conn:
        # Create memories table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key TEXT NOT NULL,
                content TEXT NOT NULL,
                metadata TEXT,  -- JSON
                namespace TEXT NOT NULL,
                category TEXT DEFAULT 'general',
                memory_type TEXT DEFAULT 'semantic',
                validation_status TEXT DEFAULT 'pending',
                source_task_id TEXT,
                tags TEXT,  -- JSON array
                importance INTEGER DEFAULT 5,
                summary TEXT,
                project TEXT,
                source TEXT,
                expires_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                embedding BLOB  -- sqlite-vec vector (serialized)
            )
        """)
        
        # Create indexes for common queries
        conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_namespace ON memories(namespace)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_category ON memories(category)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_key ON memories(key)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_created_at ON memories(created_at)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_source_task ON memories(source_task_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_namespace_key ON memories(namespace, key)")
        
        # Create trigger for updated_at
        conn.execute("""
            CREATE TRIGGER IF NOT EXISTS update_memories_timestamp
            AFTER UPDATE ON memories
            BEGIN
                UPDATE memories SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
            END
        """)
        
        logger.info("Database initialized: %s", DB_PATH)


def serialize_embedding(embedding: List[float]) -> bytes:
    """Serialize embedding list to bytes for sqlite-vec."""
    import struct
    return struct.pack(f"{len(embedding)}f", *embedding)


def deserialize_embedding(data: bytes) -> List[float]:
    """Deserialize bytes to embedding list."""
    import struct
    count = len(data) // 4
    return list(struct.unpack(f"{count}f", data))


def save_memory(
    key: str,
    content: str,
    namespace: str,
    metadata: Optional[Dict] = None,
    category: str = "general",
    memory_type: str = "semantic",
    validation_status: str = "pending",
    source_task_id: Optional[str] = None,
    tags: Optional[List[str]] = None,
    importance: int = 5,
    summary: Optional[str] = None,
    project: Optional[str] = None,
    source: Optional[str] = None,
    expires_at: Optional[str] = None,
    embedding: Optional[List[float]] = None
) -> Dict[str, Any]:
    """Save a memory entry."""
    with db_connection() as conn:
        # Check if key exists in namespace
        existing = conn.execute(
            "SELECT id FROM memories WHERE key = ? AND namespace = ?",
            (key, namespace)
        ).fetchone()
        
        embedding_blob = serialize_embedding(embedding) if embedding else None
        
        if existing:
            # Update existing
            conn.execute("""
                UPDATE memories SET
                    content = ?, metadata = ?, category = ?, memory_type = ?,
                    validation_status = ?, source_task_id = ?, tags = ?,
                    importance = ?, summary = ?, project = ?, source = ?,
                    expires_at = ?, embedding = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (
                content, json.dumps(metadata or {}), category, memory_type,
                validation_status, source_task_id, json.dumps(tags or []),
                importance, summary, project, source, expires_at,
                embedding_blob, existing["id"]
            ))
            memory_id = existing["id"]
            action = "updated"
        else:
            # Insert new
            cursor = conn.execute("""
                INSERT INTO memories (
                    key, content, metadata, namespace, category, memory_type,
                    validation_status, source_task_id, tags, importance,
                    summary, project, source, expires_at, embedding
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                key, content, json.dumps(metadata or {}), namespace, category, memory_type,
                validation_status, source_task_id, json.dumps(tags or []),
                importance, summary, project, source, expires_at, embedding_blob
            ))
            memory_id = cursor.lastrowid
            action = "created"
        
        logger.info("Memory %s: id=%d key=%s namespace=%s", action, memory_id, key, namespace)
        
        return {
            "success": True,
            "id": memory_id,
            "key": key,
            "namespace": namespace,
            "action": action
        }


def search_memories(
    query: str,
    namespace: str,
    limit: int = 10,
    offset: int = 0,
    category: Optional[str] = None,
    min_importance: int = 1
) -> Dict[str, Any]:
    """Search memories using keyword matching (semantic search requires sqlite-vec)."""
    with db_connection() as conn:
        # Build query
        sql = """
            SELECT * FROM memories 
            WHERE namespace = ? 
            AND importance >= ?
            AND (content LIKE ? OR key LIKE ? OR summary LIKE ?)
        """
        params = [namespace, min_importance, f"%{query}%", f"%{query}%", f"%{query}%"]
        
        if category:
            sql += " AND category = ?"
            params.append(category)
        
        sql += " ORDER BY importance DESC, created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        
        rows = conn.execute(sql, params).fetchall()
        
        # Get total count
        count_sql = """
            SELECT COUNT(*) FROM memories 
            WHERE namespace = ? 
            AND importance >= ?
            AND (content LIKE ? OR key LIKE ? OR summary LIKE ?)
        """
        count_params = [namespace, min_importance, f"%{query}%", f"%{query}%", f"%{query}%"]
        if category:
            count_sql += " AND category = ?"
            count_params.append(category)
        
        total = conn.execute(count_sql, count_params).fetchone()[0]
        
        results = []
        for row in rows:
            results.append(dict(row))
        
        return {
            "success": True,
            "results": results,
            "total": total,
            "limit": limit,
            "offset": offset
        }


def list_memories(
    namespace: str,
    limit: int = 10,
    offset: int = 0,
    category: Optional[str] = None
) -> Dict[str, Any]:
    """List memories in a namespace."""
    with db_connection() as conn:
        sql = "SELECT * FROM memories WHERE namespace = ?"
        params = [namespace]
        
        if category:
            sql += " AND category = ?"
            params.append(category)
        
        sql += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        
        rows = conn.execute(sql, params).fetchall()
        
        # Get total count
        count_sql = "SELECT COUNT(*) FROM memories WHERE namespace = ?"
        count_params = [namespace]
        if category:
            count_sql += " AND category = ?"
            count_params.append(category)
        
        total = conn.execute(count_sql, count_params).fetchone()[0]
        
        memories = [dict(row) for row in rows]
        
        return {
            "success": True,
            "memories": memories,
            "total": total,
            "limit": limit,
            "offset": offset
        }


def delete_memory(key: str, namespace: str) -> Dict[str, Any]:
    """Delete a memory by key and namespace."""
    with db_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM memories WHERE key = ? AND namespace = ?",
            (key, namespace)
        )
        
        if cursor.rowcount > 0:
            logger.info("Memory deleted: key=%s namespace=%s", key, namespace)
            return {"success": True, "deleted": True, "key": key}
        else:
            return {"success": False, "error": "Memory not found", "key": key}


def quantize_memory(memory_id: int, level: str = "summary") -> Dict[str, Any]:
    """Quantize/compress a memory (placeholder for future implementation)."""
    with db_connection() as conn:
        row = conn.execute(
            "SELECT * FROM memories WHERE id = ?", (memory_id,)
        ).fetchone()
        
        if not row:
            return {"success": False, "error": "Memory not found"}
        
        # TODO: Implement actual quantization logic
        # For now, just mark as quantized
        conn.execute(
            "UPDATE memories SET validation_status = ? WHERE id = ?",
            (f"quantized_{level}", memory_id)
        )
        
        return {
            "success": True,
            "memory_id": memory_id,
            "level": level,
            "note": "Quantization placeholder - needs implementation"
        }


def evaluate_memory(memory_id: int, status: str) -> Dict[str, Any]:
    """Evaluate/validate a memory."""
    valid_statuses = ["pending", "verified", "rejected"]
    if status not in valid_statuses:
        return {"success": False, "error": f"Invalid status. Must be one of: {valid_statuses}"}
    
    with db_connection() as conn:
        cursor = conn.execute(
            "UPDATE memories SET validation_status = ? WHERE id = ?",
            (status, memory_id)
        )
        
        if cursor.rowcount > 0:
            return {"success": True, "memory_id": memory_id, "status": status}
        else:
            return {"success": False, "error": "Memory not found"}


def get_memory_stats(namespace: Optional[str] = None) -> Dict[str, Any]:
    """Get memory statistics."""
    with db_connection() as conn:
        if namespace:
            total = conn.execute(
                "SELECT COUNT(*) FROM memories WHERE namespace = ?", (namespace,)
            ).fetchone()[0]
            
            by_category = dict(conn.execute("""
                SELECT category, COUNT(*) FROM memories 
                WHERE namespace = ? GROUP BY category
            """, (namespace,)).fetchall())
            
            by_status = dict(conn.execute("""
                SELECT validation_status, COUNT(*) FROM memories 
                WHERE namespace = ? GROUP BY validation_status
            """, (namespace,)).fetchall())
        else:
            total = conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
            by_category = dict(conn.execute(
                "SELECT category, COUNT(*) FROM memories GROUP BY category"
            ).fetchall())
            by_status = dict(conn.execute(
                "SELECT validation_status, COUNT(*) FROM memories GROUP BY validation_status"
            ).fetchall())
        
        return {
            "success": True,
            "total": total,
            "by_category": by_category,
            "by_status": by_status
        }