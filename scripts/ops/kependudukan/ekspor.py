"""Ekspor registri kependudukan ke XLSX terstruktur.

Kunci utama sheet `Penduduk` adalah **Nama Penduduk** (unik). Sheet lain memakai
kunci alaminya: `Kartu Keluarga` per nomor KK, `KTP` per NIK.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from . import db, mutu, teks
from .konsolidasi import urai_nik, urai_nomor_kk

DIREKTORI_EKSPOR = db.DIREKTORI_DATA / "ekspor"
JALUR_XLSX = DIREKTORI_EKSPOR / "kependudukan.xlsx"

GAYA_HEADER = Font(bold=True, color="FFFFFF")
ISI_HEADER = PatternFill("solid", fgColor="1F4E78")
GARIS = Border(*[Side(style="thin", color="BFBFBF")] * 4)
RATA_TENGAH = Alignment(horizontal="center", vertical="center", wrap_text=True)
RATA_KIRI = Alignment(vertical="top", wrap_text=True)

KOLOM_PENDUDUK = (
    "Nama Penduduk (kunci)", "NIK", "Provinsi NIK", "Kab/Kota NIK", "Kecamatan NIK",
    "Tanggal Lahir (NIK)", "JK (NIK)", "Nomor Urut NIK",
    "Jenis Kelamin", "Sumber JK", "Tempat Lahir", "Tanggal Lahir", "Sumber Tanggal Lahir",
    "Agama", "Pendidikan", "Pekerjaan", "Golongan Darah", "Status Perkawinan",
    "Status Hubungan", "Kewarganegaraan", "Nama Ayah", "Nama Ibu", "Nomor KK",
    "Kepala Keluarga", "Alamat", "RT", "RW", "Desa/Kelurahan", "Kecamatan",
    "Kabupaten/Kota", "Provinsi", "Berkas Sumber",
)
KOLOM_KK = (
    "Nomor KK", "Kepala Keluarga", "Jumlah Anggota", "Kode Wilayah", "Jenis Wilayah",
    "Tanggal Terbit (Nomor KK)", "Nomor Urut", "Alamat", "RT", "RW",
    "Desa/Kelurahan", "Kecamatan", "Kabupaten/Kota", "Provinsi", "Kode Pos",
    "Tanggal Dikeluarkan", "Skor Ekstraksi", "Berkas Sumber",
)
KOLOM_KTP = (
    "NIK", "Nama", "Jenis Kelamin", "Tempat Lahir", "Tanggal Lahir",
    "Golongan Darah", "Alamat", "RT", "RW", "Desa/Kelurahan", "Kecamatan",
    "Agama", "Status Perkawinan", "Pekerjaan", "Kewarganegaraan",
    "Berlaku Sampai", "Nomor KK Cocok", "Skor",
)
KOLOM_TEMUAN = ("Kategori", "Tingkat", "Nomor KK", "NIK", "Detail", "Dokumen")
KOLOM_MUTU = ("Dokumen", "Halaman", "Metode", "Anggota", "NIK Valid", "Skor", "Status Mutu")
KOLOM_TEKS = ("Tabel", "Kunci", "Field", "Nilai", "Masalah", "Tingkat", "Sumber", "Skor Sumber")


@dataclass
class HasilEkspor:
    jalur: Path
    penduduk: int
    kk: int
    ktp: int
    temuan: int
    nama_duplikat: int


def jalankan(jalur: Path | None = None, jalur_db=None) -> HasilEkspor:
    jalur = Path(jalur) if jalur else JALUR_XLSX
    jalur.parent.mkdir(parents=True, exist_ok=True)

    koneksi = db.sambung(jalur_db)
    try:
        penduduk = _ambil_penduduk(koneksi)
        kartu = _ambil_kk(koneksi)
        ktp = _ambil_ktp(koneksi)
        temuan = _ambil_temuan(koneksi)
        ringkasan = _ambil_ringkasan(koneksi)
        kecamatan = [tuple(r) for r in koneksi.execute(
            "SELECT * FROM v_ringkasan_kecamatan ORDER BY jumlah_anggota DESC, kecamatan"
        )]
        status = [tuple(r) for r in koneksi.execute(
            "SELECT status_ekstraksi, COUNT(*) FROM dokumen GROUP BY 1 ORDER BY 1"
        )]
        halaman = mutu.nilai_halaman(koneksi)
        rekap_mutu = mutu.rekap(halaman)
        temuan_teks = teks.audit(koneksi)
        total_rekaman = sum(
            koneksi.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            for t in ("anggota", "kk", "ktp")
        )
        rekap_teks = teks.rekap(temuan_teks)
    finally:
        koneksi.close()

    kunci, duplikat = _kunci_unik([p["nama"] for p in penduduk])
    for baris, nama_kunci in zip(penduduk, kunci):
        baris["kunci"] = nama_kunci

    buku = Workbook()
    _sheet_ringkasan(buku.active, ringkasan, kecamatan, status, rekap_mutu, rekap_teks, total_rekaman)
    _sheet_tabel(buku, "Penduduk", KOLOM_PENDUDUK,
                 [[p["kunci"], p["nik"], p["nik_provinsi"], p["nik_kab_kota"],
                   p["nik_kecamatan"], p["nik_tanggal_lahir"], p["nik_jenis_kelamin"],
                   p["nik_nomor_urut"], p["jenis_kelamin"], p["sumber_jk"],
                   p["tempat_lahir"], p["tanggal_lahir"], p["sumber_tanggal_lahir"],
                   p["agama"], p["pendidikan"], p["pekerjaan"],
                   p["golongan_darah"], p["status_perkawinan"], p["status_hubungan"],
                   p["kewarganegaraan"], p["nama_ayah"], p["nama_ibu"], p["nomor_kk"],
                   p["kepala_keluarga"], p["alamat"], p["rt"], p["rw"],
                   p["desa_kelurahan"], p["kecamatan"], p["kabupaten_kota"],
                   p["provinsi"], p["sumber"]] for p in penduduk])
    _sheet_tabel(buku, "Kartu Keluarga", KOLOM_KK, kartu)
    _sheet_tabel(buku, "KTP", KOLOM_KTP, ktp)
    _sheet_tabel(buku, "Temuan", KOLOM_TEMUAN, temuan)
    _sheet_tabel(buku, "Kualitas Halaman", KOLOM_MUTU, [
        [h.nama_berkas, h.halaman, h.metode, h.anggota, h.nik_valid, h.skor, h.status]
        for h in halaman
    ])
    _sheet_tabel(buku, "Kualitas Teks", KOLOM_TEKS, [
        [t.tabel, t.kunci, t.field, t.nilai, t.masalah, t.tingkat, t.sumber, t.skor]
        for t in temuan_teks
    ])

    buku.save(jalur)
    return HasilEkspor(
        jalur=jalur,
        penduduk=len(penduduk),
        kk=len(kartu),
        ktp=len(ktp),
        temuan=len(temuan),
        nama_duplikat=duplikat,
    )


def _kunci_unik(nama: list[str]) -> tuple[list[str], int]:
    """Pastikan kunci nama unik; beri akhiran (2), (3), ... bila perlu."""
    terpakai: dict[str, int] = {}
    hasil: list[str] = []
    duplikat = 0
    for satu in nama:
        dasar = satu or "(tanpa nama)"
        jumlah = terpakai.get(dasar, 0) + 1
        terpakai[dasar] = jumlah
        if jumlah == 1:
            hasil.append(dasar)
        else:
            duplikat += 1
            hasil.append(f"{dasar} ({jumlah})")
    return hasil, duplikat


def _ambil_penduduk(koneksi) -> list[dict]:
    baris = koneksi.execute(
        """
        SELECT a.nama, a.nik, a.jenis_kelamin, a.tempat_lahir, a.tanggal_lahir,
               a.sumber_jenis_kelamin AS sumber_jk, a.sumber_tanggal_lahir,
               a.agama, a.pendidikan, a.pekerjaan, a.golongan_darah,
               a.status_perkawinan, a.status_hubungan, a.kewarganegaraan,
               a.nama_ayah, a.nama_ibu, a.nomor_kk, k.kepala_keluarga, k.alamat,
               k.rt, k.rw, k.desa_kelurahan, k.kecamatan, k.kabupaten_kota, k.provinsi,
               (
                   SELECT GROUP_CONCAT(nama, '; ') FROM (
                       SELECT DISTINCT d.nama_berkas AS nama
                       FROM kk_sumber s JOIN dokumen d ON d.dokumen_id = s.dokumen_id
                       WHERE s.nomor_kk = a.nomor_kk
                   )
               ) AS sumber
        FROM anggota a
        JOIN kk k ON k.nomor_kk = a.nomor_kk
        ORDER BY a.nama
        """
    ).fetchall()
    hasil = []
    for r in baris:
        entri = dict(r)
        urai = urai_nik(entri.get("nik"))
        entri.update({
            "nik_provinsi": urai["provinsi"],
            "nik_kab_kota": urai["kab_kota"],
            "nik_kecamatan": urai["kecamatan"],
            "nik_tanggal_lahir": urai["tanggal_lahir"],
            "nik_jenis_kelamin": urai["jenis_kelamin"],
            "nik_nomor_urut": urai["nomor_urut"],
        })
        hasil.append(entri)
    return hasil


def _ambil_kk(koneksi) -> list[list]:
    baris = koneksi.execute(
        """
        SELECT k.nomor_kk, k.kepala_keluarga,
               (SELECT COUNT(*) FROM anggota a WHERE a.nomor_kk = k.nomor_kk) AS jumlah,
               k.alamat, k.rt, k.rw, k.desa_kelurahan, k.kecamatan, k.kabupaten_kota,
               k.provinsi, k.kode_pos, k.tanggal_dikeluarkan, k.skor_kualitas,
               (
                   SELECT GROUP_CONCAT(nama, '; ') FROM (
                       SELECT DISTINCT d.nama_berkas AS nama
                       FROM kk_sumber s JOIN dokumen d ON d.dokumen_id = s.dokumen_id
                       WHERE s.nomor_kk = k.nomor_kk
                   )
               ) AS sumber
        FROM kk k
        ORDER BY k.nomor_kk
        """
    ).fetchall()
    hasil = []
    for r in baris:
        urai = urai_nomor_kk(r[0])
        hasil.append([
            r[0], r[1], r[2], urai["kode_wilayah"], urai["jenis_wilayah"],
            urai["tanggal_terbit"], urai["nomor_urut"], *list(r)[3:],
        ])
    return hasil


def _ambil_ktp(koneksi) -> list[list]:
    baris = koneksi.execute(
        """
        SELECT t.nik, t.nama, t.jenis_kelamin, t.tempat_lahir, t.tanggal_lahir,
               t.golongan_darah, t.alamat, t.rt, t.rw, t.desa_kelurahan, t.kecamatan,
               t.agama, t.status_perkawinan, t.pekerjaan, t.kewarganegaraan,
               t.berlaku_sampai,
               (SELECT a.nomor_kk FROM anggota a WHERE a.nik = t.nik LIMIT 1) AS nomor_kk,
               t.skor_kualitas
        FROM ktp t
        ORDER BY t.nama, t.nik
        """
    ).fetchall()
    return [list(r) for r in baris]


def _ambil_temuan(koneksi) -> list[list]:
    urutan = {"kritis": 0, "peringatan": 1, "info": 2}
    baris = koneksi.execute(
        """
        SELECT t.kategori, t.tingkat, t.nomor_kk, t.nik, t.detail, d.nama_berkas
        FROM temuan_kualitas t
        LEFT JOIN dokumen d ON d.dokumen_id = t.dokumen_id
        """
    ).fetchall()
    hasil = [list(r) for r in baris]
    hasil.sort(key=lambda r: (urutan.get(r[1], 9), r[0], r[2] or "", r[4] or ""))
    return hasil


def _ambil_ringkasan(koneksi) -> list[tuple[str, object]]:
    angka = {
        "Jumlah Kartu Keluarga": "SELECT COUNT(*) FROM kk",
        "Jumlah Penduduk": "SELECT COUNT(*) FROM anggota",
        "NIK Unik": "SELECT COUNT(DISTINCT nik) FROM anggota WHERE nik IS NOT NULL",
        "KK Tanpa Anggota": "SELECT COUNT(*) FROM kk k WHERE NOT EXISTS "
                            "(SELECT 1 FROM anggota a WHERE a.nomor_kk = k.nomor_kk)",
        "KTP Terbaca": "SELECT COUNT(*) FROM ktp",
        "Temuan Kritis": "SELECT COUNT(*) FROM temuan_kualitas WHERE tingkat = 'kritis'",
        "Temuan Peringatan": "SELECT COUNT(*) FROM temuan_kualitas WHERE tingkat = 'peringatan'",
    }
    return [(label, koneksi.execute(sql).fetchone()[0]) for label, sql in angka.items()]


def _sheet_ringkasan(sheet, ringkasan, kecamatan, status, rekap_mutu, rekap_teks,
                     total_rekaman) -> None:
    sheet.title = "Ringkasan"
    sheet["A1"] = "DATABASE KEPENDUDUKAN"
    sheet["A1"].font = Font(bold=True, size=16, color="1F4E78")
    sheet["A2"] = f"Diekspor: {date.today().isoformat()}"
    sheet["A2"].font = Font(italic=True, color="666666")

    metrik = list(ringkasan) + [
        ("Halaman dinilai", rekap_mutu["halaman"]),
        ("Halaman perlu tinjauan", len(rekap_mutu["lemah"])),
        ("Rekaman diperiksa teks", total_rekaman),
        ("Rekaman bersih teks", rekap_teks["bersih"]),
        ("Catatan sah (info)", rekap_teks["catatan_sah"]),
        ("Rekaman perlu tinjauan teks", rekap_teks["perlu_tinjauan"]),
        ("Rekaman rusak teks", rekap_teks["rusak"]),
        ("Temuan teks", rekap_teks["temuan"]),
    ]
    baris = 4
    for label, nilai in metrik:
        sheet.cell(row=baris, column=1, value=label).font = Font(bold=True)
        sheet.cell(row=baris, column=2, value=nilai)
        baris += 1

    baris += 1
    sheet.cell(row=baris, column=1, value="Sebaran per Kecamatan").font = Font(bold=True, size=12)
    baris += 1
    _tulis_tabel(sheet, baris, ["Kecamatan", "Jumlah KK", "Jumlah Anggota"], [list(r) for r in kecamatan])
    baris += len(kecamatan) + 2

    sheet.cell(row=baris, column=1, value="Status Dokumen").font = Font(bold=True, size=12)
    baris += 1
    _tulis_tabel(sheet, baris, ["Status", "Jumlah"], [list(r) for r in status])

    sheet.column_dimensions["A"].width = 40


def _sheet_tabel(buku: Workbook, judul: str, header: tuple, data: list[list]) -> None:
    sheet = buku.create_sheet(judul)
    _tulis_tabel(sheet, 1, header, data)
    sheet.freeze_panes = "A2"


def _tulis_tabel(sheet, baris_awal: int, header: tuple, data: list[list]) -> None:
    for kolom, judul in enumerate(header, start=1):
        sel = sheet.cell(row=baris_awal, column=kolom, value=judul)
        sel.font = GAYA_HEADER
        sel.fill = ISI_HEADER
        sel.alignment = RATA_TENGAH
        sel.border = GARIS

    for offset, isi in enumerate(data, start=1):
        for kolom, nilai in enumerate(isi, start=1):
            sel = sheet.cell(row=baris_awal + offset, column=kolom, value=nilai)
            sel.alignment = RATA_KIRI
            sel.border = GARIS

    if data:
        sheet.auto_filter.ref = (
            f"A{baris_awal}:{get_column_letter(len(header))}{baris_awal + len(data)}"
        )
    _atur_lebar(sheet, header, data)


def _atur_lebar(sheet, header: tuple, data: list[list]) -> None:
    for kolom in range(1, len(header) + 1):
        panjang = [len(str(header[kolom - 1]))]
        panjang += [
            len(str(baris[kolom - 1])) for baris in data
            if len(baris) >= kolom and baris[kolom - 1] is not None
        ]
        sheet.column_dimensions[get_column_letter(kolom)].width = min(
            max(max(panjang) + 2, 10), 45
        )
