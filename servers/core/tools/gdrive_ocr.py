"""MCP tools untuk batch OCR PDF scan dan pencarian teks/fuzzy indeks GDrive."""
from __future__ import annotations

import json
import re
import sys
from typing import Any, Dict

from servers import security_primitives
from servers.core.tools.base import (
    BaseTool,
    ToolDefinition,
    ToolParameter,
    ToolResult,
    register_tool,
)
from servers.security_primitives import AccessMode, run_exec_guarded, scrub_sensitive_data

MAX_OCR_TIMEOUT = 600
MAX_OUTPUT_BYTES = 1_048_576
OCR_SCRIPT_REL = ("apps", "gdrive-index", "ocr_scan_pdfs.py")
SEARCH_SCRIPT_REL = ("apps", "gdrive-index", "search_index_text.py")
FILE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{5,128}$")

OCR_ALLOWED_PARAMS = frozenset({"file_id", "force", "limit", "engine", "timeout_sec"})
SEARCH_ALLOWED_PARAMS = frozenset({"query", "fuzzy_threshold", "limit"})


def _resolve_app_script(rel_parts: tuple[str, ...]):
    """Resolusi aman skrip kanonik di dalam workspace tanpa path traversal."""
    root = security_primitives.WORKSPACE_ROOT.resolve()
    target = root.joinpath(*rel_parts)
    if not target.is_file():
        return None
    safe_script, path_error = security_primitives.resolve_safe_path(str(target), AccessMode.READ)
    if safe_script is None:
        raise ValueError(path_error or "path di luar workspace")
    return safe_script


