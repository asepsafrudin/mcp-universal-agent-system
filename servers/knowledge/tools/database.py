"""
Knowledge Server Database Module

SQLite + sqlite-vec with WAL mode for knowledge chunks and hybrid search.
"""
import sqlite3
import logging
import os
import re
import time
import hashlib
from pathlib import Path
from typing import Dict, Any, List, Optional
from contextlib import contextmanager

logger = logging.getLogger(__name__)

# Database path
DB_PATH = os.environ.get("KNOWLEDGE_DB_PATH", "/home/aseps/MCP/storage/admin_data/knowledge_v2.db")

# Ensure data directory exists
Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)

# Chunking defaults
DEFAULT_CHUNK_SIZE = 1000
DEFAULT_CHUNK_OVERLAP = 200

# File extensions supported
TEXT_EXTENSIONS = frozenset([
    ".md", ".txt", ".py", ".js", ".ts", ".json", ".yaml", ".yml",
    ".toml", ".ini", ".cfg", ".sh", ".bash", ".sql", ".html", ".css",
    ".xml", ".rst", ".csv",
])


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


# DDL kanonik knowledge index.
# Kolom kanonik dipakai untuk mendeteksi drift skema pada berkas lama.
KNOWLEDGE_CHUNKS_DDL = """
            CREATE TABLE IF NOT EXISTS knowledge_chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project TEXT NOT NULL,
                file_path TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                content TEXT NOT NULL,
                file_hash TEXT,
                char_count INTEGER DEFAULT 0,
                embedding BLOB,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """

INDEXED_FILES_DDL = """
            CREATE TABLE IF NOT EXISTS indexed_files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project TEXT NOT NULL,
                file_path TEXT NOT NULL UNIQUE,
                file_hash TEXT NOT NULL,
                file_size INTEGER DEFAULT 0,
                chunk_count INTEGER DEFAULT 0,
                indexed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """

# Kolom wajib skema kanonik (dipakai untuk mendeteksi tabel legacy).
CHUNK_REQUIRED_COLUMNS = (
    "id", "project", "file_path", "chunk_index", "content",
    "file_hash", "char_count", "embedding", "created_at", "updated_at",
)
INDEXED_FILE_REQUIRED_COLUMNS = (
    "id", "project", "file_path", "file_hash", "file_size",
    "chunk_count", "indexed_at", "updated_at",
)

# Ekspresi salin data legacy -> skema kanonik (dipakai bila kolom sumber ada).
CHUNK_COPY_EXPRESSIONS = {
    "project": '"project"',
    "file_path": '"file_path"',
    "file_hash": '"file_hash"',
    "chunk_index": 'COALESCE("chunk_index", 0)',
    "content": '"content"',
    "char_count": 'COALESCE(NULLIF("char_count", 0), LENGTH("content"))',
    "embedding": '"embedding"',
    "created_at": 'COALESCE("created_at", CURRENT_TIMESTAMP)',
    "updated_at": 'COALESCE("updated_at", CURRENT_TIMESTAMP)',
}
INDEXED_FILE_COPY_EXPRESSIONS = {
    "project": '"project"',
    "file_path": '"file_path"',
    "file_hash": '"file_hash"',
    "file_size": '"file_size"',
    "chunk_count": '"chunk_count"',
    "indexed_at": '"indexed_at"',
    "updated_at": '"updated_at"',
}

# Ekspresi turunan: dipakai saat kolom sumber TIDAK ada pada tabel legacy,
# sehingga nilai NOT NULL tetap terisi dan agregasi tetap bermakna.
CHUNK_DERIVED_EXPRESSIONS = {
    "char_count": 'LENGTH("content")',
    "created_at": "CURRENT_TIMESTAMP",
    "updated_at": "CURRENT_TIMESTAMP",
}
INDEXED_FILE_DERIVED_EXPRESSIONS = {
    "file_hash": "''",
    "file_size": "0",
    "chunk_count": "0",
    "indexed_at": "CURRENT_TIMESTAMP",
    "updated_at": "CURRENT_TIMESTAMP",
}


def _table_columns(conn: sqlite3.Connection, table: str) -> Dict[str, Dict[str, Any]]:
    """Return column metadata for a table (kosong bila tabel belum ada)."""
    return {
        row[1]: {"type": (row[2] or "").upper(), "notnull": row[3], "default": row[4]}
        for row in conn.execute(f'PRAGMA table_info("{table}")').fetchall()
    }


def _is_schema_compatible(
    conn: sqlite3.Connection,
    table: str,
    required_columns: tuple,
) -> bool:
    """True bila tabel belum ada atau strukturnya sudah sesuai skema kanonik."""
    columns = _table_columns(conn, table)
    if not columns:
        return True
    if not set(required_columns).issubset(columns):
        return False
    if columns["id"]["type"] != "INTEGER":
        return False
    # Kolom tambahan NOT NULL tanpa DEFAULT akan menggagalkan INSERT kanonik.
    for name, meta in columns.items():
        if name in required_columns:
            continue
        if meta["notnull"] and meta["default"] is None:
            return False
    return True


