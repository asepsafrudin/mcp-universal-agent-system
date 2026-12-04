"""Parser data KTP dari teks hasil OCR (foto e-KTP)."""

from __future__ import annotations

import re

from .ekstraksi import (
    KANONIK_AGAMA,
    KANONIK_GOL_DARAH,
    _kanonik,
    bersihkan_nama,
    jenis_kelamin,
    normal,
    rapi,
    tanggal_iso,
)

NIK = re.compile(r"\d{16}")
LABEL = {
    "nik": ("nik",),
    "nama": ("nama",),
    "tempat": ("tempattgllahir", "tempatlahir", "tempat"),
    "jenis_kelamin": ("jeniskelamin",),
    "golongan_darah": ("golongandarah", "goldarah", "gol"),
    "alamat": ("alamat",),
    "rt_rw": ("rtrw",),
    "desa_kelurahan": ("keldesa", "kelurahan", "desa"),
    "kecamatan": ("kecamatan",),
    "agama": ("agama",),
    "status_perkawinan": ("statusperkawinan", "status"),
    "pekerjaan": ("pekerjaan",),
    "kewarganegaraan": ("kewarganegaraan",),
    "berlaku_sampai": ("berlakuhhingga", "berlakuh", "berlaku"),
}


def _pasangan(teks: str) -> list[tuple[str, str]]:
    """Pecah tiap baris menjadi pasangan (label, nilai) berdasarkan ':'."""
    hasil: list[tuple[str, str]] = []
    for baris in (rapi(b) for b in teks.splitlines() if b.strip()):
        if ":" in baris:
            kiri, kanan = baris.split(":", 1)
            hasil.append((normal(kiri), rapi(kanan)))
        else:
            hasil.append(_label_awal(baris))
    return hasil


def _label_awal(baris: str) -> tuple[str, str]:
    """Baris tanpa ':' — pisahkan label di awal baris dari nilainya."""
    kata = baris.split()
    for jumlah in range(1, min(4, len(kata)) + 1):
        label = normal(" ".join(kata[:jumlah]))
        if any(label == k for varian in LABEL.values() for k in varian):
            return label, " ".join(kata[jumlah:])
    return normal(baris), ""


def _ambil(pasangan: list[tuple[str, str]], kunci: str) -> str | None:
    for label, nilai in pasangan:
        if not nilai:
            continue
        if any(label == k or label.startswith(k) for k in LABEL[kunci]):
            return nilai
    return None


def _ambil_potongan(pasangan: list[tuple[str, str]], kunci: str) -> str | None:
    """Untuk baris gabungan seperti 'Jenis Kelamin : PEREMPUAN Gol. Darah : O'."""
    for label, nilai in pasangan:
        for k in LABEL[kunci]:
            posisi = label.find(k)
            if posisi < 0:
                continue
            sisa = nilai
            if k in ("gol", "goldarah", "golongan darah"):
                sisa = _potong_gol(nilai)
            if sisa:
                return sisa
    return None


def _potong_gol(nilai: str) -> str | None:
    m = re.search(r"\b(AB|A|B|O)\b", nilai.upper())
    return m.group(1) if m else None


def parse_ktp(teks: str) -> dict:
    pasangan = _pasangan(teks)
    hasil: dict = {}

    nik = next((m.group(0) for m in NIK.finditer(teks.replace(" ", ""))), None)
    hasil["nik"] = nik

    nama = _ambil(pasangan, "nama")
    hasil["nama"] = bersihkan_nama(nama) if nama else None

    tempat_tanggal = _ambil(pasangan, "tempat") or _ambil_potongan(pasangan, "tempat")
    if tempat_tanggal:
        bagian = [b.strip() for b in re.split(r"[,;]", tempat_tanggal) if b.strip()]
        if bagian:
            hasil["tempat_lahir"] = rapi(bagian[0]).upper() or None
        tanggal = tanggal_iso(tempat_tanggal)
        hasil["tanggal_lahir"] = tanggal

    jk = _ambil(pasangan, "jenis_kelamin") or _ambil_potongan(pasangan, "jenis_kelamin")
    hasil["jenis_kelamin"] = jenis_kelamin(jk or "")

    gol = _ambil(pasangan, "golongan_darah") or _ambil_potongan(pasangan, "golongan_darah")
    if not gol:
        m = re.search(r"gol(?:ongan)?\.?\s*darah\s*:?\s*(AB|A|B|O)\b", teks, re.IGNORECASE)
        gol = m.group(1) if m else None
    hasil["golongan_darah"] = _kanonik(gol or "", KANONIK_GOL_DARAH, 0.95)

    hasil["alamat"] = _ambil(pasangan, "alamat")
    rt_rw = _ambil(pasangan, "rt_rw")
    if rt_rw:
        bagian = rt_rw.split("/")
        hasil["rt"] = bagian[0].strip() or None
        hasil["rw"] = bagian[1].strip() if len(bagian) > 1 else None

    hasil["desa_kelurahan"] = _ambil(pasangan, "desa_kelurahan")
    hasil["kecamatan"] = _ambil(pasangan, "kecamatan")
    hasil["agama"] = _kanonik(_ambil(pasangan, "agama") or "", KANONIK_AGAMA)
    hasil["status_perkawinan"] = _ambil(pasangan, "status_perkawinan")
    hasil["pekerjaan"] = _ambil(pasangan, "pekerjaan")
    hasil["kewarganegaraan"] = _ambil(pasangan, "kewarganegaraan")
    hasil["berlaku_sampai"] = _ambil(pasangan, "berlaku_sampai")

    inti = ("nik", "nama", "tempat_lahir", "tanggal_lahir", "jenis_kelamin", "alamat")
    terisi = sum(1 for k in inti if hasil.get(k))
    hasil["skor"] = round(terisi / len(inti), 3)
    return {k: v for k, v in hasil.items() if v}
