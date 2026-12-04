"""
Knowledge Server Database Module

SQLite + sqlite-vec with WAL mode for knowledge chunks and hybrid search.
"""
import sqlite3
import logging
import math
import os
import re
import time
import hashlib
from pathlib import Path
from typing import Callable, Dict, Any, List, Optional, Sequence, Tuple
from contextlib import contextmanager

from servers.security_primitives import (  # noqa: F401 - REDACTED_MARK di-re-export untuk tes
    REDACTED as REDACTED_MARK,
    scrub_sensitive_data,
)

logger = logging.getLogger(__name__)

# Database path. Default diturunkan dari lokasi repo (portabel di CI), env tetap menimpa.
_REPO_ROOT = Path(__file__).resolve().parents[3]
DB_PATH = os.environ.get(
    "KNOWLEDGE_DB_PATH", str(_REPO_ROOT / "storage/admin_data/knowledge_v2.db")
)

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

# HIGH-C02 (Fase 0 hardening): direktori wajib dikecualikan dari indeksasi.
# Path relatif terhadap root yang dipindai, mis. root=/home/aseps/MCP maka
# "config/credentials" akan mengecualikan /home/aseps/MCP/config/credentials.
MANDATORY_EXCLUDE_DIRS = (
    "config/env",
    "config/credentials",
    "config/local",
    "config/backups",
    "storage/admin_data",
    "storage/backups",
    "storage/librechat",
    "logs",
    ".ssh",
    ".gnupg",
)

# Nama berkas materi kredensial yang tidak boleh masuk RAG.
_SECRET_FILE_RE = re.compile(
    r"^(?:\.env(?:$|\.)|id_rsa|id_ed25519|credentials\.json|token\.json|"
    r".*client_secret.*\.json|.*service[-_]?account.*\.json)$",
    re.IGNORECASE,
)

# Berkas NON-dokumen dengan nama bermuatan kredensial (mis. api_key.txt).
_DOC_EXTENSIONS = frozenset({".md", ".rst", ".txt"})
_SENSITIVE_NAME_RE = re.compile(
    r"(secret|credential|token|passwd|password|api[-_]?key|access[-_]?key)",
    re.IGNORECASE,
)


def is_secret_path(file_path: str) -> bool:
    """True bila path termasuk materi kredensial (pertahanan berlapis HIGH-C02).

    Dicek terhadap path absolut sehingga tetap berlaku walau ``root`` pemindaian
    bukan root workspace (mis. `discover_files("config")`).
    """
    path = Path(file_path)
    posix = path.as_posix()
    if any(
        f"/{excluded}/" in posix or posix.endswith(f"/{excluded}")
        for excluded in MANDATORY_EXCLUDE_DIRS
    ):
        return True
    if _SECRET_FILE_RE.match(path.name):
        return True
    if path.suffix.lower() not in _DOC_EXTENSIONS and _SENSITIVE_NAME_RE.search(path.name):
        return True
    return False


def _is_excluded(path: Path, root: Path, excludes: Sequence[str]) -> bool:
    """True bila path wajib dilewati saat pemindaian."""
    if is_secret_path(str(path)):
        return True

    try:
        relative = path.relative_to(root)
    except ValueError:
        relative = path
    relative_posix = relative.as_posix()
    if any(
        relative_posix == excluded or relative_posix.startswith(f"{excluded}/")
        for excluded in MANDATORY_EXCLUDE_DIRS
    ):
        return True
    if any(part in excludes for part in relative.parts):
        return True
    return False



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
    root_path = Path(root).resolve()

    if not root_path.is_dir():
        return files

    exclude_list = sorted(set(excludes))
    # Urutan terurut menjaga indeksasi deterministik antar pemanggilan.
    for path in sorted(root_path.rglob("*")):
        if max_files is not None and len(files) >= max_files:
            break
        if not path.is_file():
            continue
        if path.suffix.lower() not in TEXT_EXTENSIONS:
            continue
        if _is_excluded(path, root_path, exclude_list):
            continue
        files.append(str(path))

    return files


