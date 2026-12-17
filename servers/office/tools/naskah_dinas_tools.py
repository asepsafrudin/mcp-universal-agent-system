"""
Domain Tools Naskah Dinas Ditjen Bina Pembangunan Daerah.

Menyediakan generator deterministik untuk Kaskade 3-Tier (Nota Dinas Tier 1 & 2,
Surat Dinas Tier 3) beserta validator redaksional sesuai Permendagri 1/2023.
"""
import asyncio
import datetime
import logging
import pathlib
import re
import subprocess
from typing import Any, Dict, List, Optional

import docx
from docx.oxml.ns import qn
from docx.shared import Pt

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from servers.office.tools.download_signer import build_signed_download_url
from servers.office.tools.path_guard import is_safe_path, validate_extension
from servers.office.tools.slop_guard import analyze_text_quality

logger = logging.getLogger(__name__)

_ROOT = pathlib.Path(__file__).resolve().parents[3]
_TPL_DIR = _ROOT / "storage" / "templates" / "naskah_dinas" / "nota_dinas"
_DEFAULT_OUT_DIR = _ROOT / "storage" / "naskah_dinas_output"

_FORBIDDEN_HONORIFICS_RE = re.compile(r"\b(bapak|ibu|saudara)\b", re.IGNORECASE)
_PARENTHETICAL_RE = re.compile(r"\([^)]+\)")
# Sitasi statutori memakai tanda kurung secara baku: "Pasal 8 ayat (3)", "huruf (a)",
# "angka (2)". Kurung seperti ini bukan keterangan penjelas, sehingga dikecualikan.
_STATUTORY_CITATION_RE = re.compile(
    r"\b(Pasal|ayat|huruf|angka)\s+\((?:\d+[a-zA-Z]?|[a-zA-Z])\)", re.IGNORECASE
)
_COLON_HEADING_RE = re.compile(r"^[A-Za-z0-9\s/&,-]{2,45}:\s+")
_FORBIDDEN_FOREIGN_TERMS_RE = re.compile(
    r"\b(core business|single source of truth|enforceability|strategic foresight|timeline|baseline|milestone|dashboard|action plan|key performance indicator|roadmap|flowchart)\b",
    re.IGNORECASE,
)
_FORBIDDEN_DICTATING_TERMS_RE = re.compile(
    r"\b(disarankan kepada|diusulkan agar sekretaris|diusulkan agar direktur|hendaknya sekretaris|hendaknya direktur|seharusnya sekretaris|seharusnya direktur|wajib ditindaklanjuti oleh sekretaris|wajib ditindaklanjuti oleh direktur)\b",
    re.IGNORECASE,
)
_SPACE_BEFORE_COLON_RE = re.compile(r"\S\s+:")
_TYPO_NASKAH_RE = re.compile(r"\b(?:[Ss]ebagi|[Dd]ikemudian|Undang-undang|[Ee]selon\s+1)\b")

_OPENER_TEMPLATES = {
    "disposisi": {
        1: "Menindaklanjuti {trigger_ref}, dengan hormat kami laporkan hal-hal sebagai berikut:",
        2: "Menindaklanjuti {trigger_ref}, dengan hormat kami laporkan hal-hal sebagai berikut:",
        3: "Menindaklanjuti {trigger_ref}, dengan hormat disampaikan hal-hal sebagai berikut.",
    },
    "surat_masuk": {
        1: "Sehubungan dengan {trigger_ref}, dengan hormat kami laporkan hal-hal sebagai berikut:",
        2: "Sehubungan dengan {trigger_ref}, dengan hormat kami laporkan hal-hal sebagai berikut:",
        3: "Sehubungan dengan {trigger_ref}, bersama ini disampaikan hal-hal sebagai berikut.",
    },
    "inisiatif": {
        1: "Dalam rangka {trigger_ref}, dengan hormat kami laporkan hal-hal sebagai berikut:",
        2: "Dalam rangka {trigger_ref}, dengan hormat kami laporkan hal-hal sebagai berikut:",
        3: "Dalam rangka {trigger_ref}, diperlukan langkah yang terarah untuk menindaklanjuti {objek_naskah}.",
    },
}

