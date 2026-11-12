"""
Domain Tools Naskah Dinas Ditjen Bina Pembangunan Daerah.

Menyediakan generator deterministik untuk Kaskade 3-Tier (Nota Dinas Tier 1 & 2,
Surat Dinas Tier 3) beserta validator redaksional sesuai Permendagri 1/2023.
"""
import asyncio
import logging
import pathlib
import re
import subprocess
from typing import Any, Dict, List

import docx
from docx.shared import Pt

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from servers.office.tools.path_guard import is_safe_path, validate_extension

logger = logging.getLogger(__name__)

_ROOT = pathlib.Path(__file__).resolve().parents[3]
_TPL_DIR = _ROOT / "storage" / "templates" / "naskah_dinas" / "nota_dinas"
_DEFAULT_OUT_DIR = _ROOT / "storage" / "naskah_dinas_output"

_FORBIDDEN_HONORIFICS_RE = re.compile(r"\b(bapak|ibu|saudara)\b", re.IGNORECASE)
_PARENTHETICAL_RE = re.compile(r"\([^)]+\)")
_COLON_HEADING_RE = re.compile(r"^[A-Za-z0-9\s/&,-]{2,45}:\s+")


def check_redaksional(
    hal: str = "",
    opening: str = "",
    points: List[str] | None = None,
    closing_request: str = "",
    closing: str = "",
) -> List[str]:
    """Memvalidasi kaidah redaksional baku Naskah Dinas Ditjen Bina Bangda."""
    violations: List[str] = []
    fields = [("hal", hal), ("opening", opening), ("closing_request", closing_request), ("closing", closing)]
    for idx, pt in enumerate(points or [], start=1):
        fields.append((f"point_{idx}", pt))

    for name, text in fields:
        if not text:
            continue
        if m := _FORBIDDEN_HONORIFICS_RE.search(text):
            violations.append(f"{name}: mengandung kata sapaan terlarang '{m.group(0)}'")
        if m := _PARENTHETICAL_RE.search(text):
            violations.append(f"{name}: mengandung keterangan di dalam kurung '{m.group(0)}'")
        if name.startswith("point_") and _COLON_HEADING_RE.match(text.strip()):
            violations.append(f"{name}: menggunakan pola 'Judul: Penjelasan' (sebaiknya kalimat naratif utuh)")

    return violations


def _set_cell_text(cell, new_text: str, font_size_pt: float = 11.0) -> None:
    """Mengganti teks sel tabel dengan tetap mempertahankan format Arial."""
    if not cell.paragraphs:
        cell.text = new_text
        return
    p = cell.paragraphs[0]
    if p.runs:
        first_run = p.runs[0]
        first_run.text = new_text
        first_run.font.name = "Arial"
        first_run.font.size = Pt(font_size_pt)
        for r in p.runs[1:]:
            r.text = ""
    else:
        r = p.add_run(new_text)
        r.font.name = "Arial"
        r.font.size = Pt(font_size_pt)
    for extra_p in cell.paragraphs[1:]:
        el = extra_p._element
        el.getparent().remove(el)


def _set_paragraph_text(p, new_text: str, font_size_pt: float = 11.0) -> None:
    """Mengganti teks paragraf dengan tetap mempertahankan style dan format Arial."""
    if p.runs:
        first_run = p.runs[0]
        first_run.text = new_text
        first_run.font.name = "Arial"
        first_run.font.size = Pt(font_size_pt)
        first_run.bold = False
        first_run.italic = False
        for r in p.runs[1:]:
            r.text = ""
    else:
        r = p.add_run(new_text)
        r.font.name = "Arial"
        r.font.size = Pt(font_size_pt)


def _remove_paragraph(p) -> None:
    el = p._element
    el.getparent().remove(el)


def _truncate_after_paragraph(doc, last_keep_paragraph) -> None:
    """Menghapus elemen sisa template setelah blok tanda tangan."""
    body = doc.element.body
    last_el = last_keep_paragraph._element
    removing = False
    for child in list(body):
        if removing:
            if child.tag.endswith("sectPr"):
                continue
            body.remove(child)
        elif child is last_el:
            removing = True


