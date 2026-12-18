"""
Primitif Office Tools untuk MCP Office Server.

Membungkus tools/office (DOCX, XLSX, PDF, Template) dengan skema
eksplisit dan path guard tanpa dependensi ke modul legal.
"""
import asyncio
import inspect
import pathlib
from typing import Any, Dict

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from servers.office.tools.download_signer import build_signed_download_url
from servers.office.tools.path_guard import is_safe_path, validate_extension
from shared.office import (
    compress_pdf,
    convert_to_pdf,
    extract_text_pdf,
    read_docx,
    read_xlsx,
    render_docx_template,
    write_docx,
)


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

        data = await _invoke_office_fn(read_docx, file_path=file_path)
        return ToolResult.success(data)


@register_tool
class OfficeWriteDocxTool(BaseTool):
    """Membuat dokumen Word (.docx) baru dari daftar konten terstruktur."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="write_docx",
            description=(
                "Menulis berkas DOCX baru dari daftar blok konten terstruktur "
                "({type: 'paragraph'|'heading'|'table', text, level, style, alignment, data})."
            ),
            returns="Objek JSON status penulisan DOCX",
            parameters=[
                ToolParameter(name="file_path", type="string", description="Jalur absolut keluaran .docx"),
                ToolParameter(
                    name="content",
                    type="array",
                    description="Daftar blok konten ({type, text, level, style, alignment, data}) atau string paragraf",
                    items={
                        "type": "object",
                        "properties": {
                            "type": {"type": "string", "enum": ["paragraph", "heading", "table"]},
                            "text": {"type": "string"},
                            "level": {"type": "integer"},
                            "style": {"type": "string"},
                            "alignment": {"type": "string"},
                            "data": {"type": "array"},
                        },
                    },
                ),
                ToolParameter(name="title", type="string", description="Judul dokumen", required=False),
                ToolParameter(name="author", type="string", description="Penulis dokumen", required=False),
            ],
        )

    @staticmethod
    def _normalize_content(raw_content: Any) -> list[dict[str, Any]]:
        """Normalisasi item konten agar string maupun dict valid diproses write_docx."""
        import json as _json

        if not isinstance(raw_content, list):
            raw_content = [raw_content] if raw_content is not None else []
        normalized: list[dict[str, Any]] = []
        for item in raw_content:
            if isinstance(item, dict):
                normalized.append(item)
            elif isinstance(item, str):
                stripped = item.strip()
                if stripped.startswith("{") and stripped.endswith("}"):
                    try:
                        parsed = _json.loads(stripped)
                        if isinstance(parsed, dict):
                            normalized.append(parsed)
                            continue
                    except ValueError:
                        pass
                normalized.append({"type": "paragraph", "text": item})
            else:
                normalized.append({"type": "paragraph", "text": str(item)})
        return normalized

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        file_path = str(payload.get("file_path", ""))
        if err := _path_error(file_path, frozenset({".docx"})):
            return err

        normalized_content = self._normalize_content(payload.get("content", []))
        data = await _invoke_office_fn(
            write_docx,
            file_path=file_path,
            content=normalized_content,
            title=payload.get("title"),
            author=payload.get("author"),
        )
        if isinstance(data, dict) and data.get("success"):
            dl_url = build_signed_download_url(pathlib.Path(file_path))
            if dl_url:
                data["download_url"] = dl_url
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

        data = await _invoke_office_fn(extract_text_pdf, file_path=file_path)
        return ToolResult.success(data)


@register_tool
class OfficeCompressPdfTool(BaseTool):
    """Mengompresi dan mereduksi ukuran berkas PDF."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="compress_pdf",
            description="Mengompresi dan mereduksi ukuran berkas PDF (lossless deflating, downsampling gambar raster lampiran, atau target max MB adaptif).",
            returns="Objek JSON status kompresi, metrik ukuran awal/akhir, dan rasio reduksi",
            parameters=[
                ToolParameter(name="file_path", type="string", description="Jalur absolut berkas PDF sumber"),
                ToolParameter(name="output_path", type="string", description="Jalur absolut berkas keluaran .pdf opsional (default: <nama>_compressed.pdf)", required=False),
                ToolParameter(name="max_size_mb", type="number", description="Target batas maksimal ukuran berkas dalam MB (misal 5.0 atau 2.0)", required=False),
                ToolParameter(name="mode", type="string", description="Mode kompresi: 'auto' (adaptif), 'lossless' (tanpa ubah gambar), 'balanced', 'aggressive'", required=False),
                ToolParameter(name="quality", type="integer", description="Kualitas JPEG raster (10-100, default: 40 untuk mode manual)", required=False),
                ToolParameter(name="grayscale", type="boolean", description="Ubah gambar raster/scan menjadi grayscale untuk efisiensi (default: True)", required=False),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        file_path = str(payload.get("file_path", ""))
        output_path = payload.get("output_path")
        if err := _path_error(file_path, frozenset({".pdf"})):
            return err
        if output_path:
            if err := _path_error(str(output_path), frozenset({".pdf"})):
                return err

        data = await _invoke_office_fn(
            compress_pdf,
            file_path=file_path,
            output_path=output_path,
            max_size_mb=payload.get("max_size_mb"),
            mode=payload.get("mode", "auto"),
            quality=payload.get("quality", 40),
            grayscale=payload.get("grayscale", True),
        )
        if not data.get("success"):
            return ToolResult.failure(
                data.get("error", "Gagal mengompresi PDF"),
                error_code="compression_failed",
            )
        return ToolResult.success(data)

