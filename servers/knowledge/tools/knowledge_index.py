"""
Knowledge Index Tool - Knowledge Server

Harvest and index a workspace project into searchable knowledge chunks.

Fase 0 hardening (2026-12-03):
- Nama `project` divalidasi (tanpa path/traversal) sebelum dipakai.
- `root` wajib lolos sandbox `resolve_safe_path` (HIGH-C02) dan default-nya
  mengikuti `<workspace>/<project>` lalu `<repo>/<project>`.
- Embedding dihitung batch (`shared.embedding_client.get_embeddings`) sehingga
  chunk 1.000 karakter tetap ter-embed pada `/api/embed`.
- `run_index` dijalankan di thread terpisah (`asyncio.to_thread`) agar tidak
  memblokir event loop server (MED-C03).
"""
import asyncio
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.knowledge.tools.database import (
    DB_PATH,
    discover_files,
    get_stats,
    index_file,
)
import servers.security_primitives as security_primitives

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[3]

# Nama project adalah namespace logis, bukan path: tanpa separator/traversal.
PROJECT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def sanitize_project(project: str) -> str:
    """Validasi nama project sebagai namespace aman (raise ``ValueError``)."""
    if not isinstance(project, str):
        raise ValueError("INVALID_PROJECT")
    clean = project.strip()
    if not PROJECT_RE.match(clean):
        raise ValueError("INVALID_PROJECT")
    return clean


def resolve_root(project: str, root: Optional[str]) -> Tuple[Optional[Path], str]:
    """Resolusi root indeksasi sekaligus validasi sandbox (HIGH-C02).

    Urutan: ``root`` eksplisit -> ``<workspace>/<project>`` -> ``<repo>/<project>``.
    Mengembalikan ``(path, "")`` atau ``(None, KODE_ERROR)``.
    """
    workspace = Path(getattr(security_primitives, "WORKSPACE_ROOT", REPO_ROOT))

    if root:
        resolved, code = security_primitives.resolve_safe_path(str(root))
        if resolved is None:
            return None, code
        if not resolved.is_dir():
            return None, "ROOT_NOT_FOUND"
        return resolved, ""

    for candidate in (workspace / "workspace" / project, workspace / project):
        resolved, _code = security_primitives.resolve_safe_path(str(candidate))
        if resolved is not None and resolved.is_dir():
            return resolved, ""

    return None, "ROOT_NOT_FOUND"


def _make_embedding_backend():
    """Backend embedding batch dari klien bersama (``None`` bila tak tersedia)."""
    try:
        from shared.embedding_client import get_embeddings

        return get_embeddings
    except Exception as exc:  # noqa: BLE001 - klien opsional
        logger.warning("embedding_client_unavailable: %s", str(exc))
        return None


def _embedding_model_name() -> Optional[str]:
    try:
        from shared.embedding_client import embedding_model

        return embedding_model()
    except Exception:  # noqa: BLE001 - hanya informasi diagnostik
        return None


def run_index(
    project: str,
    root: Optional[str] = None,
    max_files: Optional[int] = None,
    force: bool = False,
    use_embeddings: bool = True
) -> Dict[str, Any]:
    """Index a project directory into knowledge chunks."""
    try:
        clean_project = sanitize_project(project)
    except ValueError:
        return {
            "success": False,
            "error": "Nama project tidak valid (gunakan [A-Za-z0-9._-], maks 64 karakter)",
            "error_code": "INVALID_PROJECT",
            "project": project,
        }

    resolved_root, root_error = resolve_root(clean_project, root)
    if resolved_root is None:
        return {
            "success": False,
            "error": f"Root indeksasi ditolak: {root_error}",
            "error_code": root_error,
            "project": clean_project,
        }

    files = discover_files(str(resolved_root), max_files=max_files)

    embedding_backend = _make_embedding_backend() if use_embeddings else None

    indexed = 0
    skipped = 0
    errors = 0
    total_chunks = 0
    chunks_without_embedding = 0
    details: List[Dict[str, Any]] = []

    for file_path in files:
        res = index_file(
            project=clean_project,
            file_path=file_path,
            embedding_backend=embedding_backend,
            force=force,
        )
        status = res.get("status")
        if status == "indexed":
            indexed += 1
            total_chunks += res.get("chunks", 0)
            chunks_without_embedding += res.get("embeddings_missing", 0)
        elif status == "skipped":
            skipped += 1
        else:
            errors += 1
        details.append(res)

    verification = None
    if use_embeddings:
        stats = get_stats(clean_project)
        chunk_count = stats.get("chunk_count", 0)
        embedded_chunks = stats.get("embedded_chunks", 0)
        verification = {
            "chunk_count": chunk_count,
            "embedded_chunks": embedded_chunks,
            "complete": chunk_count > 0 and embedded_chunks == chunk_count,
        }

    return {
        "success": True,
        "project": clean_project,
        "root": str(resolved_root),
        "database": DB_PATH,
        "files_scanned": len(files),
        "files_indexed": indexed,
        "files_skipped": skipped,
        "files_errors": errors,
        "total_chunks": total_chunks,
        "chunks_without_embedding": chunks_without_embedding,
        "embeddings_enabled": embedding_backend is not None,
        "embedding_model": _embedding_model_name() if use_embeddings else None,
        "verification": verification,
        "details": details[:50],  # cap detail payload
    }


@register_tool
class KnowledgeIndexTool(BaseTool):
    """Tool to index a project directory."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="knowledge_index",
            description=(
                "Harvest and index a workspace project into searchable knowledge chunks "
                "(secret paths excluded, content redacted, batched embeddings)"
            ),
            parameters=[
                ToolParameter(name="project", type="string", description="Logical project name used for namespacing", required=True),
                ToolParameter(name="root", type="string", description="Absolute path to project root (default: <workspace>/<project>, fallback <repo>/<project>)", required=False),
                ToolParameter(name="max_files", type="integer", description="Optional cap on files scanned", required=False),
                ToolParameter(name="force", type="boolean", description="Force re-index even if unchanged", required=False, default=False),
                ToolParameter(name="use_embeddings", type="boolean", description="Compute embeddings via Ollama", required=False, default=True),
            ],
            returns="Dict with index counts, verification (embedded_chunks vs chunk_count), and per-file details"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        project = payload.get("project")
        if not project:
            return ToolResult.failure("Missing required parameter: project", "MISSING_PARAMETERS")

        # MED-C03: indeksasi berat (I/O + HTTP embedding) tidak boleh di event loop.
        result = await asyncio.to_thread(
            run_index,
            project=project,
            root=payload.get("root"),
            max_files=payload.get("max_files"),
            force=payload.get("force", False),
            use_embeddings=payload.get("use_embeddings", True),
        )

        if not result.get("success"):
            return ToolResult.failure(
                result.get("error", "Indexing gagal"),
                result.get("error_code", "KNOWLEDGE_INDEX_ERROR"),
            )
        return ToolResult.success(result)


# Backward compatibility
knowledge_index = run_index
