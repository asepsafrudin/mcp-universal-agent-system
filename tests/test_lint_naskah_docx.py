"""Uji audit format DOCX naskah dinas (scripts/ops/lint_naskah_docx.py)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import docx

REPO_ROOT = Path(__file__).resolve().parents[1]
SKRIP = REPO_ROOT / "scripts/ops/lint_naskah_docx.py"


def _muat_modul():
    spesifikasi = importlib.util.spec_from_file_location("lint_naskah_docx", SKRIP)
    assert spesifikasi and spesifikasi.loader
    modul = importlib.util.module_from_spec(spesifikasi)
    sys.modules["lint_naskah_docx"] = modul
    spesifikasi.loader.exec_module(modul)
    return modul


lint = _muat_modul()


def _bersih(tmp_path: Path) -> Path:
    dokumen = docx.Document()
    par = dokumen.add_paragraph()
    run = par.add_run("Menindaklanjuti Surat Undangan Nomor 1 tanggal 1 Desember 2026.")
    run.font.name = "Arial"
    jalur = tmp_path / "bersih.docx"
    dokumen.save(jalur)
    return jalur


def _cacat(tmp_path: Path) -> Path:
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


def test_berkas_bersih_tanpa_temuan(tmp_path: Path) -> None:
    hasil = lint.periksa(_bersih(tmp_path))
    assert hasil["error"] == 0
    assert hasil["peringatan"] == 0


def test_profil_nota_mewajibkan_kop(tmp_path: Path) -> None:
    hasil = lint.periksa(_bersih(tmp_path), profil="nota")
    assert {t["kode"] for t in hasil["temuan"]} == {"kop"}


def test_menangkap_sapaan_placeholder_dan_bold(tmp_path: Path) -> None:
    hasil = lint.periksa(_cacat(tmp_path))
    kode = {t["kode"] for t in hasil["temuan"]}
    assert {"sapaan", "placeholder", "bold"} <= kode


def test_menangkap_nomor_manual_page_break_dan_penanda(tmp_path: Path) -> None:
    kode = {t["kode"] for t in lint.periksa(_cacat(tmp_path))["temuan"]}
    assert {"nomor-manual", "page-break", "nomor-kosong"} <= kode


def test_cli_gagal_untuk_berkas_cacat(tmp_path: Path) -> None:
    assert lint.main([str(_cacat(tmp_path))]) == 1


def test_cli_sukses_untuk_berkas_bersih(tmp_path: Path) -> None:
    assert lint.main([str(_bersih(tmp_path))]) == 0


def test_cli_berkas_tidak_ada() -> None:
    assert lint.main(["/tmp/tidak-ada-naskah.docx"]) == 2


def test_cli_dan_modul_berbagi_satu_logika() -> None:
    """CLI wajib memakai fungsi yang sama dengan modul audit bersama."""
    from servers.office.tools import docx_audit

    assert lint.periksa is docx_audit.periksa


def test_catatan_nomor_kosong_tidak_memblokir_strict(tmp_path: Path) -> None:
    dokumen = docx.Document()
    dokumen.add_paragraph("Nomor : 000.1.5/        /PUU")
    jalur = tmp_path / "nomor-kosong.docx"
    dokumen.save(jalur)
    hasil = lint.periksa(jalur)
    assert {t["kode"] for t in hasil["temuan"]} == {"nomor-kosong"}
    assert hasil["catatan"] == 1
    assert lint.main(["--strict", str(jalur)]) == 0
