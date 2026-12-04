"""Fase 3 — konsolidasi sumber mentah menjadi registri kependudukan kanonik.

Sumber: `ekstraksi_raw` (text layer, OCR, CSV) dan `dokumen`.
Hasil: tabel `kk`, `anggota`, `kk_sumber`, `ktp`, serta `temuan_kualitas`.

Aturan:
- Satu KK kanonik per nomor KK; kandidat terbaik dipilih berdasarkan skor,
  jumlah anggota, lalu waktu ubah berkas di Drive.
- Anggota dari kandidat lain digabung bila NIK-nya belum ada (menambah recall),
  tanpa menimpa data kandidat utama.
- CSV tidak punya nomor KK; rumah tangganya hanya dipakai sebagai pembanding
  dan dihubungkan ke KK kanonik lewat NIK/kepala keluarga.
- Seluruh tabel kanonik dibangun ulang setiap kali dijalankan (idempoten).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date
from difflib import SequenceMatcher

from . import db
from .ekstraksi import (
    KANONIK_AGAMA,
    KANONIK_GOL_DARAH,
    KANONIK_PEKERJAAN,
    KANONIK_PENDIDIKAN,
    _kanonik,
    bersihkan_nama,
    jenis_kelamin,
    rapi,
)


def _normal(teks) -> str:
    return re.sub(r"[^a-z0-9]", "", str(teks or "").lower())


METODE_PRIORITAS = {
    "text_layer": 3, "ocr_runpod": 2, "ocr_gemini": 2, "ocr_easyocr": 1,
}
JALUR_VERIFIKASI = db.DIREKTORI_DATA / "verifikasi_manual.json"
SET_PENDIDIKAN = {_normal(p) for p in KANONIK_PENDIDIKAN}
LABEL_KOLOM = (
    "nomor_kk", "kepala_keluarga", "alamat", "rt", "rw", "desa_kelurahan",
    "kecamatan", "kabupaten_kota", "provinsi", "kode_pos", "tanggal_dikeluarkan",
)
KATA_BUKAN_NAMA = {
    "KEP", "KEPALA", "KEPALA KELUARGA", "ISTRI", "ISTERI", "ANAK", "WNI", "WNA",
    "KK", "NIK", "NO",
}
KATA_HEADER_ASING = {
    "kepala", "dinas", "kepend", "pencatatan", "kartukel", "provinsi",
    "kabupatenkota", "republik",
}
KOLOM_ANGGOTA = (
    "nik", "nama", "jenis_kelamin", "tempat_lahir", "tanggal_lahir", "agama",
    "pendidikan", "pekerjaan", "golongan_darah", "status_perkawinan",
    "tanggal_perkawinan", "status_hubungan", "kewarganegaraan", "no_paspor",
    "no_kitap", "nama_ayah", "nama_ibu",
    "sumber_jenis_kelamin", "sumber_tanggal_lahir",
)


@dataclass
class KKModel:
    nomor_kk: str
    data: dict
    anggota: list[dict] = field(default_factory=list)
    sumber: list[dict] = field(default_factory=list)
    skor: float = 0.0

    def tambah_sumber(self, dokumen_id: str, halaman: int, peran: str) -> None:
        kunci = (dokumen_id, halaman)
        if any((s["dokumen_id"], s["halaman"]) == kunci for s in self.sumber):
            return
        self.sumber.append({"dokumen_id": dokumen_id, "halaman": halaman, "peran": peran})


@dataclass
class Ringkasan:
    kandidat_kk: int = 0
    kk_kanonik: int = 0
    anggota: int = 0
    kk_duplikat: int = 0
    kk_bermasalah: int = 0
    ktp: int = 0
    rumah_tangga_csv: int = 0
    csv_terhubung: int = 0
    temuan: int = 0
    detail: list[dict] = field(default_factory=list)
    temuan_tambahan: list[dict] = field(default_factory=list)


def jalankan(dry_run: bool = False, jalur_db=None) -> Ringkasan:
    ringkasan = Ringkasan()
    koneksi = db.sambung(jalur_db)
    try:
        kandidat_kk, kandidat_ktp, rumah_csv = _muat_kandidat(koneksi)
        ringkasan.kandidat_kk = len(kandidat_kk)
        ringkasan.rumah_tangga_csv = len(rumah_csv)
        ringkasan.ktp = len(kandidat_ktp)

        model = _pilih_dan_gabung(kandidat_kk, ringkasan)
        _hubungkan_csv(model, rumah_csv, ringkasan)
        for entri in model.values():
            _rapikan_anggota(entri)
        temuan = _validasi(model, kandidat_ktp, ringkasan) + ringkasan.temuan_tambahan
        ringkasan.kk_kanonik = len(model)
        ringkasan.anggota = sum(len(m.anggota) for m in model.values())
        ringkasan.temuan = len(temuan)

        if not dry_run:
            _tulis(koneksi, model, kandidat_ktp, temuan)
            koneksi.commit()
    finally:
        koneksi.close()
    return ringkasan


def _muat_kandidat(koneksi) -> tuple[list[dict], list[dict], list[dict]]:
    baris = koneksi.execute(
        """
        SELECT r.dokumen_id, r.halaman, r.metode, r.payload_json, r.skor_kualitas,
               d.nama_berkas, d.jenis, d.modified_drive
        FROM ekstraksi_raw r
        JOIN dokumen d ON d.dokumen_id = r.dokumen_id
        ORDER BY r.dokumen_id, r.halaman
        """
    ).fetchall()

    kk: list[dict] = []
    ktp: list[dict] = []
    csv_rumah: list[dict] = []
    for r in baris:
        payload = json.loads(r["payload_json"])
        dasar = {
            "dokumen_id": r["dokumen_id"],
            "halaman": r["halaman"],
            "metode": r["metode"],
            "skor": r["skor_kualitas"] or 0.0,
            "nama_berkas": r["nama_berkas"],
            "modified_drive": r["modified_drive"] or "",
        }
        if payload.get("rumah_tangga"):
            for rumah in payload["rumah_tangga"]:
                csv_rumah.append({**dasar, **rumah})
        elif payload.get("nik") and payload.get("jenis") == "ktp":
            ktp.append({**dasar, "data": payload})
        elif payload.get("nomor_kk") or payload.get("anggota"):
            kk.append({**dasar, "payload": payload})
    return kk, ktp, csv_rumah


def _peringkat(kandidat: dict) -> tuple:
    return (
        float(kandidat["skor"] or 0),
        len(kandidat["payload"].get("anggota") or []),
        kandidat["modified_drive"],
        METODE_PRIORITAS.get(kandidat["metode"], 0),
    )


def _pilih_dan_gabung(kandidat: list[dict], ringkasan: Ringkasan) -> dict[str, KKModel]:
    kelompok: dict[str, list[dict]] = {}
    tanpa_nomor: list[dict] = []
    for k in kandidat:
        nomor = str(k["payload"].get("nomor_kk") or "").strip()
        if _nomor_kk_valid(nomor):
            kelompok.setdefault(nomor, []).append(k)
        elif k["payload"].get("anggota"):
            tanpa_nomor.append(k)
        else:
            ringkasan.detail.append(
                {"jenis": "nomor_kk_tidak_valid", "berkas": k["nama_berkas"], "nomor_kk": nomor}
            )

    model: dict[str, KKModel] = {}
    for nomor, daftar in kelompok.items():
        daftar.sort(key=_peringkat, reverse=True)
        utama = daftar[0]
        isi = utama["payload"]
        entri = KKModel(
            nomor_kk=nomor,
            data=_bersihkan_header(
                {kolom: isi.get(kolom) for kolom in LABEL_KOLOM if kolom != "nomor_kk"}
            ),
            skor=float(utama["skor"] or 0.0),
        )
        entri.anggota = _bersihkan_anggota(isi.get("anggota") or [])
        entri.tambah_sumber(utama["dokumen_id"], utama["halaman"], "utama")

        if len(daftar) > 1:
            ringkasan.kk_duplikat += 1
            _gabung_duplikat(entri, daftar[1:])
        model[nomor] = entri

    _gabung_tanpa_nomor(model, tanpa_nomor, ringkasan)
    _gabung_kosong(model, kandidat, ringkasan)
    _terapkan_verifikasi(model, ringkasan)
    _lengkapi_dari_nik(model, ringkasan)
    return model


def _lengkapi_dari_nik(model: dict[str, KKModel], ringkasan: Ringkasan) -> None:
    """Isi jenis kelamin/tanggal lahir yang kosong dari NIK (sumber sekunder)."""
    for nomor, entri in model.items():
        for a in entri.anggota:
            if a.get("jenis_kelamin") and a.get("tanggal_lahir"):
                continue
            urai = urai_nik(a.get("nik") or "")
            if not a.get("jenis_kelamin") and urai["jenis_kelamin"]:
                a["jenis_kelamin"] = urai["jenis_kelamin"]
                a["sumber_jenis_kelamin"] = "NIK (sekunder)"
                ringkasan.detail.append(
                    {"jenis": "inferensi_nik", "nomor_kk": nomor,
                     "nama": a.get("nama"), "field": "jenis_kelamin"}
                )
            if not a.get("tanggal_lahir") and urai["tanggal_lahir"]:
                a["tanggal_lahir"] = urai["tanggal_lahir"]
                a["sumber_tanggal_lahir"] = "NIK (sekunder)"
                ringkasan.detail.append(
                    {"jenis": "inferensi_nik", "nomor_kk": nomor,
                     "nama": a.get("nama"), "field": "tanggal_lahir"}
                )


def _terapkan_verifikasi(model: dict[str, KKModel], ringkasan: Ringkasan) -> None:
    """Terapkan hasil verifikasi visual manual (override permanen & idempoten)."""
    if not JALUR_VERIFIKASI.exists():
        return
    data = json.loads(JALUR_VERIFIKASI.read_text(encoding="utf-8"))

    for salah, benar in (data.get("gabung_kk") or {}).items():
        if salah not in model:
            continue
        sumber_entri = model.pop(salah)
        target = model.get(benar)
        if target is None:
            sumber_entri.nomor_kk = benar
            model[benar] = sumber_entri
        else:
            for kolom, nilai in sumber_entri.data.items():
                if nilai and not target.data.get(kolom):
                    target.data[kolom] = nilai
            for s in sumber_entri.sumber:
                target.tambah_sumber(s["dokumen_id"], s["halaman"], "pembanding")
            for a in sumber_entri.anggota:
                if not _sudah_ada(target.anggota, a):
                    target.anggota.append(a)
        ringkasan.detail.append({"jenis": "gabung_manual", "dari": salah, "ke": benar})

    for nomor, isian in (data.get("kk") or {}).items():
        if nomor in model:
            for kolom, nilai in isian.items():
                if kolom in LABEL_KOLOM and nilai:
                    model[nomor].data[kolom] = nilai

    for koreksi in data.get("anggota") or []:
        entri = model.get(koreksi.get("nomor_kk"))
        if entri is None:
            continue
        nama = _normal(koreksi.get("nama"))
        for a in entri.anggota:
            if SequenceMatcher(None, _normal(a.get("nama")), nama).ratio() < 0.8:
                continue
            if koreksi.get("nik"):
                a["nik"] = koreksi["nik"]
            if koreksi.get("nama_baru"):
                a["nama"] = bersihkan_nama(koreksi["nama_baru"])
            for kolom, nilai in koreksi.items():
                if kolom in ("nomor_kk", "nama", "nama_baru", "nik", "catatan"):
                    continue
                if nilai:
                    a[kolom] = nilai
                    if kolom in ("jenis_kelamin", "tanggal_lahir"):
                        a[f"sumber_{kolom}"] = "verifikasi manual"
            ringkasan.detail.append(
                {"jenis": "koreksi_manual", "nomor_kk": koreksi.get("nomor_kk"), "nama": a.get("nama")}
            )

    for hapus in data.get("hapus_anggota") or []:
        entri = model.get(hapus.get("nomor_kk"))
        if entri is None:
            continue
        nama = _normal(hapus.get("nama"))
        sisa = [
            a for a in entri.anggota
            if SequenceMatcher(None, _normal(a.get("nama")), nama).ratio() < 0.8
        ]
        if len(sisa) != len(entri.anggota):
            ringkasan.detail.append(
                {"jenis": "hapus_anggota_manual", "nomor_kk": hapus.get("nomor_kk"),
                 "nama": hapus.get("nama")}
            )
            entri.anggota = sisa


def _gabung_kosong(model: dict[str, KKModel], kandidat: list[dict], ringkasan: Ringkasan) -> None:
    """KK tanpa anggota digabung ke KK beranggota pada halaman yang sama."""
    peta_halaman: dict[tuple, list[str]] = {}
    for k in kandidat:
        nomor = str(k["payload"].get("nomor_kk") or "").strip()
        if _nomor_kk_valid(nomor):
            peta_halaman.setdefault((k["dokumen_id"], k["halaman"]), []).append(nomor)

    for nomor in [n for n, e in model.items() if not e.anggota]:
        entri = model[nomor]
        sumber = entri.sumber[0] if entri.sumber else None
        tujuan = None
        if sumber:
            for lain in peta_halaman.get((sumber["dokumen_id"], sumber["halaman"]), []):
                if lain != nomor and lain in model and model[lain].anggota:
                    tujuan = model[lain]
                    break
        if tujuan is None:
            ringkasan.detail.append({"jenis": "kk_tanpa_anggota", "nomor_kk": nomor})
            ringkasan.temuan_tambahan.append(
                _temuan(nomor, None, "field_kosong", "peringatan",
                        "KK tanpa anggota terbaca dan tidak ada pasangan sehalaman",
                        sumber["dokumen_id"] if sumber else None)
            )
            del model[nomor]
            continue
        for kolom, nilai in entri.data.items():
            if nilai and not tujuan.data.get(kolom):
                tujuan.data[kolom] = nilai
        if sumber:
            tujuan.tambah_sumber(sumber["dokumen_id"], sumber["halaman"], "pembanding")
        ringkasan.detail.append(
            {"jenis": "gabung_header", "nomor_kk": nomor, "ke": tujuan.nomor_kk}
        )
        ringkasan.temuan_tambahan.append(
            _temuan(nomor, None, "duplikat_kk", "info",
                    f"KK {nomor} tanpa anggota digabung ke {tujuan.nomor_kk}",
                    sumber["dokumen_id"] if sumber else None)
        )
        del model[nomor]


def _gabung_tanpa_nomor(model: dict[str, KKModel], kandidat: list[dict], ringkasan: Ringkasan) -> None:
    """Halaman tanpa nomor KK ditautkan lewat NIK anggota ke KK yang sudah ada."""
    peta_nik = {
        a["nik"]: entri
        for entri in model.values()
        for a in entri.anggota
        if a.get("nik")
    }
    for k in kandidat:
        anggota = _bersihkan_anggota(k["payload"].get("anggota") or [])
        tujuan = next(
            (peta_nik[a["nik"]] for a in anggota if a.get("nik") and a["nik"] in peta_nik),
            None,
        )
        if tujuan is None:
            ringkasan.detail.append(
                {
                    "jenis": "kk_tanpa_nomor",
                    "berkas": k["nama_berkas"],
                    "anggota": len(anggota),
                }
            )
            continue
        tujuan.tambah_sumber(k["dokumen_id"], k["halaman"], "duplikat")
        _isian_header(tujuan, k["payload"])
        for a in anggota:
            if a.get("nik") and not _sudah_ada(tujuan.anggota, a):
                tujuan.anggota.append(a)
                peta_nik[a["nik"]] = tujuan


def _bersihkan_header(data: dict) -> dict:
    hasil: dict = {}
    for kolom, nilai in data.items():
        teks = rapi(str(nilai or "")).upper() if nilai else None
        if teks:
            teks = re.sub(r"^[^A-Za-z0-9]+", "", teks).strip() or None
        if teks and kolom in (
            "alamat", "desa_kelurahan", "kecamatan", "kabupaten_kota", "provinsi"
        ):
            teks = re.split(r"\b(?:KODE POS|PROVINSI|RT\s*/?\s*RW)\b", teks, flags=re.I)[0]
            teks = rapi(teks).upper() or None
        if teks and kolom in (
            "desa_kelurahan", "kecamatan", "kabupaten_kota", "provinsi"
        ) and (re.search(r"[^A-Za-z .'-]", teks) or _mengandung_kata_header(teks)):
            teks = None
        if kolom == "kepala_keluarga":
            teks = re.sub(r"^(WNI|WNA)\s+", "", teks or "", flags=re.I)
            teks = bersihkan_nama(teks) if teks else None
            if teks and (len(teks) <= 2 or teks in KATA_BUKAN_NAMA
                         or _mengandung_kata_header(teks)):
                teks = None
        elif kolom in ("rt", "rw"):
            teks = _angka_tunggal(teks, maks_digit=3)
        elif kolom == "kode_pos":
            teks = _angka_tunggal(teks, maks_digit=5)
        hasil[kolom] = teks
    return hasil


def _kewarganegaraan(nilai: str | None) -> str | None:
    n = _normal(nilai)
    if not n:
        return None
    if "indonesia" in n or n in ("wni", "warganegaraanindonesia"):
        return "WNI"
    if "asing" in n or n == "wna":
        return "WNA"
    return None


def _mengandung_kata_header(teks: str) -> bool:
    n = _normal(teks)
    return any(k in n for k in KATA_HEADER_ASING)


def _angka_tunggal(teks: str | None, maks_digit: int) -> str | None:
    """Ambil satu kelompok angka dari nilai yang tercampur teks lain."""
    if not teks:
        return None
    if re.fullmatch(rf"\d{{1,{maks_digit}}}", teks.strip()):
        return teks.strip()
    cocok = re.findall(rf"(?<!\d)(\d{{1,{maks_digit}}})(?!\d)", teks)
    return cocok[0] if len(cocok) == 1 else None


def _nomor_kk_valid(nomor: str) -> bool:
    if not re.fullmatch(r"\d{16}", nomor):
        return False
    return 11 <= int(nomor[:2]) <= 94


def urai_nik(nik: str) -> dict:
    """Uraikan NIK: wilayah (6), tanggal lahir+gender (6), nomor urut (4)."""
    hasil = {
        "valid": False,
        "kode_wilayah": None,
        "provinsi": None,
        "kab_kota": None,
        "kecamatan": None,
        "jenis_wilayah": None,
        "tanggal_lahir": None,
        "jenis_kelamin": None,
        "nomor_urut": None,
        "masalah": [],
    }
    if not nik or not re.fullmatch(r"\d{16}", nik):
        hasil["masalah"].append("bukan 16 digit")
        return hasil

    provinsi, kab_kota = int(nik[:2]), int(nik[2:4])
    hasil.update({
        "kode_wilayah": nik[:6],
        "provinsi": f"{provinsi:02d}",
        "kab_kota": f"{kab_kota:02d}",
        "kecamatan": nik[4:6],
        "nomor_urut": nik[12:],
    })
    if 1 <= kab_kota <= 69:
        hasil["jenis_wilayah"] = "KABUPATEN"
    elif 71 <= kab_kota <= 99:
        hasil["jenis_wilayah"] = "KOTA"
    else:
        hasil["masalah"].append("kode kabupaten/kota 70 tidak dikenal")
    if not 11 <= provinsi <= 94:
        hasil["masalah"].append(f"kode provinsi {provinsi:02d} di luar 11-94")

    hari_asal, bulan, tahun2 = int(nik[6:8]), int(nik[8:10]), int(nik[10:12])
    perempuan = hari_asal > 40
    hari = hari_asal - 40 if perempuan else hari_asal
    if not (1 <= hari <= 31 and 1 <= bulan <= 12):
        hasil["masalah"].append(f"tanggal lahir tidak wajar ({hari:02d}-{bulan:02d})")
    else:
        tahun = 2000 + tahun2
        if tahun > date.today().year:
            tahun = 1900 + tahun2
        hasil["tanggal_lahir"] = f"{tahun:04d}-{bulan:02d}-{hari:02d}"
        hasil["jenis_kelamin"] = "PEREMPUAN" if perempuan else "LAKI-LAKI"

    hasil["valid"] = not hasil["masalah"]
    return hasil


def urai_nomor_kk(nomor: str) -> dict:
    """Uraikan 16 digit KK: wilayah (6), tanggal terbit (6), nomor urut (4)."""
    hasil = {
        "valid": False,
        "kode_wilayah": None,
        "provinsi": None,
        "kab_kota": None,
        "kecamatan": None,
        "jenis_wilayah": None,
        "tanggal_terbit": None,
        "nomor_urut": None,
        "masalah": [],
    }
    if not nomor or not re.fullmatch(r"\d{16}", nomor):
        hasil["masalah"].append("bukan 16 digit")
        return hasil

    provinsi = int(nomor[:2])
    kab_kota = int(nomor[2:4])
    hasil["kode_wilayah"] = nomor[:6]
    hasil["provinsi"] = f"{provinsi:02d}"
    hasil["kab_kota"] = f"{kab_kota:02d}"
    hasil["kecamatan"] = nomor[4:6]
    if 1 <= kab_kota <= 69:
        hasil["jenis_wilayah"] = "KABUPATEN"
    elif 71 <= kab_kota <= 99:
        hasil["jenis_wilayah"] = "KOTA"
    else:
        hasil["masalah"].append("kode kabupaten/kota 70 tidak dikenal")

    if not 11 <= provinsi <= 94:
        hasil["masalah"].append(f"kode provinsi {provinsi:02d} di luar 11-94")

    hari, bulan, tahun2 = int(nomor[6:8]), int(nomor[8:10]), int(nomor[10:12])
    if not (1 <= hari <= 31 and 1 <= bulan <= 12):
        hasil["masalah"].append(f"tanggal terbit tidak wajar ({hari:02d}-{bulan:02d})")
    else:
        tahun = 2000 + tahun2
        if tahun > date.today().year:
            tahun = 1900 + tahun2
        hasil["tanggal_terbit"] = f"{tahun:04d}-{bulan:02d}-{hari:02d}"

    hasil["nomor_urut"] = nomor[12:]
    hasil["valid"] = not hasil["masalah"]
    return hasil


def _pendidikan_mirip(teks: str) -> bool:
    n = _normal(teks)
    return bool(n) and any(SequenceMatcher(None, n, p).ratio() >= 0.85 for p in SET_PENDIDIKAN)


def _nilai_kategori(nilai, daftar: list[str], ambang: float) -> str | None:
    """Field berkosakata tertutup: hanya nilai kanonik yang diterima."""
    if not nilai:
        return None
    return _kanonik(nilai, daftar, ambang)


def _bersihkan_anggota(anggota: list[dict]) -> list[dict]:
    hasil = []
    for a in anggota:
        bersih = {k: (a.get(k) or None) for k in KOLOM_ANGGOTA}
        bersih["nik"] = bersih["nik"] if bersih["nik"] and re.fullmatch(r"\d{16}", bersih["nik"]) else None
        for kunci, daftar, ambang in (
            ("agama", KANONIK_AGAMA, 0.72),
            ("pendidikan", KANONIK_PENDIDIKAN, 0.8),
            ("pekerjaan", KANONIK_PEKERJAAN, 0.8),
            ("golongan_darah", KANONIK_GOL_DARAH, 0.9),
        ):
            bersih[kunci] = _nilai_kategori(bersih.get(kunci), daftar, ambang)

        tempat = bersih["tempat_lahir"]
        if tempat:
            jk = jenis_kelamin(tempat)
            if jk:
                bersih["jenis_kelamin"] = bersih["jenis_kelamin"] or jk
                tempat = None
            elif _pendidikan_mirip(tempat):
                bersih["pendidikan"] = bersih["pendidikan"] or _kanonik(
                    tempat, KANONIK_PENDIDIKAN, 0.8
                )
                tempat = None
            elif re.search(r"[^A-Za-z .'-]", tempat):
                tempat = None
            bersih["tempat_lahir"] = tempat

        if bersih["pekerjaan"] and _pendidikan_mirip(bersih["pekerjaan"]):
            bersih["pendidikan"] = (
                bersih["pendidikan"] or _kanonik(bersih["pekerjaan"], KANONIK_PENDIDIKAN, 0.8)
            )
            bersih["pekerjaan"] = None

        bersih["status_hubungan"] = {
            "KEPALA": "KEPALA KELUARGA",
            "ISTERI": "ISTRI",
            "FAMILI": "FAMILI LAIN",
        }.get(bersih["status_hubungan"], bersih["status_hubungan"])
        bersih["kewarganegaraan"] = _kewarganegaraan(bersih["kewarganegaraan"])
        for nama_kolom, sumber_kolom in (
            ("jenis_kelamin", "sumber_jenis_kelamin"),
            ("tanggal_lahir", "sumber_tanggal_lahir"),
        ):
            if bersih.get(nama_kolom) and not bersih.get(sumber_kolom):
                bersih[sumber_kolom] = "dokumen"
        if not bersih["nama"]:
            continue
        hasil.append(bersih)
    return hasil


def _rapikan_anggota(entri: KKModel) -> None:
    unik: list[dict] = []
    for a in entri.anggota:
        if not _sudah_ada(unik, a):
            unik.append(a)
    entri.anggota = unik


def _sudah_ada(anggota: list[dict], baru: dict) -> bool:
    """Anggota dianggap sama bila NIK identik atau namanya sangat mirip (OCR)."""
    nama_baru = _normal(baru.get("nama"))
    for a in anggota:
        if baru.get("nik") and a.get("nik") and a["nik"] == baru["nik"]:
            return True
        nama_lama = _normal(a.get("nama"))
        if nama_baru and nama_lama:
            if SequenceMatcher(None, nama_baru, nama_lama).ratio() >= 0.8:
                return True
    return False


def _isian_header(entri: KKModel, payload: dict) -> None:
    """Lengkapi header dari salinan lain yang lebih lengkap (duplikat)."""
    for kolom in LABEL_KOLOM:
        if kolom == "nomor_kk" or entri.data.get(kolom) or not payload.get(kolom):
            continue
        bersih = _bersihkan_header({kolom: payload[kolom]})[kolom]
        if bersih:
            entri.data[kolom] = bersih


def _gabung_duplikat(entri: KKModel, lainnya: list[dict]) -> None:
    for kandidat in lainnya:
        entri.tambah_sumber(kandidat["dokumen_id"], kandidat["halaman"], "duplikat")
        _isian_header(entri, kandidat["payload"])
        for a in _bersihkan_anggota(kandidat["payload"].get("anggota") or []):
            if not a.get("nik") or _sudah_ada(entri.anggota, a):
                continue
            entri.anggota.append(a)


def _hubungkan_csv(model: dict[str, KKModel], rumah_csv: list[dict], ringkasan: Ringkasan) -> None:
    peta_nik: dict[str, KKModel] = {}
    peta_kepala: dict[str, KKModel] = {}
    for entri in model.values():
        for a in entri.anggota:
            if a.get("nik"):
                peta_nik[a["nik"]] = entri
        kepala = _normal(entri.data.get("kepala_keluarga"))
        if kepala:
            peta_kepala[kepala] = entri

    for rumah in rumah_csv:
        anggota = _bersihkan_anggota(rumah.get("anggota") or [])
        tujuan = _cocokkan_rumah(anggota, rumah.get("kepala_keluarga"), peta_nik, peta_kepala)
        if tujuan is None:
            ringkasan.detail.append(
                {
                    "jenis": "csv_tanpa_kk",
                    "kepala": rumah.get("kepala_keluarga"),
                    "anggota": len(anggota),
                }
            )
            continue

        ringkasan.csv_terhubung += 1
        tujuan.tambah_sumber(rumah["dokumen_id"], rumah["halaman"], "pembanding")
        for a in anggota:
            if a.get("nik") and not _sudah_ada(tujuan.anggota, a):
                tujuan.anggota.append(a)


def _cocokkan_rumah(anggota, kepala, peta_nik, peta_kepala) -> KKModel | None:
    for a in anggota:
        if a.get("nik") and a["nik"] in peta_nik:
            return peta_nik[a["nik"]]
    return peta_kepala.get(_normal(kepala))


def _validasi(model: dict[str, KKModel], kandidat_ktp: list[dict], ringkasan: Ringkasan) -> list[dict]:
    temuan: list[dict] = []
    pemilik_nik: dict[str, str] = {}

    for nomor, entri in model.items():
        for kolom in ("kepala_keluarga", "alamat", "desa_kelurahan", "kecamatan"):
            if not entri.data.get(kolom):
                temuan.append(_temuan(nomor, None, "field_kosong", "info",
                                      f"{kolom} tidak terisi", entri.sumber[0]["dokumen_id"]))
        if not entri.anggota:
            temuan.append(_temuan(nomor, None, "field_kosong", "peringatan",
                                  "tidak ada anggota terbaca", entri.sumber[0]["dokumen_id"]))

        kepala_dari_anggota = [
            a for a in entri.anggota if _normal(a.get("status_hubungan")) == "kepalakeluarga"
        ]
        if len(kepala_dari_anggota) > 1:
            temuan.append(_temuan(nomor, None, "konflik_nilai", "kritis",
                                  f"{len(kepala_dari_anggota)} anggota berstatus kepala keluarga",
                                  entri.sumber[0]["dokumen_id"]))
        if kepala_dari_anggota and entri.data.get("kepala_keluarga"):
            if _normal(kepala_dari_anggota[0].get("nama")) != _normal(entri.data["kepala_keluarga"]):
                temuan.append(_temuan(nomor, None, "konflik_nilai", "peringatan",
                                      "kepala keluarga pada header berbeda dengan status hubungan",
                                      entri.sumber[0]["dokumen_id"]))
        if len(entri.sumber) > 2:
            temuan.append(_temuan(nomor, None, "duplikat_kk", "info",
                                  f"KK muncul pada {len(entri.sumber)} sumber", entri.sumber[0]["dokumen_id"]))

        for urutan, anggota in enumerate(entri.anggota, start=1):
            anggota["urutan"] = urutan
            for kategori, tingkat, detail in periksa_nik(
                anggota.get("nik"), anggota.get("jenis_kelamin"), anggota.get("tanggal_lahir")
            ):
                temuan.append(_temuan(nomor, anggota.get("nik"), kategori, tingkat, detail,
                                      entri.sumber[0]["dokumen_id"]))
            if anggota.get("nik"):
                lain = pemilik_nik.get(anggota["nik"])
                if lain and lain != nomor:
                    temuan.append(_temuan(nomor, anggota["nik"], "duplikat_nik", "peringatan",
                                          f"NIK juga muncul pada KK {lain}", entri.sumber[0]["dokumen_id"]))
                pemilik_nik.setdefault(anggota["nik"], nomor)

    _validasi_ktp(kandidat_ktp, pemilik_nik, model, temuan, ringkasan)
    ringkasan.kk_bermasalah = len({t["nomor_kk"] for t in temuan
                                   if t["tingkat"] == "kritis" and t["nomor_kk"]})
    return temuan


def _validasi_ktp(kandidat_ktp, pemilik_nik, model, temuan, ringkasan: Ringkasan) -> None:
    for kandidat in kandidat_ktp:
        data = kandidat["data"]
        nik = data.get("nik")
        if not nik:
            continue
        nomor = pemilik_nik.get(nik)
        if nomor is None:
            temuan.append(_temuan(None, nik, "lainnya", "info",
                                  "NIK KTP tidak ditemukan pada KK mana pun", kandidat["dokumen_id"]))
            continue
        anggota = next((a for a in model[nomor].anggota if a.get("nik") == nik), None)
        if anggota and _normal(anggota.get("nama")) != _normal(data.get("nama")):
            temuan.append(_temuan(nomor, nik, "konflik_nilai", "peringatan",
                                  f"nama KTP '{data.get('nama')}' berbeda dengan KK '{anggota.get('nama')}'",
                                  kandidat["dokumen_id"]))


def periksa_nik(nik: str | None, jenis_kelamin: str | None, tanggal_lahir: str | None) -> list[tuple]:
    if not nik:
        return [("field_kosong", "info", "NIK kosong")]
    if not re.fullmatch(r"\d{16}", nik):
        return [("nik_tidak_valid", "kritis", f"NIK bukan 16 digit: {nik}")]

    hasil: list[tuple] = []
    provinsi = int(nik[:2])
    if not 11 <= provinsi <= 94:
        hasil.append(("nik_tidak_valid", "peringatan", f"kode provinsi {provinsi} di luar 11-94"))
    if int(nik[2:4]) == 70:
        hasil.append(("nik_tidak_valid", "peringatan",
                      "kode kabupaten/kota 70 tidak dikenal"))

    hari_asal, bulan_asal, tahun = int(nik[6:8]), int(nik[8:10]), int(nik[10:12])
    hari = hari_asal - 40 if hari_asal > 40 else hari_asal
    if not (1 <= hari <= 31 and 1 <= bulan_asal <= 12):
        hasil.append(("nik_tidak_valid", "peringatan",
                      f"tanggal pada NIK tidak wajar: {hari:02d}-{bulan_asal:02d}"))

    if tanggal_lahir and re.fullmatch(r"\d{4}-\d{2}-\d{2}", tanggal_lahir):
        tahun_lahir, bulan_lahir, hari_lahir = (int(x) for x in tanggal_lahir.split("-"))
        if (hari_lahir, bulan_lahir, tahun_lahir % 100) != (hari, bulan_asal, tahun):
            hasil.append(("konflik_nilai", "info",
                          f"6 digit tengah NIK ({hari:02d}{bulan_asal:02d}{tahun:02d}) berbeda "
                          f"dengan tanggal lahir KK {tanggal_lahir}; keduanya sah, "
                          f"tanggal lahir KK dijadikan acuan"))

    if jenis_kelamin in ("LAKI-LAKI", "PEREMPUAN"):
        perempuan = hari_asal > 40
        if (jenis_kelamin == "PEREMPUAN") != perempuan:
            hasil.append(("konflik_nilai", "info",
                          f"tanggal pada NIK ({hari_asal:02d}) berbeda dengan jenis kelamin "
                          f"KK {jenis_kelamin}; keduanya sah"))
    return hasil


def _temuan(nomor_kk, nik, kategori, tingkat, detail, dokumen_id) -> dict:
    return {
        "dokumen_id": dokumen_id,
        "nomor_kk": nomor_kk,
        "nik": nik,
        "kategori": kategori,
        "tingkat": tingkat,
        "detail": detail,
    }


def _tulis(koneksi, model: dict[str, KKModel], kandidat_ktp: list[dict], temuan: list[dict]) -> None:
    koneksi.execute("DELETE FROM temuan_kualitas")
    koneksi.execute("DELETE FROM anggota")
    koneksi.execute("DELETE FROM kk_sumber")
    koneksi.execute("DELETE FROM ktp")
    koneksi.execute("DELETE FROM kk")

    for nomor, entri in model.items():
        koneksi.execute(
            """
            INSERT INTO kk (nomor_kk, kepala_keluarga, alamat, rt, rw, desa_kelurahan,
                            kecamatan, kabupaten_kota, provinsi, kode_pos,
                            tanggal_dikeluarkan, skor_kualitas)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                nomor, entri.data.get("kepala_keluarga"), entri.data.get("alamat"),
                entri.data.get("rt"), entri.data.get("rw"), entri.data.get("desa_kelurahan"),
                entri.data.get("kecamatan"), entri.data.get("kabupaten_kota"),
                entri.data.get("provinsi"), entri.data.get("kode_pos"),
                entri.data.get("tanggal_dikeluarkan"), entri.skor,
            ),
        )
        for a in entri.anggota:
            koneksi.execute(
                f"INSERT INTO anggota ({', '.join(KOLOM_ANGGOTA)}, nomor_kk, urutan) "
                f"VALUES ({', '.join('?' for _ in KOLOM_ANGGOTA)}, ?, ?)",
                (*[a.get(k) for k in KOLOM_ANGGOTA], nomor, a["urutan"]),
            )
        for s in entri.sumber:
            koneksi.execute(
                "INSERT INTO kk_sumber (nomor_kk, dokumen_id, halaman, peran) VALUES (?, ?, ?, ?)",
                (nomor, s["dokumen_id"], s["halaman"], s["peran"]),
            )

    for kandidat in kandidat_ktp:
        data = kandidat["data"]
        if not data.get("nik"):
            continue
        koneksi.execute(
            """
            INSERT INTO ktp (nik, nama, tempat_lahir, tanggal_lahir, jenis_kelamin,
                             golongan_darah, alamat, rt, rw, desa_kelurahan, kecamatan,
                             agama, status_perkawinan, pekerjaan, kewarganegaraan,
                             berlaku_sampai, dokumen_id, skor_kualitas)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(nik) DO UPDATE SET
                nama = excluded.nama,
                tempat_lahir = excluded.tempat_lahir,
                tanggal_lahir = excluded.tanggal_lahir,
                jenis_kelamin = excluded.jenis_kelamin,
                golongan_darah = excluded.golongan_darah,
                alamat = excluded.alamat,
                rt = excluded.rt,
                rw = excluded.rw,
                desa_kelurahan = excluded.desa_kelurahan,
                kecamatan = excluded.kecamatan,
                agama = excluded.agama,
                status_perkawinan = excluded.status_perkawinan,
                pekerjaan = excluded.pekerjaan,
                kewarganegaraan = excluded.kewarganegaraan,
                berlaku_sampai = excluded.berlaku_sampai,
                dokumen_id = excluded.dokumen_id,
                skor_kualitas = excluded.skor_kualitas
            WHERE excluded.skor_kualitas >= ktp.skor_kualitas
            """,
            (
                data["nik"], data.get("nama"), data.get("tempat_lahir"),
                data.get("tanggal_lahir"), data.get("jenis_kelamin"),
                data.get("golongan_darah"), data.get("alamat"), data.get("rt"), data.get("rw"),
                data.get("desa_kelurahan"), data.get("kecamatan"), data.get("agama"),
                data.get("status_perkawinan"), data.get("pekerjaan"),
                data.get("kewarganegaraan"), data.get("berlaku_sampai"),
                kandidat["dokumen_id"], kandidat["skor"],
            ),
        )

    for t in temuan:
        koneksi.execute(
            "INSERT INTO temuan_kualitas (dokumen_id, nomor_kk, nik, kategori, tingkat, detail) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (t["dokumen_id"], t["nomor_kk"], t["nik"], t["kategori"], t["tingkat"], t["detail"]),
        )
