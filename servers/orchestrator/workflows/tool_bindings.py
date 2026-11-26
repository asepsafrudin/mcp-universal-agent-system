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

import os
import logging
from pathlib import Path

from smolagents import tool
from scripts.load_env import load_env

load_env()
logger = logging.getLogger("smolagents_tools")

_WORKSPACE_ROOT = Path("/home/aseps/MCP").resolve()


def _is_safe_workspace_path(path_str: str) -> bool:
    try:
        resolved = (Path(_WORKSPACE_ROOT) / path_str).resolve() if not Path(path_str).is_absolute() else Path(path_str).resolve()
        return resolved == _WORKSPACE_ROOT or resolved.is_relative_to(_WORKSPACE_ROOT)
    except Exception:
        return False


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
    if not _is_safe_workspace_path(str(target)):
        return f"Error: Akses ditolak. Path berada di luar workspace: {file_path}"
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w", encoding="utf-8") as f:
            f.write(content)
        return f"Sukses menulis file: {target.relative_to(_WORKSPACE_ROOT)} ({len(content)} karakter)"
    except Exception as e:
        return f"Error menulis file: {e}"


# =============================================================================
# 4. SHELL EXECUTOR TOOL
# =============================================================================
@tool
def run_sandbox_command(command: str) -> str:
    """Menjalankan perintah terminal pengujian atau kompilasi (misal: pytest, npm run lint, python syntax check).

    Args:
        command: Baris perintah shell yang ingin dijalankan di lingkungan workspace.
    """
    import subprocess
    # Blacklist dangerous operations
    dangerous = ["rm -rf", "mkfs", "dd if=", ":(){ :|:& };:"]
    if any(d in command for d in dangerous):
        return "Perintah ditolak oleh sandbox policy: Pola perintah berbahaya terdeteksi."

    try:
        res = subprocess.run(
            command,
            shell=True,
            cwd=str(_WORKSPACE_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=45,
            text=True
        )
        out = (res.stdout or "") + (f"\nSTDERR:\n{res.stderr}" if res.stderr else "")
        return out.strip()[:10000] or "Perintah selesai tanpa output (exit code 0)."
    except subprocess.TimeoutExpired:
        return "Perintah dihentikan karena melebihi batas waktu (timeout 45 detik)."
    except Exception as e:
        return f"Eksekusi shell gagal: {e}"


# =============================================================================
# 5. TEST RUNNER TOOL (Wave 1: run_tests)
# =============================================================================
@tool
def run_tests(path: str, framework: str = "auto", pattern: str = "") -> str:
    """Menjalankan test suite proyek (pytest/npm) via tool MCP Wave 1 `run_tests`.

    Args:
        path: Direktori/berkas target test relatif workspace (mis. 'servers' atau 'tests').
        framework: 'auto' | 'pytest' | 'npm' (default 'auto').
        pattern: Pola/berkas test opsional (mis. nama test).
    """
    try:
        from execution.tools.test_runner_tools import run_tests as _run_tests
    except Exception as e:
        return f"Tool run_tests tidak tersedia: {e}"
    kwargs = {"path": path}
    if framework:
        kwargs["framework"] = framework
    if pattern:
        kwargs["pattern"] = pattern
    return _run_tests(**kwargs)
