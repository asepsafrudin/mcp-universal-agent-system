#!/usr/bin/env python3
"""scripts/test_tor_handler.py — Unit Test Handler KAK/TOR (doc 07, Fase 1).

Seluruh tes bersifat offline & deterministik. Outbox diarahkan ke direktori
sementara pytest (`tmp_path`) agar storage produksi tidak tercemar.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import pytest
from pydantic import ValidationError

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORKSPACE_DIR / "src"))
from _bootstrap_path import ensure_paths

ensure_paths()

from docx import Document

from handlers.tor_handler import (
    SatriaTORHandler,
    TORData,
    TORExporter,
    format_rupiah,
    render_plain_text,
)

SAMPLE_TOR: dict = {
    "unit_eselon": "Direktorat Jenderal Bina Pembangunan Daerah",
    "program": "Program Pembinaan Pembangunan Daerah",
    "target_program": "Meningkatnya kualitas perencanaan pembangunan daerah",
    "activity": "Bimbingan Teknis SIPD",
    "performance_indicator": "Jumlah daerah yang mendapat bimtek SIPD",
    "output_volume": 34,
    "output_unit": "Provinsi",
    "background": "SIPD merupakan sistem informasi pemerintahan daerah.",
    "objective": "Meningkatkan kapasitas operator SIPD.",
    "total_budget": 450_000_000,
    "fiscal_year": 2027,
    "preparation_month": "Oktober",
    "preparation_year": 2026,
    "director_title": "Direktur Sinkronisasi Urusan Pemerintahan Daerah II",
    "director_name": "Nama Pejabat",
    "director_nip": "197001012000011001",
    "components": [
        {
            "name": "Penyusunan Modul",
            "description": "Penyusunan modul bimtek.",
            "legal_basis": ["Permendagri Nomor 70 Tahun 2019 tentang SIPD"],
            "activities": [{"title": "Rapat teknis", "description": "Pembahasan materi"}],
            "volume": 1,
            "unit": "Dokumen",
        }
    ],
    "beneficiaries": {"Langsung": [{"name": "Operator SIPD Provinsi", "benefit": "Kompetensi meningkat"}]},
    "strategies": [
        {
            "component_name": "Penyusunan Modul",
            "method": "Swakelola",
            "stages": ["Persiapan", "Pelaksanaan"],
            "involved_agencies": ["Pusdatin"],
        }
    ],
    "timeline": [{"activity": "Penyusunan Modul", "months": [3, 1, 2, 2]}],
}


@pytest.fixture
def handler(tmp_path: Path) -> SatriaTORHandler:
    """Handler dengan outbox terisolasi di direktori sementara."""
    return SatriaTORHandler(outbox_dir=tmp_path / "outbox")


@pytest.mark.unit
def test_schema_valid_and_months_normalized():
    tor = TORData.model_validate(SAMPLE_TOR)
    assert tor.timeline[0].months == [1, 2, 3]  # duplikat dibuang & terurut
    assert tor.ministry == "Kementerian Dalam Negeri"  # default


@pytest.mark.unit
@pytest.mark.parametrize(
    "patch",
    [
        {"activity": ""},
        {"fiscal_year": 1999},
        {"total_budget": -1},
        {"timeline": [{"activity": "X", "months": [13]}]},
    ],
)
def test_schema_rejects_invalid_input(patch: dict):
    with pytest.raises(ValidationError):
        TORData.model_validate({**SAMPLE_TOR, **patch})


@pytest.mark.unit
def test_format_rupiah():
    assert format_rupiah(450_000_000) == "Rp 450.000.000"
    assert format_rupiah(0) == "Rp 0"


@pytest.mark.unit
def test_plain_text_contains_core_sections():
    text = render_plain_text(TORData.model_validate(SAMPLE_TOR).model_dump(mode="json"))
    assert "BIMBINGAN TEKNIS SIPD" in text
    assert "TAHUN ANGGARAN 2027" in text
    assert "Rp 450.000.000" in text
    assert "Permendagri Nomor 70 Tahun 2019" in text
    assert "NIP. 197001012000011001" in text


@pytest.mark.unit
def test_exporter_rejects_unknown_extension(tmp_path: Path):
    with pytest.raises(ValueError, match="tidak didukung"):
        TORExporter(SAMPLE_TOR).export(tmp_path / "kak.pdf")


@pytest.mark.unit
async def test_export_all_formats(handler: SatriaTORHandler):
    started = time.perf_counter()
    res = await handler.export_tor(SAMPLE_TOR, sender_id="6281234567@s.whatsapp.net",
                                   formats=["docx", "md", "json", "txt"])
    elapsed = time.perf_counter() - started

    assert res["success"], res.get("error")
    assert set(res["files"]) == {"docx", "md", "json", "txt"}
    assert elapsed < 2.0  # kriteria penerimaan doc 07 §5

    for path_str in res["files"].values():
        path = Path(path_str)
        assert path.parent == handler.outbox_dir.resolve()  # storage isolation
        assert path.name.startswith("KAK_6281234567_2027_")
        assert path.stat().st_size > 0

    data = json.loads(Path(res["files"]["json"]).read_text(encoding="utf-8"))
    assert "raw_text" not in data and data["activity"] == "Bimbingan Teknis SIPD"
    assert "■" in Path(res["files"]["md"]).read_text(encoding="utf-8")


@pytest.mark.unit
async def test_docx_content_is_complete(handler: SatriaTORHandler):
    res = await handler.export_tor(SAMPLE_TOR, sender_id="6281234567", formats=["docx"])
    assert res["success"], res.get("error")

    doc = Document(res["files"]["docx"])
    body = "\n".join(p.text for p in doc.paragraphs)
    for expected in ("KERANGKA ACUAN KERJA", "KOMPONEN KEGIATAN", "PENERIMA MANFAAT",
                     "STRATEGI PENCAPAIAN KELUARAN", "JADWAL PELAKSANAAN", "Rp 450.000.000",
                     "Permendagri Nomor 70 Tahun 2019 tentang SIPD"):
        assert expected in body
    assert len(doc.tables) == 2  # metadata + jadwal
    jadwal = doc.tables[1]
    assert [jadwal.rows[1].cells[m].text for m in (1, 2, 3, 4)] == ["■", "■", "■", ""]


@pytest.mark.unit
async def test_export_invalid_data_returns_error(handler: SatriaTORHandler):
    res = await handler.export_tor({"activity": "X"}, sender_id="628", formats=["docx"])  # tanpa fiscal_year
    assert res["success"] is False and "fiscal_year" in res["error"]
    assert not any(handler.outbox_dir.iterdir())


@pytest.mark.unit
def test_output_path_sanitizes_sender(handler: SatriaTORHandler):
    path = handler.build_output_path("../../etc/passwd", 2027, "docx")
    assert path.parent == handler.outbox_dir.resolve()
    assert ".." not in path.name and "/" not in path.name
    with pytest.raises(ValueError):
        handler.build_output_path("628", 2027, "exe")


@pytest.mark.unit
def test_cleanup_only_removes_old_kak_files(handler: SatriaTORHandler):
    old_kak = handler.outbox_dir / "KAK_old.docx"
    new_kak = handler.outbox_dir / "KAK_new.docx"
    other = handler.outbox_dir / "laporan_lama.html"
    for f in (old_kak, new_kak, other):
        f.write_text("x")
    old_time = time.time() - 8 * 24 * 3600
    os.utime(old_kak, (old_time, old_time))
    os.utime(other, (old_time, old_time))

    assert handler.cleanup_old_outbox_files(max_age_hours=168) == 1
    assert not old_kak.exists() and new_kak.exists() and other.exists()


@pytest.mark.unit
def test_ensure_ready(handler: SatriaTORHandler):
    assert handler.ensure_ready() is True
