"""Tool inspeksi format berkas DOCX naskah dinas (read-only).

Logika audit berada di ``servers/office/tools/docx_audit.py`` dan dipakai bersama
oleh CLI ``scripts/ops/lint_naskah_docx.py``.
"""
from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, Dict

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from servers.office.tools.docx_audit import (
    PdfParseError,
    PdfTextMissingError,
    bandingkan,
    geometri_pdf,
    periksa,
)
from servers.office.tools.office_primitives import _path_error

_DOCX = frozenset({".docx"})
_PDF = frozenset({".pdf"})
_PROFIL = ("umum", "nota")


@register_tool
class DocxInspectTool(BaseTool):
    """Mengaudit format DOCX naskah dinas tanpa mengubah berkas."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="docx_inspect",
            description=(
                "Mengaudit format berkas DOCX naskah dinas: placeholder, kata sapaan, teks "
                "tebal/bergaris bawah, font non-Arial, page break yatim, media tak terpakai, "
                "nomor manual, dan penanda nomor kosong."
            ),
            returns="Objek JSON temuan format beserta ringkasan media dan detail paragraf",
            parameters=[
                ToolParameter(
                    name="file_path",
                    type="string",
                    description="Jalur absolut berkas .docx",
                ),
                ToolParameter(
                    name="profile",
                    type="string",
                    description="'umum' (default) atau 'nota' (mewajibkan kop Garuda)",
                    required=False,
                    default="umum",
                ),
                ToolParameter(
                    name="include_paragraphs",
                    type="boolean",
                    description="Sertakan detail indentasi, numbering, dan font tiap paragraf",
                    required=False,
                    default=False,
                ),
            ],
            idempotent=True,
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        file_path = str(payload.get("file_path") or "").strip()
        if not file_path:
            return ToolResult.failure(
                "Parameter file_path wajib diisi.", error_code="invalid_argument"
            )

        profil = str(payload.get("profile") or "umum").strip().lower()
        if profil not in _PROFIL:
            return ToolResult.failure(
                f"Profil tidak dikenal: {profil}. Gunakan {list(_PROFIL)}.",
                error_code="invalid_argument",
            )

        if err := _path_error(file_path, _DOCX):
            return err

        try:
            hasil = await asyncio.to_thread(
                periksa,
                Path(file_path),
                profil=profil,
                sertakan_media=True,
                sertakan_paragraf=bool(payload.get("include_paragraphs", False)),
            )
        except FileNotFoundError as exc:
            return ToolResult.failure(str(exc), error_code="not_found")
        except ValueError as exc:
            return ToolResult.failure(str(exc), error_code="invalid_document")

        return ToolResult.success(hasil)


@register_tool
class DocxDiffTool(BaseTool):
    """Membandingkan dua DOCX pada tingkat teks dan properti paragraf."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="docx_diff",
            description=(
                "Membandingkan dua berkas DOCX: teks, indentasi, numbering, perataan, "
                "tebal/garis bawah, dan font per paragraf. Berguna untuk membaca suntingan "
                "manual di Word tanpa menebak dari ukuran berkas."
            ),
            returns="Objek JSON ringkasan selisih dan daftar perubahan per paragraf",
            parameters=[
                ToolParameter(
                    name="path_a",
                    type="string",
                    description="Jalur absolut DOCX acuan",
                ),
                ToolParameter(
                    name="path_b",
                    type="string",
                    description="Jalur absolut DOCX pembanding",
                ),
                ToolParameter(
                    name="max_items",
                    type="integer",
                    description="Batas jumlah selisih yang dikembalikan (default 50)",
                    required=False,
                    default=50,
                ),
            ],
            idempotent=True,
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        path_a = str(payload.get("path_a") or "").strip()
        path_b = str(payload.get("path_b") or "").strip()
        if not path_a or not path_b:
            return ToolResult.failure(
                "Parameter path_a dan path_b wajib diisi.", error_code="invalid_argument"
            )
        if err := _path_error(path_a, _DOCX):
            return err
        if err := _path_error(path_b, _DOCX):
            return err

        try:
            batas = int(payload.get("max_items", 50))
        except (TypeError, ValueError):
            return ToolResult.failure(
                "Parameter max_items harus bilangan bulat.", error_code="invalid_argument"
            )
        if batas < 1:
            return ToolResult.failure(
                "Parameter max_items minimal 1.", error_code="invalid_argument"
            )

        try:
            hasil = await asyncio.to_thread(bandingkan, Path(path_a), Path(path_b), batas)
        except FileNotFoundError as exc:
            return ToolResult.failure(str(exc), error_code="not_found")
        except ValueError as exc:
            return ToolResult.failure(str(exc), error_code="invalid_document")

        return ToolResult.success(hasil)


@register_tool
class PdfGeometryTool(BaseTool):
    """Mengukur posisi baris teks pada PDF (pt) untuk verifikasi tata letak."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="pdf_geometry",
            description=(
                "Mengukur koordinat baris teks pada berkas PDF (x/y per baris) memakai "
                "pdftotext -bbox. Dipakai untuk membuktikan kesesuaian posisi judul, butir, "
                "dan blok tanda tangan terhadap kanon naskah dinas."
            ),
            returns="Objek JSON daftar halaman, baris berkoordinat, dan hasil pencarian kata kunci",
            parameters=[
                ToolParameter(
                    name="file_path",
                    type="string",
                    description="Jalur absolut berkas .pdf",
                ),
                ToolParameter(
                    name="halaman",
                    type="array",
                    description="Nomor halaman yang diukur (int atau daftar int); kosong = semua",
                    required=False,
                ),
                ToolParameter(
                    name="kata_kunci",
                    type="array",
                    description="Daftar kata kunci; baris yang memuatnya dikembalikan pada 'cocok'",
                    required=False,
                ),
            ],
            idempotent=True,
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        file_path = str(payload.get("file_path") or "").strip()
        if not file_path:
            return ToolResult.failure(
                "Parameter file_path wajib diisi.", error_code="invalid_argument"
            )
        if err := _path_error(file_path, _PDF):
            return err

        mentah_halaman = payload.get("halaman")
        halaman: int | list[int] | None
        if mentah_halaman in (None, "", []):
            halaman = None
        elif isinstance(mentah_halaman, (list, tuple)):
            try:
                halaman = [int(h) for h in mentah_halaman]
            except (TypeError, ValueError):
                return ToolResult.failure(
                    "Parameter halaman harus bilangan bulat atau daftar bilangan bulat.",
                    error_code="invalid_argument",
                )
        else:
            try:
                halaman = int(mentah_halaman)
            except (TypeError, ValueError):
                return ToolResult.failure(
                    "Parameter halaman harus bilangan bulat atau daftar bilangan bulat.",
                    error_code="invalid_argument",
                )

        mentah_kunci = payload.get("kata_kunci") or []
        if isinstance(mentah_kunci, str):
            mentah_kunci = [mentah_kunci]
        kata_kunci = [str(k) for k in mentah_kunci]

        try:
            hasil = await geometri_pdf(
                Path(file_path), halaman=halaman, kata_kunci=kata_kunci
            )
        except FileNotFoundError as exc:
            return ToolResult.failure(str(exc), error_code="not_found")
        except PdfTextMissingError as exc:
            return ToolResult.failure(str(exc), error_code="dependency_missing")
        except asyncio.TimeoutError:
            return ToolResult.failure(
                "Pengukuran geometri melebihi batas waktu.", error_code="timeout"
            )
        except (PdfParseError, ValueError) as exc:
            return ToolResult.failure(str(exc), error_code="invalid_document")

        return ToolResult.success(hasil)
