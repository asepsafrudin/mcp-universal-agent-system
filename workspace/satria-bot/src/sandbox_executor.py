"""
src/sandbox_executor.py — Satria Remote Sandbox Executor (Layer 5)

Modul eksekusi terisolasi untuk Remote CLI & Android API Satria Bot.
Mengimplementasikan spesifikasi RFC-004:
1. Strict RBAC: Hanya Superadmin Asep yang berhak mengakses terminal.
2. Dual-Tier Sandbox:
   - Tier 1: Virtualenv lokal tanpa sudo (SandboxRunner & EnforcementMiddleware).
   - Streaming Shell: Asinkron streaming stdout/stderr untuk Server-Sent Events (SSE).
3. Human-in-the-Loop (HITL): Mendeteksi operasi berisiko tinggi sebelum dieksekusi.
4. Storage Isolation & No-Sudo Enforcement deterministik.
"""

import asyncio
import os
import re
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from collections.abc import AsyncGenerator

# Bootstrap path terpusat (audit P0-2) — menyediakan core/mcp-unified untuk
# re-use komponen sandbox yang sudah ada (SandboxRunner & EnforcementMiddleware).
from _bootstrap_path import ensure_paths

ensure_paths()

# Root repo diturunkan dari lokasi modul, bukan literal host: gerbang jail
# sandbox harus sah di runner CI maupun pada klon di path lain (TASK-349).
# Sifat fail-closed dipertahankan — setiap path di luar root repo tetap ditolak
# oleh pemeriksaan `is_relative_to(WORKSPACE_ROOT)` di bawah.
WORKSPACE_ROOT = Path(__file__).resolve().parents[3]


class EnforcementError(Exception):
    """Kesalahan penegakan kebijakan keamanan sandbox."""


HAS_MCP_CORE = True

# Identitas Superadmin resmi (JID WhatsApp). Tidak ada klaim string literal:
# identitas lain diverifikasi terhadap profil di PostgreSQL (S1-7).
SUPERADMIN_IDENTIFIERS = frozenset([
    "191022999048285@lid",   # WhatsApp LID resmi Asep PUU
])

# Daftar pola berbahaya yang diblokir mutlak
FORBIDDEN_PATTERNS = [
    r"\bsudo\b",                             # Larangan mutlak sudo (AGENTS.md §7)
    r":\(\)\s*\{\s*:\|\:&\s*\};:",          # Fork bomb
    r"\brm\s+-[rR][fF]\s+/(?:\s|$|\*)",     # rm -rf root
    r"\bchmod\s+-R\s+777\s+/(?:\s|$|\*)",   # Recursive chmod 777 root
    r"\bmkfs\b",                   # Format filesystem
    r"\bdd\s+if=",                 # Direct disk manipulation
]

# Daftar pola tindakan berisiko yang memicu Human-in-the-Loop (HITL)
HITL_PATTERNS = [
    (r"\bsystemctl\s+(restart|stop|disable)\b", "Perubahan status service systemd"),
    (r"\bgit\s+(reset\s+--hard|clean\s+-fd|push\s+--force)\b", "Modifikasi paksa riwayat git"),
    (r"\brm\s+-[rR][fF]\b", "Penghapusan direktori rekursif"),
    (r"\bkill\s+-9\b", "Penghentian paksa proses (SIGKILL)"),
    (r"\b(pkill|killall)\b", "Penghentian massal proses"),
    (r"\b(drop|truncate)\s+table\b", "DML/DDL penghapusan data database"),
]


@dataclass
class CommandValidationResult:
    is_valid: bool
    risk_level: str  # "safe" | "medium" | "high" | "blocked"
    needs_hitl: bool
    reason: str | None = None
    hitl_action_desc: str | None = None


