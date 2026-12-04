"""Audit kualitas teks hasil ekstraksi: karakter terlarang, format, kosakata.

Berbeda dari `mutu.py` (kelengkapan per halaman), modul ini memeriksa **isi teks**
pada tabel kanonik: nama, NIK, tanggal, tempat lahir, alamat, dan field
berkosakata tertutup. Temuan diklasifikasikan kritis/peringatan/info lalu
direkap per rekaman dan per field.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date

from . import db
from .ekstraksi import (
    KANONIK_AGAMA,
    KANONIK_GOL_DARAH,
    KANONIK_PEKERJAAN,
    KANONIK_PENDIDIKAN,
)
from .konsolidasi import periksa_nik, urai_nomor_kk

DIREKTORI_LAPORAN = db.AKAR_REPO / "storage" / "reports"
NAMA_OK = re.compile(r"^[A-Za-z][A-Za-z .'-]*$")
WILAYAH_OK = re.compile(r"^[A-Za-z][A-Za-z .'-]*$")
ALAMAT_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 .,/\-]*$")
TANGGAL_OK = re.compile(r"^\d{4}-\d{2}-\d{2}$")
NIK_OK = re.compile(r"^\d{16}$")

STATUS_HUBUNGAN = {
    "KEPALA KELUARGA", "ISTRI", "ISTERI", "ANAK", "MENANTU", "CUCU",
    "ORANG TUA", "MERTUA", "FAMILI LAIN", "LAINNYA", "FAMILI",
}
STATUS_KAWIN = {
    "BELUM KAWIN", "KAWIN TERCATAT", "KAWIN BELUM TERCATAT", "CERAI HIDUP",
    "CERAI MATI", "KAWIN",
}
BOBOT = {"kritis": 3, "peringatan": 2, "info": 0}


@dataclass
class Temuan:
    tabel: str
    kunci: str
    field: str
    nilai: str
    masalah: str
    tingkat: str
    sumber: str = ""
    skor: float = 0.0


KATA_STRUKTUR_NAMA = {
    "KEP", "KEPALA", "KEPALA KELUARGA", "ISTRI", "ISTERI", "ANAK", "WNI", "WNA",
    "KK", "NIK", "NO",
}


def periksa_kepala(nilai: str) -> list[tuple]:
    hasil = periksa_nama(nilai, "kepala_keluarga")
    teks = (nilai or "").strip()
    if teks and (len(teks) <= 2 or teks in KATA_STRUKTUR_NAMA):
        hasil.append(("peringatan", "kepala_keluarga: bukan nama (kata struktural/terlalu pendek)"))
    return hasil


def periksa_nama(nilai: str, field: str = "nama") -> list[tuple]:
    if not nilai:
        return []
    hasil: list[tuple] = []
    if re.search(r"\d", nilai):
        hasil.append(("peringatan", f"{field}: mengandung angka"))
    if not NAMA_OK.match(nilai):
        hasil.append(("peringatan", f"{field}: karakter tidak lazim"))
    if "  " in nilai:
        hasil.append(("info", f"{field}: spasi ganda"))
    if any(len(token) == 1 for token in nilai.split()):
        hasil.append(("info", f"{field}: ada inisial satu huruf"))
    if len(nilai) > 60:
        hasil.append(("info", f"{field}: terlalu panjang ({len(nilai)} karakter)"))
    return hasil


def periksa_wilayah(nilai: str, field: str) -> list[tuple]:
    if not nilai:
        return []
    if re.search(r"\b(?:KODE POS|PROVINSI|RT\s*/?\s*RW)\b", nilai, re.I):
        return [("peringatan", f"{field}: tercampur label field lain")]
    if not WILAYAH_OK.match(nilai):
        return [("peringatan", f"{field}: karakter tidak lazim")]
    return []


def periksa_alamat(nilai: str) -> list[tuple]:
    if not nilai:
        return []
    hasil: list[tuple] = []
    if not ALAMAT_OK.match(nilai):
        hasil.append(("peringatan", "alamat: karakter tidak lazim"))
    if '  ' in nilai:
        hasil.append(("info", "alamat: spasi ganda"))
    return hasil


def periksa_tanggal(nilai: str, field: str) -> list[tuple]:
    if not nilai:
        return []
    if not TANGGAL_OK.match(nilai):
        return [("kritis", f"{field}: format bukan YYYY-MM-DD")]
    tahun, bulan, hari = (int(x) for x in nilai.split("-"))
    if not (1900 <= tahun <= date.today().year and 1 <= bulan <= 12 and 1 <= hari <= 31):
        return [("kritis", f"{field}: tanggal tidak wajar")]
    return []


def periksa_kategori(nilai: str, daftar: list[str], field: str) -> list[tuple]:
    if not nilai or nilai in daftar:
        return []
    return [("peringatan", f"{field}: di luar kosakata kanonik")]


def audit(koneksi) -> list[Temuan]:
    hasil: list[Temuan] = []
    hasil += _audit_kk(koneksi)
    hasil += _audit_anggota(koneksi)
    hasil += _audit_ktp(koneksi)
    _lampirkan_sumber(koneksi, hasil)
    return hasil


def _lampirkan_sumber(koneksi, daftar: list[Temuan]) -> None:
    """Tempelkan berkas/metode/skor sumber terbaik untuk tiap temuan."""
    kk: dict[str, tuple[str, float]] = {}
    for nomor, nama, metode, skor in koneksi.execute(
        """
        SELECT s.nomor_kk, d.nama_berkas, r.metode, COALESCE(r.skor_kualitas, 0)
        FROM kk_sumber s
        JOIN dokumen d ON d.dokumen_id = s.dokumen_id
        LEFT JOIN ekstraksi_raw r
               ON r.dokumen_id = s.dokumen_id AND r.halaman = s.halaman
        """
    ):
        nilai = (f"{nama} ({metode}, skor {float(skor):.2f})", float(skor))
        if nomor not in kk or nilai[1] > kk[nomor][1]:
            kk[nomor] = nilai

    peta_anggota = {
        nama: nomor for nama, nomor in koneksi.execute("SELECT nama, nomor_kk FROM anggota")
    }
    ktp: dict[str, tuple[str, float]] = {}
    for nik, nama, skor in koneksi.execute(
        "SELECT t.nik, d.nama_berkas, COALESCE(t.skor_kualitas, 0) FROM ktp t "
        "LEFT JOIN dokumen d ON d.dokumen_id = t.dokumen_id"
    ):
        ktp[nik] = (f"{nama or 'KTP'} (ktp, skor {float(skor):.2f})", float(skor))

    for t in daftar:
        if t.tabel == "kk":
            t.sumber, t.skor = kk.get(t.kunci, ("", 0.0))
        elif t.tabel == "anggota":
            t.sumber, t.skor = kk.get(peta_anggota.get(t.kunci, ""), ("", 0.0))
        else:
            t.sumber, t.skor = ktp.get(t.kunci, ("", 0.0))


def _audit_kk(koneksi) -> list[Temuan]:
    hasil: list[Temuan] = []
    for r in koneksi.execute(
        "SELECT nomor_kk, kepala_keluarga, alamat, rt, rw, desa_kelurahan, kecamatan, "
        "kabupaten_kota, provinsi, kode_pos, tanggal_dikeluarkan FROM kk"
    ):
        kunci = r["nomor_kk"]
        urai = urai_nomor_kk(kunci)
        for masalah in urai["masalah"]:
            hasil.append(Temuan("kk", kunci, "nomor_kk", kunci, masalah, "peringatan"))
        if (
            urai["tanggal_terbit"]
            and r["tanggal_dikeluarkan"]
            and urai["tanggal_terbit"] != r["tanggal_dikeluarkan"]
        ):
            hasil.append(Temuan(
                "kk", kunci, "tanggal_dikeluarkan", r["tanggal_dikeluarkan"],
                f"tanggal pada Nomor KK ({urai['tanggal_terbit']}) berbeda dengan tanggal "
                "dokumen; nomor KK memuat tanggal penerbitan pertama, tanggal dokumen bisa "
                "berbeda karena cetak ulang",
                "info",
            ))
        for tingkat, pesan in periksa_kepala(r["kepala_keluarga"] or ""):
            hasil.append(Temuan("kk", kunci, "kepala_keluarga", r["kepala_keluarga"], pesan, tingkat))
        for tingkat, pesan in periksa_alamat(r["alamat"] or ""):
            hasil.append(Temuan("kk", kunci, "alamat", r["alamat"], pesan, tingkat))
        for kolom in ("desa_kelurahan", "kecamatan", "kabupaten_kota", "provinsi"):
            for tingkat, pesan in periksa_wilayah(r[kolom] or "", kolom):
                hasil.append(Temuan("kk", kunci, kolom, r[kolom], pesan, tingkat))
        for kolom in ("rt", "rw", "kode_pos"):
            nilai = r[kolom]
            if nilai and not re.fullmatch(r"\d{1,5}", str(nilai)):
                hasil.append(Temuan("kk", kunci, kolom, str(nilai), "harus angka", "peringatan"))
        for tingkat, pesan in periksa_tanggal(
            r["tanggal_dikeluarkan"] or "", "tanggal_dikeluarkan"
        ):
            hasil.append(Temuan("kk", kunci, "tanggal_dikeluarkan",
                                r["tanggal_dikeluarkan"], pesan, tingkat))
    return hasil


def _audit_anggota(koneksi) -> list[Temuan]:
    hasil: list[Temuan] = []
    for r in koneksi.execute(
        "SELECT nama, nik, jenis_kelamin, tempat_lahir, tanggal_lahir, agama, pendidikan, "
        "pekerjaan, golongan_darah, status_perkawinan, status_hubungan, kewarganegaraan, "
        "nama_ayah, nama_ibu FROM anggota"
    ):
        kunci = r["nama"]
        for tingkat, pesan in periksa_nama(r["nama"] or ""):
            hasil.append(Temuan("anggota", kunci, "nama", r["nama"], pesan, tingkat))

        hasil += _temuan_nik(r["nik"], r["jenis_kelamin"], r["tanggal_lahir"], kunci)

        tempat = r["tempat_lahir"] or ""
        if tempat:
            for tingkat, pesan in periksa_wilayah(tempat, "tempat_lahir"):
                hasil.append(Temuan("anggota", kunci, "tempat_lahir", tempat, pesan, tingkat))
            if tempat.upper() in {x.upper() for x in KANONIK_PENDIDIKAN}:
                hasil.append(Temuan("anggota", kunci, "tempat_lahir", tempat,
                                    "tempat_lahir berisi nilai pendidikan", "peringatan"))

        for tingkat, pesan in periksa_tanggal(r["tanggal_lahir"] or "", "tanggal_lahir"):
            hasil.append(Temuan("anggota", kunci, "tanggal_lahir", r["tanggal_lahir"], pesan, tingkat))

        for kolom, daftar in (
            ("agama", KANONIK_AGAMA),
            ("pendidikan", KANONIK_PENDIDIKAN),
            ("pekerjaan", KANONIK_PEKERJAAN),
            ("golongan_darah", KANONIK_GOL_DARAH),
        ):
            for tingkat, pesan in periksa_kategori(r[kolom] or "", daftar, kolom):
                hasil.append(Temuan("anggota", kunci, kolom, r[kolom], pesan, tingkat))

        if r["status_hubungan"] and r["status_hubungan"] not in STATUS_HUBUNGAN:
            hasil.append(Temuan("anggota", kunci, "status_hubungan", r["status_hubungan"],
                                "di luar kosakata kanonik", "peringatan"))
        if r["status_perkawinan"] and r["status_perkawinan"] not in STATUS_KAWIN:
            hasil.append(Temuan("anggota", kunci, "status_perkawinan", r["status_perkawinan"],
                                "di luar kosakata kanonik", "peringatan"))
        if r["kewarganegaraan"] and r["kewarganegaraan"] not in ("WNI", "WNA"):
            hasil.append(Temuan("anggota", kunci, "kewarganegaraan", r["kewarganegaraan"],
                                "harus WNI/WNA", "peringatan"))
        for kolom in ("nama_ayah", "nama_ibu"):
            for tingkat, pesan in periksa_nama(r[kolom] or "", kolom):
                hasil.append(Temuan("anggota", kunci, kolom, r[kolom], pesan, tingkat))
    return hasil


def _temuan_nik(nik, jenis_kelamin, tanggal_lahir, kunci) -> list[Temuan]:
    if not nik:
        return []
    return [
        Temuan("anggota", kunci, "nik", nik, detail, tingkat)
        for _, tingkat, detail in periksa_nik(nik, jenis_kelamin, tanggal_lahir)
    ]


def _audit_ktp(koneksi) -> list[Temuan]:
    hasil: list[Temuan] = []
    for r in koneksi.execute(
        "SELECT nik, nama, tempat_lahir, tanggal_lahir, alamat, kecamatan, desa_kelurahan "
        "FROM ktp"
    ):
        kunci = r["nik"]
        if r["nik"] and not NIK_OK.match(r["nik"]):
            hasil.append(Temuan("ktp", kunci, "nik", r["nik"], "bukan 16 digit", "kritis"))
        for tingkat, pesan in periksa_nama(r["nama"] or ""):
            hasil.append(Temuan("ktp", kunci, "nama", r["nama"], pesan, tingkat))
        for tingkat, pesan in periksa_tanggal(r["tanggal_lahir"] or "", "tanggal_lahir"):
            hasil.append(Temuan("ktp", kunci, "tanggal_lahir", r["tanggal_lahir"], pesan, tingkat))
        for kolom in ("tempat_lahir", "alamat", "kecamatan", "desa_kelurahan"):
            nilai = r[kolom] or ""
            if nilai and not ALAMAT_OK.match(nilai):
                hasil.append(Temuan("ktp", kunci, kolom, nilai, "karakter tidak lazim", "peringatan"))
    return hasil


def rekap(daftar: list[Temuan]) -> dict:
    per_field: dict[str, int] = {}
    per_tingkat: dict[str, int] = {}
    per_kunci: dict[tuple, int] = {}
    for t in daftar:
        per_field[t.field] = per_field.get(t.field, 0) + 1
        per_tingkat[t.tingkat] = per_tingkat.get(t.tingkat, 0) + 1
        kunci = (t.tabel, t.kunci)
        per_kunci[kunci] = per_kunci.get(kunci, 0) + BOBOT.get(t.tingkat, 1)

    rusak = {k for k, v in per_kunci.items() if v >= 3}
    perlu = {k for k, v in per_kunci.items() if 0 < v < 3}
    catatan = {k for k, v in per_kunci.items() if v == 0}
    return {
        "temuan": len(daftar),
        "per_tingkat": per_tingkat,
        "per_field": dict(sorted(per_field.items(), key=lambda x: -x[1])),
        "rekaman": len(per_kunci),
        "bersih": 0,
        "catatan_sah": len(catatan),
        "perlu_tinjauan": len(perlu),
        "rusak": len(rusak),
    }


def tulis_laporan(daftar: list[Temuan], total_rekaman: int = 0) -> dict:
    DIREKTORI_LAPORAN.mkdir(parents=True, exist_ok=True)
    data = rekap(daftar)
    data["bersih"] = max(0, total_rekaman - data["rekaman"])
    tanggal = date.today().isoformat()

    json_path = DIREKTORI_LAPORAN / "kependudukan-teks.json"
    json_path.write_text(
        json.dumps(
            {
                "tanggal": tanggal,
                "rekap": data,
                "temuan": [t.__dict__ for t in daftar],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    md_path = DIREKTORI_LAPORAN / f"kependudukan-teks-{tanggal}.md"
    baris = [
        f"# Audit Kualitas Teks Kependudukan — {tanggal}",
        "",
        f"- Temuan: **{data['temuan']}** pada {data['rekaman']} rekaman",
        f"- Rekaman bersih: {data['bersih']} | catatan sah (info): {data['catatan_sah']} | "
        f"perlu tinjauan: {data['perlu_tinjauan']} | rusak: {data['rusak']}",
        f"- Tingkat: {data['per_tingkat']}",
        "",
        "Catatan: perbedaan 6 digit tengah NIK dengan tanggal lahir KK dikategorikan "
        "**info** — keduanya sah; tanggal lahir KK dijadikan acuan resmi data kelahiran.",
        "",
        "## Temuan per field",
    ]
    for field, jumlah in data["per_field"].items():
        baris.append(f"- {field}: {jumlah}")
    urutan = {"kritis": 0, "peringatan": 1, "info": 2}
    baris += ["", "## Contoh temuan (maks. 30)"]
    for t in sorted(daftar, key=lambda x: urutan.get(x.tingkat, 9))[:30]:
        baris.append(
            f"- [{t.tingkat}] {t.tabel}/{t.kunci} `{t.field}` = `{t.nilai}` — {t.masalah} "
            f"(sumber: {t.sumber or 'tidak diketahui'})"
        )
    md_path.write_text("\n".join(baris) + "\n", encoding="utf-8")
    return {"json": json_path, "markdown": md_path, "rekap": data}
