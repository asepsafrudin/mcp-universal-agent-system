"""
Tool Bindings for Smolagents (Hugging Face Agent Runtime)
=========================================================
Menyediakan interface tools murni (@tool) untuk smolagents
yang terhubung ke MCP Hub modular Rust (`mcp-rust-hub` & `mcp-execution-engine`)
dengan fallback aman ke modul Python lokal:
- Skills Server (:8006 `skill_recall`)
- Knowledge & Memory (pgvector / SQLite-vec)
- Filesystem (:8020 `octofs_read` / `octofs_write`)
- Shell & Test Executor (:8002 `run_shell` / `run_tests`)
- Syntax Validator (`mcp-execution-engine` `validate_syntax` via tree-sitter)
"""

import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
import logging
import os
from pathlib import Path
import subprocess
from typing import Any, Dict, Optional

import httpx
from smolagents import tool

from scripts.load_env import load_env
from servers import security_primitives
from servers.paths import REPO_ROOT_STR
from servers.security_primitives import AccessMode, scrub_sensitive_data

load_env()
logger = logging.getLogger("smolagents_tools")

_WORKSPACE_ROOT = Path(f"{REPO_ROOT_STR}").resolve()
_EXEC_ENGINE_BIN = _WORKSPACE_ROOT / "target" / "release" / "mcp-execution-engine"

_PORT_DEFAULTS = {
    "core": 8002,
    "skills": 8006,
    "fs": 8020,
}


def _use_rust_mcp() -> bool:
    return os.getenv("SMOLAGENTS_USE_RUST_MCP", "1").strip().lower() not in ("0", "false", "no", "off")


def _strict_rust_mcp() -> bool:
    return os.getenv("SMOLAGENTS_STRICT_RUST", "0").strip().lower() in ("1", "true", "yes", "on")


def _server_url(server: str) -> str:
    env_key = f"MCP_{server.upper()}_URL"
    default_port = _PORT_DEFAULTS[server]
    return os.getenv(env_key, f"http://127.0.0.1:{default_port}").rstrip("/")


def _call_rust_hub_tool(
    server: str,
    tool_name: str,
    payload: Dict[str, Any],
    *,
    timeout: float = 10.0,
) -> Optional[Dict[str, Any]]:
    """Panggil endpoint HTTP `/tools/call` server modular Rust.

    Mengembalikan `None` bila server tidak terjangkau (agar pemanggil bisa fallback),
    atau dict respons JSON dari server bila koneksi berhasil.
    """
    if not _use_rust_mcp():
        return None
    url = f"{_server_url(server)}/tools/call"
    try:
        resp = httpx.post(
            url,
            json={"tool": tool_name, "payload": payload},
            timeout=timeout,
        )
        if resp.status_code >= 500:
            logger.warning("Rust server %s HTTP %s untuk %s", server, resp.status_code, tool_name)
            return None
        return resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.debug("Rust server %s tidak terjangkau (%s): %s", server, tool_name, exc)
        return None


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
    rust_resp = _call_rust_hub_tool(
        "skills",
        "skill_recall",
        {"query": query, "namespace": namespace, "limit": 3},
        timeout=8.0,
    )
    if rust_resp is not None:
        if rust_resp.get("success") and isinstance(rust_resp.get("data"), dict):
            skills = rust_resp["data"].get("skills") or []
            if skills:
                items = [
                    f"### Skill: {s.get('name')}\nDeskripsi: {s.get('description')}\nTemplate/Aturan:\n{s.get('prompt_template', '')}"
                    for s in skills
                ]
                return "\n\n".join(items)
            return f"Tidak ditemukan skill spesifik untuk query '{query}'."
        if _strict_rust_mcp():
            return f"Pencarian skill '{query}' gagal pada Rust skills server: {rust_resp.get('error')}"

    try:
        from servers.skills.tools.database import recall_skills

        res = recall_skills(query=query, namespace=namespace, limit=3)
        if res.get("success") and res.get("skills"):
            items = []
            for s in res["skills"]:
                items.append(
                    f"### Skill: {s.get('name')}\nDeskripsi: {s.get('description')}\nTemplate/Aturan:\n{s.get('prompt_template', '')}"
                )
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
            "host": os.getenv("POSTGRES_HOST", "localhost"),
            "port": int(os.getenv("POSTGRES_PORT", "5433")),
            "dbname": os.getenv("POSTGRES_DB", "mcp_knowledge"),
            "user": os.getenv("POSTGRES_USER", "mcp_user"),
            "password": os.getenv("POSTGRES_PASSWORD", ""),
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
            "host": os.getenv("POSTGRES_HOST", "localhost"),
            "port": int(os.getenv("POSTGRES_PORT", "5433")),
            "dbname": os.getenv("POSTGRES_DB", "mcp_knowledge"),
            "user": os.getenv("POSTGRES_USER", "mcp_user"),
            "password": os.getenv("POSTGRES_PASSWORD", ""),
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
            "host": os.getenv("POSTGRES_HOST", "localhost"),
            "port": int(os.getenv("POSTGRES_PORT", "5433")),
            "dbname": os.getenv("POSTGRES_DB", "mcp_knowledge"),
            "user": os.getenv("POSTGRES_USER", "mcp_user"),
            "password": os.getenv("POSTGRES_PASSWORD", ""),
        }
        with psycopg.connect(**db_params, autocommit=True) as conn:
            with conn.cursor() as cur:
                # S3-1: RLS memori — set namespace pada sesi autocommit.
                cur.execute("SELECT set_config('app.namespace', %s, false)", (namespace,))
                cur.execute(
                    "INSERT INTO memories (namespace, content, created_at) VALUES (%s, %s, NOW());",
                    (namespace, content),
                )
        return "Pengalaman sukses dicatat ke Long Term Memory (LTM)."
    except Exception as e:
        return f"Gagal mencatat memori: {e}"