class SatriaSandboxExecutor:
    """
    Executor deterministik untuk mengelola eksekusi perintah CLI dan skrip
    di lingkungan terisolasi dengan proteksi RBAC dan streaming output.
    """

    @staticmethod
    def verify_rbac(user_identifier: str) -> bool:
        """Validasi hak akses Superadmin berdasarkan identitas terverifikasi.

        Sumber kebenaran: JID resmi (konstanta), allowlist env darurat
        ``SATRIA_SUPERADMIN_IDS``, atau profil ``member_profiles`` dengan
        ``functional_role = SUPERADMIN``. Klaim string seperti ``superadmin``
        tidak lagi diterima (S1-7).
        """
        if not user_identifier or not str(user_identifier).strip():
            return False
        cleaned = str(user_identifier).strip()
        allowed = {item.lower() for item in SUPERADMIN_IDENTIFIERS}
        extra = os.getenv("SATRIA_SUPERADMIN_IDS", "")
        allowed |= {item.strip().lower() for item in extra.split(",") if item.strip()}
        if cleaned.lower() in allowed:
            return True
        try:
            from servers.identity_rbac import FunctionalRole, resolve_unified_profile

            profile = resolve_unified_profile(whatsapp_id=cleaned)
            return (
                profile.resolved_from == "postgres"
                and profile.functional_role == FunctionalRole.SUPERADMIN
            )
        except Exception:  # noqa: BLE001
            return False

    @staticmethod
    def validate_command(command: str) -> CommandValidationResult:
        """
        Validasi keselamatan perintah shell sebelum dieksekusi.
        Memeriksa pola terlarang dan menentukan apakah butuh konfirmasi HITL.
        """
        if not command or not command.strip():
            return CommandValidationResult(
                is_valid=False,
                risk_level="blocked",
                needs_hitl=False,
                reason="Perintah kosong tidak dapat dieksekusi."
            )

        cmd_clean = command.strip()

        # 1. Cek pola terlarang mutlak (Blocked)
        for pattern in FORBIDDEN_PATTERNS:
            if re.search(pattern, cmd_clean, re.IGNORECASE):
                return CommandValidationResult(
                    is_valid=False,
                    risk_level="blocked",
                    needs_hitl=False,
                    reason=f"Pelanggaran Keamanan: Perintah mengandung pola terlarang ({pattern})."
                )

        # 2. Cek pola Human-in-the-Loop (HITL)
        for pattern, desc in HITL_PATTERNS:
            if re.search(pattern, cmd_clean, re.IGNORECASE):
                return CommandValidationResult(
                    is_valid=True,
                    risk_level="high",
                    needs_hitl=True,
                    reason="Perintah berisiko tinggi terdeteksi.",
                    hitl_action_desc=desc
                )

        # 3. Perintah aman
        return CommandValidationResult(
            is_valid=True,
            risk_level="safe",
            needs_hitl=False
        )

    @classmethod
    def execute_python_script(
        cls,
        script_path: str,
        args: list[str] | None = None,
        timeout_seconds: int = 60,
    ) -> dict[str, Any]:
        """
        Eksekusi skrip Python via Tier 1 Sandbox (virtualenv di .venv).
        Menerapkan pembatasan path allowlist (wajib dalam WORKSPACE_ROOT).
        """
        try:
            resolved = Path(script_path).resolve()
            # Validasi allowlist: harus berada di dalam WORKSPACE_ROOT dan bukan di sistem
            is_allowed = resolved.is_relative_to(WORKSPACE_ROOT)
            if not is_allowed or any(str(resolved).startswith(sys_p) for sys_p in ("/etc", "/tmp", "/root", "/proc")):
                return {
                    "success": False,
                    "exit_code": -1,
                    "stdout": "",
                    "stderr": (
                        f"Pelanggaran Kebijakan: Skrip '{script_path}' di luar "
                        "direktori kerja yang diizinkan (allowlist)."
                    ),
                    "duration_ms": 0.0,
                    "error_summary": "EnforcementError",
                }

            if not resolved.exists():
                return {
                    "success": False,
                    "exit_code": -1,
                    "stdout": "",
                    "stderr": f"Berkas skrip '{script_path}' tidak ditemukan.",
                    "duration_ms": 0.0,
                    "error_summary": "FileNotFound",
                }

            python_bin = WORKSPACE_ROOT / ".venv" / "bin" / "python"
            if not python_bin.exists():
                python_bin = Path(sys.executable)

            cmd = [str(python_bin), str(resolved)]
            if args:
                cmd.extend(args)

            t0 = time.perf_counter()
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                cwd=str(WORKSPACE_ROOT),
            )
            duration = round((time.perf_counter() - t0) * 1000, 2)
            return {
                "success": proc.returncode == 0,
                "exit_code": proc.returncode,
                "stdout": proc.stdout,
                "stderr": proc.stderr,
                "duration_ms": duration,
                "error_summary": None if proc.returncode == 0 else "ScriptExecutionFailed",
            }
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "exit_code": 124,
                "stdout": "",
                "stderr": f"Batas waktu eksekusi skrip ({timeout_seconds}s) terlampaui.",
                "duration_ms": float(timeout_seconds * 1000),
                "error_summary": "Timeout",
            }
        except Exception as e:
            return {
                "success": False,
                "exit_code": -1,
                "stdout": "",
                "stderr": f"Kesalahan eksekusi sandbox: {str(e)}",
                "duration_ms": 0.0,
                "error_summary": "ExecutionError",
            }

    @classmethod
    async def execute_command_stream(
        cls,
        command: str,
        cwd: str | None = None,
        timeout_seconds: int = 30,
    ) -> AsyncGenerator[dict[str, Any], None]:
        """
        Eksekusi perintah shell secara asinkron dengan streaming output
        baris per baris. Sangat cocok untuk Server-Sent Events (SSE).
        """
        validation = cls.validate_command(command)
        if not validation.is_valid:
            yield {
                "type": "error",
                "text": f"❌ {validation.reason}\n",
                "exit_code": -1
            }
            return

        working_dir = Path(cwd).resolve() if cwd else WORKSPACE_ROOT

        # Guard cwd (Audit Fase 1, P1-8): hanya direktori di dalam workspace
        # root yang boleh dipakai, agar sandbox tidak dapat dilewati lewat
        # direktori kerja di luar /home/aseps/MCP.
        if not working_dir.is_relative_to(WORKSPACE_ROOT):
            yield {
                "type": "error",
                "text": f"❌ Ditolak: cwd di luar workspace root: {working_dir}\n",
                "exit_code": -1,
                "duration_ms": 0.0,
            }
            return

        start_time = time.time()
        trace_id = f"TRC-{int(start_time)}-{uuid.uuid4().hex[:6].upper()}"

        yield {
            "type": "start",
            "trace_id": trace_id,
            "command": command,
            "cwd": str(working_dir)
        }

        try:
            # Jalankan subprocess non-root sebagai user proses saat ini (aseps)
            proc = await asyncio.create_subprocess_shell(
                command,
                cwd=str(working_dir),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=os.environ.copy()
            )

            # Gunakan hard timeout terhitung dari start_time
            try:
                while True:
                    elapsed = time.time() - start_time
                    remaining = timeout_seconds - elapsed
                    if remaining <= 0:
                        raise TimeoutError()

                    out_task = asyncio.create_task(proc.stdout.readline())
                    err_task = asyncio.create_task(proc.stderr.readline())

                    done, pending = await asyncio.wait(
                        [out_task, err_task],
                        return_when=asyncio.FIRST_COMPLETED,
                        timeout=remaining
                    )

                    if not done:
                        for task in pending:
                            task.cancel()
                        raise TimeoutError()

                    has_data = False
                    for task in done:
                        data = task.result()
                        if data:
                            has_data = True
                            if task == out_task:
                                yield {"type": "stdout", "text": data.decode("utf-8", errors="replace")}
                            else:
                                yield {"type": "stderr", "text": data.decode("utf-8", errors="replace")}

                    for task in pending:
                        task.cancel()

                    if not has_data and proc.returncode is not None:
                        break

                    # Jika kedua stream selesai
                    if proc.stdout.at_eof() and proc.stderr.at_eof():
                        break

                await asyncio.wait_for(proc.wait(), timeout=3.0)

            except TimeoutError:
                try:
                    proc.terminate()
                    await asyncio.sleep(0.3)
                    if proc.returncode is None:
                        proc.kill()
                except ProcessLookupError:
                    pass
                yield {
                    "type": "error",
                    "text": f"\n⏱️ Eksekusi terhenti: Batas waktu timeout ({timeout_seconds}s) tercapai.\n",
                    "exit_code": 124
                }
                return

            duration_ms = round((time.time() - start_time) * 1000, 2)
            yield {
                "type": "done",
                "exit_code": proc.returncode,
                "duration_ms": duration_ms,
                "success": (proc.returncode == 0)
            }

        except Exception as exc:
            duration_ms = round((time.time() - start_time) * 1000, 2)
            yield {
                "type": "error",
                "text": f"\n❌ Gagal menjalankan proses: {str(exc)}\n",
                "exit_code": 1,
                "duration_ms": duration_ms
            }
