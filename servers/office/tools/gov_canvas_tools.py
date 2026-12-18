"""
Perkakas MCP Wrapper untuk Composable Rust Visual Synthesis Engine (`diagram-worker`).

Mengekspos 3 core tools PRD v3.0 pada `mcp-office-server`:
- `render_visual_block`
- `compose_briefing_canvas`
- `mutate_visual_canvas`
"""
from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
import re
from typing import Any, Dict, List, Optional
import uuid

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from servers.paths import REPO_ROOT_STR

logger = logging.getLogger(__name__)

_REPO_ROOT = Path(REPO_ROOT_STR).resolve()
_STATE_DIR = _REPO_ROOT / "storage" / "diagrams" / "state"
_EXPORT_DIR = _REPO_ROOT / "storage" / "diagrams" / "exports"
_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_WORKER_TIMEOUT_SEC = 10.0


def _resolve_worker_binary() -> Path:
    """Cari binary `diagram-worker` (utamakan release, fallback debug)."""
    release_bin = _REPO_ROOT / "target" / "release" / "diagram-worker"
    if release_bin.is_file():
        return release_bin
    debug_bin = _REPO_ROOT / "target" / "debug" / "diagram-worker"
    if debug_bin.is_file():
        return debug_bin
    raise FileNotFoundError(
        "Binary 'diagram-worker' belum dibangun. Jalankan `cargo build --release -p diagram-worker`."
    )


def _sanitize_id(raw_id: str, label: str = "id") -> str:
    """Validasi ID agar aman dari path traversal."""
    cleaned = (raw_id or "").strip()
    if not _SAFE_ID_RE.match(cleaned):
        raise ValueError(
            f"Parameter '{label}' hanya boleh berisi huruf, angka, '-' atau '_' (1-64 karakter)."
        )
    return cleaned


def _resolve_export_png_path(export_png: bool, canvas_id: str) -> Optional[str]:
    """Kembalikan path absolut aman di `storage/diagrams/exports/` bila `export_png=True`."""
    if not export_png:
        return None
    _EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    target = (_EXPORT_DIR / f"{canvas_id}.png").resolve()
    if not str(target).startswith(str(_EXPORT_DIR.resolve())):
        raise ValueError("Path ekspor PNG di luar direktori storage/diagrams/exports/")
    return str(target)


def _save_canvas_state(canvas_id: str, spec: Dict[str, Any]) -> None:
    """Simpan state kanvas JSON secara aman ke `storage/diagrams/state/`."""
    _STATE_DIR.mkdir(parents=True, exist_ok=True)
    state_file = (_STATE_DIR / f"{canvas_id}.json").resolve()
    if not str(state_file).startswith(str(_STATE_DIR.resolve())):
        raise ValueError("Path state di luar direktori storage/diagrams/state/")
    state_file.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")


def _load_canvas_state(canvas_id: str) -> Dict[str, Any]:
    """Muat state kanvas JSON dari `storage/diagrams/state/`."""
    state_file = (_STATE_DIR / f"{canvas_id}.json").resolve()
    if not str(state_file).startswith(str(_STATE_DIR.resolve())):
        raise ValueError("Path state di luar direktori storage/diagrams/state/")
    if not state_file.is_file():
        raise FileNotFoundError(f"Canvas state '{canvas_id}' tidak ditemukan.")
    return json.loads(state_file.read_text(encoding="utf-8"))