def _embed_chunks(
    chunks: List[str],
    embedding_fn: Optional[Callable[[str], List[float]]] = None,
    embedding_backend: Optional[Callable[[List[str]], List[List[float]]]] = None,
) -> List[Optional[List[float]]]:
    """Hitung vektor untuk seluruh chunk (batch lebih dulu, lalu per chunk).

    Kegagalan embedding tidak menggagalkan indeksasi, tetapi dicatat di log dan
    dilaporkan lewat ``embeddings_missing`` pada hasil ``index_file``.
    """
    if not chunks:
        return []

    if embedding_backend is not None:
        try:
            vectors = embedding_backend(chunks)
            if vectors is not None and len(vectors) == len(chunks):
                return [vec if vec else None for vec in vectors]
            logger.warning(
                "embedding_batch_count_mismatch: chunks=%d vectors=%s",
                len(chunks),
                len(vectors) if vectors is not None else None,
            )
        except Exception as exc:  # noqa: BLE001 - kegagalan jaringan/model
            logger.warning("embedding_batch_failed: %s", str(exc))

    if embedding_fn is not None:
        vectors = []
        for index, chunk in enumerate(chunks):
            try:
                vectors.append(embedding_fn(chunk) or None)
            except Exception as exc:  # noqa: BLE001 - kegagalan jaringan/model
                logger.warning(
                    "embedding_failed: idx=%d error=%s", index, str(exc)
                )
                vectors.append(None)
        return vectors

    return [None] * len(chunks)


def index_file(
    project: str,
    file_path: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
    embedding_fn: Optional[Callable[[str], List[float]]] = None,
    force: bool = False,
    embedding_backend: Optional[Callable[[List[str]], List[List[float]]]] = None
) -> Dict[str, Any]:
    """
    Index a single file into knowledge_chunks (with incremental change detection).

    Isi berkas diredaksi (`scrub_sensitive_data`) sebelum disimpan, dan berkas
    materi kredensial ditolak lebih awal (HIGH-C02 Fase 0).

    Returns dict with status: indexed / skipped / error
    """
    try:
        if is_secret_path(file_path):
            logger.warning("index_skipped_secret_path: path=%s", file_path)
            return {"file": file_path, "status": "skipped", "reason": "secret_path"}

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

            # Redaksi kredensial sebelum masuk database RAG (HIGH-C02).
            content = scrub_sensitive_data(content)

            chunks = chunk_text(content, chunk_size, overlap)

            # Remove previous chunks for this file (re-index)
            conn.execute(
                "DELETE FROM knowledge_chunks WHERE project = ? AND file_path = ?",
                (project, file_path)
            )

            # Hitung seluruh vektor sekali jalan agar chunk panjang tetap
            # ter-embed (batch /api/embed) dan kegagalan terlaporkan.
            vectors = _embed_chunks(chunks, embedding_fn, embedding_backend)

            for idx, chunk in enumerate(chunks):
                embedding_blob = None
                vector = vectors[idx] if idx < len(vectors) else None
                if vector:
                    embedding_blob = serialize_embedding(vector)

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
                "embeddings_missing": sum(1 for vector in vectors if not vector),
                "hash": file_hash,
            }

    except Exception as e:
        logger.error("index_file_failed: file=%s error=%s", file_path, str(e))
        return {"file": file_path, "status": "error", "error": str(e)}


# Batas kandidat pencarian vektor in-process (Fase 0). Dibatasi agar query
# deterministik dan tidak memuat seluruh korpus raksasa ke memori.
MAX_SEMANTIC_CANDIDATES = 20000


def cosine_similarity(left: Sequence[float], right: Sequence[float]) -> float:
    """Cosine similarity dua vektor (0.0 bila kosong/tidak sebanding)."""
    if not left or not right or len(left) != len(right):
        return 0.0
    dot = sum(a * b for a, b in zip(left, right))
    norm_left = math.sqrt(sum(a * a for a in left))
    norm_right = math.sqrt(sum(b * b for b in right))
    if not norm_left or not norm_right:
        return 0.0
    return dot / (norm_left * norm_right)


def _query_embedding(query: str) -> Optional[List[float]]:
    """Embedding query via klien bersama; ``None`` bila layanan tak tersedia."""
    try:
        from shared.embedding_client import get_embedding

        return get_embedding(query) or None
    except Exception as exc:  # noqa: BLE001 - Ollama bisa mati/timeout
        logger.warning("query_embedding_failed: %s", str(exc))
        return None


