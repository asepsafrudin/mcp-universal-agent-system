"""Uji tool MCP ``docx_inspect`` (inspeksi format DOCX naskah dinas)."""

from __future__ import annotations

import asyncio
from pathlib import Path

import docx
import pytest
from docx.shared import Pt

from servers.office.tools import docx_tools
from servers.office.tools.docx_audit import (
    PdfParseError,
    PdfTextMissingError,
    bandingkan,
    geometri_pdf,
    periksa,
    urai_bbox,
)
from servers.office.tools.docx_tools import (
    DocxDiffTool,
    DocxInspectTool,
    PdfGeometryTool,
)


def _jalankan(payload: dict):
    return asyncio.run(DocxInspectTool().execute(payload))


def _jalankan_diff(payload: dict):
    return asyncio.run(DocxDiffTool().execute(payload))


def _pasang_numor(par, num_id: int = 42) -> None:
    pPr = par._p.get_or_add_pPr()
    numPr = pPr.get_or_add_numPr()
    numPr.get_or_add_ilvl().val = 0
    numPr.get_or_add_numId().val = num_id


@pytest.fixture()
def pasangan_docx(tmp_path: Path) -> tuple[Path, Path]:
    acuan = docx.Document()
    for teks in ("Satu", "Dua", "Tiga"):
        acuan.add_paragraph(teks)
    jalur_a = tmp_path / "acuan.docx"
    acuan.save(jalur_a)

    banding = docx.Document()
    pertama = banding.add_paragraph("Satu")
    pertama.paragraph_format.left_indent = Pt(18)
    kedua = banding.add_paragraph("Dua")
    kedua.runs[0].bold = True
    _pasang_numor(banding.add_paragraph("Tiga"))
    banding.add_paragraph("Empat")
    jalur_b = tmp_path / "banding.docx"
    banding.save(jalur_b)
    return jalur_a, jalur_b


@pytest.fixture()
def dokumen_cacat(tmp_path: Path) -> Path:
    dokumen = docx.Document()
    dokumen.add_paragraph("Bapak Sekretaris Ditjen")
    tebal = dokumen.add_paragraph().add_run("Judul tebal")
    tebal.bold = True
    dokumen.add_paragraph("1. Nomor diketik manual")
    kosong = dokumen.add_paragraph()
    kosong.add_run().add_break(docx.enum.text.WD_BREAK.PAGE)
    dokumen.add_paragraph("Nomor : 000.1.5/        /PUU")
    dokumen.add_paragraph("{{nama_pejabat}}")
    jalur = tmp_path / "cacat.docx"
    dokumen.save(jalur)
    return jalur


@pytest.fixture()
def dokumen_rapi(tmp_path: Path) -> Path:
    dokumen = docx.Document()
    run = dokumen.add_paragraph().add_run("Menindaklanjuti Surat Undangan Nomor 1.")
    run.font.name = "Arial"
    jalur = tmp_path / "rapi.docx"
    dokumen.save(jalur)
    return jalur


def test_definisi_tool() -> None:
    definisi = DocxInspectTool().tool_definition
    assert definisi.name == "docx_inspect"
    assert definisi.idempotent is True
    assert {p.name for p in definisi.parameters} == {
        "file_path", "profile", "include_paragraphs"
    }


def test_menemukan_cacat_format(dokumen_cacat: Path) -> None:
    hasil = _jalankan({"file_path": str(dokumen_cacat)})
    assert hasil.success, hasil.error
    kode = {t["kode"] for t in hasil.data["temuan"]}
    assert {"sapaan", "placeholder", "bold", "page-break", "nomor-manual"} <= kode
    assert hasil.data["error"] >= 2
    assert "media" in hasil.data


def test_paritas_dengan_logika_cli(dokumen_cacat: Path) -> None:
    hasil = _jalankan({"file_path": str(dokumen_cacat)}).data
    inti = periksa(Path(str(dokumen_cacat)))
    for kunci, nilai in inti.items():
        assert hasil[kunci] == nilai, f"medan berbeda: {kunci}"


def test_detail_paragraf_opsional(dokumen_cacat: Path) -> None:
    tanpa = _jalankan({"file_path": str(dokumen_cacat)}).data
    assert "paragraf_detail" not in tanpa
    dengan = _jalankan(
        {"file_path": str(dokumen_cacat), "include_paragraphs": True}
    ).data
    assert len(dengan["paragraf_detail"]) == dengan["paragraf"]
    medan = dengan["paragraf_detail"][0]
    assert {"indeks", "teks", "left_pt", "num_id", "tebal"} <= set(medan)


def test_profil_nota_mewajibkan_kop(dokumen_rapi: Path) -> None:
    hasil = _jalankan({"file_path": str(dokumen_rapi), "profile": "nota"}).data
    assert "kop" in {t["kode"] for t in hasil["temuan"]}


def test_menolak_jalur_di_luar_cakupan() -> None:
    hasil = _jalankan({"file_path": "/etc/passwd.docx"})
    assert not hasil.success
    assert hasil.error_code == "unsafe_path"


