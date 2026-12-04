"""Memory operations for the canonical MemForge SQLite v2 database."""
from __future__ import annotations

import base64
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import sqlite3
from typing import Any, Dict, Iterator, List, Optional
import uuid

from servers.memory import namespace as memory_namespace
from servers.paths import REPO_ROOT_STR

logger = logging.getLogger(__name__)

DB_PATH = os.environ.get(
    "MEMORY_DB_PATH",
    f"{REPO_ROOT_STR}/storage/admin_data/memory_v2.db",
)

# Direktori induk wajib ada sebelum SQLite membuka berkas (pola sama dengan
# servers/knowledge & servers/skills). Tanpa ini server gagal start di runner
# CI yang bersih (TASK-349 Fase B).
Path(DB_PATH).expanduser().parent.mkdir(parents=True, exist_ok=True)

_REQUIRED_COLUMNS = {
    "id",
    "namespace",
    "content",
    "summary",
    "category",
    "tags",
    "importance",
    "access_count",
    "quant_level",
    "memory_type",
    "validation_status",
    "source_task_id",
    "is_archived",
    "source",
    "project",
    "created_at",
    "updated_at",
    "expires_at",
}
_REQUIRED_FTS_COLUMNS = {
    "memory_id",
    "namespace",
    "content",
    "summary",
    "category",
    "tags",
}
_KEY_TAG_PREFIX = "__mcp_legacy_key__:"
_METADATA_TAG_PREFIX = "__mcp_legacy_metadata__:"
_VALIDATION_STATUSES = {"pending", "verified", "rejected"}
_QUANTIZATION_LEVELS = {"summary", "compressed"}


def get_connection() -> sqlite3.Connection:
    """Open the configured database without changing its persistent journal mode."""
    conn = sqlite3.connect(DB_PATH, timeout=5)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute("PRAGMA cache_size=-32768")
    conn.execute("PRAGMA temp_store=MEMORY")
    conn.execute("PRAGMA mmap_size=268435456")
    return conn


@contextmanager
def db_connection() -> Iterator[sqlite3.Connection]:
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
    """Validate the existing v2 schema; never create or migrate database objects."""
    path = Path(DB_PATH)
    if not path.is_file():
        raise FileNotFoundError(f"MemForge v2 database not found: {path}")

    with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as conn:
        rows = conn.execute("PRAGMA table_info(memories)").fetchall()
        columns = {row[1] for row in rows}
        fts_rows = conn.execute("PRAGMA table_info(memory_fts)").fetchall()
        fts_columns = {row[1] for row in fts_rows}

    if not columns:
        raise RuntimeError(f"MemForge v2 table 'memories' is missing in {path}")
    missing = _REQUIRED_COLUMNS - columns
    if missing:
        raise RuntimeError(
            f"MemForge v2 schema mismatch in {path}; missing columns: "
            f"{', '.join(sorted(missing))}"
        )
    id_type = next(row[2].upper() for row in rows if row[1] == "id")
    if id_type != "TEXT":
        raise RuntimeError(
            f"MemForge v2 schema mismatch in {path}; memories.id must be TEXT, "
            f"found {id_type or 'untyped'}"
        )
    missing_fts = _REQUIRED_FTS_COLUMNS - fts_columns
    if missing_fts:
        raise RuntimeError(
            f"MemForge v2 schema mismatch in {path}; memory_fts missing columns: "
            f"{', '.join(sorted(missing_fts))}"
        )
    logger.info("Validated existing MemForge v2 database: %s", path)


def _validate_namespace(
    namespace: str,
    *,
    write: bool = False,
    principal: str | None = None,
) -> str:
    """Validasi namespace kanonik + otorisasi principal (S2-1/S2-4).

    ``write=True`` mewajibkan konvensi resmi (``puu:*``, ``ghs:*``, ``shared_*``).
    Bila ``principal`` diberikan, akses lintas-namespace ditolak kecuali
    ``shared_*`` untuk baca.
    """
    clean = (
        memory_namespace.validate_write(namespace)
        if write
        else memory_namespace.validate_read(namespace)
    )
    if principal is not None and not memory_namespace.allows(
        principal, clean, write=write
    ):
        raise ValueError(
            f"NAMESPACE_FORBIDDEN: principal '{principal}' tidak berhak "
            f"{'menulis' if write else 'membaca'} namespace '{clean}'"
        )
    return clean


def _legacy_id(key: str, namespace: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"mcp-memory:{namespace}:{key}"))


