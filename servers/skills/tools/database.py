"""
Skills Server Database Module

SQLite + sqlite-vec with WAL mode for procedural memory (skill registry).
"""
import hashlib
import json
import logging
import os
import re
import sqlite3
from pathlib import Path
from typing import Dict, Any, Iterator, List, Optional
from contextlib import contextmanager
from servers.paths import REPO_ROOT_STR

logger = logging.getLogger(__name__)

# Database path. Default diturunkan dari lokasi repo (portabel di CI), env tetap menimpa.
_REPO_ROOT = Path(__file__).resolve().parents[3]
DB_PATH = os.environ.get(
    "SKILLS_DB_PATH", str(_REPO_ROOT / "storage/admin_data/skills.sqlite")
)

# Ensure data directory exists
Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)

# Default skill registry directory (on-disk YAML/JSON definitions)
DEFAULT_REGISTRY_DIR = os.environ.get(
    "SKILLS_REGISTRY_DIR", f"{REPO_ROOT_STR}/skills/registry"
)
REPO_ROOT = Path(__file__).resolve().parents[3]
TRUSTED_SKILL_SYMLINK_ROOT = REPO_ROOT / ".commandcode" / "skills"
AGENT_SKILL_NAMESPACE = "workspace_agent_skills"
AGENT_SKILL_NAME_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SKILL_QUERY_STOP_WORDS = {
    "about", "after", "all", "also", "and", "any", "are", "as", "at", "be",
    "because", "been", "before", "being", "but", "by", "can", "could", "do",
    "does", "for", "from", "had", "has", "have", "he", "her", "here", "hers",
    "him", "his", "how", "i", "if", "in", "into", "is", "it", "its", "just",
    "may", "might", "more", "most", "my", "no", "not", "of", "on", "or",
    "our", "please", "she", "should", "so", "some", "than", "that", "the",
    "their", "them", "then", "there", "these", "they", "this", "those", "to",
    "too", "up", "us", "was", "we", "were", "what", "when", "where", "which",
    "who", "why", "will", "with", "would", "you", "your",
    "agar", "akan", "atau", "bagaimana", "bahwa", "bisa", "dan", "dari",
    "dengan", "di", "ini", "itu", "jadi", "juga", "karena", "ke", "kepada",
    "oleh", "pada", "sebagai", "saya", "sudah", "tidak", "untuk", "yang",
}
MIN_SKILL_RECALL_SCORE = 4


def _validate_namespace(namespace: Optional[str], *, allow_none: bool = False) -> None:
    """Tolak namespace kosong dan `default` (zero-leakage, TASK-319).

    `None` hanya diizinkan untuk operasi baca yang memang berarti "semua namespace".
    """
    if namespace is None:
        if allow_none:
            return
        raise ValueError("namespace wajib diisi")
    bersih = str(namespace).strip()
    if not bersih:
        raise ValueError("namespace wajib diisi")
    if bersih.lower() == "default":
        raise ValueError("namespace 'default' dilarang; gunakan namespace resmi")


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
    _validate_namespace(namespace)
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
    _validate_namespace(namespace, allow_none=True)
    """
    Recall skills by weighted lexical overlap with meaningful query tokens.
    """
    with db_connection() as conn:
        sql = "SELECT * FROM skills"
        params: List[Any] = []
        if namespace:
            sql += " WHERE namespace = ?"
            params.append(namespace)
        rows = conn.execute(sql, params).fetchall()

        terms = {
            token
            for token in re.findall(r"[a-z0-9]+", query.casefold())
            if len(token) > 2 and token not in SKILL_QUERY_STOP_WORDS
        }

        scored_by_name: Dict[str, tuple] = {}
        for row in rows:
            name_tokens = set(re.findall(r"[a-z0-9]+", (row["name"] or "").casefold()))
            description_tokens = set(
                re.findall(r"[a-z0-9]+", (row["description"] or "").casefold())
            )
            template_tokens = set(
                re.findall(r"[a-z0-9]+", (row["prompt_template"] or "").casefold())
            )
            trigger_values = json.loads(row["triggers"]) if row["triggers"] else []
            trigger_tokens = {
                token
                for trigger in trigger_values
                for token in re.findall(r"[a-z0-9]+", trigger.casefold())
            }

            score = (
                len(terms & name_tokens) * 8
                + len(terms & description_tokens) * 4
                + len(terms & trigger_tokens) * 6
                + len(terms & template_tokens)
            )
            if score >= MIN_SKILL_RECALL_SCORE:
                skill = _row_to_skill(row, include_template=False)
                skill["score"] = score
                canonical_priority = int(row["namespace"] == AGENT_SKILL_NAMESPACE)
                candidate = (score, canonical_priority, skill)
                current = scored_by_name.get(row["name"])
                if current is None or candidate[:2] > current[:2]:
                    scored_by_name[row["name"]] = candidate

        ranked = sorted(
            scored_by_name.values(),
            key=lambda item: (item[0], item[1]),
            reverse=True,
        )
        results = [skill for _, _, skill in ranked[:limit]]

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
    _validate_namespace(namespace, allow_none=True)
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
    _validate_namespace(namespace)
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
    _validate_namespace(namespace)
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
    _validate_namespace(namespace)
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


