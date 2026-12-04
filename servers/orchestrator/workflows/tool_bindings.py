"""
Tool Bindings for Smolagents (Hugging Face Agent Runtime)
=========================================================
Menyediakan interface tools murni (@tool) untuk smolagents
yang terhubung langsung ke MCP Hub dan modular server:
- Skills Server (skill_recall via SQLite/FTS5)
- Knowledge & Memory (pgvector / SQLite-vec)
- Filesystem (read/write workspace)
- Shell Executor (safe sandbox commands)
"""

import asyncio
from concurrent.futures import ThreadPoolExecutor
import os
import logging
from pathlib import Path

from smolagents import tool
from scripts.load_env import load_env
from servers import security_primitives
from servers.security_primitives import AccessMode, scrub_sensitive_data
from servers.paths import REPO_ROOT_STR

load_env()
logger = logging.getLogger("smolagents_tools")

_WORKSPACE_ROOT = Path(f"{REPO_ROOT_STR}").resolve()


def _is_safe_workspace_path(path_str: str, mode: AccessMode = AccessMode.READ) -> bool:
    cand = path_str if os.path.isabs(path_str) else str(_WORKSPACE_ROOT / path_str)
    resolved, _ = security_primitives.resolve_safe_path(cand, mode)
    return resolved is not None


def _run_coro_sync(coro):
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


# =============================================================================
# 1. SKILLS TOOL
# =============================================================================
@tool
def recall_skill(query: str, namespace: str = "workspace_agent_skills") -> str:
    """Mencari pola koding, boilerplate, atau pedoman skill dari registry skills server.

    Args:
        query: Kata kunci atau topik skill yang dicari (misal: 'fastapi boilerplate', 'react setup').
        namespace: Namespace registry skill (default: 'workspace_agent_skills').
    """
    try:
        from servers.skills.tools.database import recall_skills
        res = recall_skills(query=query, namespace=namespace, limit=3)
        if res.get("success") and res.get("skills"):
            items = []
            for s in res["skills"]:
                items.append(f"### Skill: {s.get('name')}\nDeskripsi: {s.get('description')}\nTemplate/Aturan:\n{s.get('prompt_template', '')}")
            return "\n\n".join(items)
        return f"Tidak ditemukan skill spesifik untuk query '{query}'."
    except Exception as e:
        logger.warning(f"recall_skill fallback: {e}")
        return f"Pencarian skill '{query}' gagal atau server skills offline: {e}"


# =============================================================================
# 2. KNOWLEDGE & MEMORY TOOLS
# =============================================================================
@tool
def search_knowledge(query: str, namespace: str = "shared_tech") -> str:
    """Mencari dokumentasi arsitektur, standar proyek, dan pedoman teknis di Knowledge Base.

    Args:
        query: Pertanyaan atau istilah pencarian teknis.
        namespace: Namespace RAG yang ditargetkan (default: 'shared_tech').
    """
    try:
        import psycopg
        db_params = {
            'host': os.getenv('POSTGRES_HOST', 'localhost'),
            'port': int(os.getenv('POSTGRES_PORT', '5433')),
            'dbname': os.getenv('POSTGRES_DB', 'mcp_knowledge'),
            'user': os.getenv('POSTGRES_USER', 'mcp_user'),
            'password': os.getenv('POSTGRES_PASSWORD', ''),
        }
        with psycopg.connect(**db_params, autocommit=True) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT content FROM knowledge_documents "
                    "WHERE content ILIKE %s AND namespace = %s LIMIT 3;",
                    (f"%{query}%", namespace),
                )
                rows = cur.fetchall()
                if rows:
                    return "\n---\n".join([r[0][:800] for r in rows])
        return f"Tidak ditemukan dokumen knowledge terkait '{query}'."
    except Exception as e:
        return f"Query knowledge '{query}' gagal: {e}"


@tool
def recall_memory(query: str, namespace: str = "shared_tech") -> str:
    """Mengingat pengalaman atau catatan masa lalu dari Long Term Memory (LTM).

    Args:
        query: Istilah pencarian pengalaman atau kesalahan masa lalu.
        namespace: Namespace memori (default: 'shared_tech').
    """
    try:
        import psycopg
        db_params = {
            'host': os.getenv('POSTGRES_HOST', 'localhost'),
            'port': int(os.getenv('POSTGRES_PORT', '5433')),
            'dbname': os.getenv('POSTGRES_DB', 'mcp_knowledge'),
            'user': os.getenv('POSTGRES_USER', 'mcp_user'),
            'password': os.getenv('POSTGRES_PASSWORD', ''),
        }
        with psycopg.connect(**db_params, autocommit=True) as conn:
            with conn.cursor() as cur:
                # S3-1: RLS memori — set namespace pada sesi autocommit.
                cur.execute("SELECT set_config('app.namespace', %s, false)", (namespace,))
                cur.execute(
                    "SELECT content FROM memories "
                    "WHERE content ILIKE %s AND namespace = %s "
                    "ORDER BY created_at DESC LIMIT 3;",
                    (f"%{query}%", namespace),
                )
                rows = cur.fetchall()
                if rows:
                    return "\n---\n".join([str(r[0])[:600] for r in rows])
        return "Tidak ada catatan memori masa lalu terkait query ini."
    except Exception as e:
        return f"Recall memori gagal: {e}"