@register_tool
class GDriveOcrRefreshTool(BaseTool):
    """Jalankan batch OCR lokal (Tesseract/DocTR) untuk PDF scan di cache GDrive."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="gdrive_ocr_refresh",
            description=(
                "Menjalankan batch OCR lokal secara idempoten (default Rust oar-ocr via "
                "shared/ocr_worker.py dengan fallback tesseract) terhadap PDF hasil scan "
                "di storage/admin_data/gdrive_index/files/ dan menyimpan teks per halaman."
            ),
            parameters=[
                ToolParameter("file_id", "string", "Opsional: satu file_id GDrive tertentu", required=False),
                ToolParameter("force", "boolean", "Paksa OCR ulang meski hash sama", required=False, default=False),
                ToolParameter("limit", "integer", "Batas jumlah PDF yang diproses (1..500)", required=False),
                ToolParameter("engine", "string", "Mesin OCR: oar (default), tesseract, atau doctr", required=False, default="oar"),
                ToolParameter("timeout_sec", "integer", "Batas waktu proses dalam detik (1..600)", required=False, default=600),
            ],
            returns="JSON ringkasan jumlah berkas diproses, dilewati, gagal, dan halaman OCR",
            idempotent=False,
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        if set(payload) - OCR_ALLOWED_PARAMS:
            return ToolResult.failure(
                "ARGUMENT_NOT_ALLOWED: parameter tambahan tidak diizinkan",
                "ARGUMENT_NOT_ALLOWED",
            )

        file_id = payload.get("file_id")
        if file_id is not None and (not isinstance(file_id, str) or not FILE_ID_RE.match(file_id)):
            return ToolResult.failure(
                "ARGUMENT_NOT_ALLOWED: file_id tidak valid",
                "ARGUMENT_NOT_ALLOWED",
            )

        force = payload.get("force", False)
        if not isinstance(force, bool):
            return ToolResult.failure("ARGUMENT_NOT_ALLOWED: force harus boolean", "ARGUMENT_NOT_ALLOWED")

        limit = payload.get("limit")
        if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500):
            return ToolResult.failure("ARGUMENT_NOT_ALLOWED: limit harus integer 1..500", "ARGUMENT_NOT_ALLOWED")

        engine = payload.get("engine", "oar")
        if engine not in ("oar", "tesseract", "doctr"):
            return ToolResult.failure("ARGUMENT_NOT_ALLOWED: engine harus oar, tesseract, atau doctr", "ARGUMENT_NOT_ALLOWED")

        timeout_sec = payload.get("timeout_sec", MAX_OCR_TIMEOUT)
        if isinstance(timeout_sec, bool) or not isinstance(timeout_sec, int) or not 1 <= timeout_sec <= MAX_OCR_TIMEOUT:
            return ToolResult.failure(
                f"ARGUMENT_NOT_ALLOWED: timeout_sec harus integer 1..{MAX_OCR_TIMEOUT}",
                "ARGUMENT_NOT_ALLOWED",
            )

        try:
            script_path = _resolve_app_script(OCR_SCRIPT_REL)
        except Exception as exc:  # noqa: BLE001
            return ToolResult.failure(f"PATH_OUTSIDE_WORKSPACE: {exc}", "PATH_OUTSIDE_WORKSPACE")

        if script_path is None:
            return ToolResult.failure("RUNNER_NOT_FOUND: apps/gdrive-index/ocr_scan_pdfs.py tidak ditemukan", "RUNNER_NOT_FOUND")

        argv = [sys.executable, str(script_path), "--engine", engine, "--json"]
        if file_id is not None:
            argv.extend(["--file-id", file_id])
        if force:
            argv.append("--force")
        if limit is not None:
            argv.extend(["--limit", str(limit)])

        exec_res = await run_exec_guarded(
            argv,
            cwd=str(security_primitives.WORKSPACE_ROOT),
            timeout=timeout_sec,
            max_output_bytes=MAX_OUTPUT_BYTES,
        )
        if exec_res["timed_out"]:
            return ToolResult.failure(f"OCR_TIMEOUT: melebihi {timeout_sec} detik", "OCR_TIMEOUT")
        if exec_res["returncode"] != 0:
            return ToolResult.failure(
                f"OCR_FAILED: {scrub_sensitive_data(exec_res['stderr'] or exec_res['stdout'])}",
                "OCR_FAILED",
            )

        try:
            parsed = json.loads(exec_res["stdout"].strip().splitlines()[-1])
        except Exception:
            parsed = {"raw_output": scrub_sensitive_data(exec_res["stdout"])}

        return ToolResult(
            success=True,
            data={
                "summary": parsed,
                "elapsed_ms": exec_res["elapsed_ms"],
                "_security_context": {"untrusted_external_data": True},
            },
        )


@register_tool
class GDriveIndexSearchTool(BaseTool):
    """Cari kata kunci (nama, jabatan, nomor) pada hasil OCR seluruh halaman GDrive."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="gdrive_index_search",
            description=(
                "Mencari kata kunci pada seluruh halaman PDF (digital & OCR) di indeks GDrive "
                "dengan dukungan pencocokan fuzzy untuk variasi ejaan."
            ),
            parameters=[
                ToolParameter("query", "string", "Kata kunci pencarian (1..200 karakter)", required=True),
                ToolParameter("fuzzy_threshold", "number", "Ambang batas fuzzy 0.5..1.0", required=False, default=0.80),
                ToolParameter("limit", "integer", "Maksimal hasil (1..100)", required=False, default=20),
            ],
            returns="JSON daftar dokumen, nomor halaman, tipe kecocokan, skor, tautan Drive, dan cuplikan",
            idempotent=True,
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        if set(payload) - SEARCH_ALLOWED_PARAMS:
            return ToolResult.failure(
                "ARGUMENT_NOT_ALLOWED: parameter tambahan tidak diizinkan",
                "ARGUMENT_NOT_ALLOWED",
            )

        query = payload.get("query")
        if not isinstance(query, str) or not 1 <= len(query.strip()) <= 200:
            return ToolResult.failure(
                "ARGUMENT_NOT_ALLOWED: query harus string 1..200 karakter",
                "ARGUMENT_NOT_ALLOWED",
            )

        fuzzy_threshold = payload.get("fuzzy_threshold", 0.80)
        if (
            isinstance(fuzzy_threshold, bool)
            or not isinstance(fuzzy_threshold, (int, float))
            or not 0.5 <= float(fuzzy_threshold) <= 1.0
        ):
            return ToolResult.failure(
                "ARGUMENT_NOT_ALLOWED: fuzzy_threshold harus angka 0.5..1.0",
                "ARGUMENT_NOT_ALLOWED",
            )

        limit = payload.get("limit", 20)
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            return ToolResult.failure("ARGUMENT_NOT_ALLOWED: limit harus integer 1..100", "ARGUMENT_NOT_ALLOWED")

        try:
            script_path = _resolve_app_script(SEARCH_SCRIPT_REL)
        except Exception as exc:  # noqa: BLE001
            return ToolResult.failure(f"PATH_OUTSIDE_WORKSPACE: {exc}", "PATH_OUTSIDE_WORKSPACE")

        if script_path is None:
            return ToolResult.failure("RUNNER_NOT_FOUND: apps/gdrive-index/search_index_text.py tidak ditemukan", "RUNNER_NOT_FOUND")

        argv = [
            sys.executable,
            str(script_path),
            query.strip(),
            "--fuzzy-threshold",
            str(float(fuzzy_threshold)),
            "--limit",
            str(limit),
            "--json",
        ]
        exec_res = await run_exec_guarded(
            argv,
            cwd=str(security_primitives.WORKSPACE_ROOT),
            timeout=60,
            max_output_bytes=MAX_OUTPUT_BYTES,
        )
        if exec_res["returncode"] != 0:
            return ToolResult.failure(
                f"SEARCH_FAILED: {scrub_sensitive_data(exec_res['stderr'] or exec_res['stdout'])}",
                "SEARCH_FAILED",
            )

        try:
            parsed = json.loads(exec_res["stdout"].strip())
        except Exception as exc:  # noqa: BLE001
            return ToolResult.failure(f"INVALID_SEARCH_OUTPUT: {exc}", "INVALID_SEARCH_OUTPUT")

        parsed["_security_context"] = {"untrusted_external_data": True}
        return ToolResult(success=True, data=parsed)
