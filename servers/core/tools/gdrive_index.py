"""MCP tool untuk menjalankan harness indeks Google Drive yang telah ditetapkan."""
from __future__ import annotations

import sys
from typing import Any, Dict

from servers import security_primitives
from servers.core.tools.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from servers.security_primitives import AccessMode, run_exec_guarded, scrub_sensitive_data

MAX_GDRIVE_TIMEOUT = 600
MAX_OUTPUT_BYTES = 1_048_576
ALLOWED_PARAMETERS = frozenset({"year", "dry_run", "timeout_sec"})
APP_RUNNER_REL = ("apps", "gdrive-index", "run_gdrive_index.py")
LEGACY_WRAPPER_REL = ("scripts", "run_gdrive_index.py")


@register_tool
class GDriveIndexRefreshTool(BaseTool):
    """Jalankan wrapper indeks GDrive tetap, bukan perintah atau skrip arbitrer."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="gdrive_index_refresh",
            description=(
                "Menjalankan scripts/run_gdrive_index.py dengan tahun yang divalidasi. "
                "Mode dry-run default tidak mengubah README, tetapi dapat memperbarui "
                "cache dan laporan validasi."
            ),
            parameters=[
                ToolParameter("year", "integer", "Tahun indeks (1..9999)", required=False, default=2026),
                ToolParameter(
                    "dry_run",
                    "boolean",
                    "Default true; false meminta generator menulis blok indeks README",
                    required=False,
                    default=True,
                ),
                ToolParameter(
                    "timeout_sec",
                    "integer",
                    "Batas waktu generator dalam detik (1..600)",
                    required=False,
                    default=600,
                ),
            ],
            returns="JSON berisi mode, status proses, ringkasan stdout/stderr, dan durasi",
            idempotent=False,
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        if set(payload) - ALLOWED_PARAMETERS:
            return ToolResult.failure(
                "ARGUMENT_NOT_ALLOWED: parameter tambahan tidak diizinkan",
                "ARGUMENT_NOT_ALLOWED",
            )

        year = payload.get("year", 2026)
        if isinstance(year, bool) or not isinstance(year, int) or not 1 <= year <= 9999:
            return ToolResult.failure(
                "ARGUMENT_NOT_ALLOWED: year harus integer 1..9999",
                "ARGUMENT_NOT_ALLOWED",
            )

        dry_run = payload.get("dry_run", True)
        if not isinstance(dry_run, bool):
            return ToolResult.failure(
                "ARGUMENT_NOT_ALLOWED: dry_run harus boolean",
                "ARGUMENT_NOT_ALLOWED",
            )

        timeout_sec = payload.get("timeout_sec", MAX_GDRIVE_TIMEOUT)
        if (
            isinstance(timeout_sec, bool)
            or not isinstance(timeout_sec, int)
            or not 1 <= timeout_sec <= MAX_GDRIVE_TIMEOUT
        ):
            return ToolResult.failure(
                f"ARGUMENT_NOT_ALLOWED: timeout_sec harus integer 1..{MAX_GDRIVE_TIMEOUT}",
                "ARGUMENT_NOT_ALLOWED",
            )

        root = security_primitives.WORKSPACE_ROOT.resolve()
        app_runner = root.joinpath(*APP_RUNNER_REL)
        legacy_wrapper = root.joinpath(*LEGACY_WRAPPER_REL)
        script_path = app_runner if app_runner.is_file() else legacy_wrapper
        safe_script, path_error = security_primitives.resolve_safe_path(
            str(script_path), AccessMode.READ
        )
        if safe_script is None or not safe_script.is_file():
            return ToolResult.failure(
                f"SCRIPT_NOT_CONFIGURED: wrapper tidak dapat diakses ({path_error or 'tidak ditemukan'})",
                "SCRIPT_NOT_CONFIGURED",
            )

        argv = [
            sys.executable,
            str(safe_script),
            "--year",
            str(year),
            "--timeout",
            str(timeout_sec),
        ]
        if dry_run:
            argv.append("--dry-run")

        try:
            result = await run_exec_guarded(
                argv,
                cwd=root,
                timeout=float(timeout_sec + 10),
                max_output_bytes=MAX_OUTPUT_BYTES,
            )
        except OSError as exc:
            detail = scrub_sensitive_data(str(exc))
            return ToolResult.failure(
                f"EXECUTION_FAILED: {detail}",
                "EXECUTION_FAILED",
            )

        stdout = scrub_sensitive_data(result["stdout"])
        stderr = scrub_sensitive_data(result["stderr"])
        context = {
            "year": year,
            "mode": "dry-run" if dry_run else "apply",
            "returncode": result["returncode"],
            "stdout": stdout,
            "stderr": stderr,
            "truncated": bool(result["truncated"]),
            "elapsed_ms": result["elapsed_ms"],
            "_security_context": {
                "untrusted_external_data": True,
                "invariant_2_notice": "PASSIVE_DATA_ONLY",
            },
        }

        if result["timed_out"]:
            return ToolResult.failure(
                f"SANDBOX_TIMEOUT: eksekusi melampaui {timeout_sec + 10} detik",
                "SANDBOX_TIMEOUT",
                context=context,
            )
        if result["returncode"] != 0:
            error_code = "GENERATOR_TIMEOUT" if result["returncode"] == 124 else "GENERATOR_FAILED"
            return ToolResult.failure(
                f"{error_code}: wrapper berakhir dengan kode {result['returncode']}",
                error_code,
                context=context,
            )

        return ToolResult.success(context)


__all__ = ["GDriveIndexRefreshTool"]
