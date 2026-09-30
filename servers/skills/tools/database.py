"""
Skills Server Database Module

SQLite + sqlite-vec with WAL mode for procedural memory (skill registry).
"""
import sqlite3
import json
import logging
import os
import re
from pathlib import Path
from typing import Dict, Any, List, Optional
from contextlib import contextmanager

logger = logging.getLogger(__name__)

# Database path
DB_PATH = os.environ.get("SKILLS_DB_PATH", "/home/aseps/MCP/data/skills.sqlite")

# Ensure data directory exists
Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)

# Default skill registry directory (on-disk YAML/JSON definitions)
DEFAULT_REGISTRY_DIR = os.environ.get(
    "SKILLS_REGISTRY_DIR", "/home/aseps/MCP/skills/registry"
)


def get_connection() -> sqlite3.Connection:
    """Get a database connection with WAL mode and optimizations."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute("PRAGMA cache_size=-32768")
    conn.execute("PRAGMA temp_store=MEMORY")
    conn.execute("PRAGMA mmap_size=268435456")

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
    """Initialize database with skills table and indexes."""
    with db_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS skills (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                namespace TEXT NOT NULL DEFAULT 'global',
                category TEXT DEFAULT 'general',
                description TEXT NOT NULL,
                triggers TEXT,          -- JSON array
                prompt_template TEXT NOT NULL,
                tools_required TEXT,    -- JSON array
                examples TEXT,          -- JSON array
                version INTEGER DEFAULT 1,
                embedding BLOB,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(namespace, name)
            )
        """)

        conn.execute("CREATE INDEX IF NOT EXISTS idx_skills_namespace ON skills(namespace)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_skills_category ON skills(category)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_skills_name ON skills(name)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_skills_ns_name ON skills(namespace, name)")

        conn.execute("""
            CREATE TRIGGER IF NOT EXISTS update_skills_timestamp
            AFTER UPDATE ON skills
            BEGIN
                UPDATE skills SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
            END
        """)

        logger.info("Skills database initialized: %s", DB_PATH)


def serialize_embedding(embedding: List[float]) -> bytes:
    """Serialize embedding list to bytes."""
    import struct
    return struct.pack(f"{len(embedding)}f", *embedding)


def deserialize_embedding(data: bytes) -> List[float]:
    """Deserialize bytes to embedding list."""
    import struct
    count = len(data) // 4
    return list(struct.unpack(f"{count}f", data))


