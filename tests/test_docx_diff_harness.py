"""Uji harness diff DOCX: diff teks utuh, laporan, matriks, merge, redline."""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

import docx
import pytest

from scripts.ops import docx_diff_harness as harness

LONG_OLD = "Kewajiban pelaporan " * 14 + "lama."
LONG_NEW = "Kewajiban pelaporan " * 14 + "baru dengan tambahan frasa."
BARU = "Paragraf tambahan yang baru."


def _tulis(path: Path, paragraf: list[str], *, bold_pertama: bool = False) -> None:
    d = docx.Document()
    for i, teks in enumerate(paragraf):
        p = d.add_paragraph()
        run = p.add_run(teks)
        if i == 0 and bold_pertama:
            run.bold = True
    d.save(path)


@pytest.fixture()
def pasangan(tmp_path: Path) -> tuple[Path, Path]:
    a, b = tmp_path / "a.docx", tmp_path / "b.docx"
    _tulis(a, ["Pembukaan", "Pasal 1", LONG_OLD, "", "", "Penutup"])
    _tulis(b, ["Pembukaan", "Pasal 1", LONG_NEW, BARU, "Penutup"], bold_pertama=True)
    return a, b


def test_harness_menghasilkan_semua_keluaran(pasangan: tuple[Path, Path], tmp_path: Path) -> None:
    a, b = pasangan
    out = tmp_path / "keluaran"

    hasil = harness.jalankan(
        a, b, out, judul="MATRIKS PENYANDINGAN UJI", label_a="A", label_b="B"
    )

    for nama in (
        "docx_diff_full.json",
        "laporan_diff.md",
        "matriks_penyandingan.md",
        "matriks_penyandingan.docx",
        "merged_clean.docx",
        "redline_tracked_changes.docx",
        "verifikasi.json",
    ):
        assert (out / nama).is_file(), nama

    data = json.loads((out / "docx_diff_full.json").read_text(encoding="utf-8"))
    jenis = {it["jenis"] for it in data["items"]}
    assert {"Perubahan format", "Perubahan teks", "Paragraf baru", "Paragraf kosong dihapus"} <= jenis

    teks_item = next(it for it in data["items"] if it["jenis"] == "Perubahan teks")
    assert teks_item["teks_a"] == LONG_OLD
    assert teks_item["teks_b"] == LONG_NEW
    assert len(teks_item["teks_a"]) > 200

    assert hasil["verifikasi"]["merged_sama_dengan_b"] is True
    assert hasil["verifikasi"]["redline"]["accept_semua_sama_dengan_b"] is True
    assert hasil["verifikasi"]["zip_test_redline"] is True
    assert hasil["verifikasi"]["zip_test_matriks"] is True


def test_matriks_docx_format_contoh(pasangan: tuple[Path, Path], tmp_path: Path) -> None:
    a, b = pasangan
    out = tmp_path / "keluaran"
    harness.jalankan(a, b, out)
    d = docx.Document(str(out / "matriks_penyandingan.docx"))

    assert len(d.tables) == 1
    table = d.tables[0]
    assert [c.text for c in table.rows[0].cells] == [
        "No.", "Ketentuan Semula", "Ketentuan Menjadi", "Keterangan / Alasan Perubahan"
    ]
    assert len(table.rows) >= 5
    sec = d.sections[0]
    assert sec.page_width < sec.page_height  # portrait
    with zipfile.ZipFile(out / "matriks_penyandingan.docx") as z:
        xml = z.read("word/document.xml").decode("utf-8")
    assert "w:tblBorders" in xml and 'w:val="nil"' in xml

    baris_baru = next(
        row for row in table.rows if BARU in row.cells[2].text
    )
    assert any(run.bold for p in baris_baru.cells[2].paragraphs for run in p.runs)


def test_laporan_memuat_teks_utuh(pasangan: tuple[Path, Path], tmp_path: Path) -> None:
    a, b = pasangan
    out = tmp_path / "keluaran"
    harness.jalankan(a, b, out)
    laporan = (out / "laporan_diff.md").read_text(encoding="utf-8")
    assert LONG_OLD in laporan
    assert LONG_NEW in laporan
    assert "SHA-256" in laporan


def test_cli_mengembalikan_nol(pasangan: tuple[Path, Path], tmp_path: Path, capsys) -> None:
    a, b = pasangan
    out = tmp_path / "cli"
    kode = harness.main([str(a), str(b), "--out", str(out), "--judul", "MATRIKS UJI"])
    assert kode == 0
    assert json.loads(capsys.readouterr().out)["jumlah_item"] >= 3


def test_menolak_berkas_hilang_dan_bukan_docx(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        harness.jalankan(tmp_path / "x.docx", tmp_path / "y.docx", tmp_path / "o")
    txt = tmp_path / "x.txt"
    txt.write_text("bukan docx", encoding="utf-8")
    with pytest.raises(ValueError):
        harness.jalankan(txt, txt, tmp_path / "o")
