"""Unit test untuk scripts/ops/rekap_korespondensi_puu.py."""
from __future__ import annotations

import sys
from pathlib import Path

from docx import Document

MCP_ROOT = Path(__file__).resolve().parents[1]
if str(MCP_ROOT) not in sys.path:
    sys.path.insert(0, str(MCP_ROOT))

from scripts.ops.rekap_korespondensi_puu import (  # noqa: E402
    COL_WIDTHS_CM,
    RegRow,
    classify_level,
    export_markdown_to_docx,
    is_final_numbered,
    merge_rows_idempotent,
    parse_markdown_report,
    render_markdown,
    strip_srikandi_personal_name,
    verify_idempotency,
)


def test_strip_srikandi_personal_name():
    assert (
        strip_srikandi_personal_name(
            "ROMI NUGRAHA, ST.,MA - Pelaksana Penyusunan Perundang-Undangan Ditjen Bina Bangda - SUB SUBSTANSI PENYUSUNAN PERUNDANG-UNDANGAN BANGDA"
        )
        == "Sub Substansi Penyusunan PUU Ditjen Bina Bangda"
    )
    assert (
        strip_srikandi_personal_name(
            "Drs. Maddaremmeng, M.Si - Sekretaris Direktorat Jenderal Bina Pembangunan Daerah - Kementerian Dalam Negeri"
        )
        == "Sekretaris Ditjen Bina Bangda"
    )
    assert strip_srikandi_personal_name("Kementerian PPN/Bappenas") == "Kementerian PPN/Bappenas"


def test_classify_level_hierarchy():
    assert classify_level("0227/L", "DIM RUU tentang Daerah Kepulauan") == "UU"
    assert classify_level("1701/L", "Paraf RPP Konservasi Sumber Daya Ikan") == "PP"
    assert classify_level("1779/L", "RPerpres Jakstranas Sampah") == "PERPRES"
    assert classify_level("100.4.3/10716/Bangda", "Harmonisasi Rapermendagri TPID") == "PERMEN"
    assert classify_level("1852/L", "SKB Pengaturan Lalu Lintas Masa Angkutan Natal 2026") == "KEPMEN"
    assert classify_level("0828/L", "Permohonan penerbitan Inmendagri Kesehatan") == "KEPMEN"
    assert classify_level("500.7/239-37/SD.V/SUPD.II/2026", "Draf SE Mendagri Kesiapsiagaan Natal 2026") == "SE"
    assert classify_level("0200/L", "Draf SEB Optimalisasi Pemanfaatan DTSEN") == "SEB"
    assert classify_level("100.2.1.6/7495/Bangda", "Masukan Rapergub Papua Selatan") == "PHD"
    assert classify_level("500.1/XXXX/BANGDA", "Masukan Rapergub Pangan") == "PENDING"


def test_final_numbered_not_merged_with_draft():
    rows = [
        RegRow(
            origin="BANGDA",
            level="KEPMEN",
            nomor="Kepmendagri 600.5-886/2026",
            judul="Evaluasi Ranperda RTRW Provinsi Sulawesi Utara 2025-2044",
            pengirim="Penataan Ruang",
            rujukan="[Google Drive](https://drive.google.com/file/d/abc)",
            urls=["https://drive.google.com/file/d/abc"],
        ),
        RegRow(
            origin="BANGDA",
            level="KEPMEN",
            nomor="100.4.3/0480/Set/Bangda",
            judul="Rancangan Kepmendagri Evaluasi Ranperda RTRW Provinsi Sulawesi Utara",
            pengirim="Sekretariat Ditjen Bina Bangda",
            rujukan="Agenda ULA (PG)",
        ),
    ]
    assert is_final_numbered(rows[0].nomor, "KEPMEN") is True
    assert is_final_numbered(rows[1].nomor, "KEPMEN") is False
    merged = merge_rows_idempotent(rows)
    assert len(merged) == 2


def test_merge_idempotent_with_typo_and_origin_priority():
    rows = [
        RegRow(
            origin="BANGDA",
            level="UU",
            nomor="303/SD II-SUPD IV",
            judul="Laporan Rapat pembahasan RUU tentang Pelindungan Ketenagkerjaan",
            pengirim="SUPD IV",
            rujukan="Agenda ULA (PG)",
            tanggal="2026-10-01",
        ),
        RegRow(
            origin="LUAR",
            level="UU",
            nomor="1470/L (B-1/1075/HK.01.00/IX/2026)",
            judul="Permintaan Anggota Panja Pemerintah RUU Pelindungan Ketenagakerjaan",
            pengirim="Kementerian Ketenagakerjaan",
            rujukan="[Google Drive](https://drive.google.com/open?id=111)",
            urls=["https://drive.google.com/open?id=111"],
            tanggal="2026-09-14",
        ),
        RegRow(
            origin="BANGDA",
            level="UU",
            nomor="100.4.2.1/8232/Bangda",
            judul="Penyampaian DIM RUU Pelindungan Ketenagakerjaan",
            pengirim="Sub Substansi Penyusunan PUU",
            rujukan="SRIKANDI",
            tanggal="2026-09-29",
        ),
    ]
    result = verify_idempotency(rows)
    assert result["is_idempotent"] is True
    assert result["after_once"] == 1
    assert result["after_twice"] == 1

    merged = merge_rows_idempotent(rows)
    assert merged[0].origin == "LUAR"
    assert "1470/L" in merged[0].nomor
    assert "(+2 surat terkait)" in merged[0].nomor
    assert "303/SD II-SUPD IV" in merged[0].rujukan
    assert "https://drive.google.com/open?id=111" in merged[0].rujukan


def test_render_parse_and_export_docx(tmp_path: Path):
    rows = [
        RegRow(
            origin="LUAR",
            level="UU",
            nomor="0227/L",
            judul="RUU tentang Daerah Kepulauan",
            pengirim="Kepala Biro Hukum",
            rujukan="[Google Drive](https://drive.google.com/open?id=xyz)",
            urls=["https://drive.google.com/open?id=xyz"],
        ),
        RegRow(
            origin="BANGDA",
            level="SE",
            nomor="500.7/239-37/SD.V/SUPD.II/2026",
            judul="Draf SE Mendagri Kesiapsiagaan Natal 2026",
            pengirim="SUPD II",
            rujukan="Agenda ULA (PG)",
        ),
    ]
    md_text = render_markdown(rows, tahun=2026, raw_count=2)
    md_path = tmp_path / "rekap.md"
    md_path.write_text(md_text, encoding="utf-8")

    parsed = parse_markdown_report(md_path)
    assert len(parsed) == 2

    docx_path = tmp_path / "rekap.docx"
    export_markdown_to_docx(md_path, docx_path)
    assert docx_path.exists() and docx_path.stat().st_size > 1000

    doc = Document(docx_path)
    assert doc.sections[0].page_width > doc.sections[0].page_height  # A4 Lanskap
    # Pastikan tblGrid memakai lebar proporsional (bukan sama rata)
    tbl = doc.tables[0]
    grid_cols = [int(gc.get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}w")) for gc in tbl._tbl.tblGrid]
    assert len(grid_cols) == len(COL_WIDTHS_CM)
    assert grid_cols[2] > grid_cols[0] * 5  # Kolom Judul jauh lebih lebar daripada No.