def _export_pdf_sync(docx_path: pathlib.Path) -> Dict[str, Any]:
    """Mengonversi DOCX ke PDF menggunakan LibreOffice headless dan menghitung halaman."""
    out_dir = docx_path.parent
    proc = subprocess.run(
        ["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(out_dir), str(docx_path)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    pdf_path = docx_path.with_suffix(".pdf")
    if proc.returncode != 0 or not pdf_path.is_file():
        return {"pdf_exported": False, "error": proc.stderr.strip() or proc.stdout.strip()}

    pages = None
    try:
        import fitz

        with fitz.open(str(pdf_path)) as pdf_doc:
            pages = len(pdf_doc)
    except Exception:
        pass
    return {"pdf_exported": True, "pdf_path": str(pdf_path), "pages": pages}


def _build_nota_dinas_sync(
    tier: int,
    tanggal: str,
    nomor: str,
    sifat: str,
    lampiran: str,
    hal: str,
    opening: str,
    points: List[str],
    closing_request: str,
    closing: str,
    output_path: str,
    export_pdf: bool,
) -> Dict[str, Any]:
    if tier == 1:
        tpl_path = _TPL_DIR / "master_nd_pengantar_ke_sesditjen.docx"
        doc = docx.Document(str(tpl_path))
        _truncate_after_paragraph(doc, doc.paragraphs[24])
        tbl = doc.tables[0]
        _set_cell_text(tbl.rows[0].cells[2], "Sekretaris Ditjen Bina Pembangunan Daerah")
        _set_cell_text(tbl.rows[1].cells[2], "Analis Hukum Ahli Madya")
        _set_cell_text(tbl.rows[2].cells[2], "-")
        _set_cell_text(tbl.rows[3].cells[2], tanggal)
        _set_cell_text(tbl.rows[4].cells[2], nomor)
        _set_cell_text(tbl.rows[5].cells[2], sifat)
        _set_cell_text(tbl.rows[6].cells[2], lampiran)
        _set_cell_text(tbl.rows[7].cells[2], hal)

        _set_paragraph_text(doc.paragraphs[7], opening)
        # Top-level list slots di template Tier 1: P08, P09, P10, P11, P14 (P12 & P13 adalah sub-level)
        _remove_paragraph(doc.paragraphs[12])
        _remove_paragraph(doc.paragraphs[13])
        # Setelah hapus 2 paragraf: slot top-level adalah index 8, 9, 10, 11, 12; permohonan=13, penutup=14
        slot_indices = [8, 9, 10, 11, 12]
        permohonan_idx, penutup_idx = 13, 14
    elif tier == 2:
        tpl_path = _TPL_DIR / "master_nd_sesditjen_ke_dirjen.docx"
        doc = docx.Document(str(tpl_path))
        _truncate_after_paragraph(doc, doc.paragraphs[24])
        tbl = doc.tables[0]
        _set_cell_text(tbl.rows[0].cells[2], "Direktur Jenderal Bina Pembangunan Daerah")
        _set_cell_text(tbl.rows[1].cells[2], "Sekretaris Ditjen Bina Pembangunan Daerah")
        _set_cell_text(tbl.rows[2].cells[2], tanggal)
        _set_cell_text(tbl.rows[3].cells[2], nomor)
        if len(tbl.rows[3].cells) > 3:
            _set_cell_text(tbl.rows[3].cells[3], nomor)
        _set_cell_text(tbl.rows[4].cells[2], sifat)
        _set_cell_text(tbl.rows[5].cells[2], lampiran)
        _set_cell_text(tbl.rows[6].cells[2], hal)

        _set_paragraph_text(doc.paragraphs[7], opening)
        # Top-level list slots di template Tier 2: P08, P09, P10, P13 (P11 & P12 adalah sub-level)
        _remove_paragraph(doc.paragraphs[11])
        _remove_paragraph(doc.paragraphs[12])
        slot_indices = [8, 9, 10, 11]
        permohonan_idx, penutup_idx = 12, 13
    else:
        raise ValueError("tier untuk generate_nota_dinas harus 1 atau 2")

    if len(points) > len(slot_indices):
        raise ValueError(f"Maksimal {len(slot_indices)} butir untuk Tier {tier}, diterima {len(points)}")

    _set_paragraph_text(doc.paragraphs[permohonan_idx], closing_request)
    _set_paragraph_text(doc.paragraphs[penutup_idx], closing)

    slot_paras = [doc.paragraphs[i] for i in slot_indices]
    for idx, p_obj in enumerate(slot_paras):
        if idx < len(points):
            _set_paragraph_text(p_obj, points[idx])
        else:
            _remove_paragraph(p_obj)

    out = pathlib.Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out))

    result: Dict[str, Any] = {"docx_path": str(out), "tier": tier, "points_count": len(points)}
    if export_pdf:
        result.update(_export_pdf_sync(out))
    return result