async def _run_diagram_worker(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Jalankan `diagram-worker` melalui stdin/stdout dengan timeout ketat."""
    worker_bin = _resolve_worker_binary()
    raw_input = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    proc = await asyncio.create_subprocess_exec(
        str(worker_bin),
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout_bytes, stderr_bytes = await asyncio.wait_for(
            proc.communicate(input=raw_input),
            timeout=_WORKER_TIMEOUT_SEC,
        )
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        raise TimeoutError(f"diagram-worker melebihi batas waktu {_WORKER_TIMEOUT_SEC}s")

    stdout_text = stdout_bytes.decode("utf-8", errors="replace").strip()
    if not stdout_text:
        err_text = stderr_bytes.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"diagram-worker tidak mengembalikan output (stderr: {err_text})")
    return json.loads(stdout_text)


@register_tool
class RenderVisualBlockTool(BaseTool):
    """Merender satu blok visual mandiri (SVG + opsional PNG 300 DPI / @2x)."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="render_visual_block",
            description=(
                "Merender satu blok visual mandiri berbasis Rust (isometric_stack, flow_network, "
                "chronological_timeline, structured_matrix, stat_chart, callout_summary, quadrant_matrix) "
                "menjadi Self-Contained SVG dan opsional ekspor PNG ke storage/diagrams/exports/."
            ),
            parameters=[
                ToolParameter(
                    name="mode",
                    type="string",
                    description="Mode fisik: 'chatbot_canvas' (default), 'doc_attachment', atau 'presentation_16x9'.",
                    required=False,
                    default="chatbot_canvas",
                ),
                ToolParameter(
                    name="title",
                    type="string",
                    description="Judul utama kanvas.",
                    required=False,
                    default="",
                ),
                ToolParameter(
                    name="block",
                    type="object",
                    description="Objek blok visual: {block_id, col_span?, type, data}.",
                    required=True,
                ),
                ToolParameter(
                    name="export_png",
                    type="boolean",
                    description="Jika true, ekspor juga berkas PNG via resvg ke storage/diagrams/exports/.",
                    required=False,
                    default=False,
                ),
            ],
            returns="JSON hasil render berisi ok, status, canvas_id, width, height, svg, dan png_path/overflow bila ada.",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        block = payload.get("block")
        if not isinstance(block, dict):
            return ToolResult(
                success=False,
                error="Parameter 'block' wajib berupa objek JSON.",
                error_code="INVALID_PAYLOAD",
            )
        canvas_id = f"vb_{uuid.uuid4().hex[:12]}"
        mode = payload.get("mode") or "chatbot_canvas"
        title = payload.get("title") or ""
        export_png = bool(payload.get("export_png", False))

        spec = {
            "mode": mode,
            "title": title,
            "blocks": [block],
        }
        try:
            png_path = _resolve_export_png_path(export_png, canvas_id)
            worker_payload = dict(spec)
            if png_path:
                worker_payload["export_png_path"] = png_path
            res = await _run_diagram_worker(worker_payload)
            if res.get("ok"):
                _save_canvas_state(canvas_id, spec)
                res["canvas_id"] = canvas_id
                return ToolResult(success=True, data=res)
            return ToolResult(
                success=False,
                data=res,
                error=res.get("error") or res.get("status"),
                error_code=str(res.get("status", "RENDER_ERROR")).upper(),
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Gagal menjalankan render_visual_block")
            return ToolResult(success=False, error=str(exc), error_code="DIAGRAM_WORKER_ERROR")


@register_tool
class ComposeBriefingCanvasTool(BaseTool):
    """Menggabungkan 2-4 blok visual ke grid 12-kolom dengan layout 2-fase & overflow check."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="compose_briefing_canvas",
            description=(
                "Menggabungkan beberapa blok visual berbeda ke dalam satu kanvas grid 12-kolom "
                "(Measure -> Arrange) secara deterministik, mendukung mode chatbot_canvas, "
                "doc_attachment (PNG 300 DPI), dan presentation_16x9 (dengan overflow guardrail)."
            ),
            parameters=[
                ToolParameter(
                    name="mode",
                    type="string",
                    description="Mode fisik: 'chatbot_canvas', 'doc_attachment', atau 'presentation_16x9'.",
                    required=False,
                    default="chatbot_canvas",
                ),
                ToolParameter(
                    name="title",
                    type="string",
                    description="Judul utama kanvas/slide.",
                    required=False,
                    default="",
                ),
                ToolParameter(
                    name="subtitle",
                    type="string",
                    description="Subjudul opsional.",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="blocks",
                    type="array",
                    description="Daftar objek blok visual [{block_id, col_span, type, data}, ...].",
                    required=True,
                ),
                ToolParameter(
                    name="canvas_id",
                    type="string",
                    description="Opsional ID kanvas khusus (huruf/angka/-/_).",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="export_png",
                    type="boolean",
                    description="Jika true, ekspor juga PNG via resvg ke storage/diagrams/exports/.",
                    required=False,
                    default=False,
                ),
            ],
            returns="JSON hasil komposisi berisi ok, status, canvas_id, width, height, svg, dan png_path/overflow bila ada.",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        blocks = payload.get("blocks")
        if not isinstance(blocks, list) or not blocks:
            return ToolResult(
                success=False,
                error="Parameter 'blocks' wajib berupa array berisi minimal 1 blok.",
                error_code="INVALID_PAYLOAD",
            )
        try:
            raw_cid = payload.get("canvas_id")
            canvas_id = _sanitize_id(raw_cid, "canvas_id") if raw_cid else f"cv_{uuid.uuid4().hex[:12]}"
            spec = {
                "mode": payload.get("mode") or "chatbot_canvas",
                "title": payload.get("title") or "",
                "subtitle": payload.get("subtitle"),
                "blocks": blocks,
            }
            png_path = _resolve_export_png_path(bool(payload.get("export_png", False)), canvas_id)
            worker_payload = dict(spec)
            if png_path:
                worker_payload["export_png_path"] = png_path

            res = await _run_diagram_worker(worker_payload)
            if res.get("ok"):
                _save_canvas_state(canvas_id, spec)
                res["canvas_id"] = canvas_id
                return ToolResult(success=True, data=res)
            return ToolResult(
                success=False,
                data=res,
                error=res.get("error") or res.get("status"),
                error_code=str(res.get("status", "RENDER_ERROR")).upper(),
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Gagal menjalankan compose_briefing_canvas")
            return ToolResult(success=False, error=str(exc), error_code="DIAGRAM_WORKER_ERROR")


@register_tool
class MutateVisualCanvasTool(BaseTool):
    """Memperbarui kanvas yang sudah ada secara inkremental per blok menggunakan canvas_id."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="mutate_visual_canvas",
            description=(
                "Memperbarui data, menambah, atau menghapus blok tertentu pada kanvas yang sudah ada "
                "berdasarkan canvas_id (disimpan di storage/diagrams/state/) lalu merender ulang."
            ),
            parameters=[
                ToolParameter(
                    name="canvas_id",
                    type="string",
                    description="ID kanvas dari hasil render_visual_block atau compose_briefing_canvas.",
                    required=True,
                ),
                ToolParameter(
                    name="operations",
                    type="array",
                    description=(
                        "Daftar operasi: {op: 'replace_block'|'add_block'|'remove_block'|'update_meta', "
                        "block_id?, block?, title?, subtitle?, mode?}."
                    ),
                    required=True,
                ),
                ToolParameter(
                    name="export_png",
                    type="boolean",
                    description="Jika true, ekspor ulang PNG via resvg.",
                    required=False,
                    default=False,
                ),
            ],
            returns="JSON hasil render kanvas setelah mutasi.",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        try:
            canvas_id = _sanitize_id(str(payload.get("canvas_id", "")), "canvas_id")
            ops = payload.get("operations")
            if not isinstance(ops, list) or not ops:
                return ToolResult(
                    success=False,
                    error="Parameter 'operations' wajib berupa array minimal 1 operasi.",
                    error_code="INVALID_PAYLOAD",
                )
            spec = _load_canvas_state(canvas_id)
            blocks: List[Dict[str, Any]] = list(spec.get("blocks", []))

            for op_item in ops:
                if not isinstance(op_item, dict):
                    continue
                op = str(op_item.get("op", "")).strip().lower()
                if op == "remove_block":
                    target_id = op_item.get("block_id")
                    blocks = [b for b in blocks if b.get("block_id") != target_id]
                elif op == "replace_block":
                    new_block = op_item.get("block")
                    target_id = op_item.get("block_id") or (new_block or {}).get("block_id")
                    if isinstance(new_block, dict) and target_id:
                        replaced = False
                        for idx, existing in enumerate(blocks):
                            if existing.get("block_id") == target_id:
                                blocks[idx] = new_block
                                replaced = True
                                break
                        if not replaced:
                            blocks.append(new_block)
                elif op == "add_block":
                    new_block = op_item.get("block")
                    if isinstance(new_block, dict):
                        blocks.append(new_block)
                elif op == "update_meta":
                    if "title" in op_item:
                        spec["title"] = op_item["title"]
                    if "subtitle" in op_item:
                        spec["subtitle"] = op_item["subtitle"]
                    if "mode" in op_item and op_item["mode"]:
                        spec["mode"] = op_item["mode"]

            spec["blocks"] = blocks
            png_path = _resolve_export_png_path(bool(payload.get("export_png", False)), canvas_id)
            worker_payload = dict(spec)
            if png_path:
                worker_payload["export_png_path"] = png_path

            res = await _run_diagram_worker(worker_payload)
            if res.get("ok"):
                _save_canvas_state(canvas_id, spec)
                res["canvas_id"] = canvas_id
                return ToolResult(success=True, data=res)
            return ToolResult(
                success=False,
                data=res,
                error=res.get("error") or res.get("status"),
                error_code=str(res.get("status", "RENDER_ERROR")).upper(),
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Gagal menjalankan mutate_visual_canvas")
            return ToolResult(success=False, error=str(exc), error_code="DIAGRAM_WORKER_ERROR")