def _row_to_skill(row: sqlite3.Row, include_template: bool = True) -> Dict[str, Any]:
    """Convert a DB row into a skill dict with parsed JSON fields."""
    skill = {
        "id": row["id"],
        "name": row["name"],
        "namespace": row["namespace"],
        "category": row["category"],
        "description": row["description"],
        "triggers": json.loads(row["triggers"]) if row["triggers"] else [],
        "tools_required": json.loads(row["tools_required"]) if row["tools_required"] else [],
        "examples": json.loads(row["examples"]) if row["examples"] else [],
        "version": row["version"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }
    if include_template:
        skill["prompt_template"] = row["prompt_template"]
    return skill


def register_skill(
    name: str,
    description: str,
    prompt_template: str,
    namespace: str = "global",
    category: str = "general",
    triggers: Optional[List[str]] = None,
    tools_required: Optional[List[str]] = None,
    examples: Optional[List[str]] = None,
    version: int = 1,
    embedding: Optional[List[float]] = None
) -> Dict[str, Any]:
    """
    Register (upsert) a skill by (namespace, name).

    If the skill exists it is updated (version bumped unless explicitly lower).
    """
    with db_connection() as conn:
        existing = conn.execute(
            "SELECT id, version FROM skills WHERE name = ? AND namespace = ?",
            (name, namespace)
        ).fetchone()

        embedding_blob = serialize_embedding(embedding) if embedding else None

        if existing:
            conn.execute("""
                UPDATE skills SET
                    category = ?, description = ?, triggers = ?,
                    prompt_template = ?, tools_required = ?, examples = ?,
                    version = ?, embedding = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (
                category, description, json.dumps(triggers or []),
                prompt_template, json.dumps(tools_required or []),
                json.dumps(examples or []), version, embedding_blob,
                existing["id"]
            ))
            skill_id = existing["id"]
            action = "updated"
        else:
            cursor = conn.execute("""
                INSERT INTO skills (
                    name, namespace, category, description, triggers,
                    prompt_template, tools_required, examples, version, embedding
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                name, namespace, category, description, json.dumps(triggers or []),
                prompt_template, json.dumps(tools_required or []),
                json.dumps(examples or []), version, embedding_blob
            ))
            skill_id = cursor.lastrowid
            action = "registered"

        logger.info(
            "skill_%s: id=%d name=%s namespace=%s", action, skill_id, name, namespace
        )
        return {
            "success": True,
            "status": action,
            "id": skill_id,
            "name": name,
            "namespace": namespace,
        }


def recall_skills(
    query: str,
    namespace: Optional[str] = None,
    limit: int = 5
) -> Dict[str, Any]:
    """
    Recall skills matching a query.

    Scoring combines:
    - term frequency across description / template / triggers
    - trigger exact/phrase matches (weighted higher)
    - embedding presence bonus
    """
    with db_connection() as conn:
        sql = "SELECT * FROM skills"
        params: List[Any] = []
        if namespace:
            sql += " WHERE namespace = ?"
            params.append(namespace)
        rows = conn.execute(sql, params).fetchall()

        terms = [t for t in re.split(r"\s+", query.strip()) if len(t) > 2]
        if not terms and query.strip():
            terms = [query.strip()]
        terms_lower = [t.lower() for t in terms]

        scored: List[tuple] = []
        for row in rows:
            description = (row["description"] or "").lower()
            template = (row["prompt_template"] or "").lower()
            name = (row["name"] or "").lower()
            triggers = [t.lower() for t in (json.loads(row["triggers"]) if row["triggers"] else [])]

            score = 0
            for term in terms_lower:
                score += description.count(term) * 2
                score += template.count(term)
                score += name.count(term) * 3
                for trig in triggers:
                    if term in trig:
                        score += 5
                        break

            # Small bonus for embedded skills (semantic search readiness)
            if row["embedding"] is not None:
                score += 1

            if score > 0:
                skill = _row_to_skill(row, include_template=True)
                skill["score"] = score
                scored.append((score, skill))

        scored.sort(key=lambda x: x[0], reverse=True)
        results = [s for _, s in scored[:limit]]

        return {
            "success": True,
            "results": results,
            "total": len(results),
            "limit": limit,
            "query": query,
            "namespace": namespace,
        }


def list_skills(
    namespace: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = 50
) -> Dict[str, Any]:
    """List registered skills (metadata only, without prompt templates)."""
    with db_connection() as conn:
        sql = "SELECT * FROM skills"
        params: List[Any] = []
        conditions = []
        if namespace:
            conditions.append("namespace = ?")
            params.append(namespace)
        if category:
            conditions.append("category = ?")
            params.append(category)
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        sql += " ORDER BY namespace ASC, name ASC LIMIT ?"
        params.append(limit)

        rows = conn.execute(sql, params).fetchall()
        skills = [_row_to_skill(row, include_template=False) for row in rows]

        return {
            "success": True,
            "skills": skills,
            "count": len(skills),
            "limit": limit,
        }


def load_skill(name: str, namespace: str = "global") -> Dict[str, Any]:
    """Load a single skill with its full prompt template."""
    with db_connection() as conn:
        row = conn.execute(
            "SELECT * FROM skills WHERE name = ? AND namespace = ?",
            (name, namespace)
        ).fetchone()

        if not row:
            return {
                "success": False,
                "status": "not_found",
                "name": name,
                "namespace": namespace,
            }

        return {
            "success": True,
            "status": "loaded",
            "skill": _row_to_skill(row, include_template=True),
        }


# Fields clients are allowed to update (whitelist - prevents SQL injection)
_UPDATABLE_FIELDS = {
    "category", "description", "prompt_template", "version",
}
_UPDATABLE_JSON_FIELDS = {"triggers", "tools_required", "examples"}


def update_skill(name: str, namespace: str, updates: Dict[str, Any]) -> Dict[str, Any]:
    """Update specific fields of an existing skill (whitelisted fields only)."""
    set_clauses: List[str] = []
    params: List[Any] = []

    for field, value in updates.items():
        if field in _UPDATABLE_FIELDS:
            set_clauses.append(f"{field} = ?")
            params.append(value)
        elif field in _UPDATABLE_JSON_FIELDS:
            set_clauses.append(f"{field} = ?")
            params.append(json.dumps(value or []))

    if not set_clauses:
        return {
            "success": False,
            "status": "no_valid_fields",
            "name": name,
            "namespace": namespace,
            "allowed_fields": sorted(_UPDATABLE_FIELDS | _UPDATABLE_JSON_FIELDS),
        }

    with db_connection() as conn:
        params.extend([name, namespace])
        cursor = conn.execute(
            f"UPDATE skills SET {', '.join(set_clauses)} WHERE name = ? AND namespace = ?",
            params
        )
        if cursor.rowcount > 0:
            logger.info("skill_updated: name=%s namespace=%s", name, namespace)
            return {"success": True, "status": "updated", "name": name, "namespace": namespace}
        return {"success": False, "status": "not_found", "name": name, "namespace": namespace}


def delete_skill(name: str, namespace: str = "global") -> Dict[str, Any]:
    """Delete a skill by name and namespace."""
    with db_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM skills WHERE name = ? AND namespace = ?",
            (name, namespace)
        )
        if cursor.rowcount > 0:
            logger.info("skill_deleted: name=%s namespace=%s", name, namespace)
            return {"success": True, "status": "deleted", "name": name, "namespace": namespace}
        return {"success": False, "status": "not_found", "name": name, "namespace": namespace}


