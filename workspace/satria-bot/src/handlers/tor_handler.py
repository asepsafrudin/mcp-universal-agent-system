"""
TOR Handler — Layer 5 (Document Drafting Capability)
Satria Cognitive Assistant

Penyusunan dokumen Kerangka Acuan Kerja (KAK / TOR) dan ekspornya ke format
.docx, .md, .json, dan .txt.

Diadaptasi dari prototipe `kerangka acuan kerja.py` (pola Export Adapter) dengan
perubahan berikut (lihat docs/07-rencana-implementasi-kak-omnichannel-handoff.md, Fase 1):
- Sumber data berupa skema Pydantic `TORData` (bukan objek `tor_instance` bebas),
  sehingga input dari WhatsApp, form web, maupun LLM tervalidasi sebelum dirender.
- Teks polos (`raw_text`) dibangun oleh `render_plain_text()`; prototipe bergantung
  pada `tor_instance.generate_document()` yang tidak tersedia.
- DocxExporter merender seluruh bagian (aktivitas, penerima manfaat, strategi,
  jadwal, anggaran) — prototipe hanya merender metadata, komponen, dan dasar hukum.
- Storage Isolation (AGENTS.md §4): berkas hanya ditulis ke storage/satria_data/outbox/
  dengan nama berkas yang dibangun internal (tidak ada path dari pengguna).
- Non-blocking (AGENTS.md §12): rendering python-docx yang sinkron dijalankan via
  `asyncio.to_thread` pada API async.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator

# Bootstrap path terpusat (audit P0-2): MCP_ROOT dipakai untuk direktori storage.
from _bootstrap_path import MCP_ROOT, ensure_paths

ensure_paths()

try:
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Cm, Pt

    HAS_DOCX = True
except ImportError:  # pragma: no cover - python-docx terpasang di .venv (v1.2.0)
    HAS_DOCX = False

logger = logging.getLogger("satria_tor_handler")

OUTBOX_DIR = MCP_ROOT / "storage" / "satria_data" / "outbox"

MONTH_NAMES_ID = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]

# Batas ukuran input untuk mencegah dokumen raksasa dari input tak tepercaya.
MAX_SHORT = 300
MAX_LONG = 5000
MAX_ITEMS = 50


# ---------------------------------------------------------------------------
# Skema data KAK / TOR
# ---------------------------------------------------------------------------
class TORActivity(BaseModel):
    """Aktivitas di dalam satu komponen kegiatan."""

    title: str = Field(..., min_length=1, max_length=MAX_SHORT)
    description: str = Field("", max_length=MAX_LONG)


class TORComponent(BaseModel):
    """Komponen kegiatan beserta dasar hukum dan aktivitasnya."""

    name: str = Field(..., min_length=1, max_length=MAX_SHORT)
    description: str = Field("", max_length=MAX_LONG)
    legal_basis: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    activities: list[TORActivity] = Field(default_factory=list, max_length=MAX_ITEMS)
    volume: float | None = Field(None, ge=0)
    unit: str | None = Field(None, max_length=MAX_SHORT)


class TORStakeholder(BaseModel):
    """Penerima manfaat beserta manfaat yang diperoleh."""

    name: str = Field(..., min_length=1, max_length=MAX_SHORT)
    benefit: str = Field("", max_length=MAX_LONG)


class TORStrategy(BaseModel):
    """Strategi / metode pelaksanaan per komponen."""

    component_name: str = Field(..., min_length=1, max_length=MAX_SHORT)
    method: str = Field("", max_length=MAX_LONG)
    stages: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    involved_agencies: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)


class TORTimelineItem(BaseModel):
    """Baris jadwal pelaksanaan; `months` berisi nomor bulan 1-12."""

    activity: str = Field(..., min_length=1, max_length=MAX_SHORT)
    months: list[int] = Field(default_factory=list, max_length=12)

    @field_validator("months")
    @classmethod
    def _validate_months(cls, value: list[int]) -> list[int]:
        invalid = [m for m in value if not 1 <= m <= 12]
        if invalid:
            raise ValueError(f"Nomor bulan harus 1-12, ditemukan: {invalid}")
        return sorted(set(value))


class TORData(BaseModel):
    """Struktur lengkap dokumen KAK / TOR."""

    ministry: str = Field("Kementerian Dalam Negeri", max_length=MAX_SHORT)
    unit_eselon: str = Field("", max_length=MAX_SHORT)
    program: str = Field("", max_length=MAX_SHORT)
    target_program: str = Field("", max_length=MAX_LONG)
    activity: str = Field(..., min_length=1, max_length=MAX_SHORT)
    activity_target: str = Field("", max_length=MAX_LONG)
    performance_indicator: str = Field("", max_length=MAX_LONG)
    output_classification: str = Field("", max_length=MAX_SHORT)
    output_detail: str = Field("", max_length=MAX_SHORT)
    output_volume: float | None = Field(None, ge=0)
    output_unit: str = Field("", max_length=MAX_SHORT)
    background: str = Field("", max_length=MAX_LONG)
    objective: str = Field("", max_length=MAX_LONG)
    total_budget: float = Field(0, ge=0)
    budget_source: str = Field("APBN", max_length=MAX_SHORT)
    fiscal_year: int = Field(..., ge=2000, le=2100)
    location: str = Field("Jakarta", max_length=MAX_SHORT)
    preparation_month: str = Field("", max_length=50)
    preparation_year: int | None = Field(None, ge=2000, le=2100)
    director_title: str = Field("", max_length=MAX_SHORT)
    director_name: str = Field("", max_length=MAX_SHORT)
    director_nip: str = Field("", max_length=50)
    components: list[TORComponent] = Field(default_factory=list, max_length=MAX_ITEMS)
    beneficiaries: dict[str, list[TORStakeholder]] = Field(default_factory=dict)
    strategies: list[TORStrategy] = Field(default_factory=list, max_length=MAX_ITEMS)
    timeline: list[TORTimelineItem] = Field(default_factory=list, max_length=MAX_ITEMS)

    @field_validator("beneficiaries")
    @classmethod
    def _limit_beneficiaries(cls, value: dict[str, list[TORStakeholder]]) -> dict[str, list[TORStakeholder]]:
        if len(value) > MAX_ITEMS or any(len(v) > MAX_ITEMS for v in value.values()):
            raise ValueError(f"Kelompok/penerima manfaat maksimal {MAX_ITEMS} per daftar")
        return value


# ---------------------------------------------------------------------------
# Helper format
# ---------------------------------------------------------------------------
def format_rupiah(amount: float) -> str:
    """Format angka ke gaya Rupiah Indonesia: 450000000 -> 'Rp 450.000.000'."""
    return "Rp " + f"{amount:,.0f}".replace(",", ".")


def format_number(value: float | None) -> str:
    """Tampilkan angka tanpa desimal bila bulat (5.0 -> '5')."""
    if value is None:
        return "-"
    return str(int(value)) if float(value).is_integer() else str(value)


def _volume_text(data: dict[str, Any]) -> str:
    vol = data.get("output_volume")
    if vol is None:
        return "-"
    return f"{format_number(vol)} {data.get('output_unit') or ''}".strip()


def _signature_place_date(data: dict[str, Any]) -> str:
    month = data.get("preparation_month") or MONTH_NAMES_ID[datetime.now().month - 1]
    year = data.get("preparation_year") or datetime.now().year
    return f"{data.get('location') or 'Jakarta'}, {month} {year}"


def _metadata_rows(data: dict[str, Any]) -> list[tuple[str, str]]:
    return [
        ("Kementerian/Lembaga", data.get("ministry") or "-"),
        ("Unit Eselon I/II", data.get("unit_eselon") or "-"),
        ("Program", data.get("program") or "-"),
        ("Sasaran Program", data.get("target_program") or "-"),
        ("Kegiatan", data.get("activity") or "-"),
        ("Sasaran Kegiatan", data.get("activity_target") or "-"),
        ("Indikator Kinerja", data.get("performance_indicator") or "-"),
        ("Klasifikasi Rincian Output", data.get("output_classification") or "-"),
        ("Rincian Output", data.get("output_detail") or "-"),
        ("Volume Output", _volume_text(data)),
    ]


def render_plain_text(data: dict[str, Any]) -> str:
    """Bangun representasi teks polos KAK (pengganti `generate_document()` prototipe)."""
    lines = [
        "KERANGKA ACUAN KERJA (KAK / TOR)",
        (data.get("activity") or "").upper(),
        f"TAHUN ANGGARAN {data.get('fiscal_year', '')}",
        "",
    ]
    lines += [f"{label:<28}: {value}" for label, value in _metadata_rows(data)]

    for title, key in (("A. LATAR BELAKANG", "background"), ("B. MAKSUD DAN TUJUAN", "objective")):
        if data.get(key):
            lines += ["", title, data[key]]

    if data.get("components"):
        lines += ["", "C. KOMPONEN KEGIATAN"]
        for i, comp in enumerate(data["components"], 1):
            lines.append(f"{i}. {comp['name']}")
            if comp.get("description"):
                lines.append(f"   {comp['description']}")
            for law in comp.get("legal_basis", []):
                lines.append(f"   - Dasar hukum: {law}")
            for act in comp.get("activities", []):
                lines.append(f"   * {act['title']}: {act.get('description', '')}")

    lines += [
        "",
        "D. BIAYA",
        f"Total: {format_rupiah(data.get('total_budget') or 0)}",
        f"Sumber: {data.get('budget_source') or 'APBN'} TA {data.get('fiscal_year', '')}",
        "",
        _signature_place_date(data),
        data.get("director_title") or "",
        "",
        data.get("director_name") or "",
    ]
    if data.get("director_nip"):
        lines.append(f"NIP. {data['director_nip']}")
    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------------------
# Export adapters
# ---------------------------------------------------------------------------
class ExportAdapter(ABC):
    """Abstract base class untuk semua format ekspor."""

    @abstractmethod
    def export(self, tor_data: dict[str, Any], output_path: Path) -> Path:
        """Tulis dokumen ke `output_path` dan kembalikan path tersebut."""


class TextExporter(ExportAdapter):
    """Ekspor ke format Plain Text (.txt)."""

    def export(self, tor_data: dict[str, Any], output_path: Path) -> Path:
        output_path.write_text(tor_data.get("raw_text") or render_plain_text(tor_data), encoding="utf-8")
        return output_path


class MarkdownExporter(ExportAdapter):
    """Ekspor ke format Markdown (.md) — cocok untuk dokumentasi teknis/git dan pratinjau web."""

    def export(self, tor_data: dict[str, Any], output_path: Path) -> Path:
        lines = [
            "# KERANGKA ACUAN KERJA (TOR)",
            "",
            f"## {tor_data.get('activity', '')}",
            "",
            f"**Tahun Anggaran:** {tor_data.get('fiscal_year', '')}",
            "",
            "| Atribut | Nilai |",
            "|---------|-------|",
        ]
        lines += [f"| {label} | {str(value).replace('|', '/')} |" for label, value in _metadata_rows(tor_data)]

        for title, key in (("Latar Belakang", "background"), ("Maksud dan Tujuan", "objective")):
            if tor_data.get(key):
                lines += ["", f"## {title}", "", tor_data[key]]

        lines += ["", "## Komponen Kegiatan", ""]
        for i, comp in enumerate(tor_data.get("components", []), 1):
            lines += [f"### {i}. {comp['name']}", "", comp.get("description", ""), ""]
            if comp.get("legal_basis"):
                lines.append("**Dasar Hukum:**")
                lines += [f"{n}. {law}" for n, law in enumerate(comp["legal_basis"], 1)]
                lines.append("")
            if comp.get("activities"):
                lines.append("**Aktivitas:**")
                lines += [f"- **{act['title']}**: {act.get('description', '')}" for act in comp["activities"]]
                lines.append("")

        if tor_data.get("timeline"):
            header = "| Kegiatan | " + " | ".join(m[:3] for m in MONTH_NAMES_ID) + " |"
            lines += ["## Jadwal Pelaksanaan", "", header, "|---" * 13 + "|"]
            for item in tor_data["timeline"]:
                marks = " | ".join("■" if m in item.get("months", []) else "" for m in range(1, 13))
                lines.append(f"| {item['activity']} | {marks} |")
            lines.append("")

        lines += [
            "## Anggaran",
            "",
            f"**Total:** {format_rupiah(tor_data.get('total_budget') or 0)}  ",
            f"**Sumber:** {tor_data.get('budget_source') or 'APBN'} TA {tor_data.get('fiscal_year', '')}",
            "",
        ]
        output_path.write_text("\n".join(lines), encoding="utf-8")
        return output_path


class JsonExporter(ExportAdapter):
    """Ekspor ke format JSON (.json) — cocok untuk integrasi API/SIPD."""

    def export(self, tor_data: dict[str, Any], output_path: Path) -> Path:
        # Buang raw_text karena tidak diperlukan dalam data terstruktur.
        export_data = {k: v for k, v in tor_data.items() if k != "raw_text"}
        output_path.write_text(json.dumps(export_data, indent=2, ensure_ascii=False), encoding="utf-8")
        return output_path


class DocxExporter(ExportAdapter):
    """Ekspor ke format Word (.docx) — dokumen dinas.

    Catatan: tata letak dibangun dari nol (font, margin, tabel). Penyelarasan penuh
    dengan template master tata naskah dinas instansi dijadwalkan sebagai lanjutan
    (opsi `template_path` sudah disediakan agar template dapat dipakai tanpa ubah API).
    """

    FONT_NAME = "Arial"
    FONT_SIZE_PT = 11

    def __init__(self, template_path: Path | None = None):
        self.template_path = template_path

    def _new_document(self):
        if self.template_path and self.template_path.is_file():
            return Document(str(self.template_path))
        doc = Document()
        style = doc.styles["Normal"]
        style.font.name = self.FONT_NAME
        style.font.size = Pt(self.FONT_SIZE_PT)
        for section in doc.sections:
            section.top_margin = Cm(3)
            section.bottom_margin = Cm(2.5)
            section.left_margin = Cm(3)
            section.right_margin = Cm(2.5)
        return doc

    @staticmethod
    def _centered(doc, text: str, bold: bool = True, size: int | None = None) -> None:
        para = doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = para.add_run(text)
        run.bold = bold
        if size:
            run.font.size = Pt(size)

    @staticmethod
    def _section_heading(doc, text: str) -> None:
        run = doc.add_paragraph().add_run(text)
        run.bold = True

    def export(self, tor_data: dict[str, Any], output_path: Path) -> Path:
        if not HAS_DOCX:
            raise ImportError("python-docx belum terpasang: /home/aseps/MCP/.venv/bin/pip install python-docx")

        doc = self._new_document()
        self._centered(doc, "KERANGKA ACUAN KERJA (KAK)", size=14)
        self._centered(doc, (tor_data.get("activity") or "").upper())
        self._centered(doc, f"TAHUN ANGGARAN {tor_data.get('fiscal_year', '')}")

        rows = _metadata_rows(tor_data)
        table = doc.add_table(rows=len(rows), cols=2)
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, (label, value) in enumerate(rows):
            table.rows[i].cells[0].text = label
            table.rows[i].cells[1].text = str(value)

        section_no = iter("ABCDEFGHIJ")
        for title, key in (("LATAR BELAKANG", "background"), ("MAKSUD DAN TUJUAN", "objective")):
            if tor_data.get(key):
                self._section_heading(doc, f"{next(section_no)}. {title}")
                doc.add_paragraph(tor_data[key])

        self._section_heading(doc, f"{next(section_no)}. KOMPONEN KEGIATAN")
        for i, comp in enumerate(tor_data.get("components", []), 1):
            run = doc.add_paragraph().add_run(f"{i}. {comp['name']}")
            run.bold = True
            if comp.get("description"):
                doc.add_paragraph(comp["description"])
            if comp.get("legal_basis"):
                doc.add_paragraph("Dasar Hukum:")
                for law in comp["legal_basis"]:
                    doc.add_paragraph(law, style="List Number")
            if comp.get("activities"):
                doc.add_paragraph("Aktivitas:")
                for act in comp["activities"]:
                    doc.add_paragraph(f"{act['title']}: {act.get('description', '')}", style="List Bullet")

        if tor_data.get("beneficiaries"):
            self._section_heading(doc, f"{next(section_no)}. PENERIMA MANFAAT")
            for group, items in tor_data["beneficiaries"].items():
                doc.add_paragraph(group)
                for item in items:
                    doc.add_paragraph(f"{item['name']}: {item.get('benefit', '')}", style="List Bullet")

        if tor_data.get("strategies"):
            self._section_heading(doc, f"{next(section_no)}. STRATEGI PENCAPAIAN KELUARAN")
            for strat in tor_data["strategies"]:
                doc.add_paragraph(f"{strat['component_name']} — Metode: {strat.get('method') or '-'}")
                for stage in strat.get("stages", []):
                    doc.add_paragraph(stage, style="List Number")
                if strat.get("involved_agencies"):
                    doc.add_paragraph("Pihak terlibat: " + ", ".join(strat["involved_agencies"]))

        if tor_data.get("timeline"):
            self._section_heading(doc, f"{next(section_no)}. JADWAL PELAKSANAAN")
            tl = doc.add_table(rows=len(tor_data["timeline"]) + 1, cols=13)
            tl.style = "Table Grid"
            tl.rows[0].cells[0].text = "Kegiatan"
            for m in range(12):
                tl.rows[0].cells[m + 1].text = MONTH_NAMES_ID[m][:3]
            for r, item in enumerate(tor_data["timeline"], 1):
                tl.rows[r].cells[0].text = item["activity"]
                for m in item.get("months", []):
                    tl.rows[r].cells[m].text = "■"

        self._section_heading(doc, f"{next(section_no)}. BIAYA")
        doc.add_paragraph(
            f"Total biaya kegiatan sebesar {format_rupiah(tor_data.get('total_budget') or 0)} "
            f"bersumber dari {tor_data.get('budget_source') or 'APBN'} "
            f"Tahun Anggaran {tor_data.get('fiscal_year', '')}."
        )

        # Blok tanda tangan
        for text, bold in (
            (_signature_place_date(tor_data), False),
            (tor_data.get("director_title") or "", True),
            ("\n\n", False),
            (tor_data.get("director_name") or "", True),
            (f"NIP. {tor_data['director_nip']}" if tor_data.get("director_nip") else "", False),
        ):
            if not text:
                continue
            para = doc.add_paragraph()
            para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            para.add_run(text).bold = bold

        doc.save(str(output_path))
        return output_path


# ---------------------------------------------------------------------------
# Orchestrator ekspor
# ---------------------------------------------------------------------------
class TORExporter:
    """Orchestrator ekspor TOR ke berbagai format berdasarkan ekstensi berkas.

    Usage:
        exporter = TORExporter(TORData(...))
        exporter.export(Path("storage/satria_data/outbox/KAK.docx"))
    """

    EXPORTERS: dict[str, type[ExportAdapter]] = {
        ".txt": TextExporter,
        ".md": MarkdownExporter,
        ".json": JsonExporter,
        ".docx": DocxExporter,
    }

    def __init__(self, tor: TORData | dict[str, Any]):
        self._tor = tor if isinstance(tor, TORData) else TORData.model_validate(tor)
        self._data_cache: dict[str, Any] | None = None

    def get_data(self) -> dict[str, Any]:
        """Data TOR sebagai dictionary (di-cache) termasuk `raw_text`."""
        if self._data_cache is None:
            data = self._tor.model_dump(mode="json")
            data["raw_text"] = render_plain_text(data)
            self._data_cache = data
        return self._data_cache

    def export(self, output_path: Path | str) -> Path:
        """Auto-detect format berdasarkan ekstensi berkas."""
        path = Path(output_path)
        ext = path.suffix.lower()
        if ext not in self.EXPORTERS:
            supported = ", ".join(self.EXPORTERS)
            raise ValueError(f"Format '{ext}' tidak didukung. Gunakan: {supported}")
        return self.EXPORTERS[ext]().export(self.get_data(), path)


# ---------------------------------------------------------------------------
# Handler Satria (API async + storage isolation)
# ---------------------------------------------------------------------------
class SatriaTORHandler:
    """Handler penyusunan KAK/TOR untuk Satria Bot."""

    SUPPORTED_FORMATS = tuple(ext.lstrip(".") for ext in TORExporter.EXPORTERS)

    def __init__(self, outbox_dir: Path = OUTBOX_DIR):
        self.outbox_dir = outbox_dir
        self.outbox_dir.mkdir(parents=True, exist_ok=True)

    def ensure_ready(self) -> bool:
        """Pemeriksaan nyata untuk /health: python-docx tersedia & outbox dapat ditulis."""
        return HAS_DOCX and self.outbox_dir.is_dir() and _is_writable(self.outbox_dir)

    @staticmethod
    def _safe_token(value: str, max_len: int = 24) -> str:
        """Sanitasi bagian nama berkas (hanya [A-Za-z0-9_-])."""
        token = re.sub(r"[^A-Za-z0-9_-]+", "_", value or "").strip("_")
        return token[:max_len] or "anon"

    def build_output_path(self, sender_id: str, fiscal_year: int, fmt: str) -> Path:
        """Bangun path keluaran di outbox: KAK_{sender}_{tahun}_{timestamp}.{fmt}."""
        fmt = fmt.lower().lstrip(".")
        if fmt not in self.SUPPORTED_FORMATS:
            raise ValueError(f"Format '{fmt}' tidak didukung. Gunakan: {', '.join(self.SUPPORTED_FORMATS)}")
        sender = self._safe_token(sender_id.split("@")[0])
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        path = (self.outbox_dir / f"KAK_{sender}_{fiscal_year}_{stamp}.{fmt}").resolve()
        if path.parent != self.outbox_dir.resolve():  # defense in depth
            raise ValueError("Path keluaran di luar direktori outbox")
        return path

    def _export_sync(self, tor: TORData, sender_id: str, formats: list[str]) -> dict[str, str]:
        exporter = TORExporter(tor)
        results: dict[str, str] = {}
        for fmt in formats:
            path = self.build_output_path(sender_id, tor.fiscal_year, fmt)
            exporter.export(path)
            results[fmt] = str(path)
        return results

    async def export_tor(
        self,
        tor: TORData | dict[str, Any],
        sender_id: str,
        formats: list[str] | None = None,
    ) -> dict[str, Any]:
        """Validasi data lalu ekspor ke satu atau beberapa format (non-blocking)."""
        started = time.perf_counter()
        try:
            data = tor if isinstance(tor, TORData) else TORData.model_validate(tor)
            fmts = [f.lower().lstrip(".") for f in (formats or ["docx"])]
            files = await asyncio.to_thread(self._export_sync, data, sender_id, fmts)
            duration_ms = round((time.perf_counter() - started) * 1000, 1)
            logger.info(
                "[TOR] %s format diekspor untuk kegiatan '%s' (%.1f ms)", len(files), data.activity, duration_ms
            )
            return {"success": True, "files": files, "activity": data.activity, "duration_ms": duration_ms}
        except Exception as e:
            logger.error("[TOR] Gagal mengekspor KAK: %s", e, exc_info=True)
            return {"success": False, "error": str(e), "files": {}}

    def cleanup_old_outbox_files(self, max_age_hours: int = 168, prefix: str = "KAK_") -> int:
        """Hapus berkas KAK di outbox yang lebih tua dari `max_age_hours` (default 7 hari).

        Hanya menyentuh berkas berawalan `prefix` agar keluaran modul lain di outbox aman.
        """
        cutoff = time.time() - max_age_hours * 3600
        removed = 0
        try:
            for item in self.outbox_dir.glob(f"{prefix}*"):
                if item.is_file() and item.stat().st_mtime < cutoff:
                    item.unlink(missing_ok=True)
                    removed += 1
            if removed:
                logger.info("Pembersihan outbox KAK: %s berkas lama dihapus.", removed)
        except OSError as e:
            logger.warning("Gagal membersihkan outbox KAK: %s", e)
        return removed


def _is_writable(directory: Path) -> bool:
    """True bila proses (user aseps) dapat menulis ke direktori."""
    return os.access(directory, os.W_OK)


# Singleton instance TOR handler
satria_tor = SatriaTORHandler()
