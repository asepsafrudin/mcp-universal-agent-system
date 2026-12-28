#!/usr/bin/env python3
"""Bangun *index kejadian* laporan SIKERJA dari folder berkas mentah.

Alur: berkas mentah (PDF/DOCX/XLSX/XLS/HTML/gambar) -> kejadian ternormalisasi
-> ``storage/sikerja/source/<periode>-raw/index.json``.

Prinsip yang ditegakkan (``.clinerules`` + SKILL ``sikerja-automation`` v2.0.0):

1. **Tanpa karangan** — tanggal, jam, dan kegiatan hanya diambil dari teks sumber.
   Tidak ada jam bawaan, tidak ada narasi tambahan.
2. **Fail-closed SKP** — kolom A hanya terisi bila ``core.skp.choose_option``
   menerima satu opsi kanonik (skor >= 0,86 dan margin >= 0,02). Selain itu
   ``uraian_tugas_kanonik`` = null dengan status ``PERLU_SKP``.
3. **Provenance wajib** — setiap kejadian menyimpan berkas, lokasi, kutipan, dan
   confidence (1.0 untuk teks native, rata-rata keyakinan kata untuk OCR).
4. **Periode dijaga** — kejadian di luar bulan target dicatat pada
   ``di_luar_periode``, tidak dibuang diam-diam.

Skrip ini **tidak** menulis ``data/<periode>.json`` dan tidak menyentuh portal.
Berkas ``data/`` baru boleh dibangun setelah tabel pemetaan disetujui manusia.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SIKERJA_PKG = REPO_ROOT / "workspace" / "sikerja_kemendagri"
GROQ_PROCESSOR = SIKERJA_PKG / "groq_logbook_processor.py"
sys.path.insert(0, str(SIKERJA_PKG))

from core.guard import normalize_whitespace  # noqa: E402
from core.skp import (  # noqa: E402
    DEFAULT_MIN_SCORE,
    Option,
    UnmappedTaskError,
    choose_option,
)

WIB = timezone(timedelta(hours=7))

BULAN = {
    "januari": 1,
    "februari": 2,
    "maret": 3,
    "april": 4,
    "mei": 5,
    "juni": 6,
    "juli": 7,
    "agustus": 8,
    "september": 9,
    "oktober": 10,
    "november": 11,
    "desember": 12,
}

# Kategori dokumen. ``bahan`` tidak pernah menjadi kejadian.
UNDANGAN = "undangan"
LAPORAN_RAPAT = "laporan_rapat"
SURAT = "surat"
BAHAN = "bahan"

# Prioritas status ketika beberapa alasan muncul sekaligus.
PRIORITAS_STATUS = ("DUPLIKAT", "PERLU_REVIEW", "PERLU_JAM", "PERLU_SKP", "SIAP")

AMBANG_CONFIDENCE = 0.90


@dataclass
class Sumber:
    """Satu rujukan bukti: berkas + lokasi + kutipan + confidence."""

    file: str
    lokasi: str
    kutipan: str
    confidence: float

    def as_dict(self) -> dict:
        return {
            "file": self.file,
            "lokasi": self.lokasi,
            "kutipan": self.kutipan,
            "confidence": self.confidence,
        }


@dataclass
class Berkas:
    """Hasil pembacaan satu berkas mentah."""

    path: Path
    rel: str
    ukuran: int
    md5: str
    ekstensi: str
    teks: str = ""
    metode: str = ""
    confidence: float = 1.0
    galat: str = ""


@dataclass
class Kejadian:
    """Calon baris laporan sebelum diberi id dan status."""

    tanggal: date | None
    tanggal_akhir: date | None
    jam_mulai: str | None
    jam_selesai: str | None
    kegiatan: str
    kategori: str
    nomor_surat: str
    sumber: Sumber
    penyelenggara: str = ""
    substansi: str = ""
    keterangan_perbaikan: str | None = None
    multi_hari: bool = False
    usulan_skp: str | None = None
    catatan: list[str] = field(default_factory=list)


def muat_daftar_tugas(path: Path) -> list[str]:
    """Ambil ``DAFTAR_TUGAS`` dari modul Groq lewat AST (tanpa efek samping impor)."""

    pohon = ast.parse(path.read_text(encoding="utf-8"))
    for simpul in pohon.body:
        if isinstance(simpul, ast.Assign):
            for target in simpul.targets:
                if getattr(target, "id", "") == "DAFTAR_TUGAS":
                    nilai = ast.literal_eval(simpul.value)
                    return [str(item) for item in nilai]
    raise RuntimeError(f"DAFTAR_TUGAS tidak ditemukan di {path}")


def opsi_kanonik() -> list[Option]:
    """Bangun :class:`Option` dropdown SKP dari daftar kanonik tunggal."""

    return [Option(value=str(i), text=teks) for i, teks in enumerate(muat_daftar_tugas(GROQ_PROCESSOR))]


def _buat_tanggal(hari: str, nama_bulan: str, tahun: str) -> date | None:
    bulan = BULAN.get(nama_bulan.lower())
    if not bulan:
        return None
    try:
        return date(int(tahun), bulan, int(hari))
    except ValueError:
        return None


_RE_RENTANG_TANGGAL = re.compile(
    r"(\d{1,2})\s*(?:s\.?\s*d\.?|s/d|dan|sampai|[-–—])\s*(\d{1,2})\s+([A-Za-z]+)\s*,?\s*(20\d{2})",
    re.IGNORECASE,
)
_RE_TUNGGAL_TANGGAL = re.compile(r"(\d{1,2})\s+([A-Za-z]+)\s*,?\s*(20\d{2})", re.IGNORECASE)
_RE_JAM_RENTANG = re.compile(
    r"\b(\d{1,2})[.:](\d{2})\s*(?:WIB|wib)?\s*(?:s\.?\s*d\.?|s/d|sampai|[-–—])\s*"
    r"(?:pukul\s*)?(\d{1,2})[.:](\d{2})\b",
    re.IGNORECASE,
)
_RE_JAM = re.compile(r"\b(\d{1,2})[.:](\d{2})\b")
_RE_NOMOR = re.compile(r"\bNomor\s*:?\s*([0-9][0-9A-Za-z./-]{4,})", re.IGNORECASE)
_RE_PELAKSANAAN = re.compile(
    r"(?:telah\s+)?dilaksanakan\s+pada\s+hari\s+([A-Za-z]+)\s*,?\s*(?:tanggal\s+)?"
    r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})\s*,?\s*(?:pukul|jam)\s*(\d{1,2})[.:](\d{2})",
    re.IGNORECASE,
)
_RE_MULTI_HARI = re.compile(
    r"selama\s+\d+\s*\([^)]*\)\s*hari\s+pada\s+tanggal\s+(\d{1,2})\s+dan\s+(\d{1,2})\s+"
    r"([A-Za-z]+)\s+(\d{4})",
    re.IGNORECASE,
)
_RE_OBJEK_KEGIATAN = re.compile(
    r"\bKegiatan\s+(.{8,200}?)\s*,?\s*(?:telah\s+)?dilaksanakan", re.IGNORECASE | re.DOTALL
)

LABEL_TANGGAL = ("Hari/Tanggal", "Hari / Tanggal", "Hari, Tanggal", "Tanggal", "Hari")
LABEL_WAKTU = ("Waktu", "Pukul", "Jam")
LABEL_ACARA = ("Acara", "Agenda", "Perihal", "Hal")
LABEL_TEMPAT = ("Tempat", "Media", "Lokasi")


def cari_tanggal(teks: str) -> tuple[date | None, date | None, str]:
    """Kembalikan ``(tanggal_awal, tanggal_akhir, potongan)`` dari teks bebas."""

    teks = normalisasi_singkatan_bulan(teks)
    cocok = _RE_RENTANG_TANGGAL.search(teks)
    if cocok:
        awal = _buat_tanggal(cocok.group(1), cocok.group(3), cocok.group(4))
        akhir = _buat_tanggal(cocok.group(2), cocok.group(3), cocok.group(4))
        if awal and akhir and akhir >= awal:
            return awal, akhir, cocok.group(0)
    cocok = _RE_TUNGGAL_TANGGAL.search(teks)
    if cocok:
        awal = _buat_tanggal(cocok.group(1), cocok.group(2), cocok.group(3))
        if awal:
            return awal, None, cocok.group(0)
    return None, None, ""


def _jam(jam: str, menit: str) -> str | None:
    nilai_jam, nilai_menit = int(jam), int(menit)
    if nilai_jam > 23 or nilai_menit > 59:
        return None
    return f"{nilai_jam:02d}:{nilai_menit:02d}"


def cari_waktu(teks: str) -> tuple[str | None, str | None]:
    """Kembalikan ``(jam_mulai, jam_selesai)``; selesai None bila "s.d. selesai"."""

    for cocok in _RE_JAM_RENTANG.finditer(teks):
        mulai = _jam(cocok.group(1), cocok.group(2))
        selesai = _jam(cocok.group(3), cocok.group(4))
        if mulai and selesai:
            return mulai, selesai
    cocok = _RE_JAM.search(teks)
    if cocok:
        mulai = _jam(cocok.group(1), cocok.group(2))
        if mulai:
            return mulai, None
    return None, None


def ambil_baris(baris: list[str], label: tuple[str, ...]) -> tuple[str, int]:
    """Ambil isi baris berlabel (``hari : Kamis`` -> ``Kamis``) beserta indeksnya."""

    for lab in label:
        for indeks, teks in enumerate(baris):
            if not teks.lower().startswith(lab.lower()):
                continue
            sisa_mentah = teks[len(lab):]
            if sisa_mentah[:1] not in ("", " ", "\t", ":", "/", ",", ".", "-"):
                continue
            sisa = sisa_mentah.lstrip(" \t:/,.–-")
            if sisa:
                return sisa, indeks
    return "", -1


def baca_pdf(berkas: Path) -> tuple[str, str]:
    """Baca PDF; ``metode`` = ``text-native`` atau ``pindaian``."""

    import fitz

    with fitz.open(str(berkas)) as dokumen:
        teks = "\n".join(halaman.get_text() for halaman in dokumen)
    if len(normalize_whitespace(teks)) > 120:
        return teks, "text-native"
    return "", "pindaian"


def ocr_gambar(berkas: Path, bahasa: str = "ind") -> tuple[str, float]:
    """OCR satu gambar; kembalikan teks + rata-rata keyakinan kata (0..1).

    Citra dinormalkan lebih dulu (grayscale + autocontrast) karena pindaian
    naskah dinas sering memiliki latar tidak rata.
    """

    import pytesseract
    from PIL import Image, ImageOps

    with Image.open(str(berkas)) as gambar:
        siap = ImageOps.autocontrast(gambar.convert("L"))
        data = pytesseract.image_to_data(siap, lang=bahasa, output_type=pytesseract.Output.DICT)

    baris: dict[tuple[int, int, int], list[str]] = {}
    keyakinan: list[float] = []
    for indeks, kata in enumerate(data["text"]):
        if not str(kata).strip():
            continue
        kunci = (data["block_num"][indeks], data["par_num"][indeks], data["line_num"][indeks])
        baris.setdefault(kunci, []).append(str(kata))
        try:
            nilai = float(data["conf"][indeks])
        except (TypeError, ValueError):
            nilai = -1.0
        if nilai >= 0:
            keyakinan.append(nilai)

    teks = "\n".join(" ".join(baris[kunci]) for kunci in sorted(baris))
    if not keyakinan:
        return teks, 0.0
    rata = sum(keyakinan) / len(keyakinan) / 100.0
    return teks, round(min(rata, 1.0), 3)


_RE_KATA_KUNCI_NASKAH = re.compile(
    r"\b(rapat|undangan|penyusunan|pembahasan|penyampaian|evaluasi|koordinasi|laporan|"
    r"fasilitasi|harmonisasi|permohonan|asistensi|sosialisasi|workshop|seminar|rembuk|"
    r"penjaringan|net/konsep|pengelolaan|rancangan|peraturan|kebijakan)\b",
    re.IGNORECASE,
)


def terbaca_sebagai_naskah(nilai: str, minimal_kata: int = 3) -> bool:
    """Gerbang keterbacaan: tolak teks OCR yang tidak berbentuk kalimat naskah.

    Halaman stempel/disposisi yang dipindai sering menghasilkan rangkaian huruf
    acak; teks seperti itu tidak boleh menjadi uraian kegiatan.
    """

    rapi = normalize_whitespace(nilai)
    kata = [k for k in rapi.split() if len(k) >= 4]
    if len(kata) < minimal_kata:
        return False
    return bool(_RE_KATA_KUNCI_NASKAH.search(rapi))


def _skor_halaman(teks: str) -> int:
    """Kepadatan label naskah pada satu halaman OCR (untuk memilih halaman terbaik)."""

    label = len(re.findall(r"(?:hari|tanggal|waktu|pukul|acara|hal|tempat)\s*[.:]", teks, re.I))
    rangka = len(re.findall(r"dalam rangka", teks, re.I))
    return label + 2 * rangka


def ocr_pdf(berkas: Path, maks_halaman: int = 3, dpi: int = 300) -> tuple[str, float]:
    """Rasterisasi halaman awal PDF lalu OCR; dibatasi ``maks_halaman``.

    DPI 300 dipilih karena pindaian 200 DPI kehilangan baris ``hari/tanggal``
    pada naskah dinas (terbukti pada 1034-UND-PUU-2026.pdf).
    """

    import fitz

    potongan: list[str] = []
    nilai: list[float] = []
    with tempfile.TemporaryDirectory(prefix="sikerja_ocr_") as temp:
        with fitz.open(str(berkas)) as dokumen:
            for nomor, halaman in enumerate(dokumen):
                if nomor >= maks_halaman:
                    break
                png = Path(temp) / f"halaman-{nomor + 1}.png"
                halaman.get_pixmap(dpi=dpi).save(str(png))
                teks, konf = ocr_gambar(png)
                potongan.append(teks)
                nilai.append(konf)
    if not nilai:
        return "", 0.0
    # Halaman dengan label naskah terbanyak ditaruh paling depan agar parser
    # membaca suratnya, bukan halaman stempel/disposisi.
    potongan.sort(key=_skor_halaman, reverse=True)
    return "\n".join(potongan), round(sum(nilai) / len(nilai), 3)


def baca_docx(berkas: Path) -> str:
    """Baca paragraf + tabel DOCX menjadi teks baris-per-baris."""

    import docx

    dokumen = docx.Document(str(berkas))
    bagian = [paragraf.text for paragraf in dokumen.paragraphs]
    for tabel in dokumen.tables:
        for baris in tabel.rows:
            bagian.append(" | ".join(sel.text.replace("\n", " ") for sel in baris.cells))
    return "\n".join(bagian)


def baca_spreadsheet(berkas: Path) -> str:
    """Ringkas isi XLSX/XLS (dipakai hanya untuk inventaris, bukan kejadian)."""

    if berkas.suffix.lower() == ".xlsx":
        import openpyxl

        buku = openpyxl.load_workbook(str(berkas), read_only=True, data_only=True)
        baris: list[str] = []
        for nama in buku.sheetnames:
            lembar = buku[nama]
            for indeks, isi in enumerate(lembar.iter_rows(values_only=True)):
                if indeks >= 5:
                    break
                baris.append(f"{nama}: " + " | ".join("" if sel is None else str(sel) for sel in isi))
        buku.close()
        return "\n".join(baris)

    import xlrd

    buku = xlrd.open_workbook(str(berkas))
    baris = []
    for lembar in buku.sheets():
        for indeks in range(min(5, lembar.nrows)):
            nilai = [str(lembar.cell_value(indeks, kolom)) for kolom in range(min(6, lembar.ncols))]
            baris.append(f"{lembar.name}: " + " | ".join(nilai))
    return "\n".join(baris)


def baca_html(berkas: Path) -> str:
    """Ambil teks polos dari HTML tanpa pustaka tambahan."""

    mentah = berkas.read_text(encoding="utf-8", errors="ignore")
    mentah = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", mentah)
    mentah = re.sub(r"(?s)<[^>]+>", " ", mentah)
    import html as modul_html

    return " ".join(modul_html.unescape(mentah).split())


def md5_berkas(berkas: Path, blok: int = 1048576) -> str:
    """Hitung MD5 isi berkas (deteksi duplikat)."""

    sidik = hashlib.md5()
    with berkas.open("rb") as tuas:
        while True:
            potongan = tuas.read(blok)
            if not potongan:
                break
            sidik.update(potongan)
    return sidik.hexdigest()


def _deteksi_jenis(berkas: Path) -> str:
    """Tentukan jenis isi berkas; ekstensi aneh (mis. ``.docx.bak_2026``) tetap dikenali."""

    ekstensi = berkas.suffix.lower().lstrip(".")
    dikenal = {"pdf", "docx", "xlsx", "xls", "html", "htm", "jpg", "jpeg", "png", "pptx"}
    if ekstensi in dikenal:
        return ekstensi
    nama = berkas.name.lower()
    for calon in ("docx", "xlsx", "pptx", "pdf"):
        if f".{calon}" in nama:
            return calon
    try:
        kepala = berkas.open("rb").read(4)
    except OSError:
        return ekstensi
    if kepala.startswith(b"%PDF"):
        return "pdf"
    if kepala.startswith(b"PK"):
        return "zip"
    return ekstensi


def baca_berkas(berkas: Path, pakai_ocr: bool, maks_halaman: int, root: Path | None = None) -> Berkas:
    """Baca satu berkas mentah sesuai jenisnya (dengan OCR bila perlu)."""

    rel = str(berkas.relative_to(root)) if root is not None else berkas.name
    hasil = Berkas(
        path=berkas,
        rel=rel,
        ukuran=berkas.stat().st_size,
        md5=md5_berkas(berkas),
        ekstensi=berkas.suffix.lower().lstrip("."),
    )
    ekstensi = _deteksi_jenis(berkas)
    try:
        if ekstensi == "pdf":
            hasil.teks, hasil.metode = baca_pdf(berkas)
            if not hasil.teks and pakai_ocr:
                hasil.teks, hasil.confidence = ocr_pdf(berkas, maks_halaman=maks_halaman)
                hasil.metode = "ocr"
        elif ekstensi == "docx":
            hasil.teks, hasil.metode = baca_docx(berkas), "text-native"
        elif ekstensi in ("xlsx", "xls"):
            hasil.teks, hasil.metode = baca_spreadsheet(berkas), "spreadsheet"
        elif ekstensi in ("html", "htm"):
            hasil.teks, hasil.metode = baca_html(berkas), "text-native"
        elif ekstensi in ("jpg", "jpeg", "png"):
            if pakai_ocr:
                hasil.teks, hasil.confidence = ocr_gambar(berkas)
                hasil.metode = "ocr"
            else:
                hasil.metode = "belum-ocr"
        else:
            hasil.metode = "tidak-didukung"
    except Exception as galat:  # noqa: BLE001 - dicatat, bukan ditelan
        hasil.galat = f"{type(galat).__name__}: {galat}"
    return hasil


def _baris_rapi(teks: str) -> list[str]:
    return [baris for baris in (normalize_whitespace(item) for item in teks.splitlines()) if baris]


def _kalimat_sekitar(teks: str, posisi: int, lebar: int = 360) -> str:
    """Ambil satu kalimat utuh yang memuat ``posisi`` (tanpa memotong kata)."""

    awal = teks.rfind(". ", 0, posisi)
    awal = 0 if awal < 0 else awal + 2
    akhir = teks.find(". ", posisi)
    akhir = len(teks) if akhir < 0 else akhir + 1
    return teks[awal: min(akhir, awal + lebar)].strip()


_EKOR_LABEL = (
    r"(?=\s(?:hari\s*[/,]?\s*tanggal|tanggal|waktu|pukul|tempat|media|lokasi|acara|agenda|"
    r"nomor|sifat|lampiran|hal|pemimpin\s+rapat|catatan)\s*[:.]|$)"
)
_RE_LABEL_TANGGAL = re.compile(
    r"(?:hari\s*[/,]?\s*tanggal|tanggal)\s*[:.]?\s*(?:[A-Za-z]{3,}\s*,?\s*)?"
    r"(\d{1,2})\s*(?:s\.?\s*d\.?\s*)?(\d{1,2})?\s+([A-Za-z]+)\s*,?\s*(20\d{2})",
    re.IGNORECASE,
)
_RE_LABEL_ACARA = re.compile(r"\b(?:acara|agenda)\s*:(.{5,220})", re.IGNORECASE | re.DOTALL)
_RE_LABEL_HAL = re.compile(r"\bHal\s*:(.{3,220})", re.IGNORECASE | re.DOTALL)
_RE_LABEL_TEMPAT = re.compile(r"\b(?:tempat|media|lokasi)\s*:(.{3,180})", re.IGNORECASE | re.DOTALL)
_RE_HARI_LABEL = re.compile(
    r"\bhari\b(?:[\s/,.:]*tanggal)?[\s/,.:]{0,6}(senin|selasa|rabu|kamis|jumat|sabtu|minggu)",
    re.IGNORECASE,
)
_RE_ADA_WAKTU = re.compile(r"\b(?:waktu|pukul)\s*[:.]", re.IGNORECASE)
_RE_WAKTU_KHUSUS = re.compile(r"\bwaktu\s*[:.]?\s*(?:pukul\s*)?(.{0,90})", re.I | re.S)
_RE_PUKUL_KHUSUS = re.compile(r"\bpukul\s*[:.]?\s*(?:pukul\s*)?(.{0,90})", re.I | re.S)

HARI = {
    "senin": 0,
    "selasa": 1,
    "rabu": 2,
    "kamis": 3,
    "jumat": 4,
    "sabtu": 5,
    "minggu": 6,
}


_RE_POTONG_LABEL = re.compile(
    r"\s(?:media|tempat|pemimpin\s+rapat|nomor|sifat|lampiran|hal|catatan|waktu|pukul|"
    r"hari(?:\s*[/,]\s*tanggal)?|acara|agenda|tautan(?:\s+[A-Za-z]+)?|meeting\s*id|passcode|"
    r"password|link)\s*:",
    re.IGNORECASE,
)
_RE_AKHIR_KALIMAT = re.compile(
    r"\s(?:Sehubungan\s+dengan|Mengingat|Demikian|Atas\s+kehadiran|Atas\s+perhatian|"
    r"Untuk\s+informasi|Apabila|Yth\.?|Kami\s+(?:sangat\s+)?mengharapkan|Bapak/Ibu|"
    r"dalam\s+pertemuan\s+ini|Adapun|Selanjutnya|Oleh\s+karena\s+itu|Hormat\s+kami)\b",
    re.IGNORECASE,
)
_SINGKATAN_BULAN = {
    "jan": "Januari",
    "feb": "Februari",
    "mar": "Maret",
    "apr": "April",
    "jun": "Juni",
    "jul": "Juli",
    "agu": "Agustus",
    "agt": "Agustus",
    "ags": "Agustus",
    "sep": "September",
    "sept": "September",
    "okt": "Oktober",
    "nov": "November",
    "nop": "November",
    "des": "Desember",
}
_RE_SINGKATAN_BULAN = re.compile(
    r"\b(?:jan|feb|mar|apr|jun|jul|agu|agt|ags|sep|sept|okt|nov|nop|des)\b", re.IGNORECASE
)


def normalisasi_singkatan_bulan(teks: str) -> str:
    """Ubah ``19 Nop 26``/``25 Nov 2026`` menjadi nama bulan penuh (khusus OCR)."""

    teks = re.sub(r"\bNopember\b", "November", teks, flags=re.IGNORECASE)
    return _RE_SINGKATAN_BULAN.sub(
        lambda cocok: _SINGKATAN_BULAN.get(cocok.group(0).lower(), cocok.group(0)), teks
    )


_RE_PENYELENGGARA = re.compile(
    r"(DIREKTORAT JENDERAL [A-Z][A-Z ]{3,60}|SEKRETARIAT JENDERAL|SEKRETARIAT DIREKTORAT JENDERAL|"
    r"BIRO [A-Z][A-Z ]{3,40}|INSPEKTORAT JENDERAL)",
)
_RE_SUBSTANSI = re.compile(
    r"(?:Dalam rangka|Sehubungan dengan|Menindaklanjuti)\b", re.IGNORECASE
)
_RE_SUBSTANSI_STOP = re.compile(
    r"\b(?:Demikian|Atas\s+perhatian|Kami|Bapak/Ibu|Mengingat|Sehubungan\s+dengan|"
    r"Adapun|Selanjutnya|Oleh\s+karena\s+itu|Apabila|Yth)\b",
    re.IGNORECASE,
)
_KATA_GANTUNG = {
    "dan",
    "atau",
    "dalam",
    "ke",
    "dari",
    "untuk",
    "yang",
    "pada",
    "dengan",
    "serta",
    "di",
    "sebagai",
    "terhadap",
    "bagi",
    "oleh",
    "antara",
}


def cari_penyelenggara(teks: str) -> str:
    """Ambil nama unit pengirim dari kop surat (mis. 'DIREKTORAT JENDERAL BINA KEUANGAN DAERAH')."""

    cocok = _RE_PENYELENGGARA.search(teks[:900].upper())
    if not cocok:
        return ""
    return " ".join(kata.capitalize() if kata.isupper() and len(kata) > 3 else kata
                    for kata in cocok.group(1).split())


def potong_rapi(teks: str, batas: int = 300) -> str:
    """Potong teks pada batas kata/koma terdekat agar tidak terputus di tengah frasa."""

    rapi = teks.strip()
    if len(rapi) <= batas:
        return rapi
    potong = rapi[:batas]
    koma = potong.rfind(",")
    if koma >= int(batas * 0.6):
        return potong[:koma].rstrip(" ,;:")
    return potong.rsplit(" ", 1)[0].rstrip(" ,;:")


def cari_substansi(teks: str) -> str:
    """Ambil satu klausa substansi (tujuan/konteks kegiatan) apa adanya.

    Klausa berhenti pada akhir kalimat atau pada penanda kalimat berikutnya
    (mis. "Kami sangat mengharapkan…"), lalu dipotong pada batas kata/koma
    dan ekor kata gantung dibuang agar tidak terputus di tengah frasa.
    """

    rapi = normalize_whitespace(teks)
    awal = None
    for cocok in _RE_SUBSTANSI.finditer(rapi):
        awal = cocok.start()
        break
    if awal is None:
        return ""

    sisa = rapi[awal:]
    akhir = len(sisa)
    titik = sisa.find(".")
    if 0 < titik < akhir:
        akhir = titik
    henti = _RE_SUBSTANSI_STOP.search(sisa[3:])
    if henti:
        akhir = min(akhir, 3 + henti.start())

    klausa = potong_rapi(sisa[:akhir].strip(" ,;:"))
    kata = klausa.split()
    while kata and kata[-1].lower().strip(",.;:") in _KATA_GANTUNG:
        kata.pop()
    klausa = " ".join(kata).rstrip(" ,;:")
    if len(klausa) < 30:
        return ""
    return klausa


def _potong_label(nilai: str) -> str:
    """Buang sisa label/kalimat setelah nilai (jaring pengaman terakhir)."""

    rapi = normalize_whitespace(nilai)
    for pola in (_RE_POTONG_LABEL, _RE_AKHIR_KALIMAT):
        cocok = pola.search(rapi)
        if cocok:
            rapi = rapi[: cocok.start()]
    return rapi.strip(" .;:-,)")


def cari_tanggal_berlabel(teks: str) -> tuple[date | None, date | None, str, str]:
    """Pilih tanggal *acara* (bukan referensi naratif) memakai skor konteks.

    Skor: +3 bila didahului label ``hari``, +2 bila hari cocok dengan kalender,
    +2 bila diikuti label ``waktu``, -2 bila berbentuk frasa referensi
    ``pada tanggal ...``, -3 bila nama hari bertentangan dengan tanggal.
    """

    kandidat: list[tuple[int, int, date, date | None, str]] = []
    teks = normalisasi_singkatan_bulan(teks)
    for cocok in _RE_LABEL_TANGGAL.finditer(teks):
        awal = _buat_tanggal(cocok.group(1), cocok.group(3), cocok.group(4))
        if awal is None:
            continue
        akhir = (
            _buat_tanggal(cocok.group(2), cocok.group(3), cocok.group(4))
            if cocok.group(2)
            else None
        )
        if akhir is not None and akhir < awal:
            akhir = None

        skor = 0
        if ":" in cocok.group(0):
            skor += 2
        hari = _RE_HARI_LABEL.search(teks[max(0, cocok.start() - 40): cocok.start() + 12])
        if hari:
            skor += 3
            skor += 2 if awal.weekday() == HARI[hari.group(1).lower()] else -3
        if _RE_ADA_WAKTU.search(teks[cocok.end(): cocok.end() + 220]):
            skor += 2
        if _RE_ADA_WAKTU.search(teks[max(0, cocok.start() - 220): cocok.start()]):
            skor += 1
        kandidat.append((skor, cocok.start(), awal, akhir, cocok.group(0)))

    if not kandidat:
        return None, None, "", ""
    skor, posisi, awal, akhir, potongan = max(kandidat, key=lambda item: (item[0], item[1]))
    return awal, akhir, potongan, f"teks ! posisi {posisi} (skor {skor})"


def cari_waktu_berlabel(teks: str) -> tuple[str | None, str | None]:
    """Label ``waktu`` diprioritaskan; ``pukul`` hanya dipakai bila tidak ada."""

    for pola in (_RE_WAKTU_KHUSUS, _RE_PUKUL_KHUSUS):
        for cocok in pola.finditer(teks):
            mulai, selesai = cari_waktu(cocok.group(1))
            if mulai:
                return mulai, selesai
    return None, None


def label_pertama(pola: re.Pattern, teks: str, minimal: int = 4, maksimal: int = 160) -> str:
    """Nilai label pertama yang memadai; dipotong di akhir kalimat bila kepanjangan."""

    for cocok in pola.finditer(teks):
        nilai = _potong_label(cocok.group(1))
        if len(nilai) > maksimal:
            kalimat = re.split(r"\.\s", nilai)[0]
            nilai = kalimat if len(kalimat) >= minimal else nilai[:maksimal]
        if len(nilai) >= minimal:
            return nilai
    return ""


def konflik_hari(teks: str, tanggal: date | None) -> str:
    """Deteksi label hari yang tidak cocok dengan kalender (mis. Kamis vs Rabu)."""

    if tanggal is None:
        return ""
    for cocok in _RE_HARI_LABEL.finditer(teks):
        nama = cocok.group(1).lower()
        if tanggal.weekday() != HARI[nama]:
            return f"KONFLIK_HARI: label '{nama}' vs kalender '{tanggal.strftime('%A')}'"
    return ""


def _nomor_dari(teks: str) -> str:
    """Ambil nomor surat; ekor label yang menempel (``Bangdatanggal``) dibuang."""

    cocok = _RE_NOMOR.search(normalize_whitespace(teks))
    if not cocok:
        return ""
    nomor = re.sub(r"(tanggal|sifat|lampiran|hal|yth)$", "", cocok.group(1), flags=re.IGNORECASE)
    return nomor.rstrip("/")


def kejadian_undangan(berkas: Berkas) -> Kejadian | None:
    """Baca ``hari/tanggal``, ``waktu``, ``acara`` dari surat undangan."""

    rapi = normalize_whitespace(berkas.teks)
    awal, akhir, potongan, lokasi = cari_tanggal_berlabel(rapi)
    if awal is None:
        baris = _baris_rapi(berkas.teks)
        isi_tanggal, indeks = ambil_baris(baris, LABEL_TANGGAL)
        if isi_tanggal:
            awal, akhir, potongan = cari_tanggal(isi_tanggal)
            if awal is not None and 0 <= indeks < len(baris):
                lokasi, potongan = f"teks ! baris {indeks + 1}", baris[indeks]
    if awal is None:
        return None

    mulai, selesai = cari_waktu_berlabel(rapi)
    isi_acara = label_pertama(_RE_LABEL_ACARA, rapi, minimal=8)
    if not layak_kegiatan(isi_acara, minimal=20, dari_label=True):
        isi_acara = label_pertama(_RE_LABEL_HAL, rapi, minimal=20)
    tempat = label_pertama(_RE_LABEL_TEMPAT, rapi, minimal=3)

    catatan: list[str] = []
    if tempat:
        catatan.append(f"tempat: {tempat[:120]}")
    konflik = konflik_hari(rapi, awal)
    if konflik:
        catatan.append(konflik)
    kegiatan = kegiatan_undangan(berkas.teks, isi_acara)
    if kegiatan and not terbaca_sebagai_naskah(kegiatan):
        catatan.append("KEGIATAN_TIDAK_TERBACA (teks OCR tidak berbentuk naskah)")
        kegiatan = ""
    if not kegiatan:
        catatan.append("KEGIATAN_TIDAK_TERBACA (tidak ada baris acara/hal)")

    substansi = cari_substansi(rapi)
    if substansi and kegiatan and substansi.lower()[:40] in kegiatan.lower():
        substansi = ""

    return Kejadian(
        tanggal=awal,
        tanggal_akhir=akhir,
        jam_mulai=mulai,
        jam_selesai=selesai,
        kegiatan=kegiatan,
        kategori=UNDANGAN,
        nomor_surat=_nomor_dari(berkas.teks),
        penyelenggara=cari_penyelenggara(berkas.teks),
        substansi=substansi,
        sumber=Sumber(berkas.rel, lokasi or "teks ! awal", potongan[:240], berkas.confidence),
        multi_hari=akhir is not None,
        catatan=catatan,
    )


def kejadian_laporan(berkas: Berkas) -> Kejadian | None:
    """Baca kalimat pelaksanaan pada nota dinas laporan rapat."""

    teks = normalize_whitespace(berkas.teks)
    objek = _RE_OBJEK_KEGIATAN.search(teks)
    cocok = _RE_PELAKSANAAN.search(teks)
    if cocok:
        awal = _buat_tanggal(cocok.group(2), cocok.group(3), cocok.group(4))
        if awal:
            kegiatan = _potong_label(objek.group(1)) if objek else _kalimat_sekitar(teks, cocok.start())
            return Kejadian(
                tanggal=awal,
                tanggal_akhir=None,
                jam_mulai=_jam(cocok.group(5), cocok.group(6)),
                jam_selesai=None,
                kegiatan=kegiatan,
                kategori=LAPORAN_RAPAT,
                nomor_surat=_nomor_dari(berkas.teks),
                sumber=Sumber(berkas.rel, "teks ! kalimat pelaksanaan", kegiatan[:240], berkas.confidence),
                catatan=["jam selesai tertulis 's.d. selesai' (tidak ada angka)"],
            )

    multi = _RE_MULTI_HARI.search(teks)
    if multi:
        awal = _buat_tanggal(multi.group(1), multi.group(3), multi.group(4))
        akhir = _buat_tanggal(multi.group(2), multi.group(3), multi.group(4))
        if awal and akhir:
            kegiatan = _potong_label(objek.group(1)) if objek else _kalimat_sekitar(teks, multi.start())
            return Kejadian(
                tanggal=awal,
                tanggal_akhir=akhir,
                jam_mulai=None,
                jam_selesai=None,
                kegiatan=kegiatan,
                kategori=LAPORAN_RAPAT,
                nomor_surat=_nomor_dari(berkas.teks),
                sumber=Sumber(berkas.rel, "teks ! kalimat pelaksanaan", kegiatan[:240], berkas.confidence),
                multi_hari=True,
                catatan=["kegiatan dua hari tanpa jam pada sumber"],
            )
    return None


def kejadian_surat(berkas: Berkas) -> Kejadian | None:
    """Surat dinas / foto surat bertanda tangan: tanggal ada, jam tidak ada."""

    rapi = normalize_whitespace(berkas.teks)
    if len(rapi) < 40:
        return None

    awal = akhir = None
    potongan = ""
    lokasi = "teks ! tanggal surat"
    isi_tanggal, indeks = ambil_baris(_baris_rapi(berkas.teks), ("Tanggal",))
    if isi_tanggal:
        awal, akhir, potongan = cari_tanggal(isi_tanggal)
        if awal is not None:
            lokasi = f"teks ! baris {indeks + 1}"
    if awal is None:
        awal, akhir, potongan, _ = cari_tanggal_berlabel(rapi)
    if awal is None:
        awal, akhir, potongan = cari_tanggal(rapi)
    if awal is None:
        return None

    cocok_hal = _RE_LABEL_HAL.search(rapi)
    kegiatan = _potong_label(cocok_hal.group(1)) if cocok_hal else ""
    if not layak_kegiatan(kegiatan, minimal=12, dari_label=True) or not terbaca_sebagai_naskah(
        kegiatan
    ):
        kegiatan = ""
    catatan = ["tanggal = tanggal surat; jam pelaksanaan tidak tercantum"]
    if not kegiatan:
        catatan.append("KEGIATAN_TIDAK_TERBACA (hanya kop/paraf yang terbaca)")
    return Kejadian(
        tanggal=awal,
        tanggal_akhir=akhir,
        jam_mulai=None,
        jam_selesai=None,
        kegiatan=kegiatan,
        kategori=SURAT,
        nomor_surat=_nomor_dari(berkas.teks),
        sumber=Sumber(berkas.rel, lokasi, (potongan or rapi[:120])[:240], berkas.confidence),
        catatan=catatan,
    )


def tampak_seperti_surat(teks: str) -> bool:
    """Heuristik konservatif: hanya dokumen berkop surat dinas yang dianggap surat."""

    rapi = normalize_whitespace(teks)
    penanda = ("Yth.", "Yth", "Sifat", "Hal :", "Hal:")
    return bool(_RE_NOMOR.search(rapi)) and sum(1 for item in penanda if item in rapi) >= 2


def klasifikasi(berkas: Berkas) -> str:
    """Tentukan kategori dokumen dari isinya (bukan dari nama berkas)."""

    teks = normalize_whitespace(berkas.teks)
    if not teks:
        return BAHAN
    if _RE_PELAKSANAAN.search(teks) or _RE_MULTI_HARI.search(teks):
        return LAPORAN_RAPAT
    awal, _, _, _ = cari_tanggal_berlabel(teks)
    mulai, _ = cari_waktu_berlabel(teks)
    ada_hari = re.search(
        r"\bhari\s*[:/]?\s*(senin|selasa|rabu|kamis|jumat|sabtu|minggu)", teks, re.IGNORECASE
    )
    if awal is not None and (mulai is not None or ada_hari):
        return UNDANGAN
    if tampak_seperti_surat(teks):
        return SURAT
    return BAHAN


_KOP_PENANDA = (
    "telepon",
    "faksimile",
    "laman",
    "jalan ",
    "pos-el",
    "www.",
    "@kemendagri",
    "http",
    "nomor :",
    "sifat :",
    "lampiran :",
    "pimpinan rapat",
    "meeting id",
    "kode sandi",
    "no. surat",
    "passcode",
)
_KOP_PREFIKS = ("KEMENTERIAN ", "REPUBLIK INDONESIA", "DIREKTORAT JENDERAL", "SEKRETARIAT JENDERAL")


_RE_FRASA_RANGKA = re.compile(r"\bDalam rangka\b[^.]{10,260}", re.IGNORECASE)


def layak_kegiatan(nilai: str, minimal: int = 12, dari_label: bool = False) -> bool:
    """Saring nilai yang bukan judul kegiatan (kop surat, metadata, URL, daftar peserta).

    ``dari_label`` = nilai diambil langsung dari label ``acara``/``hal`` (verbatim),
    sehingga huruf kecil di awal ("acara : rapat koordinasi …") tetap diterima.
    """

    rapi = nilai.strip()
    if len(rapi) < minimal:
        return False
    if not dari_label and rapi[:1].islower() and not re.match(
        r"(dalam|untuk|pada|sebagai|berkaitan)\b", rapi, re.IGNORECASE
    ):
        return False
    if rapi.upper().startswith(_KOP_PREFIKS):
        return False
    kata_pertama = rapi.split()[0]
    if len(kata_pertama) >= 5 and kata_pertama.isupper():
        return False
    rendah = rapi.lower()
    if any(penanda in rendah for penanda in _KOP_PENANDA):
        return False
    return not re.match(r"^(kepala|direktur|sekretaris|deputi|asisten)\b", rendah)


def kegiatan_undangan(teks: str, isi_acara: str) -> str:
    """Pakai baris acara; bila tidak ada, ambil frasa "Dalam rangka ..." apa adanya."""

    if layak_kegiatan(isi_acara, minimal=20, dari_label=True):
        return isi_acara
    rapi = normalize_whitespace(teks)
    for cocok in _RE_FRASA_RANGKA.finditer(rapi):
        frasa = _potong_label(cocok.group(0))
        if layak_kegiatan(frasa, minimal=25):
            return frasa
    for cocok in re.finditer(r"\b(rapat|pembahasan|harmonisasi)\b", rapi, re.IGNORECASE):
        kalimat = _kalimat_sekitar(rapi, cocok.start(), lebar=320)
        if layak_kegiatan(kalimat, minimal=30) and "Yth" not in kalimat:
            return kalimat
    return ""


def peta_skp(kegiatan: str, opsi: list[Option], min_score: float) -> tuple[str | None, float, str]:
    """Petakan kegiatan ke opsi kanonik; gagal = (None, skor terbaik, rincian)."""

    if not kegiatan:
        return None, 0.0, "kegiatan kosong"
    try:
        hasil = choose_option(kegiatan, opsi, min_score=min_score)
        return hasil.text, round(hasil.score, 4), ""
    except UnmappedTaskError as galat:
        rincian = "; ".join(f"{teks[:55]} ({skor:.2f})" for teks, skor in galat.candidates)
        return None, round(galat.best_score, 4), rincian


def tentukan_status(kejadian: Kejadian, kanonik: str | None) -> tuple[str, list[str]]:
    """Hitung status + seluruh alasan penghalang (tidak ada yang disembunyikan)."""

    alasan: list[str] = []
    if kejadian.sumber.confidence < AMBANG_CONFIDENCE:
        alasan.append("CONFIDENCE_RENDAH")
    if not kejadian.kegiatan:
        alasan.append("KEGIATAN_KOSONG")
    if not kejadian.jam_mulai:
        alasan.append("TANPA_JAM")
    if kanonik is None:
        alasan.append("SKP_TIDAK_COCOK")
    if kejadian.multi_hari:
        alasan.append("MULTI_HARI")

    if "CONFIDENCE_RENDAH" in alasan or "KEGIATAN_KOSONG" in alasan or "MULTI_HARI" in alasan:
        return "PERLU_REVIEW", alasan
    if "TANPA_JAM" in alasan:
        return "PERLU_JAM", alasan
    if "SKP_TIDAK_COCOK" in alasan:
        return "PERLU_SKP", alasan
    return "SIAP", alasan


def _nama_dasar(nama: str) -> str:
    """Nama berkas tanpa ekstensi/salinan (``x.docx.bak_2026`` -> ``x``)."""

    dasar = re.sub(r"\.bak_\d+$", "", nama, flags=re.IGNORECASE)
    dasar = re.sub(r"\.[A-Za-z0-9]+$", "", dasar)
    return normalize_whitespace(dasar).lower()


def kunci_duplikat(kejadian: Kejadian) -> list[str]:
    """Kunci duplikat: slot, nomor surat + tanggal, dan nama dasar berkas."""

    kegiatan = normalize_whitespace(kejadian.kegiatan).lower()[:60]
    kunci = [
        f"slot|{kejadian.tanggal}|{kejadian.jam_mulai}|{kegiatan}",
        f"nama|{_nama_dasar(kejadian.sumber.file)}",
    ]
    if kejadian.nomor_surat:
        kunci.append(f"nomor|{kejadian.nomor_surat.lower()}|{kejadian.tanggal}")
    return kunci


def rentang_bulan(periode: str) -> tuple[date, date]:
    """Ubah ``"November 2026"`` menjadi (awal, akhir) bulan."""

    cocok = re.search(r"([A-Za-z]+)\s+(20\d{2})", periode)
    if not cocok or cocok.group(1).lower() not in BULAN:
        raise SystemExit(f"periode tidak dikenali: {periode!r} (contoh: 'November 2026')")
    bulan = BULAN[cocok.group(1).lower()]
    tahun = int(cocok.group(2))
    awal = date(tahun, bulan, 1)
    berikutnya = date(tahun + (bulan == 12), (bulan % 12) + 1, 1)
    return awal, date.fromordinal(berikutnya.toordinal() - 1)


def usulan_skp(kegiatan: str, opsi: list[Option]) -> str:
    """Usulan deterministik (belum disetujui) berdasarkan kata kunci kegiatan."""

    teks = normalize_whitespace(kegiatan).lower()
    if re.search(r"undangan|surat masuk|agenda", teks):
        pilihan = 0
    elif re.search(r"laporan|rekap|evaluasi", teks):
        pilihan = 1
    elif re.search(r"rapat|pembahasan|koordinasi|harmonisasi|workshop|seminar", teks):
        pilihan = 2
    else:
        pilihan = 6
    return opsi[pilihan].text


def _kutipan_ringkas(teks: str, lebar: int = 160) -> str:
    rapi = normalize_whitespace(teks)
    return rapi[:lebar] if rapi else "(tanpa teks terbaca)"


def bangun_index(
    folder: Path,
    periode: str,
    pakai_ocr: bool,
    maks_halaman: int,
    min_score: float,
    peta: dict[str, str],
    rekursif: bool = False,
) -> dict:
    """Rakit index kejadian lengkap dengan provenance, status, dan pembuangan."""

    opsi = opsi_kanonik()
    teks_kanonik = {item.text for item in opsi}
    for kategori, teks in peta.items():
        if teks not in teks_kanonik:
            raise SystemExit(f"peta SKP untuk {kategori!r} bukan opsi kanonik: {teks!r}")

    awal_bulan, akhir_bulan = rentang_bulan(periode)
    sumber_iter = folder.rglob("*") if rekursif else folder.iterdir()
    daftar = sorted(
        (
            item
            for item in sumber_iter
            if item.is_file() and not item.name.startswith(".") and item.name.lower() != "desktop.ini"
        ),
        key=lambda p: str(p).lower(),
    )
    root_rel = folder if rekursif else None
    dibaca = [baca_berkas(item, pakai_ocr, maks_halaman, root=root_rel) for item in daftar]

    per_ekstensi: dict[str, int] = {}
    for berkas in dibaca:
        kunci = berkas.ekstensi or "tanpa-ekstensi"
        per_ekstensi[kunci] = per_ekstensi.get(kunci, 0) + 1

    dibuang: list[dict] = []
    unik: list[Berkas] = []
    pemilik_md5: dict[str, Berkas] = {}
    for berkas in dibaca:
        kembar = pemilik_md5.get(berkas.md5)
        if kembar is not None:
            dibuang.append(
                {
                    "file": berkas.rel,
                    "alasan": "DUPLIKAT",
                    "kutipan": f"MD5 {berkas.md5}",
                    "catatan": f"identik dengan {kembar.rel}",
                }
            )
            continue
        pemilik_md5[berkas.md5] = berkas
        unik.append(berkas)

    kandidat: list[Kejadian] = []
    for berkas in unik:
        if berkas.galat:
            dibuang.append(
                {
                    "file": berkas.rel,
                    "alasan": "TANPA_KEGIATAN",
                    "kutipan": _kutipan_ringkas(berkas.teks),
                    "catatan": f"gagal dibaca: {berkas.galat}",
                }
            )
            continue

        kategori = klasifikasi(berkas)
        if kategori == BAHAN and not berkas.teks.strip():
            dibuang.append(
                {
                    "file": berkas.rel,
                    "alasan": "TANPA_TANGGAL",
                    "kutipan": "(tanpa teks terbaca)",
                    "catatan": f"metode={berkas.metode}; confidence={berkas.confidence}",
                }
            )
            continue
        if kategori == BAHAN:
            dibuang.append(
                {
                    "file": berkas.rel,
                    "alasan": "TANPA_KEGIATAN",
                    "kutipan": _kutipan_ringkas(berkas.teks),
                    "catatan": f"bahan/draf ({berkas.metode}); bukan kejadian laporan",
                }
            )
            continue

        if kategori == UNDANGAN:
            kejadian = kejadian_undangan(berkas)
            if kejadian is not None:
                kejadian.kegiatan = kegiatan_undangan(berkas.teks, kejadian.kegiatan)
        elif kategori == LAPORAN_RAPAT:
            kejadian = kejadian_laporan(berkas)
        else:
            kejadian = kejadian_surat(berkas)

        if kejadian is None:
            alasan = "TANPA_TANGGAL" if berkas.teks.strip() else "TANPA_KEGIATAN"
            dibuang.append(
                {
                    "file": berkas.rel,
                    "alasan": alasan,
                    "kutipan": _kutipan_ringkas(berkas.teks),
                    "catatan": f"metode={berkas.metode}; confidence={berkas.confidence}",
                }
            )
            continue
        kandidat.append(kejadian)

    urut_prioritas = sorted(
        kandidat, key=lambda k: (-k.sumber.confidence, len(k.sumber.file), k.sumber.file.lower())
    )
    primair: dict[str, Kejadian] = {}
    dipakai: list[Kejadian] = []
    for kejadian in urut_prioritas:
        kunci_list = kunci_duplikat(kejadian)
        kembar = next((primair[kunci] for kunci in kunci_list if kunci in primair), None)
        if kembar is not None:
            dibuang.append(
                {
                    "file": kejadian.sumber.file,
                    "alasan": "DUPLIKAT",
                    "kutipan": kejadian.sumber.kutipan,
                    "catatan": f"kejadian sama dengan {kembar.sumber.file}",
                }
            )
            continue
        for kunci in kunci_list:
            primair[kunci] = kejadian
        dipakai.append(kejadian)

    dalam_periode: list[Kejadian] = []
    di_luar_periode: list[dict] = []
    for kejadian in dipakai:
        if kejadian.tanggal is None or not (awal_bulan <= kejadian.tanggal <= akhir_bulan):
            di_luar_periode.append(
                {
                    "file": kejadian.sumber.file,
                    "tanggal": kejadian.tanggal.isoformat() if kejadian.tanggal else None,
                    "kegiatan": kejadian.kegiatan[:160],
                    "kutipan": kejadian.sumber.kutipan,
                    "catatan": "tanggal kejadian di luar periode " + periode,
                }
            )
            continue
        dalam_periode.append(kejadian)

    dalam_periode.sort(key=lambda k: (k.tanggal or date.max, k.jam_mulai or "99:99"))

    events: list[dict] = []
    hitung_status: dict[str, int] = {}
    for nomor, kejadian in enumerate(dalam_periode, start=1):
        kanonik = peta.get(kejadian.kategori)
        if kanonik:
            skor, rincian = 1.0, "dipetakan lewat peta-kategori yang disetujui"
        else:
            kanonik, skor, rincian = peta_skp(kejadian.kegiatan, opsi, min_score)

        status, alasan = tentukan_status(kejadian, kanonik)
        hitung_status[status] = hitung_status.get(status, 0) + 1

        catatan = list(kejadian.catatan)
        if kejadian.nomor_surat:
            catatan.append(f"nomor: {kejadian.nomor_surat}")
        if kejadian.multi_hari and kejadian.tanggal_akhir:
            catatan.append(f"MULTI_HARI {kejadian.tanggal} s.d. {kejadian.tanggal_akhir}")
        if rincian:
            catatan.append(f"kandidat SKP: {rincian}")
        if kanonik is None:
            catatan.append(f"USULAN_SKP (belum disetujui): {usulan_skp(kejadian.kegiatan, opsi)}")

        events.append(
            {
                "id": f"EV-{nomor:04d}",
                "tanggal": kejadian.tanggal.isoformat() if kejadian.tanggal else None,
                "jam_mulai": kejadian.jam_mulai,
                "jam_selesai": kejadian.jam_selesai,
                "kegiatan": kejadian.kegiatan,
                "uraian_tugas_kandidat": None,
                "uraian_tugas_kanonik": kanonik,
                "skp_score": skor,
                "keterangan_perbaikan": kejadian.keterangan_perbaikan,
                "sumber": [kejadian.sumber.as_dict()],
                "status": status,
                "catatan": "; ".join(catatan),
                "alasan_status": alasan,
                "kategori": kejadian.kategori,
                "nomor_surat": kejadian.nomor_surat,
                "penyelenggara": kejadian.penyelenggara,
                "substansi": kejadian.substansi,
            }
        )

    return {
        "periode": periode,
        "dibuat": datetime.now(WIB).isoformat(timespec="seconds"),
        "sumber_folder": str(folder),
        "ringkasan": {
            "berkas_total": len(dibaca),
            "per_ekstensi": dict(sorted(per_ekstensi.items())),
            "kejadian": len(events),
            "per_status": dict(sorted(hitung_status.items())),
            "dibuang": len(dibuang),
            "di_luar_periode": len(di_luar_periode),
            "confidence_rendah": sum(1 for e in events if e["sumber"][0]["confidence"] < AMBANG_CONFIDENCE),
            "berkas_dibaca_ocr": sum(1 for b in dibaca if b.metode == "ocr"),
        },
        "events": events,
        "dibuang": dibuang,
        "di_luar_periode": di_luar_periode,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Bangun index kejadian laporan SIKERJA dari berkas mentah")
    parser.add_argument("--sumber", required=True, help="Folder berkas mentah (read-only)")
    parser.add_argument("--periode", default="November 2026", help="Periode target, mis. 'November 2026'")
    parser.add_argument("--keluaran", default="", help="Path index.json (bawaan: storage/sikerja/source/<slug>-raw/)")
    parser.add_argument("--tanpa-ocr", action="store_true", help="Jangan panggil OCR (hanya teks native)")
    parser.add_argument(
        "--maks-halaman-ocr", type=int, default=3, help="Batas halaman PDF yang di-OCR (bawaan 3)"
    )
    parser.add_argument("--skp-min-score", type=float, default=DEFAULT_MIN_SCORE, help="Ambang SKP (0-1)")
    parser.add_argument("--peta-skp", default="", help="JSON {'kategori': 'teks opsi kanonik'} yang sudah disetujui")
    parser.add_argument("--rekursif", action="store_true", help="Telusuri subdirektori di dalam folder sumber")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    folder = Path(args.sumber).expanduser()
    if not folder.is_dir():
        raise SystemExit(f"folder sumber tidak ditemukan: {folder}")

    peta: dict[str, str] = {}
    if args.peta_skp:
        peta = json.loads(Path(args.peta_skp).read_text(encoding="utf-8"))

    slug = re.sub(r"[^a-z0-9]+", "-", args.periode.lower()).strip("-")
    keluaran = (
        Path(args.keluaran)
        if args.keluaran
        else REPO_ROOT / "storage" / "sikerja" / "source" / f"{slug}-raw" / "index.json"
    )

    index = bangun_index(
        folder=folder,
        periode=args.periode,
        pakai_ocr=not args.tanpa_ocr,
        maks_halaman=args.maks_halaman_ocr,
        min_score=args.skp_min_score,
        peta=peta,
        rekursif=args.rekursif,
    )

    keluaran.parent.mkdir(parents=True, exist_ok=True)
    sementara = keluaran.with_suffix(".json.tmp")
    sementara.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    sementara.replace(keluaran)

    print(json.dumps(index["ringkasan"], ensure_ascii=False, indent=2))
    print(f"Index     : {keluaran}")
    print(f"Kejadian  : {len(index['events'])} | dibuang: {len(index['dibuang'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