_CLOSER_BY_TIER = {
    1: "Demikian kami laporkan dan mohon arahan Sekretaris Ditjen lebih lanjut.",
    2: "Demikian kami laporkan dan mohon arahan Bapak Direktur Jenderal lebih lanjut.",
    3: "Demikian disampaikan, atas perhatian dan kerja samanya, diucapkan terima kasih.",
}


def check_tier_anti_duplication(
    tier1_points: List[str],
    tier2_points: List[str],
    threshold: float = 0.70,
) -> List[str]:
    """Mendeteksi duplikasi substansi antara butir Tier 1 dan Tier 2 (Jaccard token)."""
    violations: List[str] = []
    for i, p1 in enumerate(tier1_points, start=1):
        t1 = set(re.findall(r"\w+", p1.lower()))
        if not t1:
            continue
        for j, p2 in enumerate(tier2_points, start=1):
            t2 = set(re.findall(r"\w+", p2.lower()))
            if not t2:
                continue
            sim = len(t1 & t2) / len(t1 | t2)
            if sim >= threshold:
                violations.append(
                    f"point_{j} Tier 2 terlalu mirip dengan point_{i} Tier 1 (kemiripan {sim:.0%}, batas {threshold:.0%})"
                )
    return violations


def compose_skeleton(
    tier: int,
    trigger_type: str,
    trigger_ref: str,
    objek_naskah: str,
    subdit_pengusul: str = "",
    via_srikandi: bool = True,
) -> Dict[str, Any]:
    """Menyusun kerangka kalimat baku Naskah Dinas berdasarkan matriks hierarki & korpus."""
    if tier not in (1, 2, 3):
        raise ValueError("tier harus 1, 2, atau 3")
    if trigger_type not in _OPENER_TEMPLATES:
        raise ValueError("trigger_type harus 'disposisi', 'surat_masuk', atau 'inisiatif'")

    opening = _OPENER_TEMPLATES[trigger_type][tier].format(
        trigger_ref=trigger_ref.strip(),
        objek_naskah=objek_naskah.strip(),
    )
    closing = _CLOSER_BY_TIER[tier]

    if tier == 1:
        hal = f"Penyampaian Hasil Pencermatan {objek_naskah} dan Konsep Nota Dinas Sekretaris Ditjen kepada Direktur Jenderal"
        subdit_label = subdit_pengusul.strip() or "subdirektorat pengusul"
        coord_point = (
            f"Substansi Perundang-undangan berkoordinasi dengan {subdit_label} telah melakukan "
            f"pencermatan terhadap {objek_naskah} dari aspek substansi maupun teknik penyusunan "
            f"naskah hukum sesuai ketentuan peraturan perundang-undangan."
        )
        kanal = "aplikasi Srikandi" if via_srikandi else "naskah fisik"
        closing_request = (
            f"Berkenan dengan hal tersebut, bersama ini kami sampaikan konsep Nota Dinas Sekretaris Ditjen "
            f"yang ditujukan kepada Bapak Direktur Jenderal Bina Pembangunan Daerah untuk mohon perkenan tanda tangan "
            f"serta {objek_naskah} untuk mohon perkenan paraf koordinasi melalui {kanal}."
        )
        return {
            "tier": 1,
            "hal": hal,
            "opening": opening,
            "recommended_coordination_point": coord_point,
            "closing_request": closing_request,
            "closing": closing,
        }

    if tier == 2:
        hal = f"Penyampaian Hasil Pencermatan {objek_naskah}"
        qa_point = (
            f"Sekretariat Direktorat Jenderal Bina Pembangunan Daerah telah melakukan pencermatan terhadap kesesuaian dasar hukum, "
            f"tata naskah dinas, dan penyelarasan redaksional pada {objek_naskah} sehingga siap diajukan "
            f"sesuai ketentuan yang berlaku."
        )
        if via_srikandi:
            closing_request = (
                f"Berkenan dengan hal tersebut, apabila Direktur Jenderal tidak berpendapat lain, "
                f"mohon perkenan Direktur Jenderal untuk menandatangani surat pengantar penyampaian "
                f"{objek_naskah} melalui aplikasi Srikandi."
            )
        else:
            closing_request = (
                f"Berkenan dengan hal tersebut, apabila Direktur Jenderal tidak berpendapat lain, "
                f"terlampir disampaikan {objek_naskah} beserta konsep surat pengantar untuk mohon perkenan tanda tangan."
            )
        return {
            "tier": 2,
            "hal": hal,
            "opening": opening,
            "recommended_qa_point": qa_point,
            "closing_request": closing_request,
            "closing": closing,
        }

    # Tier 3
    hal = f"Penyampaian {objek_naskah}"
    body_mid = (
        f"Sehubungan dengan hal tersebut, terlampir disampaikan {objek_naskah} "
        f"untuk mohon perkenan pencermatan dan pemrosesan lebih lanjut sesuai ketentuan peraturan perundang-undangan."
    )
    return {
        "tier": 3,
        "hal": hal,
        "paragraphs": [opening, body_mid, closing],
    }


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
        if m := _PARENTHETICAL_RE.search(_STATUTORY_CITATION_RE.sub("", text)):
            violations.append(f"{name}: mengandung keterangan di dalam kurung '{m.group(0)}'")
        if name.startswith("point_") and _COLON_HEADING_RE.match(text.strip()):
            violations.append(f"{name}: menggunakan pola 'Judul: Penjelasan' (sebaiknya kalimat naratif utuh)")
        if m := _FORBIDDEN_FOREIGN_TERMS_RE.search(text):
            violations.append(
                f"{name}: mengandung istilah bahasa asing '{m.group(0)}', gunakan padanan bahasa Indonesia formal (misal: 'tugas dan fungsi utama', 'pangkalan data rujukan tunggal', 'daya laku dan daya ikat')"
            )
        if m := _FORBIDDEN_DICTATING_TERMS_RE.search(text):
            violations.append(
                f"{name}: mengandung frasa mendikte atasan '{m.group(0)}', gunakan formula etika kesantunan kedinasan yang memohon arahan pimpinan (misal: 'sebagai bahan pertimbangan, mohon perkenan arahan...', 'kiranya [Jabatan] berkenan...')"
            )
        if m := _SPACE_BEFORE_COLON_RE.search(text):
            violations.append(
                f"{name}: terdapat spasi sebelum tanda titik dua '{m.group(0)}', rapatkan tanda titik dua tanpa spasi"
            )
        for m in _TYPO_NASKAH_RE.finditer(text):
            violations.append(
                f"{name}: mengandung ejaan/penulisan tidak baku '{m.group(0)}' (gunakan 'sebagai', 'di kemudian', 'Undang-Undang', 'Eselon I')"
            )

    return violations