# =============================================================================
# 3. FILESYSTEM TOOLS (Rust `fs` / `octofs` + fallback lokal aman)
# =============================================================================
@tool
def read_workspace_file(file_path: str) -> str:
    """Membaca isi file di dalam workspace MCP secara aman (prioritas Rust octofs_read).

    Args:
        file_path: Lokasi file relatif terhadap workspace atau absolut.
    """
    target = Path(file_path) if Path(file_path).is_absolute() else _WORKSPACE_ROOT / file_path
    if not _is_safe_workspace_path(str(target)):
        return f"Error: Akses ditolak. File di luar workspace: {file_path}"

    rust_resp = _call_rust_hub_tool(
        "fs",
        "octofs_read",
        {"path": str(target), "root": str(_WORKSPACE_ROOT), "max_chars": 50000},
        timeout=8.0,
    )
    if rust_resp is not None:
        if rust_resp.get("success") and isinstance(rust_resp.get("data"), dict):
            data = rust_resp["data"]
            if data.get("status") == "ok":
                return str(data.get("content", ""))[:50000]
            return f"Error: {scrub_sensitive_data(str(data.get('error') or 'gagal membaca file'))}"
        if _strict_rust_mcp():
            return f"Error membaca file via Rust octofs: {scrub_sensitive_data(str(rust_resp.get('error')))}"

    if not target.exists():
        return f"Error: File tidak ditemukan: {file_path}"
    try:
        with open(target, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()[:50000]
    except Exception as e:
        return f"Error membaca file: {e}"


@tool
def write_workspace_file(file_path: str, content: str) -> str:
    """Menulis atau memperbarui file kode di dalam workspace MCP (prioritas Rust octofs_write).

    Args:
        file_path: Lokasi file target di dalam workspace.
        content: Isi teks lengkap yang akan ditulis.
    """
    target = Path(file_path) if Path(file_path).is_absolute() else _WORKSPACE_ROOT / file_path
    if not _is_safe_workspace_path(str(target), AccessMode.WRITE):
        return f"Error: Akses ditolak. Path berada di luar workspace atau terproteksi: {file_path}"

    rust_resp = _call_rust_hub_tool(
        "fs",
        "octofs_write",
        {"path": str(target), "content": content, "root": str(_WORKSPACE_ROOT)},
        timeout=8.0,
    )
    if rust_resp is not None:
        if rust_resp.get("success") and isinstance(rust_resp.get("data"), dict):
            data = rust_resp["data"]
            if data.get("status") == "ok":
                rel = target.relative_to(_WORKSPACE_ROOT)
                return f"Sukses menulis file: {rel} ({len(content)} karakter)"
            return f"Error menulis file: {scrub_sensitive_data(str(data.get('error') or 'octofs_write gagal'))}"
        if _strict_rust_mcp():
            return f"Error menulis file via Rust octofs: {scrub_sensitive_data(str(rust_resp.get('error')))}"

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w", encoding="utf-8") as f:
            f.write(content)
        return f"Sukses menulis file: {target.relative_to(_WORKSPACE_ROOT)} ({len(content)} karakter)"
    except Exception as e:
        return f"Error menulis file: {e}"


# =============================================================================
# 4. SHELL EXECUTOR TOOL (Rust `core:run_shell` + fallback Python)
# =============================================================================
@tool
def run_sandbox_command(command: str) -> str:
    """Menjalankan perintah inspeksi workspace ber-guard ketat tanpa shell (prioritas Rust core:run_shell).

    Args:
        command: Perintah read-only dalam allowlist binary workspace (tanpa operator shell).
    """
    rust_resp = _call_rust_hub_tool(
        "core",
        "run_shell",
        {"command": command},
        timeout=35.0,
    )
    if rust_resp is not None:
        if rust_resp.get("success") and isinstance(rust_resp.get("data"), dict):
            data = rust_resp["data"]
            stdout = data.get("stdout") or ""
            stderr = data.get("stderr") or ""
            out = stdout + (f"\nSTDERR:\n{stderr}" if stderr else "")
            return out.strip()[:10000] or "Perintah selesai tanpa output (exit code 0)."
        code = rust_resp.get("error_code") or "COMMAND_REJECTED"
        detail = rust_resp.get("error") or "perintah ditolak"
        return f"Perintah ditolak oleh guard ({code}): {scrub_sensitive_data(str(detail))}"
    if _strict_rust_mcp():
        return "Perintah ditolak: Rust core server (:8002) tidak terjangkau."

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
# 5. TEST RUNNER TOOL (Rust `core:run_tests` + fallback Python)
# =============================================================================
@tool
def run_tests(path: str, framework: str = "auto", pattern: str = "") -> str:
    """Menjalankan test suite proyek (pytest/npm_test) via Rust ``core:run_tests`` atau fallback Python.

    Args:
        path: Direktori/berkas target test relatif workspace (mis. 'servers' atau 'shared/tests').
        framework: 'auto' | 'pytest' | 'npm' (default 'auto').
        pattern: Ekspresi filter test opsional (-k untuk pytest).
    """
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

    rust_resp = _call_rust_hub_tool("core", "run_tests", payload, timeout=120.0)
    if rust_resp is not None:
        if rust_resp.get("success") and isinstance(rust_resp.get("data"), dict):
            data = rust_resp["data"]
            out = (data.get("stdout") or "") + (f"\nSTDERR:\n{data['stderr']}" if data.get("stderr") else "")
            status = "PASSED" if data.get("passed_run") else f"FAILED (rc={data.get('returncode')})"
            return f"[{status}]\n{out.strip()[:10000]}".strip()
        code = rust_resp.get("error_code") or "RUN_TESTS_ERROR"
        return f"Eksekusi run_tests ditolak ({code}): {scrub_sensitive_data(str(rust_resp.get('error') or ''))}"
    if _strict_rust_mcp():
        return "Eksekusi run_tests ditolak: Rust core server (:8002) tidak terjangkau."

    from servers.core.tools.dev_tasks import RunTestsTool

    res = _run_coro_sync(RunTestsTool().execute(payload))
    if not res.success:
        return f"Eksekusi run_tests ditolak ({res.error_code}): {scrub_sensitive_data(res.error or '')}"
    data = res.data or {}
    out = (data.get("stdout") or "") + (f"\nSTDERR:\n{data['stderr']}" if data.get("stderr") else "")
    status = "PASSED" if data.get("passed_run") else f"FAILED (rc={data.get('returncode')})"
    return f"[{status}]\n{out.strip()[:10000]}".strip()


# =============================================================================
# 6. AST SYNTAX VALIDATOR (Rust `mcp-execution-engine` / tree-sitter)
# =============================================================================
@tool
def validate_syntax(language: str, code: str) -> str:
    """Memvalidasi sintaks Python/JavaScript/TypeScript via tree-sitter di `mcp-execution-engine` (tanpa eksekusi).

    Args:
        language: Bahasa sumber ('python' | 'javascript' | 'typescript').
        code: Cuplikan kode yang akan diperiksa sintaksnya.
    """
    lang = (language or "").strip().lower()
    if lang not in {"python", "javascript", "typescript"}:
        return f"Bahasa tidak didukung: {language!r} (pilih python, javascript, atau typescript)."
    if not _EXEC_ENGINE_BIN.is_file():
        return "Validator sintaks Rust (mcp-execution-engine) belum di-build; lewati atau gunakan run_tests."

    sandbox_root = _WORKSPACE_ROOT / "storage" / "tmp" / "exec-sandbox"
    sandbox_root.mkdir(parents=True, exist_ok=True)
    req_lines = "\n".join(
        [
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {},
                        "clientInfo": {"name": "smolagents", "version": "1.0"},
                    },
                }
            ),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {
                        "name": "validate_syntax",
                        "arguments": {"language": lang, "code": code},
                    },
                }
            ),
        ]
    ) + "\n"

    try:
        proc = subprocess.run(
            [str(_EXEC_ENGINE_BIN), "--workspace", str(sandbox_root)],
            input=req_lines,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except Exception as exc:  # noqa: BLE001
        return f"Gagal menjalankan mcp-execution-engine: {scrub_sensitive_data(str(exc))}"

    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        if msg.get("id") == 2:
            if "error" in msg:
                return f"Error validate_syntax: {msg['error']}"
            content = (msg.get("result") or {}).get("content") or []
            if content and isinstance(content[0], dict):
                return str(content[0].get("text", ""))
            return json.dumps(msg.get("result"), ensure_ascii=False)

    return f"Respons validate_syntax tidak ditemukan (rc={proc.returncode})."