def _quarantine_table(conn: sqlite3.Connection, table: str) -> str:
    """Arsipkan tabel legacy dengan rename in-place (tanpa menghapus data)."""
    archived = f"{table}_legacy_{time.strftime('%Y%m%d%H%M%S')}"
    conn.execute(f'ALTER TABLE "{table}" RENAME TO "{archived}"')
    logger.warning(
        "knowledge_schema_quarantined: table=%s archived_as=%s", table, archived
    )
    return archived


def _restore_quarantined_rows(
    conn: sqlite3.Connection,
    archived: str,
    target: str,
    copy_expressions: Dict[str, str],
    essential_columns: tuple,
    derived_expressions: Dict[str, str] | None = None,
    ignore_conflicts: bool = False,
) -> int:
    """Salin baris karantina ke skema kanonik bila kolom esensial tersedia."""
    columns = _table_columns(conn, archived)
    if not set(essential_columns).issubset(columns):
        logger.warning(
            "knowledge_schema_restore_skipped: archived=%s missing=%s",
            archived,
            sorted(set(essential_columns) - set(columns)),
        )
        return 0

    derived = derived_expressions or {}
    targets: List[str] = []
    selects: List[str] = []
    for column, expression in copy_expressions.items():
        if column in columns:
            targets.append(column)
            selects.append(expression)
        elif column in derived:
            targets.append(column)
            selects.append(derived[column])
    if not targets:
        return 0

    verb = "INSERT OR IGNORE" if ignore_conflicts else "INSERT"
    sql = (
        f'{verb} INTO "{target}" ({", ".join(targets)}) '
        f'SELECT {", ".join(selects)} FROM "{archived}"'
    )
    restored = conn.execute(sql).rowcount
    logger.warning(
        "knowledge_schema_restored: target=%s archived=%s rows=%s",
        target, archived, restored,
    )
    return restored


def _reconcile_legacy_schema(conn: sqlite3.Connection) -> None:
    """Selaraskan tabel legacy dengan skema kanonik tanpa menghapus data.

    Tabel legacy diarsipkan (rename) lalu skema kanonik dibuat ulang dan baris
    yang kompatibel disalin kembali. Idempoten: aman dipanggil berulang.
    """
    if not _is_schema_compatible(conn, "knowledge_chunks", CHUNK_REQUIRED_COLUMNS):
        archived = _quarantine_table(conn, "knowledge_chunks")
        conn.execute(KNOWLEDGE_CHUNKS_DDL)
        _restore_quarantined_rows(
            conn,
            archived,
            "knowledge_chunks",
            CHUNK_COPY_EXPRESSIONS,
            ("project", "file_path", "content"),
            derived_expressions=CHUNK_DERIVED_EXPRESSIONS,
        )

    if not _is_schema_compatible(conn, "indexed_files", INDEXED_FILE_REQUIRED_COLUMNS):
        archived = _quarantine_table(conn, "indexed_files")
        conn.execute(INDEXED_FILES_DDL)
        _restore_quarantined_rows(
            conn,
            archived,
            "indexed_files",
            INDEXED_FILE_COPY_EXPRESSIONS,
            ("project", "file_path"),
            derived_expressions=INDEXED_FILE_DERIVED_EXPRESSIONS,
            ignore_conflicts=True,
        )


def init_database() -> None:
    """Initialize database with knowledge tables and indexes (self-healing)."""
    with db_connection() as conn:
        _reconcile_legacy_schema(conn)

        conn.execute(KNOWLEDGE_CHUNKS_DDL)
        conn.execute(INDEXED_FILES_DDL)

        # Indexes for common queries
        conn.execute("CREATE INDEX IF NOT EXISTS idx_chunks_project ON knowledge_chunks(project)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_chunks_file ON knowledge_chunks(file_path)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_chunks_project_file ON knowledge_chunks(project, file_path)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_files_project ON indexed_files(project)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_files_path ON indexed_files(file_path)")

        logger.info("Knowledge database initialized: %s", DB_PATH)


def serialize_embedding(embedding: List[float]) -> bytes:
    """Serialize embedding list to bytes."""
    import struct
    return struct.pack(f"{len(embedding)}f", *embedding)


def deserialize_embedding(data: bytes) -> List[float]:
    """Deserialize bytes to embedding list."""
    import struct
    count = len(data) // 4
    return list(struct.unpack(f"{count}f", data))