def _build_surat_dinas_sync(
    tanggal: str,
    nomor: str,
    sifat: str,
    lampiran: str,
    hal: str,
    tujuan: str,
    paragraphs: List[str],
    output_path: str,
    export_pdf: bool,
) -> Dict[str, Any]:
    tpl_path = _TPL_DIR / "Surat Dinas Sekretaros ke kemeterian atau komponen lain.docx"
    doc = docx.Document(str(tpl_path))

    doc.paragraphs[4].paragraph_format.left_indent = Pt(0)
    _set_paragraph_text(doc.paragraphs[4], tanggal)
    _set_paragraph_text(doc.paragraphs[7], f"Nomor\t:\t{nomor}")
    _set_paragraph_text(doc.paragraphs[8], f"Sifat\t: \t{sifat}")
    _set_paragraph_text(doc.paragraphs[9], f"Lampiran\t: \t{lampiran}")
    _set_paragraph_text(doc.paragraphs[10], f"Hal\t:\t{hal}")
    _set_paragraph_text(doc.paragraphs[13], f"Yth. \t{tujuan}")

    body_indices = [16, 17, 18]
    if len(paragraphs) != 3:
        raise ValueError("paragraphs untuk generate_surat_dinas harus tepat 3 paragraf (pembuka, isi, penutup)")
    for idx, p_idx in enumerate(body_indices):
        text = paragraphs[idx] if paragraphs[idx].startswith("\t") else f"\t{paragraphs[idx]}"
        _set_paragraph_text(doc.paragraphs[p_idx], text)

    out = pathlib.Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out))

    result: Dict[str, Any] = {"docx_path": str(out), "tier": 3}
    if export_pdf:
        result.update(_export_pdf_sync(out))
    return result


