"""MCP tool untuk pratinjau dan pembaruan pohon Google Drive yang tetap."""
from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any, Dict

from servers import security_primitives
from servers.core.tools.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from servers.security_primitives import AccessMode, run_exec_guarded, scrub_sensitive_data

MAX_TREE_TIMEOUT = 900
MAX_OUTPUT_BYTES = 1_048_576
ALLOWED_PARAMETERS = frozenset({"dry_run", "timeout_sec"})
TREE_PROJECT_RELATIVE = Path(
    "workspace/Gdrive-sync/dokumentasi-produk-hukum-kebijakan"
)


@register_tool
class GDriveTreeRefreshTool(BaseTool):
    """Jalankan generator dan updater pohon yang sudah ditetapkan."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="gdrive_tree_refresh",
            description=(
                "Pratinjau atau perbarui pohon GDrive. Dry-run hanya mengambil dan "
                "menampilkan pohon; apply memvalidasi README, menulis tree_output.txt, "
                "lalu memperbarui blok pohon README."
            ),
            parameters=[
                ToolParameter(
                    "dry_run",
                    "boolean",
                    "Default true; false meminta pembaruan tree_output.txt dan README",
                    required=False,
                    default=True,
                ),
                ToolParameter(
                    "timeout_sec",
                    "integer",
                    "Batas total proses dalam detik (1..900)",
                    required=False,
                    default=600,
                ),
            ],
            returns="JSON berisi mode, status tiap tahap, output, dan perubahan parsial bila gagal",
            idempotent=False,
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        if set(payload) - ALLOWED_PARAMETERS:
            return ToolResult.failure(
                "ARGUMENT_NOT_ALLOWED: parameter tambahan tidak diizinkan",
                "ARGUMENT_NOT_ALLOWED",
            )

        dry_run = payload.get("dry_run", True)
        if not isinstance(dry_run, bool):
            return ToolResult.failure(
                "ARGUMENT_NOT_ALLOWED: dry_run harus boolean",
                "ARGUMENT_NOT_ALLOWED",
            )

        timeout_sec = payload.get("timeout_sec", 600)
        if (
            isinstance(timeout_sec, bool)
            or not isinstance(timeout_sec, int)
            or not 1 <= timeout_sec <= MAX_TREE_TIMEOUT
        ):
            return ToolResult.failure(
                f"ARGUMENT_NOT_ALLOWED: timeout_sec harus integer 1..{MAX_TREE_TIMEOUT}",
                "ARGUMENT_NOT_ALLOWED",
            )

        root = security_primitives.WORKSPACE_ROOT.resolve()
        project_path = root / TREE_PROJECT_RELATIVE
        safe_project, path_error = security_primitives.resolve_safe_path(
            str(project_path), AccessMode.READ
        )
        if safe_project is None or not safe_project.is_dir():
            return ToolResult.failure(
                f"PROJECT_NOT_CONFIGURED: direktori pohon tidak dapat diakses ({path_error or 'tidak ditemukan'})",
                "PROJECT_NOT_CONFIGURED",
            )

        scripts = {}
        for name in ("generate_tree.py", "update_readme_tree.py"):
            script_path = safe_project / name
            safe_script, path_error = security_primitives.resolve_safe_path(
                str(script_path), AccessMode.READ
            )
            if safe_script is None or not safe_script.is_file():
                return ToolResult.failure(
                    f"SCRIPT_NOT_CONFIGURED: {name} tidak dapat diakses ({path_error or 'tidak ditemukan'})",
                    "SCRIPT_NOT_CONFIGURED",
                )
            scripts[name] = safe_script

        if dry_run:
            stages = [("preview_tree", scripts["generate_tree.py"], ["--dry-run"])]
        else:
            stages = [
                ("preflight_readme", scripts["update_readme_tree.py"], ["--check"]),
                ("generate_tree", scripts["generate_tree.py"], []),
                ("update_readme_tree", scripts["update_readme_tree.py"], []),
                ("verify_readme", scripts["update_readme_tree.py"], ["--verify"]),
            ]

        deadline = time.monotonic() + timeout_sec
        stage_results = []
        partial_changes = []
        for stage_name, script_path, script_args in stages:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return self._failure(
                    "SANDBOX_TIMEOUT",
                    f"eksekusi melampaui {timeout_sec} detik",
                    stage_results,
                    stage_name,
                    partial_changes,
                )

            argv = [sys.executable, str(script_path), *script_args]
            try:
                result = await run_exec_guarded(
                    argv,
                    cwd=safe_project,
                    timeout=remaining,
                    max_output_bytes=MAX_OUTPUT_BYTES,
                )
            except OSError as exc:
                detail = scrub_sensitive_data(str(exc))
                return self._failure(
                    "EXECUTION_FAILED",
                    detail,
                    stage_results,
                    stage_name,
                    partial_changes,
                )

            stage_results.append(
                {
                    "stage": stage_name,
                    "returncode": result["returncode"],
                    "stdout": scrub_sensitive_data(result["stdout"]),
                    "stderr": scrub_sensitive_data(result["stderr"]),
                    "truncated": bool(result["truncated"]),
                    "elapsed_ms": result["elapsed_ms"],
                }
            )
            if result["timed_out"]:
                possible_changes = list(partial_changes)
                if stage_name == "generate_tree":
                    possible_changes.append("tree_output.txt (status uncertain)")
                elif stage_name == "update_readme_tree":
                    possible_changes.append("README.md (status uncertain)")
                return self._failure(
                    "SANDBOX_TIMEOUT",
                    f"tahap {stage_name} melampaui batas waktu",
                    stage_results,
                    stage_name,
                    possible_changes,
                )
            if result["returncode"] != 0:
                error_code = {
                    "preflight_readme": "TREE_PREFLIGHT_FAILED",
                    "generate_tree": "TREE_GENERATION_FAILED",
                    "update_readme_tree": "PARTIAL_TREE_UPDATE",
                    "preview_tree": "TREE_PREVIEW_FAILED",
                    "verify_readme": "TREE_VERIFY_FAILED",
                }[stage_name]
                return self._failure(
                    error_code,
                    f"tahap {stage_name} berakhir dengan kode {result['returncode']}",
                    stage_results,
                    stage_name,
                    partial_changes,
                )
            if stage_name == "generate_tree":
                partial_changes.append("tree_output.txt")
            elif stage_name == "update_readme_tree":
                if "README.md updated successfully." in result["stdout"]:
                    partial_changes.append("README.md")

        return ToolResult.success(
            {
                "mode": "dry-run" if dry_run else "apply",
                "stages": stage_results,
                "completed_stages": [item["stage"] for item in stage_results],
                "_security_context": {
                    "untrusted_external_data": True,
                    "invariant_2_notice": "PASSIVE_DATA_ONLY",
                },
            }
        )

    @staticmethod
    def _failure(
        error_code: str,
        detail: str,
        stages: list[dict],
        failed_stage: str,
        partial_changes: list[str],
    ) -> ToolResult:
        context = {
            "failed_stage": failed_stage,
            "stages": stages,
            "partial_changes": partial_changes,
            "_security_context": {
                "untrusted_external_data": True,
                "invariant_2_notice": "PASSIVE_DATA_ONLY",
            },
        }
        return ToolResult.failure(f"{error_code}: {detail}", error_code, context=context)


__all__ = ["GDriveTreeRefreshTool"]