def test_menolak_ekstensi_lain(tmp_path: Path) -> None:
    berkas = tmp_path / "catatan.txt"
    berkas.write_text("bukan docx", encoding="utf-8")
    hasil = _jalankan({"file_path": str(berkas)})
    assert not hasil.success
    assert hasil.error_code == "invalid_extension"


def test_berkas_tidak_ada(tmp_path: Path) -> None:
    hasil = _jalankan({"file_path": str(tmp_path / "hilang.docx")})
    assert not hasil.success
    assert hasil.error_code == "not_found"


def test_parameter_kosong_ditolak() -> None:
    assert _jalankan({"file_path": "  "}).error_code == "invalid_argument"


def test_profil_tidak_dikenal(dokumen_rapi: Path) -> None:
    hasil = _jalankan({"file_path": str(dokumen_rapi), "profile": "khusus"})
    assert hasil.error_code == "invalid_argument"


# --------------------------------------------------------------- docx_diff
def test_definisi_diff() -> None:
    definisi = DocxDiffTool().tool_definition
    assert definisi.name == "docx_diff"
    assert definisi.idempotent is True
    assert {p.name for p in definisi.parameters} == {"path_a", "path_b", "max_items"}


def test_diff_paritas_dengan_modul(pasangan_docx: tuple[Path, Path]) -> None:
    a, b = pasangan_docx
    hasil = _jalankan_diff({"path_a": str(a), "path_b": str(b)}).data
    assert hasil == bandingkan(Path(str(a)), Path(str(b)))


def test_diff_menemukan_perubahan(pasangan_docx: tuple[Path, Path]) -> None:
    a, b = pasangan_docx
    hasil = _jalankan_diff({"path_a": str(a), "path_b": str(b)})
    assert hasil.success, hasil.error
    medan = {s["medan"] for s in hasil.data["selisih"]}
    assert {"left_pt", "tebal", "num_id", "ditambah"} <= medan
    assert hasil.data["ringkasan"]["ditambah"] == 1
    assert hasil.data["ringkasan"]["dihapus"] == 0
    assert hasil.data["ringkasan"]["sama_teks"] is False


def test_diff_simetris(pasangan_docx: tuple[Path, Path]) -> None:
    a, b = pasangan_docx
    maju = _jalankan_diff({"path_a": str(a), "path_b": str(b)}).data
    balik = _jalankan_diff({"path_a": str(b), "path_b": str(a)}).data
    assert maju["ringkasan"]["selisih_medan"] == balik["ringkasan"]["selisih_medan"]
    assert maju["ringkasan"]["ditambah"] == balik["ringkasan"]["dihapus"]
    assert balik["ringkasan"]["ditambah"] == maju["ringkasan"]["dihapus"]


def test_diff_membatasi_keluaran(pasangan_docx: tuple[Path, Path]) -> None:
    a, b = pasangan_docx
    hasil = _jalankan_diff({"path_a": str(a), "path_b": str(b), "max_items": 2}).data
    assert len(hasil["selisih"]) == 2
    assert hasil["ringkasan"]["dipotong"] is True


def test_diff_max_items_tidak_valid(pasangan_docx: tuple[Path, Path]) -> None:
    a, b = pasangan_docx
    hasil = _jalankan_diff({"path_a": str(a), "path_b": str(b), "max_items": 0})
    assert hasil.error_code == "invalid_argument"


def test_diff_path_kurang(pasangan_docx: tuple[Path, Path]) -> None:
    a, _ = pasangan_docx
    assert _jalankan_diff({"path_a": str(a)}).error_code == "invalid_argument"


def test_diff_berkas_hilang(pasangan_docx: tuple[Path, Path], tmp_path: Path) -> None:
    a, _ = pasangan_docx
    hasil = _jalankan_diff({
        "path_a": str(a), "path_b": str(tmp_path / "hilang.docx"),
    })
    assert hasil.error_code == "not_found"


def test_diff_menolak_path_luar(pasangan_docx: tuple[Path, Path]) -> None:
    a, _ = pasangan_docx
    hasil = _jalankan_diff({"path_a": str(a), "path_b": "/etc/passwd.docx"})
    assert hasil.error_code == "unsafe_path"


def test_diff_melaporkan_teks_utuh_di_atas_200_karakter(tmp_path: Path) -> None:
    isi_a = "klausul " * 30 + "lama."
    isi_b = "klausul " * 30 + "baru."
    doc_a, doc_b = docx.Document(), docx.Document()
    doc_a.add_paragraph(isi_a)
    doc_b.add_paragraph(isi_b)
    jalur_a, jalur_b = tmp_path / "a.docx", tmp_path / "b.docx"
    doc_a.save(jalur_a)
    doc_b.save(jalur_b)

    hasil = _jalankan_diff({"path_a": str(jalur_a), "path_b": str(jalur_b)}).data
    selisih = next(s for s in hasil["selisih"] if s["medan"] == "teks")
    assert selisih["nilai_a"] == isi_a
    assert selisih["nilai_b"] == isi_b
    assert len(selisih["nilai_a"]) > 200