def _encode_tag(prefix: str, value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return prefix + base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _decode_tag(prefix: str, value: str) -> Any:
    encoded = value[len(prefix):]
    encoded += "=" * (-len(encoded) % 4)
    return json.loads(base64.urlsafe_b64decode(encoded).decode("utf-8"))


def _serialize_tags(
    tags: Optional[List[str]], key: str, metadata: Optional[Dict[str, Any]]
) -> str:
    stored = [tag for tag in (tags or []) if isinstance(tag, str)]
    stored.extend((_encode_tag(_KEY_TAG_PREFIX, key),))
    if metadata:
        stored.append(_encode_tag(_METADATA_TAG_PREFIX, metadata))
    return json.dumps(stored, ensure_ascii=False)


def _memory_from_row(row: sqlite3.Row) -> Dict[str, Any]:
    memory = dict(row)
    try:
        stored_tags = json.loads(memory.get("tags") or "[]")
    except (TypeError, json.JSONDecodeError):
        stored_tags = []

    tags: List[str] = []
    for tag in stored_tags if isinstance(stored_tags, list) else []:
        if not isinstance(tag, str):
            continue
        if tag.startswith(_KEY_TAG_PREFIX):
            memory["key"] = _decode_tag(_KEY_TAG_PREFIX, tag)
        elif tag.startswith(_METADATA_TAG_PREFIX):
            memory["metadata"] = _decode_tag(_METADATA_TAG_PREFIX, tag)
        else:
            tags.append(tag)
    memory["tags"] = tags
    memory.setdefault("key", None)
    memory.setdefault("metadata", {})
    return memory


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _visible_memory_filter() -> str:
    return "(is_archived = 0 AND (expires_at IS NULL OR julianday(expires_at) IS NULL OR julianday(expires_at) > julianday('now')))"


def _update_fts(
    conn: sqlite3.Connection,
    memory_id: str,
    namespace: str,
    content: str,
    summary: Optional[str],
    category: str,
    tags: str,
) -> None:
    conn.execute("DELETE FROM memory_fts WHERE memory_id = ?", (memory_id,))
    conn.execute(
        """
        INSERT INTO memory_fts (memory_id, namespace, content, summary, category, tags)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (memory_id, namespace, content, summary or "", category, tags),
    )


def save_memory(
    key: str,
    content: str,
    namespace: str,
    metadata: Optional[Dict[str, Any]] = None,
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
    embedding: Optional[List[float]] = None,
    principal: str | None = None,
) -> Dict[str, Any]:
    """Create or update a memory using the legacy tool contract over v2 columns."""
    namespace = _validate_namespace(namespace, write=True, principal=principal)
    if not key or not content:
        raise ValueError("key dan content wajib diisi")
    if not 1 <= importance <= 10:
        raise ValueError("importance harus di antara 1 dan 10")
    if validation_status not in _VALIDATION_STATUSES:
        raise ValueError(f"validation_status harus salah satu dari {sorted(_VALIDATION_STATUSES)}")
    if embedding is not None:
        raise ValueError(
            "embedding manual tidak didukung; gunakan jalur MemForge v2 yang menghasilkan embedding"
        )

    memory_id = _legacy_id(key, namespace)
    timestamp = _now_iso()
    encoded_tags = _serialize_tags(tags, key, metadata)
    with db_connection() as conn:
        existing = conn.execute(
            "SELECT id FROM memories WHERE id = ? AND namespace = ?",
            (memory_id, namespace),
        ).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE memories SET
                    content = ?, summary = ?, category = ?, tags = ?, importance = ?,
                    quant_level = 'raw', memory_type = ?, validation_status = ?,
                    source_task_id = ?, is_archived = 0, source = ?, project = ?,
                    updated_at = ?, expires_at = ?
                WHERE id = ? AND namespace = ?
                """,
                (
                    content, summary or key, category, encoded_tags, importance,
                    memory_type, validation_status, source_task_id, source, project,
                    timestamp, expires_at, memory_id, namespace,
                ),
            )
            action = "updated"
        else:
            conn.execute(
                """
                INSERT INTO memories (
                    id, namespace, content, summary, category, tags, importance,
                    access_count, quant_level, memory_type, validation_status,
                    source_task_id, is_archived, source, project, created_at,
                    updated_at, expires_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, 'raw', ?, ?, ?, 0, ?, ?, ?, ?, ?)
                """,
                (
                    memory_id, namespace, content, summary or key, category,
                    encoded_tags, importance, memory_type, validation_status,
                    source_task_id, source, project, timestamp, timestamp, expires_at,
                ),
            )
            action = "created"
        _update_fts(
            conn,
            memory_id,
            namespace,
            content,
            summary or key,
            category,
            encoded_tags,
        )

    logger.info("Memory %s: id=%s namespace=%s", action, memory_id, namespace)
    return {
        "success": True,
        "id": memory_id,
        "key": key,
        "namespace": namespace,
        "action": action,
    }


def search_memories(
    query: str,
    namespace: str,
    limit: int = 10,
    offset: int = 0,
    category: Optional[str] = None,
    min_importance: int = 1,
    principal: str | None = None,
) -> Dict[str, Any]:
    """Search active memories by text in the selected namespace."""
    namespace = _validate_namespace(namespace, principal=principal)
    if not query.strip():
        raise ValueError("query wajib diisi")
    if limit < 1 or offset < 0:
        raise ValueError("limit harus positif dan offset tidak boleh negatif")
    escaped_query = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    pattern = f"%{escaped_query}%"
    clauses = [
        "namespace = ?",
        "importance >= ?",
        _visible_memory_filter(),
        "(content LIKE ? ESCAPE '\\' OR summary LIKE ? ESCAPE '\\' OR tags LIKE ? ESCAPE '\\')",
    ]
    params: List[Any] = [namespace, min_importance, pattern, pattern, pattern]
    if category:
        clauses.append("category = ?")
        params.append(category)
    where = " AND ".join(clauses)

    with db_connection() as conn:
        rows = conn.execute(
            f"SELECT * FROM memories WHERE {where} "
            "ORDER BY importance DESC, created_at DESC LIMIT ? OFFSET ?",
            (*params, limit, offset),
        ).fetchall()
        total = conn.execute(
            f"SELECT COUNT(*) FROM memories WHERE {where}", params
        ).fetchone()[0]

    return {
        "success": True,
        "results": [_memory_from_row(row) for row in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def list_memories(
    namespace: str,
    limit: int = 10,
    offset: int = 0,
    category: Optional[str] = None,
    principal: str | None = None,
) -> Dict[str, Any]:
    """List active memories in one namespace."""
    namespace = _validate_namespace(namespace, principal=principal)
    if limit < 1 or offset < 0:
        raise ValueError("limit harus positif dan offset tidak boleh negatif")
    clauses = ["namespace = ?", _visible_memory_filter()]
    params: List[Any] = [namespace]
    if category:
        clauses.append("category = ?")
        params.append(category)
    where = " AND ".join(clauses)

    with db_connection() as conn:
        rows = conn.execute(
            f"SELECT * FROM memories WHERE {where} "
            "ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (*params, limit, offset),
        ).fetchall()
        total = conn.execute(
            f"SELECT COUNT(*) FROM memories WHERE {where}", params
        ).fetchone()[0]

    return {
        "success": True,
        "memories": [_memory_from_row(row) for row in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def delete_memory(
    key: str, namespace: str, principal: str | None = None
) -> Dict[str, Any]:
    """Delete only the legacy-keyed memory in the selected namespace."""
    namespace = _validate_namespace(namespace, write=True, principal=principal)
    memory_id = _legacy_id(key, namespace)
    with db_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM memories WHERE id = ? AND namespace = ?",
            (memory_id, namespace),
        )
        if cursor.rowcount:
            conn.execute(
                "DELETE FROM memory_fts WHERE memory_id = ? AND namespace = ?",
                (memory_id, namespace),
            )
    return {
        "success": cursor.rowcount > 0,
        "deleted": cursor.rowcount > 0,
        "key": key,
    }


def quantize_memory(
    memory_id: str,
    namespace: str,
    level: str = "summary",
    principal: str | None = None,
) -> Dict[str, Any]:
    """Set the v2 quantization marker for one memory."""
    namespace = _validate_namespace(namespace, write=True, principal=principal)
    if level not in _QUANTIZATION_LEVELS:
        raise ValueError(f"level harus salah satu dari {sorted(_QUANTIZATION_LEVELS)}")
    with db_connection() as conn:
        cursor = conn.execute(
            "UPDATE memories SET quant_level = ?, updated_at = ? WHERE id = ? AND namespace = ?",
            (level, _now_iso(), str(memory_id), namespace),
        )
    return {
        "success": cursor.rowcount > 0,
        "memory_id": str(memory_id),
        "namespace": namespace,
        "level": level,
        "error": None if cursor.rowcount > 0 else "Memory not found",
    }


def evaluate_memory(
    memory_id: str,
    namespace: str,
    status: str,
    principal: str | None = None,
) -> Dict[str, Any]:
    """Update validation status for one v2 memory."""
    namespace = _validate_namespace(namespace, write=True, principal=principal)
    if status not in _VALIDATION_STATUSES:
        raise ValueError(f"status harus salah satu dari {sorted(_VALIDATION_STATUSES)}")
    with db_connection() as conn:
        cursor = conn.execute(
            "UPDATE memories SET validation_status = ?, updated_at = ? WHERE id = ? AND namespace = ?",
            (status, _now_iso(), str(memory_id), namespace),
        )
    return {
        "success": cursor.rowcount > 0,
        "memory_id": str(memory_id),
        "namespace": namespace,
        "status": status if cursor.rowcount > 0 else None,
        "error": None if cursor.rowcount > 0 else "Memory not found",
    }


def get_memory_stats(
    namespace: Optional[str] = None, principal: str | None = None
) -> Dict[str, Any]:
    """Return counts grouped by category and validation status."""
    if namespace is not None:
        namespace = _validate_namespace(namespace, principal=principal)
    with db_connection() as conn:
        if namespace:
            total = conn.execute(
                "SELECT COUNT(*) FROM memories WHERE namespace = ?", (namespace,)
            ).fetchone()[0]
            by_category = dict(conn.execute(
                "SELECT category, COUNT(*) FROM memories WHERE namespace = ? GROUP BY category",
                (namespace,),
            ).fetchall())
            by_status = dict(conn.execute(
                "SELECT validation_status, COUNT(*) FROM memories "
                "WHERE namespace = ? GROUP BY validation_status",
                (namespace,),
            ).fetchall())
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
        "by_status": by_status,
    }