def compute_file_hash(path: str) -> str:
    """Compute SHA256 hash of a file for change detection."""
    sha = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for block in iter(lambda: f.read(65536), b""):
                sha.update(block)
        return sha.hexdigest()
    except (OSError, PermissionError) as e:
        logger.warning("hash_failed: path=%s error=%s", path, str(e))
        return ""


def chunk_text(
    text: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP
) -> List[str]:
    """
    Split text into overlapping chunks, preferring paragraph boundaries.
    """
    if not text:
        return []

    if len(text) <= chunk_size:
        return [text]

    chunks: List[str] = []
    # Split into paragraphs first
    paragraphs = re.split(r"\n\s*\n", text)
    current = ""

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        # If a single paragraph exceeds chunk_size, hard-split it
        if len(para) > chunk_size:
            if current:
                chunks.append(current)
                current = ""
            start = 0
            while start < len(para):
                chunks.append(para[start:start + chunk_size])
                start += chunk_size - overlap
            continue

        if len(current) + len(para) + 2 <= chunk_size:
            current = f"{current}\n\n{para}" if current else para
        else:
            if current:
                chunks.append(current)
            # Start new chunk with overlap from previous tail
            tail = current[-overlap:] if current else ""
            current = f"{tail}\n\n{para}".strip() if tail else para

    if current:
        chunks.append(current)

    return chunks


def discover_files(
    root: str,
    max_files: Optional[int] = None,
    exclude_patterns: Optional[List[str]] = None
) -> List[str]:
    """
    Discover indexable text files under a root directory.

    Args:
        root: Root directory to scan
        max_files: Optional cap on number of files
        exclude_patterns: List of glob-ish substrings to skip (e.g. ".git", "__pycache__")

    Returns:
        List of file paths
    """
    excludes = exclude_patterns if exclude_patterns is not None else [
        ".git", "__pycache__", ".venv", "node_modules", ".pytest_cache",
        ".ruff_cache", ".mypy_cache", "dist", "build", ".idea", ".vscode",
    ]

    files: List[str] = []
    root_path = Path(root)

    if not root_path.exists():
        return files

    for path in root_path.rglob("*"):
        if max_files is not None and len(files) >= max_files:
            break
        if not path.is_file():
            continue
        if path.suffix.lower() not in TEXT_EXTENSIONS:
            continue
        parts = set(path.parts)
        if any(ex in parts for ex in excludes):
            continue
        files.append(str(path))

    return files