@register_tool
class ValidateNaskahDinasTextTool(BaseTool):
    """Memvalidasi draf teks Naskah Dinas terhadap aturan redaksional Ditjen Bina Bangda."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="validate_naskah_dinas_text",
            description="Memeriksa pelanggaran redaksional (kata sapaan terlarang, kalimat dalam kurung, pola Judul: Isi).",
            returns="Objek JSON hasil eksekusi tool",
            parameters=[
                ToolParameter(name="hal", type="string", description="Perihal naskah", required=False),
                ToolParameter(name="opening", type="string", description="Paragraf pembuka", required=False),
                ToolParameter(name="points", type="array", description="Daftar butir isi", required=False),
                ToolParameter(name="closing_request", type="string", description="Paragraf permohonan", required=False),
                ToolParameter(name="closing", type="string", description="Paragraf penutup", required=False),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        violations = check_redaksional(
            hal=payload.get("hal", ""),
            opening=payload.get("opening", ""),
            points=payload.get("points"),
            closing_request=payload.get("closing_request", ""),
            closing=payload.get("closing", ""),
        )
        return ToolResult.success({"valid": len(violations) == 0, "violations": violations})


@register_tool
class GenerateNotaDinasTool(BaseTool):
    """Menghasilkan Nota Dinas Tier 1 atau Tier 2 berformat baku Ditjen Bina Bangda."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="generate_nota_dinas",
            description="Membuat Nota Dinas Tier 1 (PUU ke Sesditjen) atau Tier 2 (Sesditjen ke Dirjen) dengan Kop Garuda dan guardrail redaksional.",
            returns="Objek JSON hasil eksekusi tool",
            parameters=[
                ToolParameter(name="tier", type="integer", description="1 untuk PUU->Sesditjen, 2 untuk Sesditjen->Dirjen"),
                ToolParameter(name="tanggal", type="string", description="Tanggal naskah, misal '12 November 2026'"),
                ToolParameter(name="nomor", type="string", description="Nomor naskah dinas"),
                ToolParameter(name="hal", type="string", description="Perihal Nota Dinas"),
                ToolParameter(name="opening", type="string", description="Paragraf pembuka"),
                ToolParameter(name="points", type="array", description="Daftar butir naratif (maks 5 untuk Tier 1, maks 4 untuk Tier 2)"),
                ToolParameter(name="closing_request", type="string", description="Paragraf permohonan perkenan"),
                ToolParameter(name="closing", type="string", description="Paragraf penutup"),
                ToolParameter(name="output_path", type="string", description="Jalur absolut file .docx keluaran"),
                ToolParameter(name="sifat", type="string", description="Sifat surat (Segera/Sangat Segera/Biasa)", required=False, default="Segera"),
                ToolParameter(name="lampiran", type="string", description="Keterangan lampiran", required=False, default="Satu berkas"),
                ToolParameter(name="strict", type="boolean", description="Tolak otomatis jika melanggar guardrail redaksional", required=False, default=True),
                ToolParameter(name="export_pdf", type="boolean", description="Konversi ke PDF via LibreOffice", required=False, default=False),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        tier = int(payload.get("tier", 1))
        tanggal = str(payload.get("tanggal", ""))
        nomor = str(payload.get("nomor", ""))
        hal = str(payload.get("hal", ""))
        opening = str(payload.get("opening", ""))
        points = list(payload.get("points", []))
        closing_request = str(payload.get("closing_request", ""))
        closing = str(payload.get("closing", ""))
        output_path = str(payload.get("output_path", ""))
        sifat = str(payload.get("sifat", "Segera"))
        lampiran = str(payload.get("lampiran", "Satu berkas"))
        strict = bool(payload.get("strict", True))
        export_pdf = bool(payload.get("export_pdf", False))

        if not is_safe_path(output_path) or not validate_extension(output_path, frozenset({".docx"})):
            return ToolResult.failure(
                f"Jalur output tidak valid atau ditolak: {output_path}",
                error_code="unsafe_path",
            )
        if strict:
            violations = check_redaksional(
                hal=hal, opening=opening, points=points, closing_request=closing_request, closing=closing
            )
            if violations:
                return ToolResult.failure(
                    f"Pelanggaran redaksional terdeteksi: {'; '.join(violations)}",
                    error_code="redaksional_violation",
                )
        data = await asyncio.to_thread(
            _build_nota_dinas_sync,
            tier, tanggal, nomor, sifat, lampiran, hal,
            opening, points, closing_request, closing, output_path, export_pdf,
        )
        return ToolResult.success(data)


@register_tool
class GenerateSuratDinasTool(BaseTool):
    """Menghasilkan Surat Dinas Tier 3 (Sekretaris Ditjen ke Karo Hukum / K/L)."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="generate_surat_dinas",
            description="Membuat Surat Dinas resmi Sekretaris Ditjen ke Karo Hukum / komponen lain dengan Kop Garuda dan guardrail redaksional.",
            returns="Objek JSON hasil eksekusi tool",
            parameters=[
                ToolParameter(name="tanggal", type="string", description="Tanggal surat"),
                ToolParameter(name="nomor", type="string", description="Nomor surat"),
                ToolParameter(name="hal", type="string", description="Perihal surat"),
                ToolParameter(name="tujuan", type="string", description="Jabatan tujuan setelah 'Yth.'"),
                ToolParameter(name="paragraphs", type="array", description="Tepat 3 paragraf: pembuka, isi, penutup"),
                ToolParameter(name="output_path", type="string", description="Jalur absolut file .docx keluaran"),
                ToolParameter(name="sifat", type="string", description="Sifat surat", required=False, default="Segera"),
                ToolParameter(name="lampiran", type="string", description="Lampiran surat", required=False, default="Satu Berkas"),
                ToolParameter(name="strict", type="boolean", description="Tolak otomatis jika melanggar guardrail redaksional", required=False, default=True),
                ToolParameter(name="export_pdf", type="boolean", description="Konversi ke PDF via LibreOffice", required=False, default=False),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        tanggal = str(payload.get("tanggal", ""))
        nomor = str(payload.get("nomor", ""))
        hal = str(payload.get("hal", ""))
        tujuan = str(payload.get("tujuan", ""))
        paragraphs = list(payload.get("paragraphs", []))
        output_path = str(payload.get("output_path", ""))
        sifat = str(payload.get("sifat", "Segera"))
        lampiran = str(payload.get("lampiran", "Satu Berkas"))
        strict = bool(payload.get("strict", True))
        export_pdf = bool(payload.get("export_pdf", False))

        if not is_safe_path(output_path) or not validate_extension(output_path, frozenset({".docx"})):
            return ToolResult.failure(
                f"Jalur output tidak valid atau ditolak: {output_path}",
                error_code="unsafe_path",
            )
        if strict:
            violations = check_redaksional(hal=hal, points=paragraphs)
            if violations:
                return ToolResult.failure(
                    f"Pelanggaran redaksional terdeteksi: {'; '.join(violations)}",
                    error_code="redaksional_violation",
                )
        data = await asyncio.to_thread(
            _build_surat_dinas_sync,
            tanggal, nomor, sifat, lampiran, hal, tujuan, paragraphs, output_path, export_pdf,
        )
        return ToolResult.success(data)