def _set_cell_text(cell, new_text: str, font_size_pt: float = 12.0) -> None:
    """Mengganti teks sel tabel dengan tetap mempertahankan format Arial 12 pt baku."""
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


def _set_paragraph_text(p, new_text: str, font_size_pt: float = 12.0) -> None:
    """Mengganti teks paragraf dengan tetap mempertahankan style dan format Arial 12 pt baku."""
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
        if "Normal" in doc.styles:
            doc.styles["Normal"].font.name = "Arial"
            doc.styles["Normal"].font.size = Pt(12)
        _truncate_after_paragraph(doc, doc.paragraphs[24])
        tbl = doc.tables[0]
        # Pastikan tabel metadata segaris rata kiri dan kanan dengan body teks
        sec = doc.sections[0]
        body_w_dxa = int((sec.page_width - sec.left_margin - sec.right_margin) / 635)
        tblPr = tbl._element.tblPr
        tblW_elem = tblPr.xpath("./w:tblW")
        if tblW_elem:
            tblW_elem[0].set(qn("w:w"), str(body_w_dxa))
        jc_elem = tblPr.xpath("./w:jc")
        if jc_elem:
            jc_elem[0].set(qn("w:val"), "left")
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
        if "Normal" in doc.styles:
            doc.styles["Normal"].font.name = "Arial"
            doc.styles["Normal"].font.size = Pt(12)
        _truncate_after_paragraph(doc, doc.paragraphs[24])
        tbl = doc.tables[0]
        sec = doc.sections[0]
        body_w_dxa = int((sec.page_width - sec.left_margin - sec.right_margin) / 635)
        tblPr = tbl._element.tblPr
        tblW_elem = tblPr.xpath("./w:tblW")
        if tblW_elem:
            tblW_elem[0].set(qn("w:w"), str(body_w_dxa))
        jc_elem = tblPr.xpath("./w:jc")
        if jc_elem:
            jc_elem[0].set(qn("w:val"), "left")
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
    dl_url = build_signed_download_url(out)
    if dl_url:
        result["download_url"] = dl_url
    if export_pdf:
        pdf_info = _export_pdf_sync(out)
        result.update(pdf_info)
        if pdf_info.get("pdf_path"):
            pdf_url = build_signed_download_url(pathlib.Path(pdf_info["pdf_path"]))
            if pdf_url:
                result["pdf_download_url"] = pdf_url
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
    dl_url = build_signed_download_url(out)
    if dl_url:
        result["download_url"] = dl_url
    if export_pdf:
        pdf_info = _export_pdf_sync(out)
        result.update(pdf_info)
        if pdf_info.get("pdf_path"):
            pdf_url = build_signed_download_url(pathlib.Path(pdf_info["pdf_path"]))
            if pdf_url:
                result["pdf_download_url"] = pdf_url
    return result