def _parse_agent_skill_file(path: Path) -> Dict[str, Any]:
    """Parse and validate a standard Agent Skill SKILL.md file."""
    try:
        import yaml
    except ImportError as exc:
        raise ValueError("PyYAML is required to parse SKILL.md frontmatter") from exc

    raw = path.read_text(encoding="utf-8")
    lines = raw.splitlines()
    if not lines or lines[0] != "---":
        raise ValueError("frontmatter must begin on the first line")

    closing_index = next(
        (index for index, line in enumerate(lines[1:], start=1) if line == "---"),
        None,
    )
    if closing_index is None:
        raise ValueError("frontmatter closing delimiter is missing")

    try:
        metadata = yaml.safe_load("\n".join(lines[1:closing_index]))
    except yaml.YAMLError as exc:
        raise ValueError(f"invalid YAML frontmatter: {exc}") from exc

    if not isinstance(metadata, dict):
        raise ValueError("frontmatter must be a YAML mapping")

    name = metadata.get("name")
    if not isinstance(name, str) or not AGENT_SKILL_NAME_PATTERN.fullmatch(name):
        raise ValueError("name must use lowercase letters, digits, and single hyphens")
    if len(name) > 64:
        raise ValueError("name must not exceed 64 characters")
    if name != path.parent.name:
        raise ValueError("name must match the skill directory name")

    description = metadata.get("description")
    if not isinstance(description, str) or not description.strip():
        raise ValueError("description is required")
    if len(description) > 1024:
        raise ValueError("description must not exceed 1024 characters")

    prompt_template = "\n".join(lines[closing_index + 1:]).strip()
    if not prompt_template:
        raise ValueError("skill instructions after frontmatter are empty")

    extra_metadata = metadata.get("metadata", {})
    if extra_metadata is not None and not isinstance(extra_metadata, dict):
        raise ValueError("metadata must be a mapping when provided")

    version_value = extra_metadata.get("version", 1) if extra_metadata else 1
    try:
        version = int(version_value)
    except (TypeError, ValueError):
        version = 1

    return {
        "name": name,
        "namespace": AGENT_SKILL_NAMESPACE,
        "category": "agent-skill",
        "description": description.strip(),
        "prompt_template": f"Skill source: {path.resolve()}\n\n{prompt_template}",
        "triggers": [],
        "tools_required": [],
        "examples": [],
        "version": version,
        "source_hash": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
    }


def _iter_registry_files(registry_root: Path) -> Iterator[Path]:
    """Iterate registry files, allowing only known in-repo skill directory links."""
    registry_root = Path(registry_root)
    if registry_root.is_symlink():
        raise ValueError("registry root must not be a symbolic link")

    for child in sorted(registry_root.iterdir()):
        if child.is_symlink():
            if not child.is_dir():
                raise ValueError(f"unsupported file symlink: {child}")
            resolved = child.resolve(strict=True)
            if (
                resolved != TRUSTED_SKILL_SYMLINK_ROOT
                and TRUSTED_SKILL_SYMLINK_ROOT not in resolved.parents
            ):
                raise ValueError(f"skill directory symlink target is not trusted: {child}")
            for entry in sorted(resolved.rglob("*")):
                if entry.is_symlink():
                    raise ValueError(f"nested symlink is not supported: {entry}")
                if entry.is_file():
                    yield child / entry.relative_to(resolved)
        elif child.is_dir():
            for entry in sorted(child.rglob("*")):
                if entry.is_symlink():
                    raise ValueError(f"nested symlink is not supported: {entry}")
                if entry.is_file():
                    yield entry
        elif child.is_file():
            yield child


def _is_agent_skill_support_file(file_path: Path, registry_root: Path) -> bool:
    """Keep skill references/assets from being mistaken for registry entries."""
    try:
        relative_parent = file_path.parent.relative_to(registry_root)
    except ValueError:
        return False

    current = registry_root
    if (current / "SKILL.md").is_file():
        return True
    for part in relative_parent.parts:
        current = current / part
        if (current / "SKILL.md").is_file():
            return True
    return False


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