def _keyword_candidates(
    query: str, project: Optional[str], fetch_limit: int
) -> List[Dict[str, Any]]:
    """Kandidat keyword: LIKE per term + jumlah kemunculan sebagai skor."""
    terms = [t for t in re.split(r"\s+", query.strip()) if len(t) > 2]
    if not terms:
        terms = [query.strip()] if query.strip() else []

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
    sql_params.append(max(fetch_limit, 1))

    with db_connection() as conn:
        rows = conn.execute(sql, sql_params).fetchall()

    candidates: List[Dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        content_lower = (item.get("content") or "").lower()
        item["keyword_score"] = sum(
            content_lower.count(term.lower()) for term in terms
        )
        candidates.append(item)
    return candidates


def _vector_candidates(
    query: str, project: Optional[str], limit: int
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """Kandidat cosine atas embedding tersimpan -> ``(kandidat, alasan_degradasi)``."""
    sql = (
        "SELECT project, file_path, chunk_index, content, char_count, embedding "
        "FROM knowledge_chunks WHERE embedding IS NOT NULL"
    )
    params: List[Any] = []
    if project:
        sql += " AND project = ?"
        params.append(project)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(MAX_SEMANTIC_CANDIDATES)

    with db_connection() as conn:
        rows = conn.execute(sql, params).fetchall()

    if not rows:
        return [], "no_embeddings"

    query_vector = _query_embedding(query)
    if not query_vector:
        return [], "query_embedding_unavailable"

    scored: List[Dict[str, Any]] = []
    for row in rows:
        embedding_blob = row["embedding"]
        if not embedding_blob:
            continue
        item = dict(row)
        item.pop("embedding", None)
        item["has_embedding"] = 1
        item["vector_score"] = round(
            cosine_similarity(query_vector, deserialize_embedding(embedding_blob)), 6
        )
        scored.append(item)

    scored.sort(key=lambda item: item["vector_score"], reverse=True)
    return scored[: max(limit * 4, 1)], None


def search_chunks(
    query: str,
    project: Optional[str] = None,
    limit: int = 5,
    mode: str = "hybrid"
) -> Dict[str, Any]:
    """Cari chunk knowledge dengan mode yang dilaporkan secara jujur.

    - ``keyword``  : LIKE + jumlah kemunculan term (tanpa vektor).
    - ``semantic`` : cosine similarity atas embedding tersimpan.
    - ``hybrid``   : gabungan keyword (dinormalisasi) + cosine.

    Bila embedding tidak tersedia (korpus belum di-embed atau Ollama mati),
    fungsi turun ke keyword dan mengisi ``mode_effective`` + ``degraded_reason``
    sehingga pemanggil tidak menyimpulkan kualitas yang tidak ada.
    """
    requested = (mode or "hybrid").strip().lower()
    if requested not in ("keyword", "semantic", "hybrid"):
        requested = "hybrid"

    need_keyword = requested in ("keyword", "hybrid")
    vector_candidates: List[Dict[str, Any]] = []
    degraded_reason: Optional[str] = None
    if requested in ("semantic", "hybrid"):
        vector_candidates, degraded_reason = _vector_candidates(query, project, limit)
        if requested == "semantic" and degraded_reason:
            need_keyword = True

    keyword_candidates = (
        _keyword_candidates(query, project, limit * 8) if need_keyword else []
    )

    effective = requested
    if requested in ("semantic", "hybrid") and degraded_reason:
        effective = "keyword"

    merged: Dict[Tuple[Any, Any, Any], Dict[str, Any]] = {}
    for item in keyword_candidates:
        key = (item.get("project"), item.get("file_path"), item.get("chunk_index"))
        merged[key] = dict(item)
        merged[key].setdefault("vector_score", 0.0)
    for item in vector_candidates:
        key = (item.get("project"), item.get("file_path"), item.get("chunk_index"))
        entry = merged.setdefault(key, {**item, "keyword_score": 0})
        entry["vector_score"] = item.get("vector_score", 0.0)
        entry["has_embedding"] = 1

    max_keyword = max(
        (item.get("keyword_score") or 0 for item in merged.values()), default=0
    )

    results: List[Dict[str, Any]] = []
    for item in merged.values():
        keyword_score = float(item.get("keyword_score") or 0)
        vector_score = float(item.get("vector_score") or 0)
        keyword_norm = keyword_score / max_keyword if max_keyword else 0.0
        if effective == "keyword":
            score = keyword_score
        elif effective == "semantic":
            score = vector_score
        else:
            # Hybrid aditif: hanya komponen positif agar chunk acak tidak naik.
            score = round(0.5 * keyword_norm + 0.5 * max(vector_score, 0.0), 6)
        if score <= 0:
            continue
        item["score"] = score
        item["keyword_score"] = keyword_score
        item["vector_score"] = vector_score
        item.setdefault("has_embedding", 0)
        results.append(item)

    results.sort(
        key=lambda item: (item["score"], -int(item.get("chunk_index") or 0)),
        reverse=True,
    )
    trimmed = results[:limit]

    return {
        "success": True,
        "results": trimmed,
        "total": len(trimmed),
        "limit": limit,
        "mode": requested,
        "mode_effective": effective,
        "degraded_reason": degraded_reason,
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