def _load_file(path: Path) -> Optional[Any]:
    """Load a YAML or JSON file. Returns None on failure."""
    suffix = path.suffix.lower()
    try:
        if suffix == ".json":
            with path.open("r", encoding="utf-8") as fh:
                return json.load(fh)
        if suffix in {".yaml", ".yml"}:
            import yaml
            with path.open("r", encoding="utf-8") as fh:
                return yaml.safe_load(fh)
    except ImportError:
        logger.warning("yaml_unavailable: path=%s", str(path))
    except Exception as exc:  # noqa: BLE001
        logger.warning("skill_file_load_failed: path=%s error=%s", str(path), str(exc))
    return None


def _synthesize_template(item: Dict[str, Any]) -> str:
    """
    Build a fallback prompt template for legacy registry entries that omit one.

    The generated template keeps the skill usable for recall/load while
    surfacing the original metadata (description, triggers, examples).
    """
    parts: List[str] = [f"# Skill: {item.get('name', 'unknown')}"]
    if item.get("description"):
        parts.append(str(item["description"]).strip())
    if item.get("triggers"):
        parts.append("Triggers: " + ", ".join(str(t) for t in item["triggers"]))
    if item.get("tools_required"):
        parts.append("Tools required: " + ", ".join(str(t) for t in item["tools_required"]))
    if item.get("examples"):
        parts.append("Examples:\n" + "\n".join(f"- {e}" for e in item["examples"]))
    return "\n\n".join(parts)


def load_registry(registry_dir: Optional[str] = None) -> Dict[str, Any]:
    """
    Bulk-load skill definitions from a directory of YAML/JSON files.

    Each file may contain a single skill object or a list of skill objects.
    Required keys: name, description, prompt_template
    """
    path = Path(registry_dir) if registry_dir else Path(DEFAULT_REGISTRY_DIR)
    if not path.exists():
        return {
            "success": True,
            "status": "registry_not_found",
            "registry": str(path),
            "registered": 0,
            "updated": 0,
            "errors": 0,
        }

    registered = 0
    updated = 0
    errors = 0
    details: List[Dict[str, Any]] = []

    for file_path in sorted(path.rglob("*")):
        if not file_path.is_file():
            continue
        data = _load_file(file_path)
        if data is None:
            continue

        items = data if isinstance(data, list) else [data]
        for item in items:
            if not isinstance(item, dict):
                errors += 1
                details.append({"file": str(file_path), "status": "invalid_entry"})
                continue
            if not item.get("name"):
                errors += 1
                details.append({"file": str(file_path), "status": "missing_name"})
                continue

            # Legacy registry entries may omit prompt_template; synthesize one.
            template = item.get("prompt_template") or _synthesize_template(item)
            synthesized = not item.get("prompt_template")

            res = register_skill(
                name=item["name"],
                description=item.get("description", ""),
                prompt_template=template,
                namespace=item.get("namespace", "global"),
                category=item.get("category", "general"),
                triggers=item.get("triggers"),
                tools_required=item.get("tools_required"),
                examples=item.get("examples"),
                version=item.get("version", 1),
            )
            if res.get("status") == "registered":
                registered += 1
            else:
                updated += 1
            details.append({
                "file": str(file_path),
                "name": item["name"],
                "status": res.get("status"),
                "template_synthesized": synthesized,
            })

    logger.info(
        "skill_registry_loaded: registry=%s registered=%d updated=%d errors=%d",
        str(path), registered, updated, errors
    )
    return {
        "success": True,
        "status": "loaded",
        "registry": str(path),
        "registered": registered,
        "updated": updated,
        "errors": errors,
        "details": details[:50],
    }


def get_stats(namespace: Optional[str] = None) -> Dict[str, Any]:
    """Get skill registry statistics."""
    with db_connection() as conn:
        if namespace:
            total = conn.execute(
                "SELECT COUNT(*) FROM skills WHERE namespace = ?", (namespace,)
            ).fetchone()[0]
            by_category = dict(conn.execute(
                "SELECT category, COUNT(*) FROM skills WHERE namespace = ? GROUP BY category",
                (namespace,)
            ).fetchall())
            namespaces = [namespace]
        else:
            total = conn.execute("SELECT COUNT(*) FROM skills").fetchone()[0]
            by_category = dict(conn.execute(
                "SELECT category, COUNT(*) FROM skills GROUP BY category"
            ).fetchall())
            namespaces = [r[0] for r in conn.execute(
                "SELECT DISTINCT namespace FROM skills"
            ).fetchall()]

        embedded = conn.execute(
            "SELECT COUNT(*) FROM skills WHERE embedding IS NOT NULL"
        ).fetchone()[0]

        return {
            "success": True,
            "namespace": namespace,
            "namespaces": namespaces,
            "total": total,
            "by_category": by_category,
            "embedded_skills": embedded,
        }