def load_registry(
    registry_dir: Optional[str] = None,
    dry_run: bool = True,
) -> Dict[str, Any]:
    """
    Index skill definitions from YAML/JSON files and Agent Skill SKILL.md files.

    YAML/JSON files may contain one skill object or a list. Agent Skills use
    standard frontmatter and are isolated in the workspace_agent_skills namespace.
    Dry-run is enabled by default; stale indexed skills are reported, not deleted.
    """
    path = Path(registry_dir) if registry_dir else Path(DEFAULT_REGISTRY_DIR)
    if not path.exists():
        return {
            "success": True,
            "status": "registry_not_found",
            "registry": str(path),
            "dry_run": dry_run,
            "registered": 0,
            "updated": 0,
            "unchanged": 0,
            "errors": 0,
            "stale_skills": [],
        }

    registered = 0
    updated = 0
    unchanged = 0
    errors = 0
    details: List[Dict[str, Any]] = []
    seen_agent_skill_names = set()
    has_agent_skill_sources = False

    try:
        registry_files = _iter_registry_files(path)
        files = list(registry_files)
    except (OSError, ValueError) as exc:
        return {
            "success": False,
            "status": "invalid_registry_source",
            "registry": str(path),
            "dry_run": dry_run,
            "registered": 0,
            "updated": 0,
            "unchanged": 0,
            "errors": 1,
            "stale_skills": [],
            "details": [{
                "file": str(path),
                "status": "invalid_registry_source",
                "error": str(exc),
            }],
        }

    for file_path in files:
        if file_path.name == "SKILL.md":
            has_agent_skill_sources = True
            try:
                item = _parse_agent_skill_file(file_path)
            except (OSError, ValueError) as exc:
                errors += 1
                details.append({
                    "file": str(file_path),
                    "status": "invalid_agent_skill",
                    "error": str(exc),
                })
                continue

            name = item["name"]
            if name in seen_agent_skill_names:
                errors += 1
                details.append({
                    "file": str(file_path),
                    "name": name,
                    "status": "duplicate_agent_skill_name",
                })
                continue
            seen_agent_skill_names.add(name)
            is_agent_skill = True
        elif _is_agent_skill_support_file(file_path, path):
            continue
        elif file_path.suffix.lower() in {".json", ".yaml", ".yml"}:
            data = _load_file(file_path)
            if data is None:
                errors += 1
                details.append({
                    "file": str(file_path),
                    "status": "invalid_registry_file",
                })
                continue
            items = data if isinstance(data, list) else [data]
            is_agent_skill = False
        else:
            continue

        if is_agent_skill:
            items = [item]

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
            namespace = item.get("namespace", "global")
            category = item.get("category", "general")
            description = item.get("description", "")
            triggers = item.get("triggers") or []
            tools_required = item.get("tools_required") or []
            examples = item.get("examples") or []
            version = item.get("version", 1)

            existing_result = load_skill(item["name"], namespace)
            existing = existing_result.get("skill") if existing_result.get("success") else None
            unchanged_entry = bool(
                existing
                and existing.get("category") == category
                and existing.get("description") == description
                and existing.get("prompt_template") == template
                and existing.get("triggers") == triggers
                and existing.get("tools_required") == tools_required
                and existing.get("examples") == examples
                and existing.get("version") == version
            )

            if unchanged_entry:
                unchanged += 1
                status = "unchanged"
            elif existing:
                updated += 1
                status = "would_update" if dry_run else "updated"
            else:
                registered += 1
                status = "would_register" if dry_run else "registered"

            if not dry_run and not unchanged_entry:
                register_skill(
                    name=item["name"],
                    description=description,
                    prompt_template=template,
                    namespace=namespace,
                    category=category,
                    triggers=triggers,
                    tools_required=tools_required,
                    examples=examples,
                    version=version,
                )

            detail = {
                "file": str(file_path),
                "name": item["name"],
                "namespace": namespace,
                "status": status,
                "template_synthesized": synthesized,
            }
            if is_agent_skill:
                detail["source_hash"] = item["source_hash"]
            details.append(detail)

    stale_skills = []
    if has_agent_skill_sources:
        existing_agent_skills = list_skills(
            namespace=AGENT_SKILL_NAMESPACE,
            limit=1000,
        ).get("skills", [])
        stale_skills = sorted(
            skill["name"]
            for skill in existing_agent_skills
            if skill["name"] not in seen_agent_skill_names
        )

    logger.info(
        "skill_registry_indexed: registry=%s dry_run=%s registered=%d updated=%d unchanged=%d errors=%d stale=%d",
        str(path), dry_run, registered, updated, unchanged, errors, len(stale_skills)
    )
    return {
        "success": True,
        "status": "preview" if dry_run else "loaded",
        "registry": str(path),
        "dry_run": dry_run,
        "registered": registered,
        "updated": updated,
        "unchanged": unchanged,
        "errors": errors,
        "stale_skills": stale_skills,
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
