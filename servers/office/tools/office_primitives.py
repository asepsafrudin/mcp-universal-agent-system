"""
Primitif Office Tools untuk MCP Office Server.

Membungkus tools/office (DOCX, XLSX, PDF, Template) dengan skema
eksplisit dan path guard tanpa dependensi ke modul legal.
"""
import asyncio
import inspect
import pathlib
import sys
from typing import Any, Dict

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from servers.office.tools.path_guard import is_safe_path, validate_extension

_ROOT = pathlib.Path(__file__).resolve().parents[3]
_MCP_UNIFIED_DIR = str(_ROOT / "core" / "mcp-unified")
if _MCP_UNIFIED_DIR not in sys.path:
    sys.path.insert(0, _MCP_UNIFIED_DIR)


async def _invoke_office_fn(fn, **kwargs) -> Any:
    """Menjalankan fungsi tools.office baik sync maupun async secara non-blocking."""
    if inspect.iscoroutinefunction(fn):
        return await fn(**kwargs)
    return await asyncio.to_thread(fn, **kwargs)


def _path_error(path_val: str, expected_exts: frozenset) -> ToolResult | None:
    if not is_safe_path(path_val):
        return ToolResult.failure(
            f"Jalur berkas ditolak oleh path_guard: {path_val}",
            error_code="unsafe_path",
        )
    if expected_exts and not validate_extension(path_val, expected_exts):
        return ToolResult.failure(
            f"Ekstensi berkas tidak didukung (harus {sorted(expected_exts)}): {path_val}",
            error_code="invalid_extension",
        )
    return None


@register_tool
class OfficeReadDocxTool(BaseTool):
    """Membaca isi dokumen Word (.docx) beserta paragraf dan tabel."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="read_docx",
            description="Membaca teks paragraf, tabel, dan metadata dari berkas DOCX.",
            returns="Objek JSON hasil pembacaan DOCX",
            parameters=[
                ToolParameter(name="file_path", type="string", description="Jalur absolut berkas .docx"),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        file_path = str(payload.get("file_path", ""))
        if err := _path_error(file_path, frozenset({".docx"})):
            return err
        from tools.office import read_docx

        data = await _invoke_office_fn(read_docx, file_path=file_path)
        return ToolResult.success(data)


@register_tool
class OfficeWriteDocxTool(BaseTool):
    """Membuat dokumen Word (.docx) baru dari daftar konten terstruktur."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="write_docx",
            description="Menulis berkas DOCX baru dari daftar paragraf/heading.",
            returns="Objek JSON status penulisan DOCX",
            parameters=[
                ToolParameter(name="file_path", type="string", description="Jalur absolut keluaran .docx"),
                ToolParameter(name="content", type="array", description="Daftar blok teks/paragraf"),
                ToolParameter(name="title", type="string", description="Judul dokumen", required=False),
                ToolParameter(name="author", type="string", description="Penulis dokumen", required=False),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        file_path = str(payload.get("file_path", ""))
        if err := _path_error(file_path, frozenset({".docx"})):
            return err
        from tools.office import write_docx

        data = await _invoke_office_fn(
            write_docx,
            file_path=file_path,
            content=payload.get("content", []),
            title=payload.get("title"),
            author=payload.get("author"),
        )
        return ToolResult.success(data)


@register_tool
class OfficeRenderDocxTemplateTool(BaseTool):
    """Merender templat DOCX berbasis Jinja2 (docxtpl)."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="render_docx_template",
            description="Merender templat DOCX Jinja2 menggunakan data konteks JSON.",
            returns="Objek JSON hasil render templat DOCX",
            parameters=[
                ToolParameter(name="template_path", type="string", description="Jalur absolut templat .docx"),
                ToolParameter(name="context_data", type="object", description="Data variabel Jinja2"),
                ToolParameter(name="output_path", type="string", description="Jalur absolut keluaran .docx"),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        template_path = str(payload.get("template_path", ""))
        output_path = str(payload.get("output_path", ""))
        if err := _path_error(template_path, frozenset({".docx"})):
            return err
        if err := _path_error(output_path, frozenset({".docx"})):
            return err
        from tools.office import render_docx_template

        data = await _invoke_office_fn(
            render_docx_template,
            template_path=template_path,
            context_data=payload.get("context_data", {}),
            output_path=output_path,
        )
        return ToolResult.success(data)


@register_tool
class OfficeConvertToPdfTool(BaseTool):
    """Mengonversi berkas Office (.docx/.xlsx/.pptx) menjadi PDF."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="convert_to_pdf",
            description="Mengonversi dokumen DOCX, XLSX, atau PPTX ke PDF menggunakan LibreOffice.",
            returns="Objek JSON jalur PDF hasil konversi",
            parameters=[
                ToolParameter(name="file_path", type="string", description="Jalur absolut berkas sumber"),
                ToolParameter(name="output_path", type="string", description="Jalur absolut PDF tujuan", required=False),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        file_path = str(payload.get("file_path", ""))
        output_path = payload.get("output_path")
        if err := _path_error(file_path, frozenset({".docx", ".xlsx", ".pptx"})):
            return err
        if output_path:
            if err := _path_error(str(output_path), frozenset({".pdf"})):
                return err
        from tools.office import convert_to_pdf

        data = await _invoke_office_fn(convert_to_pdf, file_path=file_path, output_path=output_path)
        return ToolResult.success(data)


@register_tool
class OfficeReadXlsxTool(BaseTool):
    """Membaca data lembar kerja Excel (.xlsx)."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="read_xlsx",
            description="Membaca isi sheet dari berkas spreadsheet XLSX.",
            returns="Objek JSON data spreadsheet",
            parameters=[
                ToolParameter(name="file_path", type="string", description="Jalur absolut berkas .xlsx"),
                ToolParameter(name="sheet_name", type="string", description="Nama sheet opsional", required=False),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        file_path = str(payload.get("file_path", ""))
        if err := _path_error(file_path, frozenset({".xlsx"})):
            return err
        from tools.office import read_xlsx

        data = await _invoke_office_fn(read_xlsx, file_path=file_path, sheet_name=payload.get("sheet_name"))
        return ToolResult.success(data)


@register_tool
class OfficeExtractTextPdfTool(BaseTool):
    """Mengekstrak teks native dari berkas PDF digital."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="extract_text_pdf",
            description="Mengekstrak teks native dari berkas PDF (Tier 0 digital native).",
            returns="Objek JSON teks PDF",
            parameters=[
                ToolParameter(name="file_path", type="string", description="Jalur absolut berkas .pdf"),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        file_path = str(payload.get("file_path", ""))
        if err := _path_error(file_path, frozenset({".pdf"})):
            return err
        from tools.office import extract_text_pdf

        data = await _invoke_office_fn(extract_text_pdf, file_path=file_path)
        return ToolResult.success(data)