def index_file(
    project: str,
    file_path: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
    embedding_fn=None,
    force: bool = False
) -> Dict[str, Any]:
    """
    Index a single file into knowledge_chunks (with incremental change detection).

    Returns dict with status: indexed / skipped / error
    """
    try:
        file_hash = compute_file_hash(file_path)
        if not file_hash:
            return {"file": file_path, "status": "error", "error": "cannot hash file"}

        with db_connection() as conn:
            if not force:
                row = conn.execute(
                    "SELECT file_hash FROM indexed_files WHERE file_path = ?",
                    (file_path,)
                ).fetchone()
                if row and row["file_hash"] == file_hash:
                    return {"file": file_path, "status": "skipped", "reason": "unchanged"}

            # Read content
            try:
                content = Path(file_path).read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                return {"file": file_path, "status": "error", "error": "unreadable"}

            chunks = chunk_text(content, chunk_size, overlap)

            # Remove previous chunks for this file (re-index)
            conn.execute(
                "DELETE FROM knowledge_chunks WHERE project = ? AND file_path = ?",
                (project, file_path)
            )

            for idx, chunk in enumerate(chunks):
                embedding_blob = None
                if embedding_fn is not None:
                    try:
                        vec = embedding_fn(chunk)
                        if vec:
                            embedding_blob = serialize_embedding(vec)
                    except Exception as e:
                        logger.warning("embedding_failed: file=%s idx=%d error=%s", file_path, idx, str(e))

                conn.execute("""
                    INSERT INTO knowledge_chunks
                        (project, file_path, chunk_index, content, file_hash, char_count, embedding)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    project, file_path, idx, chunk, file_hash, len(chunk), embedding_blob
                ))

            # Upsert indexed_files record
            file_size = os.path.getsize(file_path)
            conn.execute("""
                INSERT INTO indexed_files (project, file_path, file_hash, file_size, chunk_count)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(file_path) DO UPDATE SET
                    project = excluded.project,
                    file_hash = excluded.file_hash,
                    file_size = excluded.file_size,
                    chunk_count = excluded.chunk_count,
                    updated_at = CURRENT_TIMESTAMP
            """, (project, file_path, file_hash, file_size, len(chunks)))

            logger.info("indexed: project=%s file=%s chunks=%d", project, file_path, len(chunks))
            return {
                "file": file_path,
                "status": "indexed",
                "chunks": len(chunks),
                "hash": file_hash,
            }

    except Exception as e:
        logger.error("index_file_failed: file=%s error=%s", file_path, str(e))
        return {"file": file_path, "status": "error", "error": str(e)}


def search_chunks(
    query: str,
    project: Optional[str] = None,
    limit: int = 5,
    mode: str = "hybrid"
) -> Dict[str, Any]:
    """
    Search knowledge chunks using keyword matching (semantic requires embeddings).

    Args:
        query: Search query
        project: Optional project filter
        limit: Max results
        mode: "keyword" | "semantic" | "hybrid" (currently keyword-backed)
    """
    with db_connection() as conn:
        terms = [t for t in re.split(r"\s+", query.strip()) if len(t) > 2]
        if not terms:
            terms = [query.strip()] if query.strip() else []

        # Build LIKE conditions for each term
        like_clauses = []
        params: List[Any] = []
        for term in terms:
            like_clauses.append("(content LIKE ? OR file_path LIKE ?)")
            params.extend([f"%{term}%", f"%{term}%"])

        where = " AND ".join(like_clauses) if like_clauses else "1=1"
        sql = f"""
            SELECT project, file_path, chunk_index, content, char_count,
                   (embedding IS NOT NULL) AS has_embedding
            FROM knowledge_chunks
            WHERE {where}
        """
        sql_params = list(params)

        if project:
            sql += " AND project = ?"
            sql_params.append(project)

        sql += " LIMIT ?"
        sql_params.append(limit * 4)  # over-fetch for simple ranking

        rows = conn.execute(sql, sql_params).fetchall()

        # Simple relevance scoring: count term occurrences per chunk
        scored = []
        for row in rows:
            content_lower = row["content"].lower()
            score = sum(content_lower.count(t.lower()) for t in terms)
            scored.append((score, dict(row)))

        scored.sort(key=lambda x: x[0], reverse=True)
        results = []
        for score, row in scored[:limit]:
            row["score"] = score
            results.append(row)

        return {
            "success": True,
            "results": results,
            "total": len(results),
            "limit": limit,
            "mode": mode,
            "query": query,
        }


def get_stats(project: Optional[str] = None) -> Dict[str, Any]:
    """Get knowledge index statistics."""
    with db_connection() as conn:
        if project:
            chunk_count = conn.execute(
                "SELECT COUNT(*) FROM knowledge_chunks WHERE project = ?", (project,)
            ).fetchone()[0]
            file_count = conn.execute(
                "SELECT COUNT(*) FROM indexed_files WHERE project = ?", (project,)
            ).fetchone()[0]
            total_chars = conn.execute(
                "SELECT COALESCE(SUM(char_count), 0) FROM knowledge_chunks WHERE project = ?",
                (project,)
            ).fetchone()[0]
            embedded = conn.execute(
                "SELECT COUNT(*) FROM knowledge_chunks WHERE project = ? AND embedding IS NOT NULL",
                (project,)
            ).fetchone()[0]
            projects = [project]
        else:
            chunk_count = conn.execute("SELECT COUNT(*) FROM knowledge_chunks").fetchone()[0]
            file_count = conn.execute("SELECT COUNT(*) FROM indexed_files").fetchone()[0]
            total_chars = conn.execute(
                "SELECT COALESCE(SUM(char_count), 0) FROM knowledge_chunks"
            ).fetchone()[0]
            embedded = conn.execute(
                "SELECT COUNT(*) FROM knowledge_chunks WHERE embedding IS NOT NULL"
            ).fetchone()[0]
            projects = [r[0] for r in conn.execute(
                "SELECT DISTINCT project FROM knowledge_chunks"
            ).fetchall()]

        return {
            "success": True,
            "project": project,
            "projects": projects,
            "chunk_count": chunk_count,
            "file_count": file_count,
            "total_chars": total_chars,
            "embedded_chunks": embedded,
        }


def forget_project(project: str) -> Dict[str, Any]:
    """Delete all knowledge chunks and file records for a project."""
    with db_connection() as conn:
        cur_chunks = conn.execute(
            "DELETE FROM knowledge_chunks WHERE project = ?", (project,)
        )
        cur_files = conn.execute(
            "DELETE FROM indexed_files WHERE project = ?", (project,)
        )
        logger.info(
            "forgot_project: project=%s chunks=%d files=%d",
            project, cur_chunks.rowcount, cur_files.rowcount
        )
        return {
            "success": True,
            "project": project,
            "deleted_chunks": cur_chunks.rowcount,
            "deleted_files": cur_files.rowcount,
        }


def needs_reindex(file_path: str, project: str) -> bool:
    """Check whether a file needs re-indexing based on hash."""
    file_hash = compute_file_hash(file_path)
    with db_connection() as conn:
        row = conn.execute(
            "SELECT file_hash FROM indexed_files WHERE file_path = ? AND project = ?",
            (file_path, project)
        ).fetchone()
    if not row:
        return True
    return row["file_hash"] != file_hash
