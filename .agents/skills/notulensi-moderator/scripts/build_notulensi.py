#!/usr/bin/env python3
"""Pembangun & validator DOCX Notulen Sidang/Rapat format moderator.

Format kanonik diekstrak dari ``contoh format notulensi.docx``
(OneDrive PUU BANGDA/PUU 2026/Desember/notulensi moderator). Rincian hasil
ekstraksi ada di ``references/format-notulensi-moderator.md``.

Pemakaian::

    # Bangun DOCX + PDF (Wordcraft utama, LibreOffice fallback) + pratinjau PNG
    python build_notulensi.py --spec assets/contoh_spesifikasi.json \\
        --out storage/reports/notulensi/notulen-rapat.docx --pdf --pratinjau

    # Pilih mesin PDF secara eksplisit
    python build_notulensi.py --spec spec.json --out out.docx --pdf \\
        --pdf-engine wordcraft

    # Cetak spesifikasi contoh ke stdout
    python build_notulensi.py --contoh

    # Validasi format DOCX yang sudah ada
    python build_notulensi.py --check storage/reports/notulensi/notulen-rapat.docx

Keluar dengan kode 0 bila sukses, 1 bila validasi gagal, 2 bila input salah.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterable

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Pt, Twips
from docx.table import Table, _Cell
from docx.text.paragraph import Paragraph

# ---------------------------------------------------------------------------
# Konstanta format kanonik (satuan twips = 1/20 pt)
# ---------------------------------------------------------------------------

AKAR_REPO = Path(__file__).resolve().parents[4]
WORDCRAFT_ENV = "WORDCRAFT_CLI"
WORDCRAFT_RELATIF = Path("storage") / "bin" / "wordcraft-cli"
MESIN_PDF = ("auto", "wordcraft", "libreoffice")

FONT_NAME = "Arial"
FONT_SIZE = Pt(11)

HALAMAN = {
    "lebar": 11906,
    "tinggi": 16838,
    "atas": 1134,
    "bawah": 1701,
    "kiri": 1412,
    "kanan": 1134,
    "header": 720,
    "footer": 720,
}
TOLERANSI_TWIPS = 20

LEBAR_KOLOM = {
    "identitas": (2547, 283, 6517),
    "kegiatan": (2689, 283, 6375),
}

JUDUL = "NOTULEN"
LABEL_IDENTITAS = (
    "Sidang/Rapat",
    "Hari, Tanggal",
    "Surat Undangan",
    "Waktu Sidang/Rapat",
    "Acara",
)
LABEL_PIMPINAN = ("Ketua", "Sekretaris", "Pencatat", "Peserta Sidang/Rapat")
LABEL_KEGIATAN = "Kegiatan Sidang/Rapat"
LABEL_MODERATOR = "MODERATOR"

SPASI_IDENTITAS_PT = 3
SPASI_JUDUL_PT = 6

JENIS_DAFTAR: dict[str, tuple[tuple[str, str], ...]] = {
    "angka": (("decimal", "%1."), ("lowerLetter", "%2."), ("lowerRoman", "%3.")),
    "huruf": (("lowerLetter", "%1."), ("decimal", "%2."), ("lowerRoman", "%3.")),
    "strip": (("bullet", "-"), ("bullet", "-"), ("bullet", "-")),
}
INDENTASI_DAFTAR = ((720, 360), (1440, 360), (2160, 180))

# Salah ketik yang lazim pada naskah sumber dan aman dibetulkan otomatis.
NORMALISASI_TEKS = (
    ("Perundang – undangan", "Perundang-undangan"),
    ("Perundang - undangan", "Perundang-undangan"),
    ("Perundang–undangan", "Perundang-undangan"),
    ("Direktorat Jendral", "Direktorat Jenderal"),
    ("Direktorat jendral", "Direktorat jenderal"),
)
POLA_SAPAN = re.compile(r"\b(Bapak|Ibu|Saudara|Sdr\.?)\b")
POLA_PLACEHOLDER = ("{{", "}}", "TODO", "TBD", "XXX", "Lorem ipsum")


CONTOH_SPESIFIKASI: dict[str, Any] = {
    "sidang_rapat": (
        "Evaluasi dan Percepatan Penyelesaian Penyusunan Peraturan "
        "Perundang-undangan di Lingkungan Direktorat Jenderal Bina "
        "Pembangunan Daerah"
    ),
    "hari_tanggal": "Selasa, 22 September 2026",
    "surat_undangan": "Nomor ... tanggal ...",
    "waktu": "09.00 WIB s.d. 12.00 WIB",
    "acara": [
        "Penyelarasan Substansi dengan Peraturan Perundang-undangan "
        "(Nama Narasumber, Jabatan)",
        "Pembahasan dan percepatan penyelesaian penyusunan Rancangan "
        "Permendagri Tahun 2026",
    ],
    "pimpinan": {
        "ketua": "Sekretaris Direktorat Jenderal Bina Pembangunan Daerah",
        "sekretaris": "",
        "pencatat": "Nama Pencatat, S.H. (Unit Kerja)",
        "peserta": [
            "Sekretaris Direktorat Jenderal Bina Pembangunan Daerah, "
            "Kementerian Dalam Negeri;",
            "Kepala Biro Hukum, Kementerian Dalam Negeri;",
            "Kepala Subbagian Tata Usaha Direktorat SUPD II, "
            "Kementerian Dalam Negeri.",
        ],
    },
    "kegiatan": [
        {
            "blok": [
                {
                    "tipe": "paragraf",
                    "teks": "Adapun yang menjadi pembahasan dalam rapat adalah",
                },
                {
                    "tipe": "daftar",
                    "penomoran": "angka",
                    "butir": [
                        "Penyusunan Rancangan Permendagri di Lingkungan "
                        "Direktorat Jenderal Bina Pembangunan Daerah Tahun 2026",
                        {
                            "teks": "Kepmendagri tentang Propmendagri Tahun 2026, "
                            "diantaranya:",
                            "butir": [
                                "Rancangan Permendagri tentang Pedoman Umum "
                                "Pelaksanaan Pengarusutamaan Gender di Daerah",
                                "Rancangan Permendagri tentang Pedoman Pembentukan "
                                "Tim Pengendalian Inflasi Daerah",
                            ],
                        },
                    ],
                },
                {"tipe": "subjudul", "teks": "Pembahasan Permasalahan di Daerah"},
                {
                    "tipe": "paragraf",
                    "teks": "Dalam pelaksanaan program terdapat beberapa "
                    "permasalahan, antara lain kapasitas layanan, tata kelola, "
                    "dan keberlanjutan pembiayaan.",
                },
                {
                    "tipe": "paragraf",
                    "teks": "Terhadap permasalahan tersebut terdapat beberapa "
                    "usulan, di antaranya:",
                },
                {
                    "tipe": "daftar",
                    "penomoran": "huruf",
                    "butir": [
                        "Pelaksanaan program perlu memperhatikan kesiapan "
                        "masing-masing daerah;",
                        "Penyelesaian permasalahan daerah perlu melibatkan "
                        "instrumen pemerintahan daerah yang tersedia;",
                        "Diperlukan dasar hukum yang kuat bagi pimpinan daerah "
                        "dalam mengambil kebijakan.",
                    ],
                },
            ]
        }
    ],
    "moderator": "Nama Moderator, S.H.",
}


class KesalahanSpesifikasi(ValueError):
    """Spesifikasi input tidak memenuhi kontrak minimal."""


# ---------------------------------------------------------------------------
# Normalisasi & validasi spesifikasi
# ---------------------------------------------------------------------------


def normalisasi_teks(teks: str, *, aktifkan: bool = True) -> str:
    """Rapikan spasi ganda dan salah ketik baku yang aman dibetulkan."""
    if not isinstance(teks, str):
        raise KesalahanSpesifikasi(f"Teks harus string, diterima: {type(teks)!r}")
    hasil = teks.replace("\u00a0", " ")
    if aktifkan:
        for salah, benar in NORMALISASI_TEKS:
            hasil = hasil.replace(salah, benar)
        hasil = re.sub(r"s\.d(?![.\w])\s*", "s.d. ", hasil)
        hasil = re.sub(r"(\d{2})\.\s+(\d{2})\b", r"\1.\2", hasil)
    hasil = re.sub(r"[ \t]{2,}", " ", hasil)
    return hasil.strip()


def _normalisasi_nilai(nilai: Any, *, aktifkan: bool) -> Any:
    if isinstance(nilai, str):
        return normalisasi_teks(nilai, aktifkan=aktifkan)
    if isinstance(nilai, list):
        return [_normalisasi_nilai(item, aktifkan=aktifkan) for item in nilai]
    if isinstance(nilai, dict):
        return {
            kunci: _normalisasi_nilai(isi, aktifkan=aktifkan)
            for kunci, isi in nilai.items()
        }
    return nilai


def normalisasi_spesifikasi(
    spec: dict[str, Any], *, aktifkan: bool = True
) -> dict[str, Any]:
    """Terapkan normalisasi teks ke seluruh nilai string pada spesifikasi."""
    return _normalisasi_nilai(spec, aktifkan=aktifkan)


def _wajib_isi(spec: dict[str, Any], kunci: str, *, longgar: bool = False) -> None:
    nilai = spec.get(kunci)
    if isinstance(nilai, str) and nilai.strip():
        return
    if longgar:
        return
    raise KesalahanSpesifikasi(f"Field wajib '{kunci}' kosong atau tidak ada.")


def _baris_kegiatan(
    spec: dict[str, Any], *, longgar: bool = False
) -> list[list[dict[str, Any]]]:
    """Kembalikan daftar baris tabel Kegiatan; tiap baris = daftar blok."""
    kegiatan = spec.get("kegiatan")
    if isinstance(kegiatan, dict):
        kegiatan = [kegiatan]
    if not isinstance(kegiatan, list) or not kegiatan:
        if longgar:
            return [[{"tipe": "paragraf", "teks": "-"}]]
        raise KesalahanSpesifikasi(
            "Field 'kegiatan' harus berupa daftar baris berisi blok pembahasan."
        )

    hasil: list[list[dict[str, Any]]] = []
    for nomor_baris, baris in enumerate(kegiatan, 1):
        blok = baris.get("blok") if isinstance(baris, dict) else baris
        if not isinstance(blok, list) or not blok:
            raise KesalahanSpesifikasi(
                f"Baris kegiatan ke-{nomor_baris} tidak memiliki blok."
            )
        for nomor_blok, item in enumerate(blok, 1):
            if not isinstance(item, dict):
                raise KesalahanSpesifikasi(
                    f"Blok {nomor_blok} pada baris {nomor_baris} harus objek."
                )
            tipe = item.get("tipe", "paragraf")
            if tipe in ("paragraf", "subjudul"):
                if not isinstance(item.get("teks"), str):
                    raise KesalahanSpesifikasi(
                        f"Blok {tipe} wajib memiliki 'teks' bertipe string."
                    )
            elif tipe == "daftar":
                if item.get("penomoran", "angka") not in JENIS_DAFTAR:
                    raise KesalahanSpesifikasi(
                        "Jenis penomoran daftar harus salah satu dari: "
                        + ", ".join(sorted(JENIS_DAFTAR))
                    )
                butir = item.get("butir")
                if not isinstance(butir, list) or not butir:
                    raise KesalahanSpesifikasi("Blok daftar wajib punya 'butir'.")
            else:
                raise KesalahanSpesifikasi(
                    f"Tipe blok tidak dikenal: {tipe!r} "
                    "(gunakan paragraf, subjudul, atau daftar)."
                )
        hasil.append(blok)
    return hasil


def validasi_spesifikasi(spec: dict[str, Any], *, longgar: bool = False) -> None:
    """Pastikan kontrak minimal spesifikasi terpenuhi sebelum membangun DOCX."""
    if not isinstance(spec, dict):
        raise KesalahanSpesifikasi("Spesifikasi akar harus berupa objek JSON.")

    for kunci in ("sidang_rapat", "hari_tanggal", "waktu", "moderator"):
        _wajib_isi(spec, kunci, longgar=longgar)

    acara = spec.get("acara")
    if not isinstance(acara, list) or not acara:
        raise KesalahanSpesifikasi("Field 'acara' harus berupa daftar paragraf.")
    for index, paragraf in enumerate(acara, 1):
        if not isinstance(paragraf, str) or not paragraf.strip():
            raise KesalahanSpesifikasi(f"Butir acara ke-{index} kosong.")

    pimpinan = spec.get("pimpinan")
    if not isinstance(pimpinan, dict):
        raise KesalahanSpesifikasi("Field 'pimpinan' harus berupa objek.")
    for kunci in ("ketua", "pencatat"):
        _wajib_isi(pimpinan, kunci, longgar=longgar)
    peserta = pimpinan.get("peserta")
    if not isinstance(peserta, list) or not peserta:
        raise KesalahanSpesifikasi("Field 'pimpinan.peserta' harus berupa daftar.")
    if any(not isinstance(item, str) or not item.strip() for item in peserta):
        raise KesalahanSpesifikasi("Setiap peserta wajib berisi teks jabatan.")

    _baris_kegiatan(spec, longgar=longgar)


# ---------------------------------------------------------------------------
# Primitif DOCX
# ---------------------------------------------------------------------------


def _atur_gaya_normal(doc: Document) -> None:
    """Seragamkan gaya Normal: Arial 11 pt, spasi tunggal, bahasa id-ID."""
    gaya = doc.styles["Normal"]
    gaya.font.name = FONT_NAME
    gaya.font.size = FONT_SIZE
    rpr = gaya.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for atribut in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(atribut), FONT_NAME)
    bahasa = rpr.find(qn("w:lang"))
    if bahasa is None:
        bahasa = OxmlElement("w:lang")
        rpr.append(bahasa)
    bahasa.set(qn("w:val"), "id-ID")
    bahasa.set(qn("w:eastAsia"), "id-ID")

    format_paragraf = gaya.paragraph_format
    format_paragraf.space_before = Pt(0)
    format_paragraf.space_after = Pt(0)
    format_paragraf.line_spacing = 1.0


def _tulis_run(paragraf: Paragraph, teks: str) -> None:
    run = paragraf.add_run(teks)
    run.font.name = FONT_NAME
    run.font.size = FONT_SIZE
    rfonts = run._element.get_or_add_rPr().find(qn("w:rFonts"))
    if rfonts is not None:
        rfonts.set(qn("w:eastAsia"), FONT_NAME)
        rfonts.set(qn("w:cs"), FONT_NAME)


def _atur_paragraf(
    paragraf: Paragraph,
    *,
    spasi_pt: float = 0,
    rata: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.JUSTIFY,
) -> Paragraph:
    paragraf.alignment = rata
    paragraf.paragraph_format.space_before = Pt(spasi_pt)
    paragraf.paragraph_format.space_after = Pt(spasi_pt)
    paragraf.paragraph_format.first_line_indent = Pt(0)
    paragraf.paragraph_format.left_indent = Pt(0)
    return paragraf


def _paragraf(
    wadah: Any,
    teks: str,
    *,
    pertama: bool,
    spasi_pt: float = 0,
    rata: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.JUSTIFY,
) -> Paragraph:
    if pertama and wadah.paragraphs:
        paragraf = wadah.paragraphs[0]
    else:
        paragraf = wadah.add_paragraph()
    _atur_paragraf(paragraf, spasi_pt=spasi_pt, rata=rata)
    if teks:
        _tulis_run(paragraf, teks)
    return paragraf


def _ganti_ppr(paragraf: Paragraph, isi_ppr: str) -> None:
    """Ganti seluruh w:pPr agar urutan elemen sesuai skema OOXML."""
    lama = paragraf._p.get_or_add_pPr()
    paragraf._p.replace(lama, parse_xml(f'<w:pPr {nsdecls("w")}>{isi_ppr}</w:pPr>'))


def _definisi_abstract(jenis: str, abstract_id: int) -> str:
    """Bangun XML satu abstractNum unik untuk satu daftar."""
    definisi = JENIS_DAFTAR[jenis]
    level_xml = []
    for tingkat, (fmt, teks_level) in enumerate(definisi):
        kiri, gantung = INDENTASI_DAFTAR[tingkat]
        level_xml.append(
            f'<w:lvl w:ilvl="{tingkat}"><w:start w:val="1"/>'
            f'<w:numFmt w:val="{fmt}"/><w:lvlText w:val="{teks_level}"/>'
            '<w:lvlJc w:val="left"/><w:pPr>'
            f'<w:ind w:left="{kiri}" w:hanging="{gantung}"/></w:pPr></w:lvl>'
        )
    return (
        f'<w:abstractNum {nsdecls("w")} w:abstractNumId="{abstract_id}">'
        f'<w:nsid w:val="{abstract_id:08X}"/>'
        '<w:multiLevelType w:val="hybridMultilevel"/>'
        + "".join(level_xml)
        + "</w:abstractNum>"
    )


def _penomoran_baru(doc: Document, jenis: str) -> int:
    """Buat daftar baru (abstractNum + num unik) yang selalu mulai dari 1."""
    if jenis not in JENIS_DAFTAR:
        raise KesalahanSpesifikasi(f"Jenis penomoran tidak dikenal: {jenis!r}")

    numbering = doc.part.numbering_part.element
    terpakai = {
        int(abstract.get(qn("w:abstractNumId")))
        for abstract in numbering.findall(qn("w:abstractNum"))
        if (abstract.get(qn("w:abstractNumId")) or "").isdigit()
    }
    abstract_id = 90
    while abstract_id in terpakai:
        abstract_id += 1

    xml = parse_xml(_definisi_abstract(jenis, abstract_id))
    num_pertama = numbering.find(qn("w:num"))
    if num_pertama is None:
        numbering.append(xml)
    else:
        # abstractNum wajib mendahului seluruh w:num (urutan skema OOXML)
        num_pertama.addprevious(xml)

    nomor = numbering.add_num(abstract_id)
    return int(nomor.numId)


def _paragraf_bernomor(
    wadah: Any,
    teks: str,
    *,
    num_id: int,
    tingkat: int,
    pertama: bool,
    spasi_pt: float = 0,
) -> Paragraph:
    paragraf = _paragraf(wadah, "", pertama=pertama, spasi_pt=spasi_pt)
    setengah = round(spasi_pt * 20)
    _ganti_ppr(
        paragraf,
        f'<w:numPr><w:ilvl w:val="{tingkat}"/><w:numId w:val="{num_id}"/></w:numPr>'
        f'<w:spacing w:before="{setengah}" w:after="{setengah}" '
        'w:line="240" w:lineRule="auto"/>'
        '<w:jc w:val="both"/>',
    )
    if teks:
        _tulis_run(paragraf, teks)
    return paragraf


def _siapkan_tabel(doc: Document, lebar: Iterable[int], baris: int) -> Table:
    """Buat tabel borderless 3 kolom dengan lebar kolom baku."""
    lebar = tuple(lebar)
    tabel = doc.add_table(rows=0, cols=3)
    for _ in range(baris):
        tabel.add_row()

    tabel_pr = parse_xml(
        f'<w:tblPr {nsdecls("w")}>'
        '<w:tblStyle w:val="TableGrid"/>'
        '<w:tblW w:w="0" w:type="auto"/>'
        "<w:tblBorders>"
        '<w:top w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:left w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:bottom w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:right w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:insideH w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:insideV w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        "</w:tblBorders>"
        '<w:tblLayout w:type="fixed"/>'
        '<w:tblLook w:val="04A0" w:firstRow="1" w:lastRow="0" '
        'w:firstColumn="1" w:lastColumn="0" w:noHBand="0" w:noVBand="1"/>'
        "</w:tblPr>"
    )
    tabel._tbl.replace(tabel._tbl.tblPr, tabel_pr)

    grid = tabel._tbl.tblGrid
    for kolom, ukuran in zip(grid.findall(qn("w:gridCol")), lebar):
        kolom.set(qn("w:w"), str(ukuran))
    for baris_tabel in tabel.rows:
        for sel, ukuran in zip(baris_tabel.cells, lebar):
            sel.width = Twips(ukuran)
    return tabel


def _isi_sel(
    sel: _Cell,
    nilai: Any,
    *,
    spasi_pt: float = 0,
) -> None:
    """Isi sel dengan satu atau beberapa paragraf (list = paragraf terpisah)."""
    butir = nilai if isinstance(nilai, list) else [nilai]
    for indeks, teks in enumerate(butir):
        _paragraf(sel, str(teks), pertama=indeks == 0, spasi_pt=spasi_pt)


def _isi_peserta(sel: _Cell, peserta: list[str], *, doc: Document) -> None:
    """Daftar peserta: satu baris per jabatan, bernomor otomatis 1., 2., ..."""
    num_id = _penomoran_baru(doc, "angka")
    for indeks, teks in enumerate(peserta):
        _paragraf_bernomor(
            sel,
            teks,
            num_id=num_id,
            tingkat=0,
            pertama=indeks == 0,
            spasi_pt=SPASI_IDENTITAS_PT,
        )


def _isi_acara(sel: _Cell, acara: list[str], *, doc: Document) -> None:
    """Paragraf pertama Acara polos; paragraf berikutnya menjadi butir strip."""
    _paragraf(sel, acara[0], pertama=True, spasi_pt=SPASI_IDENTITAS_PT)
    if len(acara) == 1:
        return
    num_id = _penomoran_baru(doc, "strip")
    for indeks, teks in enumerate(acara[1:], 1):
        _paragraf_bernomor(
            sel,
            teks,
            num_id=num_id,
            tingkat=0,
            pertama=False,
            spasi_pt=SPASI_IDENTITAS_PT,
        )


def _tulis_blok(sel: _Cell, blok: list[dict[str, Any]], *, doc: Document) -> None:
    """Render blok pembahasan (paragraf/subjudul/daftar) ke dalam satu sel."""
    pertama = True
    for item in blok:
        tipe = item.get("tipe", "paragraf")
        if tipe == "paragraf":
            _paragraf(sel, item.get("teks", ""), pertama=pertama)
            pertama = False
            continue
        if tipe == "subjudul":
            paragraf = _paragraf(sel, item.get("teks", ""), pertama=pertama)
            # Beri jarak sebelum sub-judul; contoh asli memakai paragraf kosong.
            paragraf.paragraph_format.space_before = Pt(6)
            paragraf.paragraph_format.space_after = Pt(0)
            pertama = False
            continue

        num_id = _penomoran_baru(doc, item.get("penomoran", "angka"))
        for butir in item.get("butir", []):
            teks = butir if isinstance(butir, str) else butir.get("teks", "")
            _paragraf_bernomor(sel, teks, num_id=num_id, tingkat=0, pertama=pertama)
            pertama = False
            anak = [] if isinstance(butir, str) else butir.get("butir", [])
            for sub in anak:
                sub_teks = sub if isinstance(sub, str) else sub.get("teks", "")
                _paragraf_bernomor(
                    sel, sub_teks, num_id=num_id, tingkat=1, pertama=False
                )


def _cegah_pecah_baris(baris: Any) -> None:
    """Cegah satu baris tabel terbelah di antara dua halaman."""
    tr_pr = baris._tr.get_or_add_trPr()
    if tr_pr.find(qn("w:cantSplit")) is None:
        tr_pr.append(OxmlElement("w:cantSplit"))


def _siapkan_halaman(doc: Document) -> None:
    bagian = doc.sections[0]
    bagian.page_width = Twips(HALAMAN["lebar"])
    bagian.page_height = Twips(HALAMAN["tinggi"])
    bagian.top_margin = Twips(HALAMAN["atas"])
    bagian.bottom_margin = Twips(HALAMAN["bawah"])
    bagian.left_margin = Twips(HALAMAN["kiri"])
    bagian.right_margin = Twips(HALAMAN["kanan"])
    bagian.header_distance = Twips(HALAMAN["header"])
    bagian.footer_distance = Twips(HALAMAN["footer"])
    bagian.gutter = Twips(0)


def bangun_dokumen(
    spec: dict[str, Any], *, normalisasi: bool = True, longgar: bool = False
) -> Document:
    """Bangun objek ``Document`` sesuai format kanonik notulen moderator."""
    data = normalisasi_spesifikasi(spec, aktifkan=True) if normalisasi else spec
    validasi_spesifikasi(data, longgar=longgar)

    doc = Document()
    _siapkan_halaman(doc)
    _atur_gaya_normal(doc)
    doc.core_properties.title = "Notulen Sidang/Rapat"
    doc.core_properties.subject = "Notulen rapat format moderator"

    _paragraf(
        doc,
        JUDUL,
        pertama=True,
        spasi_pt=SPASI_JUDUL_PT,
        rata=WD_ALIGN_PARAGRAPH.CENTER,
    )
    _paragraf(
        doc, "", pertama=False, spasi_pt=SPASI_JUDUL_PT, rata=WD_ALIGN_PARAGRAPH.CENTER
    )

    identitas = _siapkan_tabel(doc, LEBAR_KOLOM["identitas"], len(LABEL_IDENTITAS))
    nilai_identitas: list[Any] = [
        data["sidang_rapat"],
        data["hari_tanggal"],
        data.get("surat_undangan", ""),
        data["waktu"],
        data["acara"],
    ]
    for baris, label, isi in zip(identitas.rows, LABEL_IDENTITAS, nilai_identitas):
        _cegah_pecah_baris(baris)
        _isi_sel(baris.cells[0], label, spasi_pt=SPASI_IDENTITAS_PT)
        _isi_sel(baris.cells[1], ":", spasi_pt=SPASI_IDENTITAS_PT)
        if label == "Acara":
            _isi_acara(baris.cells[2], isi, doc=doc)
        else:
            _isi_sel(baris.cells[2], isi, spasi_pt=SPASI_IDENTITAS_PT)

    _paragraf(doc, "Pimpinan Sidang/Rapat", pertama=False, spasi_pt=SPASI_JUDUL_PT)

    pimpinan = data["pimpinan"]
    tabel_pimpinan = _siapkan_tabel(doc, LEBAR_KOLOM["identitas"], len(LABEL_PIMPINAN))
    nilai_pimpinan: list[Any] = [
        pimpinan.get("ketua", ""),
        pimpinan.get("sekretaris", ""),
        pimpinan.get("pencatat", ""),
        pimpinan.get("peserta", []),
    ]
    for baris, label, isi in zip(tabel_pimpinan.rows, LABEL_PIMPINAN, nilai_pimpinan):
        _cegah_pecah_baris(baris)
        _isi_sel(baris.cells[0], label, spasi_pt=SPASI_IDENTITAS_PT)
        _isi_sel(baris.cells[1], ":", spasi_pt=SPASI_IDENTITAS_PT)
        if label.startswith("Peserta"):
            _isi_peserta(baris.cells[2], isi, doc=doc)
        else:
            _isi_sel(baris.cells[2], isi, spasi_pt=SPASI_IDENTITAS_PT)

    _paragraf(doc, "", pertama=False)

    daftar_kegiatan = _baris_kegiatan(data, longgar=longgar)
    tabel_kegiatan = _siapkan_tabel(doc, LEBAR_KOLOM["kegiatan"], len(daftar_kegiatan))
    for baris, blok in zip(tabel_kegiatan.rows, daftar_kegiatan):
        _isi_sel(baris.cells[0], LABEL_KEGIATAN)
        _isi_sel(baris.cells[1], ":")
        _tulis_blok(baris.cells[2], blok, doc=doc)

    tabel_ttd = _siapkan_tabel(doc, LEBAR_KOLOM["kegiatan"], 1)
    _cegah_pecah_baris(tabel_ttd.rows[0])
    sel_ttd = tabel_ttd.rows[0].cells[2]
    _paragraf(sel_ttd, "", pertama=True, rata=WD_ALIGN_PARAGRAPH.CENTER)
    _paragraf(sel_ttd, LABEL_MODERATOR, pertama=False, rata=WD_ALIGN_PARAGRAPH.CENTER)
    for _ in range(4):
        _paragraf(sel_ttd, "", pertama=False, rata=WD_ALIGN_PARAGRAPH.CENTER)
    _paragraf(
        sel_ttd,
        f"({data['moderator']})",
        pertama=False,
        rata=WD_ALIGN_PARAGRAPH.CENTER,
    )

    _paragraf(doc, "", pertama=False, spasi_pt=SPASI_JUDUL_PT)
    return doc


# ---------------------------------------------------------------------------
# Validasi format DOCX hasil
# ---------------------------------------------------------------------------


def _twips(nilai: Any) -> int | None:
    return None if nilai is None else int(nilai.twips)


def _semua_paragraf(doc: Document) -> Iterable[Paragraph]:
    yield from doc.paragraphs
    for tabel in doc.tables:
        for baris in tabel.rows:
            for sel in baris.cells:
                yield from sel.paragraphs


def periksa_dokumen(path: str | Path) -> list[dict[str, str]]:
    """Periksa DOCX terhadap format kanonik; kembalikan daftar temuan."""
    doc = Document(str(path))
    temuan: list[dict[str, str]] = []

    def salah(kode: str, pesan: str) -> None:
        temuan.append({"level": "error", "kode": kode, "pesan": pesan})

    def peringatan(kode: str, pesan: str) -> None:
        temuan.append({"level": "peringatan", "kode": kode, "pesan": pesan})

    # 1. Halaman
    bagian = doc.sections[0]
    aktual = {
        "lebar": _twips(bagian.page_width),
        "tinggi": _twips(bagian.page_height),
        "atas": _twips(bagian.top_margin),
        "bawah": _twips(bagian.bottom_margin),
        "kiri": _twips(bagian.left_margin),
        "kanan": _twips(bagian.right_margin),
        "header": _twips(bagian.header_distance),
        "footer": _twips(bagian.footer_distance),
    }
    for kunci, harapan in HALAMAN.items():
        nilai = aktual[kunci]
        if nilai is None or abs(nilai - harapan) > TOLERANSI_TWIPS:
            salah("HALAMAN", f"{kunci} = {nilai} twips, seharusnya {harapan}")

    # 2. Tipografi
    gaya = doc.styles["Normal"]
    if (gaya.font.name or "") != FONT_NAME:
        salah("FONT_NORMAL", f"Gaya Normal memakai {gaya.font.name!r}, bukan Arial")
    if gaya.font.size != FONT_SIZE:
        salah("UKURAN_NORMAL", f"Gaya Normal memakai {gaya.font.size}, bukan 11 pt")
    for paragraf in _semua_paragraf(doc):
        for run in paragraf.runs:
            if run.bold:
                salah("FONT_BOLD", f"Teks tebal tidak dipakai: {run.text[:40]!r}")
            if run.font.name and run.font.name != FONT_NAME:
                salah("FONT_RUN", f"Font {run.font.name!r} pada {run.text[:40]!r}")
            if run.font.size and run.font.size != FONT_SIZE:
                salah(
                    "UKURAN_RUN",
                    f"Ukuran {run.font.size.pt} pt pada {run.text[:40]!r}",
                )

    # 3. Struktur tabel
    if len(doc.tables) != 4:
        salah("TABEL_JUMLAH", f"Jumlah tabel {len(doc.tables)}, seharusnya 4")
    else:
        tabel_identitas, tabel_pimpinan, tabel_kegiatan, tabel_ttd = doc.tables
        pasangan = (
            (tabel_identitas, LABEL_IDENTITAS, LEBAR_KOLOM["identitas"], "identitas"),
            (tabel_pimpinan, LABEL_PIMPINAN, LEBAR_KOLOM["identitas"], "pimpinan"),
        )
        for tabel, label, lebar, nama in pasangan:
            if len(tabel.rows) != len(label):
                salah(
                    "TABEL_BARIS",
                    f"Tabel {nama} berisi {len(tabel.rows)} baris, "
                    f"seharusnya {len(label)}",
                )
            for baris, teks_label in zip(tabel.rows, label):
                isi_label = baris.cells[0].text.strip()
                if isi_label != teks_label:
                    salah(
                        "TABEL_LABEL",
                        f"Label tabel {nama} {isi_label!r} != {teks_label!r}",
                    )
                if baris.cells[1].text.strip() != ":":
                    salah("TABEL_PEMISAH", f"Kolom pemisah {nama} bukan ':'")
            for baris in tabel.rows[:1]:
                for sel, harapan in zip(baris.cells, lebar):
                    if _twips(sel.width) != harapan:
                        salah(
                            "LEBAR_KOLOM",
                            f"Lebar kolom {nama} {_twips(sel.width)} != {harapan}",
                        )

        if not tabel_kegiatan.rows:
            salah("KEGIATAN_KOSONG", "Tabel kegiatan tidak punya baris")
        for baris in tabel_kegiatan.rows:
            if baris.cells[0].text.strip() != LABEL_KEGIATAN:
                salah("KEGIATAN_LABEL", "Label baris kegiatan tidak baku")
            if not baris.cells[2].text.strip():
                salah("KEGIATAN_ISI", "Isi kegiatan kosong")
            for sel, harapan in zip(baris.cells, LEBAR_KOLOM["kegiatan"]):
                if _twips(sel.width) != harapan:
                    salah(
                        "LEBAR_KEGIATAN",
                        f"Lebar kolom kegiatan {_twips(sel.width)} != {harapan}",
                    )

        teks_ttd = "\n".join(sel.text for sel in tabel_ttd.rows[0].cells)
        if LABEL_MODERATOR not in teks_ttd:
            salah("TTD_MODERATOR", "Blok tanda tangan tanpa kata MODERATOR")
        if "(" not in teks_ttd or ")" not in teks_ttd:
            salah("TTD_NAMA", "Nama moderator dalam tanda kurung tidak ditemukan")

        # 4. Field wajib tidak kosong
        for indeks, label in ((0, "Sidang/Rapat"), (1, "Hari, Tanggal"), (3, "Waktu")):
            if not tabel_identitas.rows[indeks].cells[2].text.strip():
                salah("FIELD_KOSONG", f"Nilai {label} masih kosong")
        for indeks, label in ((0, "Ketua"), (2, "Pencatat")):
            if not tabel_pimpinan.rows[indeks].cells[2].text.strip():
                salah("FIELD_KOSONG", f"Nilai {label} masih kosong")

    # 5. Placeholder, spasi ganda, sapaan, dan salah ketik
    for paragraf in _semua_paragraf(doc):
        teks = paragraf.text
        for penanda in POLA_PLACEHOLDER:
            if penanda in teks:
                salah("PLACEHOLDER", f"Placeholder {penanda!r} tersisa: {teks[:60]!r}")
        if re.search(r"[ \t]{2,}", teks):
            peringatan("SPASI_GANDA", f"Spasi ganda: {teks[:60]!r}")
        for salah_ketik, _ in NORMALISASI_TEKS:
            if salah_ketik in teks:
                salah("SALAH_KETIK", f"'{salah_ketik}' pada {teks[:60]!r}")
        if POLA_SAPAN.search(teks):
            peringatan(
                "SAPAAN",
                f"Gunakan nama jabatan, bukan sapaan: {teks[:60]!r}",
            )

    return temuan


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _slug(teks: str, maksimum: int = 60) -> str:
    dasar = re.sub(r"[^a-z0-9]+", "-", teks.lower()).strip("-")
    return dasar[:maksimum].rstrip("-") or "notulen"


def _baca_spesifikasi(lokasi: str) -> dict[str, Any]:
    if lokasi == "-":
        return json.load(sys.stdin)
    return json.loads(Path(lokasi).read_text(encoding="utf-8"))


def _laporan(temuan: list[dict[str, str]], *, sebagai_json: bool) -> None:
    if sebagai_json:
        print(json.dumps({"temuan": temuan}, ensure_ascii=False, indent=2))
        return
    if not temuan:
        print("✅ Format sesuai: tidak ada temuan.")
        return
    for item in temuan:
        tanda = "❌" if item["level"] == "error" else "⚠️"
        print(f"{tanda} [{item['kode']}] {item['pesan']}")


def cari_wordcraft() -> Path | None:
    """Cari biner ``wordcraft-cli`` (env ``WORDCRAFT_CLI``, repo, lalu PATH)."""
    kandidat: list[Path] = []
    dari_env = os.environ.get(WORDCRAFT_ENV)
    if dari_env:
        kandidat.append(Path(dari_env).expanduser())
    kandidat.append(AKAR_REPO / WORDCRAFT_RELATIF)
    for jalur in kandidat:
        if jalur.is_file() and os.access(jalur, os.X_OK):
            return jalur
    di_path = shutil.which("wordcraft-cli")
    return Path(di_path) if di_path else None


def _jalankan(perintah: list[str]) -> subprocess.CompletedProcess:
    """Jalankan perintah tanpa melempar eksepsi; hasil diperiksa pemanggil."""
    return subprocess.run(perintah, capture_output=True, text=True, check=False)


def _pdf_wordcraft(docx: Path, biner: Path) -> Path | None:
    pdf = docx.with_suffix(".pdf")
    hasil = _jalankan([str(biner), "convert", str(docx), str(pdf)])
    if hasil.returncode == 0 and pdf.is_file() and pdf.stat().st_size > 0:
        return pdf
    pesan = (hasil.stderr or hasil.stdout).strip() or f"kode keluar {hasil.returncode}"
    print(f"⚠️ Wordcraft gagal mengonversi: {pesan}", file=sys.stderr)
    return None


def _pdf_libreoffice(docx: Path) -> Path | None:
    try:
        hasil = _jalankan(
            [
                "soffice",
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                str(docx.parent),
                str(docx),
            ]
        )
    except OSError as galat:
        print(f"⚠️ LibreOffice tidak dapat dijalankan: {galat}", file=sys.stderr)
        return None
    pdf = docx.with_suffix(".pdf")
    if hasil.returncode != 0 or not pdf.is_file() or pdf.stat().st_size == 0:
        print(
            f"⚠️ LibreOffice gagal mengonversi: {(hasil.stderr or hasil.stdout).strip()}",
            file=sys.stderr,
        )
        return None
    return pdf


def _cetak_pdf(docx: Path, *, mesin: str = "auto") -> tuple[Path | None, str | None]:
    """Konversi DOCX→PDF; Wordcraft diutamakan, LibreOffice sebagai fallback."""
    if mesin not in MESIN_PDF:
        raise KesalahanSpesifikasi(f"Mesin PDF tidak dikenal: {mesin!r}")

    if mesin in ("auto", "wordcraft"):
        biner = cari_wordcraft()
        if biner is not None:
            pdf = _pdf_wordcraft(docx, biner)
            if pdf is not None:
                return pdf, "wordcraft"
            if mesin == "wordcraft":
                return None, None
        elif mesin == "wordcraft":
            print(
                "⚠️ wordcraft-cli tidak ditemukan (set WORDCRAFT_CLI atau "
                f"letakkan di {WORDCRAFT_RELATIF}).",
                file=sys.stderr,
            )
            return None, None
        else:
            print(
                "⚠️ wordcraft-cli tidak ditemukan; memakai LibreOffice.",
                file=sys.stderr,
            )

    pdf = _pdf_libreoffice(docx)
    return (pdf, "libreoffice") if pdf is not None else (None, None)


def info_wordcraft(docx: Path) -> dict[str, Any] | None:
    """Ambil metadata paginasi dari ``wordcraft-cli info`` (opsional)."""
    biner = cari_wordcraft()
    if biner is None:
        return None
    hasil = _jalankan([str(biner), "info", str(docx)])
    if hasil.returncode != 0:
        return None
    try:
        data = json.loads(hasil.stdout)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def render_pratinjau(docx: Path, halaman: int = 1, skala: float = 1.4) -> Path | None:
    """Render satu halaman DOCX ke PNG melalui Wordcraft untuk audit visual."""
    biner = cari_wordcraft()
    if biner is None:
        print(
            "⚠️ Pratinjau PNG memerlukan wordcraft-cli (tidak ditemukan).",
            file=sys.stderr,
        )
        return None
    png = docx.with_name(f"{docx.stem}-hal{halaman}.png")
    hasil = _jalankan(
        [
            str(biner),
            "render",
            str(docx),
            str(png),
            "--page",
            str(halaman),
            "--scale",
            str(skala),
        ]
    )
    if hasil.returncode == 0 and png.is_file() and png.stat().st_size > 0:
        return png
    print(
        f"⚠️ Render pratinjau gagal: {(hasil.stderr or hasil.stdout).strip()}",
        file=sys.stderr,
    )
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Bangun/validasi DOCX Notulen Sidang/Rapat format moderator."
    )
    parser.add_argument("--spec", help="Berkas spesifikasi JSON ('-' untuk stdin)")
    parser.add_argument("--out", help="Jalur DOCX keluaran")
    parser.add_argument("--check", metavar="DOCX", help="Validasi DOCX yang sudah ada")
    parser.add_argument(
        "--contoh", action="store_true", help="Cetak spesifikasi contoh ke stdout"
    )
    parser.add_argument("--pdf", action="store_true", help="Konversi hasil ke PDF")
    parser.add_argument(
        "--pdf-engine",
        choices=MESIN_PDF,
        default="auto",
        help=(
            "Mesin PDF: auto (Wordcraft lalu LibreOffice), wordcraft, "
            "atau libreoffice"
        ),
    )
    parser.add_argument(
        "--pratinjau",
        type=int,
        nargs="?",
        const=1,
        default=None,
        metavar="HALAMAN",
        help="Render pratinjau PNG halaman tertentu via Wordcraft (default 1)",
    )
    parser.add_argument(
        "--info",
        action="store_true",
        help="Tampilkan jumlah halaman/paragraf dari wordcraft-cli info",
    )
    parser.add_argument(
        "--tanpa-normalisasi",
        action="store_true",
        help="Jangan rapikan spasi ganda/salah ketik otomatis",
    )
    parser.add_argument(
        "--longgar", action="store_true", help="Izinkan field wajib kosong (draf)"
    )
    parser.add_argument("--json", action="store_true", help="Keluarkan laporan JSON")
    args = parser.parse_args(argv)

    if args.contoh:
        print(json.dumps(CONTOH_SPESIFIKASI, ensure_ascii=False, indent=2))
        return 0

    if args.check:
        try:
            temuan = periksa_dokumen(args.check)
        except Exception as galat:  # noqa: BLE001 - laporkan kegagalan baca apa adanya
            print(f"❌ Gagal membaca {args.check}: {galat}", file=sys.stderr)
            return 2
        _laporan(temuan, sebagai_json=args.json)
        return 1 if any(item["level"] == "error" for item in temuan) else 0

    if not args.spec:
        parser.error("--spec wajib diisi (atau gunakan --contoh / --check)")

    try:
        spec = _baca_spesifikasi(args.spec)
        doc = bangun_dokumen(
            spec,
            normalisasi=not args.tanpa_normalisasi,
            longgar=args.longgar,
        )
    except (KesalahanSpesifikasi, json.JSONDecodeError, OSError) as galat:
        print(f"❌ Spesifikasi tidak valid: {galat}", file=sys.stderr)
        return 2

    keluar = (
        Path(args.out)
        if args.out
        else (
            Path("storage/reports/notulensi")
            / f"notulen-{_slug(str(spec.get('sidang_rapat', 'notulen')))}.docx"
        )
    )
    keluar.parent.mkdir(parents=True, exist_ok=True)
    doc.save(keluar)

    temuan = periksa_dokumen(keluar)
    _laporan(temuan, sebagai_json=args.json)
    print(f"📄 DOCX: {keluar}")

    if args.pdf:
        pdf, mesin = _cetak_pdf(keluar, mesin=args.pdf_engine)
        if pdf is not None:
            print(f"📄 PDF ({mesin}): {pdf}")

    if args.pratinjau is not None:
        png = render_pratinjau(keluar, halaman=args.pratinjau)
        if png is not None:
            print(f"🖼️ Pratinjau: {png}")

    if args.info:
        info = info_wordcraft(keluar)
        if info is None:
            print("ℹ️ Info paginasi tidak tersedia (wordcraft-cli tidak ada).")
        else:
            print(
                f"ℹ️ Wordcraft: {info.get('pages')} halaman, "
                f"{info.get('paragraphs')} paragraf, "
                f"layout {info.get('layoutMs', 0):.1f} ms"
            )

    return 1 if any(item["level"] == "error" for item in temuan) else 0


if __name__ == "__main__":
    raise SystemExit(main())
