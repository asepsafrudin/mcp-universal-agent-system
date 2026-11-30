"""Uji generator Notulen Sidang/Rapat format moderator.

Menguji kontrak format hasil ekstraksi ``contoh format notulensi.docx``:
A4, margin baku, Arial 11 tanpa tebal, empat tabel borderless 3 kolom,
penomoran Word yang selalu mulai dari 1, dan blok tanda tangan MODERATOR.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest
from docx import Document
from docx.oxml.ns import qn

REPO_ROOT = Path(__file__).resolve().parents[1]
SKRIP = REPO_ROOT / ".agents/skills/notulensi-moderator/scripts/build_notulensi.py"
CONTOH = REPO_ROOT / ".agents/skills/notulensi-moderator/assets/contoh_spesifikasi.json"


def _muat_modul():
    spesifikasi = importlib.util.spec_from_file_location("build_notulensi", SKRIP)
    assert spesifikasi and spesifikasi.loader
    modul = importlib.util.module_from_spec(spesifikasi)
    sys.modules["build_notulensi"] = modul
    spesifikasi.loader.exec_module(modul)
    return modul


nb = _muat_modul()


@pytest.fixture()
def spesifikasi() -> dict:
    return copy.deepcopy(json.loads(json.dumps(nb.CONTOH_SPESIFIKASI)))


@pytest.fixture()
def docx_jadi(spesifikasi, tmp_path: Path) -> Path:
    jalur = tmp_path / "notulen.docx"
    nb.bangun_dokumen(spesifikasi).save(jalur)
    return jalur


def test_contoh_spesifikasi_aset_valid() -> None:
    data = json.loads(CONTOH.read_text(encoding="utf-8"))
    nb.validasi_spesifikasi(data)


def test_aset_contoh_sinkron_dengan_modul() -> None:
    data = json.loads(CONTOH.read_text(encoding="utf-8"))
    assert data == json.loads(json.dumps(nb.CONTOH_SPESIFIKASI))


def test_dokumen_lolos_validator(docx_jadi: Path) -> None:
    temuan = nb.periksa_dokumen(docx_jadi)
    galat = [item for item in temuan if item["level"] == "error"]
    assert galat == [], galat


def test_halaman_dan_margin_baku(docx_jadi: Path) -> None:
    bagian = Document(docx_jadi).sections[0]
    assert int(bagian.page_width.twips) == 11906
    assert int(bagian.page_height.twips) == 16838
    assert int(bagian.top_margin.twips) == 1134
    assert int(bagian.bottom_margin.twips) == 1701
    assert int(bagian.left_margin.twips) == 1412
    assert int(bagian.right_margin.twips) == 1134


def test_struktur_empat_tabel(docx_jadi: Path) -> None:
    dokumen = Document(docx_jadi)
    assert len(dokumen.tables) == 4
    identitas, pimpinan, kegiatan, ttd = dokumen.tables
    assert [b.cells[0].text for b in identitas.rows] == list(nb.LABEL_IDENTITAS)
    assert [b.cells[0].text for b in pimpinan.rows] == list(nb.LABEL_PIMPINAN)
    assert all(b.cells[0].text == nb.LABEL_KEGIATAN for b in kegiatan.rows)
    assert [int(c.width.twips) for c in identitas.rows[0].cells] == [2547, 283, 6517]
    assert [int(c.width.twips) for c in kegiatan.rows[0].cells] == [2689, 283, 6375]
    assert nb.LABEL_MODERATOR in ttd.rows[0].cells[2].text


def test_tabel_borderless(docx_jadi: Path) -> None:
    dokumen = Document(docx_jadi)
    for tabel in dokumen.tables:
        borders = tabel._tbl.tblPr.find(qn("w:tblBorders"))
        assert borders is not None
        for sisi in borders:
            assert sisi.get(qn("w:val")) == "none"


def test_tipografi_arial_11_tanpa_tebal(docx_jadi: Path) -> None:
    dokumen = Document(docx_jadi)
    gaya = dokumen.styles["Normal"]
    assert gaya.font.name == "Arial"
    assert gaya.font.size.pt == 11
    jumlah_run = 0
    for paragraf in nb._semua_paragraf(dokumen):
        for run in paragraf.runs:
            if not run.text.strip():
                continue
            jumlah_run += 1
            assert run.font.name == "Arial"
            assert run.font.size.pt == 11
            assert not run.bold
    assert jumlah_run > 20


def _num_id(paragraf):
    ppr = paragraf._p.find(qn("w:pPr"))
    numpr = ppr.find(qn("w:numPr")) if ppr is not None else None
    return None if numpr is None else numpr.find(qn("w:numId")).get(qn("w:val"))


def test_penomoran_setiap_daftar_punya_abstract_sendiri(docx_jadi: Path) -> None:
    dokumen = Document(docx_jadi)
    numbering = dokumen.part.numbering_part.element
    peta = {}
    for nomor in numbering.findall(qn("w:num")):
        peta[nomor.get(qn("w:numId"))] = nomor.find(qn("w:abstractNumId")).get(
            qn("w:val")
        )

    dipakai = []
    for paragraf in nb._semua_paragraf(dokumen):
        nomor = _num_id(paragraf)
        if nomor is not None:
            dipakai.append(nomor)

    unik = set(dipakai)
    assert len(unik) >= 4, unik
    abstract = [peta[nomor] for nomor in unik]
    assert len(set(abstract)) == len(abstract), "abstractNum harus unik per daftar"


def test_peserta_dan_kegiatan_daftar_terpisah(docx_jadi: Path) -> None:
    dokumen = Document(docx_jadi)
    pimpinan, kegiatan = dokumen.tables[1], dokumen.tables[2]
    peserta = _num_id(pimpinan.rows[3].cells[2].paragraphs[0])
    isi_kegiatan = _num_id(kegiatan.rows[0].cells[2].paragraphs[1])
    assert peserta is not None and isi_kegiatan is not None
    assert peserta != isi_kegiatan


def test_normalisasi_salah_ketik() -> None:
    assert nb.normalisasi_teks("Perundang – undangan") == "Perundang-undangan"
    assert nb.normalisasi_teks("Direktorat Jendral") == "Direktorat Jenderal"
    assert nb.normalisasi_teks("09. 00 WIB s.d 12.00 WIB") == "09.00 WIB s.d. 12.00 WIB"
    assert nb.normalisasi_teks("kata   ganda") == "kata ganda"


def test_field_wajib_kosong_ditolak(spesifikasi: dict) -> None:
    spesifikasi["moderator"] = ""
    with pytest.raises(nb.KesalahanSpesifikasi):
        nb.bangun_dokumen(spesifikasi)


def test_mode_longgar_izinkan_kosong(spesifikasi: dict, tmp_path: Path) -> None:
    spesifikasi["moderator"] = ""
    jalur = tmp_path / "longgar.docx"
    nb.bangun_dokumen(spesifikasi, longgar=True).save(jalur)
    kode = {item["kode"] for item in nb.periksa_dokumen(jalur)}
    assert "FIELD_KOSONG" not in kode


def test_validator_menangkap_placeholder(docx_jadi: Path, tmp_path: Path) -> None:
    dokumen = Document(docx_jadi)
    dokumen.tables[0].rows[0].cells[2].paragraphs[0].add_run(" TODO")
    rusak = tmp_path / "rusak.docx"
    dokumen.save(rusak)
    kode = {item["kode"] for item in nb.periksa_dokumen(rusak)}
    assert "PLACEHOLDER" in kode


def test_cli_check_sukses(docx_jadi: Path) -> None:
    assert nb.main(["--check", str(docx_jadi)]) == 0


# ---------------------------------------------------------------------------
# Mesin PDF: Wordcraft utama, LibreOffice fallback
# ---------------------------------------------------------------------------


def test_cetak_pdf_prioritas_wordcraft(monkeypatch, tmp_path: Path) -> None:
    docx = tmp_path / "notulen.docx"
    docx.write_bytes(b"docx")
    biner = tmp_path / "wordcraft-cli"
    biner.write_text("#!/bin/sh\n")
    biner.chmod(0o755)
    monkeypatch.setattr(nb, "cari_wordcraft", lambda: biner)

    dipanggil: list[list[str]] = []

    def palsu(perintah: list[str]):
        dipanggil.append(perintah)
        if perintah[1] == "convert":
            Path(perintah[3]).write_bytes(b"%PDF-1.4 wordcraft")
        return subprocess.CompletedProcess(perintah, 0, "", "")

    monkeypatch.setattr(nb, "_jalankan", palsu)
    pdf, mesin = nb._cetak_pdf(docx)

    assert mesin == "wordcraft"
    assert pdf == docx.with_suffix(".pdf")
    assert dipanggil and dipanggil[0][1] == "convert"


def test_cetak_pdf_fallback_libreoffice(monkeypatch, tmp_path: Path) -> None:
    docx = tmp_path / "notulen.docx"
    docx.write_bytes(b"docx")
    monkeypatch.setattr(nb, "cari_wordcraft", lambda: None)

    def palsu(perintah: list[str]):
        if perintah[0] == "soffice":
            outdir = Path(perintah[perintah.index("--outdir") + 1])
            (outdir / docx.with_suffix(".pdf").name).write_bytes(b"%PDF-1.4 lo")
            return subprocess.CompletedProcess(perintah, 0, "", "")
        return subprocess.CompletedProcess(perintah, 1, "", "tidak didukung")

    monkeypatch.setattr(nb, "_jalankan", palsu)
    pdf, mesin = nb._cetak_pdf(docx)
    assert mesin == "libreoffice"
    assert pdf is not None and pdf.is_file()


def test_wordcraft_gagal_jatuh_ke_libreoffice(monkeypatch, tmp_path: Path) -> None:
    docx = tmp_path / "notulen.docx"
    docx.write_bytes(b"docx")
    biner = tmp_path / "wordcraft-cli"
    biner.write_text("#!/bin/sh\n")
    biner.chmod(0o755)
    monkeypatch.setattr(nb, "cari_wordcraft", lambda: biner)

    def palsu(perintah: list[str]):
        if perintah[1] == "convert":
            return subprocess.CompletedProcess(perintah, 1, "", "gagal render")
        outdir = Path(perintah[perintah.index("--outdir") + 1])
        (outdir / docx.with_suffix(".pdf").name).write_bytes(b"%PDF-1.4 lo")
        return subprocess.CompletedProcess(perintah, 0, "", "")

    monkeypatch.setattr(nb, "_jalankan", palsu)
    pdf, mesin = nb._cetak_pdf(docx)
    assert mesin == "libreoffice"
    assert pdf is not None


def test_wordcraft_eksplisit_tanpa_biner(monkeypatch, tmp_path: Path) -> None:
    docx = tmp_path / "notulen.docx"
    docx.write_bytes(b"docx")
    monkeypatch.setattr(nb, "cari_wordcraft", lambda: None)
    assert nb._cetak_pdf(docx, mesin="wordcraft") == (None, None)


def test_mesin_pdf_tidak_dikenal(tmp_path: Path) -> None:
    with pytest.raises(nb.KesalahanSpesifikasi):
        nb._cetak_pdf(tmp_path / "a.docx", mesin="pandoc")


def test_pratinjau_tanpa_wordcraft(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(nb, "cari_wordcraft", lambda: None)
    assert nb.render_pratinjau(tmp_path / "a.docx") is None


@pytest.mark.skipif(nb.cari_wordcraft() is None, reason="wordcraft-cli tidak tersedia")
def test_integrasi_wordcraft_menghasilkan_pdf(docx_jadi: Path, tmp_path: Path) -> None:
    docx = tmp_path / "notulen.docx"
    docx.write_bytes(docx_jadi.read_bytes())
    pdf, mesin = nb._cetak_pdf(docx, mesin="wordcraft")
    assert mesin == "wordcraft"
    assert pdf is not None and pdf.stat().st_size > 1000


# ---------------------------------------------------------------------------
# Aset notulen per sesi & tanda tangan garis titik (audit 30 November 2026)
# ---------------------------------------------------------------------------

CONTOH_SESI = REPO_ROOT / ".agents/skills/notulensi-moderator/assets/contoh_spesifikasi_sesi.json"


def test_aset_contoh_spesifikasi_sesi_valid() -> None:
    data = json.loads(CONTOH_SESI.read_text(encoding="utf-8"))
    nb.validasi_spesifikasi(data)
    assert len(data["acara"]) == 1
    assert len(data["kegiatan"]) == 1


def test_contoh_sesi_lolos_validator(tmp_path: Path) -> None:
    data = json.loads(CONTOH_SESI.read_text(encoding="utf-8"))
    jalur = tmp_path / "notulen-sesi.docx"
    nb.bangun_dokumen(data).save(jalur)
    galat = [item for item in nb.periksa_dokumen(jalur) if item["level"] == "error"]
    assert galat == [], galat


def test_moderator_garis_titik_diterima(spesifikasi: dict, tmp_path: Path) -> None:
    spesifikasi["moderator"] = "\u2026" * 20
    jalur = tmp_path / "notulen-garis.docx"
    nb.bangun_dokumen(spesifikasi).save(jalur)
    teks_ttd = Document(jalur).tables[3].rows[0].cells[2].text
    assert "\u2026" in teks_ttd
    kode = {item["kode"] for item in nb.periksa_dokumen(jalur)}
    assert "TTD_NAMA" not in kode and "PLACEHOLDER" not in kode

# ---------------------------------------------------------------------------
# Aset caption distribusi WhatsApp (Satria Bot, SKILL.md §10)
# ---------------------------------------------------------------------------

CAPTION_WA = (
    REPO_ROOT / ".agents/skills/notulensi-moderator/assets/caption-whatsapp.txt"
)


def test_caption_whatsapp_memuat_placeholder_wajib() -> None:
    teks = CAPTION_WA.read_text(encoding="utf-8")
    for wajib in (
        "{judul_notulen}",
        "{tanggal}",
        "{jumlah_halaman}",
        "{jumlah_konfirmasi}",
        "[konfirmasi: <deskripsi>]",
    ):
        assert wajib in teks, wajib
    assert "Satu berkas per pesan" in teks
    assert "Jangan menyebut nama peserta" in teks


def test_caption_whatsapp_tanpa_elipsis_ascii() -> None:
    teks = CAPTION_WA.read_text(encoding="utf-8")
    assert "..." not in teks
    assert len(teks) < 2000, "caption WhatsApp harus ringkas"