@register_tool
class ComposeNaskahDinasSkeletonTool(BaseTool):
    """Menyusun kerangka kalimat baku Naskah Dinas sesuai matriks hierarki & korpus."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="compose_naskah_dinas_skeleton",
            description="Menghasilkan kerangka pembuka, butir koordinasi/QA, permohonan, dan penutup baku untuk Tier 1, 2, atau 3.",
            returns="Objek JSON kerangka kalimat Naskah Dinas",
            parameters=[
                ToolParameter(name="tier", type="integer", description="1 (PUU->Sesditjen), 2 (Sesditjen->Dirjen), atau 3 (Sesditjen->Karo Hukum/KL)"),
                ToolParameter(name="trigger_type", type="string", description="disposisi | surat_masuk | inisiatif"),
                ToolParameter(name="trigger_ref", type="string", description="Rujukan surat/disposisi/tujuan strategis"),
                ToolParameter(name="objek_naskah", type="string", description="Nama rancangan produk hukum/kebijakan"),
                ToolParameter(name="subdit_pengusul", type="string", description="Nama subdirektorat pengusul (untuk Tier 1)", required=False),
                ToolParameter(name="via_srikandi", type="boolean", description="Apakah pengajuan melalui aplikasi Srikandi", required=False, default=True),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        data = compose_skeleton(
            tier=int(payload.get("tier", 1)),
            trigger_type=str(payload.get("trigger_type", "disposisi")),
            trigger_ref=str(payload.get("trigger_ref", "")),
            objek_naskah=str(payload.get("objek_naskah", "")),
            subdit_pengusul=str(payload.get("subdit_pengusul", "")),
            via_srikandi=bool(payload.get("via_srikandi", True)),
        )
        return ToolResult.success(data)


@register_tool
class ValidateNaskahDinasTextTool(BaseTool):
    """Memvalidasi draf teks Naskah Dinas terhadap aturan redaksional Ditjen Bina Bangda."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="validate_naskah_dinas_text",
            description="Memeriksa pelanggaran redaksional dan duplikasi substansi antar-tier.",
            returns="Objek JSON hasil eksekusi tool",
            parameters=[
                ToolParameter(name="hal", type="string", description="Perihal naskah", required=False),
                ToolParameter(name="opening", type="string", description="Paragraf pembuka", required=False),
                ToolParameter(name="points", type="array", description="Daftar butir isi", required=False),
                ToolParameter(name="closing_request", type="string", description="Paragraf permohonan", required=False),
                ToolParameter(name="closing", type="string", description="Paragraf penutup", required=False),
                ToolParameter(name="prior_tier_points", type="array", description="Butir Tier 1 untuk cek anti-duplikasi Tier 2", required=False),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        points = payload.get("points")
        violations = check_redaksional(
            hal=payload.get("hal", ""),
            opening=payload.get("opening", ""),
            points=points,
            closing_request=payload.get("closing_request", ""),
            closing=payload.get("closing", ""),
        )
        prior_points = payload.get("prior_tier_points")
        if prior_points and points:
            violations.extend(check_tier_anti_duplication(prior_points, points))

        text_parts: List[str] = []
        for field_val in (
            payload.get("hal", ""),
            payload.get("opening", ""),
        ):
            if isinstance(field_val, str) and field_val.strip():
                text_parts.append(field_val.strip())
        if isinstance(points, list):
            text_parts.extend(str(p).strip() for p in points if str(p).strip())
        for field_val in (
            payload.get("closing_request", ""),
            payload.get("closing", ""),
        ):
            if isinstance(field_val, str) and field_val.strip():
                text_parts.append(field_val.strip())

        result_data: Dict[str, Any] = {
            "valid": len(violations) == 0,
            "violations": violations,
        }
        if text_parts:
            slop_report = analyze_text_quality("\n".join(text_parts), strict_grounding=True)
            result_data["quality_score"] = slop_report.quality_score
            result_data["slop_warnings"] = [f.to_dict() for f in slop_report.findings]
            result_data["slop_summary"] = slop_report.summary

        return ToolResult.success(result_data)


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
                ToolParameter(name="nomor", type="string", description="Nomor naskah dinas (Isi 'AUTO' untuk alokasi otomatis dari Register PUU Blok 501+)", required=False, default="AUTO"),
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
                ToolParameter(name="prior_tier_points", type="array", description="Butir Tier 1 untuk cek anti-duplikasi saat tier=2", required=False),
                ToolParameter(name="max_pages", type="integer", description="Batas maksimum halaman PDF jika export_pdf=True (0 untuk nonaktif)", required=False, default=1),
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
        prior_tier_points = payload.get("prior_tier_points")
        max_pages = int(payload.get("max_pages", 1))

        if not is_safe_path(output_path) or not validate_extension(output_path, frozenset({".docx"})):
            return ToolResult.failure(
                f"Jalur output tidak valid atau ditolak: {output_path}",
                error_code="unsafe_path",
            )
        if strict:
            violations = check_redaksional(
                hal=hal, opening=opening, points=points, closing_request=closing_request, closing=closing
            )
            if tier == 2 and prior_tier_points:
                violations.extend(check_tier_anti_duplication(prior_tier_points, points))
            if violations:
                return ToolResult.failure(
                    f"Pelanggaran redaksional terdeteksi: {'; '.join(violations)}",
                    error_code="redaksional_violation",
                )
        allocated_reg = None
        if tier == 1 and (not nomor or nomor.strip().upper() == "AUTO" or nomor.strip() == "-"):
            try:
                from servers.office.tools.puu_register_tools import allocate_nomor_sync
                alloc_res = await asyncio.to_thread(
                    allocate_nomor_sync,
                    hal=hal,
                    tujuan="Sekretaris Ditjen Bina Pembangunan Daerah",
                    jenis_naskah="Nota Dinas",
                    file_path=output_path,
                )
                if alloc_res.get("status") == "success":
                    nomor = alloc_res["nomor_lengkap"]
                    allocated_reg = alloc_res
            except Exception as e:
                logger.warning("Gagal auto-allocate nomor PUU: %s", e)

        data = await asyncio.to_thread(
            _build_nota_dinas_sync,
            tier, tanggal, nomor, sifat, lampiran, hal,
            opening, points, closing_request, closing, output_path, export_pdf,
        )
        if allocated_reg:
            data["allocated_register"] = allocated_reg
        data["nomor"] = nomor
        if export_pdf and max_pages > 0 and data.get("pages") and data["pages"] > max_pages:
            return ToolResult.failure(
                f"Nota Dinas melebihi batas {max_pages} halaman (terdeteksi {data['pages']} halaman)",
                error_code="page_limit_exceeded",
                context=data,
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


def _generate_preview_md_sync(
    tier: int,
    hal: str,
    opening: str,
    points: List[str],
    closing_request: str,
    closing: str,
    nomor: str = "AUTO",
    tanggal: str = "",
    sifat: str = "Segera",
    lampiran: str = "Satu berkas",
    prior_tier_points: Optional[List[str]] = None,
    output_md_path: str = "",
) -> Dict[str, Any]:
    """Menyusun pratinjau naskah dinas dalam format Markdown lengkap dengan linting dan opsi redaksional."""
    if not tanggal:
        tanggal = datetime.date.today().strftime("%d %B %Y")

    nomor_display = nomor if (nomor and nomor.strip().upper() != "AUTO") else "100.4.3/.../PUU (Dialokasikan Otomatis dari Blok 501+)"
    yth = "Sekretaris Direktorat Jenderal Bina Pembangunan Daerah" if tier == 1 else "Direktur Jenderal Bina Pembangunan Daerah"
    dari = "Analis Hukum Ahli Madya" if tier == 1 else "Sekretaris Direktorat Jenderal"

    violations = check_redaksional(
        hal=hal, opening=opening, points=points, closing_request=closing_request, closing=closing
    )
    if tier == 2 and prior_tier_points:
        violations.extend(check_tier_anti_duplication(prior_tier_points, points))

    is_valid = len(violations) == 0

    options = {
        "pembuka_alternatif": [
            f"Menindaklanjuti arahan disposisi pimpinan atas permohonan/usulan terkait {hal[:50]}..., bersama ini dilaporkan hal-hal sebagai berikut:",
            f"Sehubungan dengan penyelarasan peraturan perundang-undangan dan instrumen kebijakan mengenai {hal[:50]}..., bersama ini disampaikan pertimbangan hukum sebagai berikut:"
        ],
        "rekomendasi_pendekatan": [
            "Opsi A (Ringkas & Terarah): Mengedepankan aspek mandat regulasi dan permohonan persetujuan naskah.",
            "Opsi B (Komprehensif): Menyertakan analisis kronologis perundang-undangan, implikasi kewenangan, dan catatan kelembagaan."
        ]
    }

    md_lines = [
        f"# NOTA DINAS (PRATINJAU DRAF TIER {tier})",
        "",
        "> [!TIP] **Status Pemeriksaan Redaksional**: " + ("✅ **LULUS (0 Pelanggaran)**" if is_valid else f"⚠️ **{len(violations)} Pelanggaran Terdeteksi**"),
    ]
    if not is_valid:
        md_lines.append("> [!WARNING] **Catatan Perbaikan Redaksional**:")
        for v in violations:
            md_lines.append(f"> - {v}")

    md_lines.extend([
        "",
        "---",
        "",
        "## KEMENTERIAN DALAM NEGERI REPUBLIK INDONESIA",
        "### DIREKTORAT JENDERAL BINA PEMBANGUNAN DAERAH",
        "*Jalan Taman Makam Pahlawan Nomor 20 Kalibata, Jakarta Selatan 12750*",
        "",
        "---",
        "",
        "| Atribut | Keterangan |",
        "|---|---|",
        f"| **Yth.** | {yth} |",
        f"| **Dari** | {dari} |",
        "| **Tembusan** | - |",
        f"| **Tanggal** | {tanggal} |",
        f"| **Nomor** | `{nomor_display}` |",
        f"| **Sifat** | {sifat} |",
        f"| **Lampiran** | {lampiran} |",
        f"| **Hal** | **{hal}** |",
        "",
        "---",
        "",
        "### 1. Paragraf Pembuka",
        opening,
        "",
        "### 2. Butir Telaahan / Pertimbangan",
    ])

    for i, pt in enumerate(points):
        md_lines.append(f"{i+1}. {pt}")
        md_lines.append("")

    md_lines.extend([
        "### 3. Paragraf Permohonan",
        closing_request,
        "",
        "### 4. Paragraf Penutup",
        closing,
        "",
        "---",
        "",
        "**Penandatangan:**",
        "",
        f"**{dari}**,",
        "",
        "*(ruang tanda tangan)*",
        "",
        "**LADY DIANA HANDAYANI, M.H.**" if tier == 1 else "**Drs. MADDAREMMENG, M.Si**",
        "Pembina Tingkat I (IV/b)" if tier == 1 else "Pembina Utama Madya (IV/d)",
        "NIP 19830306 200812 2 001" if tier == 1 else "NIP 19700920 199101 1 001",
        "",
        "---",
        "",
        "### 💡 Pilihan Variasi Redaksional (Bila Diperlukan Penyesuaian)",
        "* **Alternatif Pembuka 1**: " + options["pembuka_alternatif"][0],
        "* **Alternatif Pembuka 2**: " + options["pembuka_alternatif"][1],
        "",
        "* **Pilihan Pendekatan Telaah**:",
        f"  - {options['rekomendasi_pendekatan'][0]}",
        f"  - {options['rekomendasi_pendekatan'][1]}",
    ])

    md_text = "\n".join(md_lines)

    saved_path = None
    if output_md_path and output_md_path.strip():
        p = pathlib.Path(output_md_path.strip())
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(md_text, encoding="utf-8")
        saved_path = str(p.resolve())

    return {
        "valid": is_valid,
        "violations": violations,
        "markdown_preview": md_text,
        "file_path": saved_path,
        "nomor": nomor_display,
        "options": options,
    }


@register_tool
class PreviewNotaDinasMarkdownTool(BaseTool):
    """Menghasilkan pratinjau Nota Dinas dalam format Markdown beserta linting redaksional dan opsi paragraf alternatif."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="preview_nota_dinas_markdown",
            description="Menyajikan pratinjau Nota Dinas berformat Markdown lengkap sebelum dicetak ke DOCX/PDF, memeriksa pelanggaran redaksional, dan memberikan opsi variasi paragraf.",
            returns="Objek JSON berisi teks markdown preview, hasil linting guardrail, jalur berkas .md di editor, dan opsi paragraf",
            parameters=[
                ToolParameter(name="tier", type="integer", description="1 untuk PUU->Sesditjen, 2 untuk Sesditjen->Dirjen"),
                ToolParameter(name="hal", type="string", description="Perihal Nota Dinas"),
                ToolParameter(name="opening", type="string", description="Paragraf pembuka"),
                ToolParameter(name="points", type="array", description="Daftar butir isi naratif"),
                ToolParameter(name="closing_request", type="string", description="Paragraf permohonan perkenan"),
                ToolParameter(name="closing", type="string", description="Paragraf penutup"),
                ToolParameter(name="nomor", type="string", description="Nomor naskah dinas (atau 'AUTO')", required=False, default="AUTO"),
                ToolParameter(name="tanggal", type="string", description="Tanggal naskah dinas", required=False, default=""),
                ToolParameter(name="sifat", type="string", description="Sifat surat", required=False, default="Segera"),
                ToolParameter(name="lampiran", type="string", description="Keterangan lampiran", required=False, default="Satu berkas"),
                ToolParameter(name="prior_tier_points", type="array", description="Butir Tier 1 untuk cek anti-duplikasi saat tier=2", required=False),
                ToolParameter(name="output_md_path", type="string", description="Jalur berkas .md keluaran untuk disunting di editor", required=False, default=""),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        tier = int(payload.get("tier", 1))
        hal = str(payload.get("hal", ""))
        opening = str(payload.get("opening", ""))
        points = list(payload.get("points", []))
        closing_request = str(payload.get("closing_request", ""))
        closing = str(payload.get("closing", ""))
        nomor = str(payload.get("nomor", "AUTO"))
        tanggal = str(payload.get("tanggal", ""))
        sifat = str(payload.get("sifat", "Segera"))
        lampiran = str(payload.get("lampiran", "Satu berkas"))
        prior_tier_points = payload.get("prior_tier_points")
        output_md_path = str(payload.get("output_md_path", ""))

        data = await asyncio.to_thread(
            _generate_preview_md_sync,
            tier=tier,
            hal=hal,
            opening=opening,
            points=points,
            closing_request=closing_request,
            closing=closing,
            nomor=nomor,
            tanggal=tanggal,
            sifat=sifat,
            lampiran=lampiran,
            prior_tier_points=prior_tier_points,
            output_md_path=output_md_path,
        )
        return ToolResult.success(data)