@tool
def store_memory(content: str, namespace: str = "shared_tech") -> str:
    """Menyimpan pengalaman baru, catatan sukses, atau lesson learned ke Long Term Memory (LTM).

    Args:
        content: Rangkuman pembelajaran atau catatan arsitektur penting.
        namespace: Namespace memori (default: 'shared_tech').
    """
    try:
        import psycopg
        db_params = {
            'host': os.getenv('POSTGRES_HOST', 'localhost'),
            'port': int(os.getenv('POSTGRES_PORT', '5433')),
            'dbname': os.getenv('POSTGRES_DB', 'mcp_knowledge'),
            'user': os.getenv('POSTGRES_USER', 'mcp_user'),
            'password': os.getenv('POSTGRES_PASSWORD', ''),
        }
        with psycopg.connect(**db_params, autocommit=True) as conn:
            with conn.cursor() as cur:
                # S3-1: RLS memori — set namespace pada sesi autocommit.
                cur.execute("SELECT set_config('app.namespace', %s, false)", (namespace,))
                cur.execute(
                    "INSERT INTO memories (namespace, content, created_at) VALUES (%s, %s, NOW());",
                    (namespace, content)
                )
        return "Pengalaman sukses dicatat ke Long Term Memory (LTM)."
    except Exception as e:
        return f"Gagal mencatat memori: {e}"


# =============================================================================
# 3. FILESYSTEM TOOLS
# =============================================================================
@tool
def read_workspace_file(file_path: str) -> str:
    """Membaca isi file di dalam workspace MCP secara aman.

    Args:
        file_path: Lokasi file relatif terhadap workspace atau absolut.
    """
    target = Path(file_path) if Path(file_path).is_absolute() else _WORKSPACE_ROOT / file_path
    if not _is_safe_workspace_path(str(target)):
        return f"Error: Akses ditolak. File di luar workspace: {file_path}"
    if not target.exists():
        return f"Error: File tidak ditemukan: {file_path}"
    try:
        with open(target, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()[:50000]
    except Exception as e:
        return f"Error membaca file: {e}"


@tool
def write_workspace_file(file_path: str, content: str) -> str:
    """Menulis atau memperbarui file kode di dalam workspace MCP.

    Args:
        file_path: Lokasi file target di dalam workspace.
        content: Isi teks lengkap yang akan ditulis.
    """
    target = Path(file_path) if Path(file_path).is_absolute() else _WORKSPACE_ROOT / file_path
    if not _is_safe_workspace_path(str(target), AccessMode.WRITE):
        return f"Error: Akses ditolak. Path berada di luar workspace atau terproteksi: {file_path}"
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w", encoding="utf-8") as f:
            f.write(content)
        return f"Sukses menulis file: {target.relative_to(_WORKSPACE_ROOT)} ({len(content)} karakter)"
    except Exception as e:
        return f"Error menulis file: {e}"


# =============================================================================
# 4. SHELL EXECUTOR TOOL (Guarded — tanpa shell=True, TASK-345 Fase 4 / G7)
# =============================================================================
@tool
def run_sandbox_command(command: str) -> str:
    """Menjalankan perintah inspeksi workspace ber-guard ketat tanpa shell (delegasi ke core run_shell).

    Args:
        command: Perintah read-only dalam allowlist binary workspace (tanpa operator shell).
    """
    from servers.core.tools.shell import _run_shell_impl

    res = _run_coro_sync(_run_shell_impl(command, user_context="orchestrator_qa"))
    if not res.get("success"):
        code = res.get("error_code", "COMMAND_REJECTED")
        detail = res.get("error") or res.get("stderr") or "perintah ditolak"
        return f"Perintah ditolak oleh guard ({code}): {scrub_sensitive_data(detail)}"
    stdout = res.get("stdout") or ""
    stderr = res.get("stderr") or ""
    out = stdout + (f"\nSTDERR:\n{stderr}" if stderr else "")
    return out.strip()[:10000] or "Perintah selesai tanpa output (exit code 0)."


# =============================================================================
# 5. TEST RUNNER TOOL (Modular core.dev_tasks.RunTestsTool — TASK-345 Fase 4 / G2)
# =============================================================================
@tool
def run_tests(path: str, framework: str = "auto", pattern: str = "") -> str:
    """Menjalankan test suite proyek (pytest/npm_test) via tool modular ``servers.core.tools.dev_tasks``.

    Args:
        path: Direktori/berkas target test relatif workspace (mis. 'servers' atau 'shared/tests').
        framework: 'auto' | 'pytest' | 'npm' (default 'auto').
        pattern: Ekspresi filter test opsional (-k untuk pytest).
    """
    from servers.core.tools.dev_tasks import RunTestsTool

    target_dir = Path(path) if Path(path).is_absolute() else (_WORKSPACE_ROOT / path)
    fw = (framework or "auto").strip().lower()
    if fw == "auto":
        runner = "npm_test" if (target_dir.is_dir() and (target_dir / "package.json").is_file()) else "pytest"
    elif fw == "npm":
        runner = "npm_test"
    elif fw == "pytest":
        runner = "pytest"
    else:
        runner = fw

    payload = (
        {"runner": runner, "cwd": path}
        if runner == "npm_test"
        else {"runner": runner, "targets": [path], "keyword": pattern or "", "cwd": str(_WORKSPACE_ROOT)}
    )
    res = _run_coro_sync(RunTestsTool().execute(payload))
    if not res.success:
        return f"Eksekusi run_tests ditolak ({res.error_code}): {scrub_sensitive_data(res.error or '')}"
    data = res.data or {}
    out = (data.get("stdout") or "") + (f"\nSTDERR:\n{data['stderr']}" if data.get("stderr") else "")
    status = "PASSED" if data.get("passed_run") else f"FAILED (rc={data.get('returncode')})"
    return f"[{status}]\n{out.strip()[:10000]}".strip()