def test_inspect_teks_paragraf_tetap_dibatasi_200(tmp_path: Path) -> None:
    dokumen = docx.Document()
    dokumen.add_paragraph("x" * 300)
    jalur = tmp_path / "panjang.docx"
    dokumen.save(jalur)

    hasil = _jalankan({"file_path": str(jalur), "include_paragraphs": True}).data
    assert len(hasil["paragraf_detail"][0]["teks"]) == 200


# ----------------------------------------------------------- pdf_geometry
BBOX_CONTOH = """<html xmlns="http://www.w3.org/1999/xhtml"><body><doc>
<page width="595.3" height="841.9">
<word xMin="71.0" yMin="100.0" xMax="80.0" yMax="110.0">I.</word>
<word xMin="89.0" yMin="100.2" xMax="150.0" yMax="110.0">Pelaksanaan</word>
<word xMin="71.0" yMin="120.0" xMax="90.0" yMax="130.0">Kegiatan</word>
</page></doc></body></html>"""


def _jalankan_geo(payload: dict):
    return asyncio.run(PdfGeometryTool().execute(payload))


def test_urai_bbox_mengelompokkan_baris() -> None:
    halaman = urai_bbox(BBOX_CONTOH)
    assert len(halaman) == 1
    baris = halaman[0]["baris"]
    assert len(baris) == 2
    assert baris[0]["teks"] == "I. Pelaksanaan"
    assert baris[0]["x"] == 71.0
    assert baris[0]["y"] == 100.0
    assert baris[1]["y"] == 120.0


def test_urai_bbox_tidak_valid() -> None:
    with pytest.raises(PdfParseError):
        urai_bbox("<html><body>")


def test_geometri_biner_hilang(tmp_path: Path, monkeypatch) -> None:
    berkas = tmp_path / "dokumen.pdf"
    berkas.write_bytes(b"%PDF-1.4")
    monkeypatch.setattr("shutil.which", lambda _nama: None)
    with pytest.raises(PdfTextMissingError):
        asyncio.run(geometri_pdf(berkas))


def test_geometri_berkas_hilang(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        asyncio.run(geometri_pdf(tmp_path / "hilang.pdf"))


def test_geo_menolak_path_luar() -> None:
    assert _jalankan_geo({"file_path": "/etc/passwd.pdf"}).error_code == "unsafe_path"


def test_geo_menolak_ekstensi(tmp_path: Path) -> None:
    berkas = tmp_path / "catatan.docx"
    berkas.write_bytes(b"bukan pdf")
    assert _jalankan_geo({"file_path": str(berkas)}).error_code == "invalid_extension"


def test_geo_halaman_tidak_valid(tmp_path: Path) -> None:
    berkas = tmp_path / "dokumen.pdf"
    berkas.write_bytes(b"%PDF-1.4")
    assert _jalankan_geo({"file_path": str(berkas), "halaman": "abc"}).error_code == \
        "invalid_argument"


def test_geo_dependency_missing(pasangan_docx, tmp_path: Path, monkeypatch) -> None:
    berkas = tmp_path / "dokumen.pdf"
    berkas.write_bytes(b"%PDF-1.4")

    async def _palsu(*_args, **_kwargs):
        raise PdfTextMissingError("pdftotext tidak ditemukan")

    monkeypatch.setattr(docx_tools, "geometri_pdf", _palsu)
    assert _jalankan_geo({"file_path": str(berkas)}).error_code == "dependency_missing"


PDF_NASKAH = (
    Path("/home/aseps/MCP/storage/naskah_dinas_output/ND_Laporan_Rapat_IRH_2027_20261201.pdf")
)


@pytest.mark.skipif(not PDF_NASKAH.exists(), reason="PDF naskah IRH belum dihasilkan")
def test_geo_pdf_nyata_mengukur_kanon() -> None:
    hasil = _jalankan_geo({
        "file_path": str(PDF_NASKAH),
        "kata_kunci": ["Pelaksanaan Kegiatan", "Lady Diana"],
    })
    assert hasil.success, hasil.error
    assert hasil.data["jumlah_halaman"] == 2
    cocok = {c["kata_kunci"]: c for c in hasil.data["cocok"]}
    assert abs(cocok["Pelaksanaan Kegiatan"]["x"] - 71.0) <= 0.5
    assert abs(cocok["Lady Diana"]["x"] - 377.0) <= 0.5


@pytest.mark.skipif(not PDF_NASKAH.exists(), reason="PDF naskah IRH belum dihasilkan")
def test_geo_filter_halaman() -> None:
    hasil = _jalankan_geo({"file_path": str(PDF_NASKAH), "halaman": 2}).data
    assert [h["nomor"] for h in hasil["halaman"]] == [2]
    assert hasil["jumlah_halaman"] == 2
