"""Parser Kartu Keluarga dari text layer PDF (Tier 0, tanpa OCR).

Dua jalur:
- `baris_teks`  : dokumen digital yang urutan barisnya sudah benar (rotasi 0).
- `koordinat`   : scan yang text layer-nya berorientasi 90°; baris direkonstruksi
                  dari koordinat kata lalu kolom dipetakan lewat penanda (1)..(9).

Kualitas dipetakan ke `skor` 0..1 dan setiap kejanggalan dicatat di `catatan`
agar bisa ditindaklanjuti, bukan dibuang diam-diam.
"""

from __future__ import annotations

import re
import statistics
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher

import fitz

NIK = re.compile(r"^\d{16}$")
PENANDA = re.compile(r"^[\(\[]?\s*(\d{1,2})\s*[\)\]]?$")
TANGGAL = re.compile(r"(\d{1,2})\s*[-~·.,_]+\s*(\d{1,2})\s*[-~·.,_]+\s*(\d{4})")
SAMPAH = re.compile(r"^[.\-_~,;:'\"/\\|()\[\]+=*]+$")
ANGKA = re.compile(r"^\d{1,2}$")

AGAMA = {
    "islam": "ISLAM",
    "kristen": "KRISTEN",
    "katholik": "KATHOLIK",
    "katolik": "KATHOLIK",
    "hindu": "HINDU",
    "buddha": "BUDDHA",
    "budha": "BUDDHA",
    "konghucu": "KONGHUCU",
}

PEKERJAAN_KATA = (
    "karyawan", "buruh", "wiraswasta", "pedagang", "petani", "nelayan", "sopir",
    "guru", "pns", "tni", "polri", "pensiunan", "pelajar", "mahasiswa", "mengurus",
    "belum", "tidak", "ibu", "rumah", "tangga", "swasta", "honorer", "security",
)

STATUS_KAWIN = (
    "belum kawin", "kawin tercatat", "kawin belum tercatat", "cerai hidup",
    "cerai mati", "kawin siri", "cerai",
)

HUBUNGAN = (
    "kepala keluarga", "kepala", "istri", "isteri", "anak", "menantu", "cucu",
    "orang tua", "mertua", "famili lain", "lainnya", "famili",
)

LABEL_HEADER = {
    "namakepalakeluarga": "kepala_keluarga",
    "alamat": "alamat",
    "rtrw": "rt_rw",
    "desakelurahan": "desa_kelurahan",
    "kecamatan": "kecamatan",
    "kabupatenkota": "kabupaten_kota",
    "kodepos": "kode_pos",
    "provinsi": "provinsi",
}

FIELD_TABEL1 = [
    "nik", "jenis_kelamin", "tempat_lahir", "tanggal_lahir",
    "agama", "pendidikan", "pekerjaan", "golongan_darah",
]
FIELD_TABEL1_POSISIONAL = ["nama", *FIELD_TABEL1]

KANONIK_AGAMA = ["ISLAM", "KRISTEN", "KATHOLIK", "HINDU", "BUDDHA", "KONGHUCU"]
KANONIK_PENDIDIKAN = [
    "TIDAK/BELUM SEKOLAH", "BELUM TAMAT SD/SEDERAJAT", "TAMAT SD/SEDERAJAT",
    "SLTP/SEDERAJAT", "SLTA/SEDERAJAT", "DIPLOMA I/II",
    "AKADEMI/DIPLOMA III/S. MUDA", "DIPLOMA IV/STRATA I", "STRATA II", "STRATA III",
]
KANONIK_PEKERJAAN = [
    "BELUM/TIDAK BEKERJA", "MENGURUS RUMAH TANGGA", "PELAJAR/MAHASISWA",
    "BURUH HARIAN LEPAS", "BURUH TANI/PERKEBUNAN", "KARYAWAN SWASTA",
    "KARYAWAN BUMN", "KARYAWAN HONORER", "WIRASWASTA", "PEDAGANG", "PETANI",
    "NELAYAN", "SOPIR", "PNS", "TNI", "POLRI", "GURU", "PENSIUNAN", "IBU RUMAH TANGGA",
]
KANONIK_GOL_DARAH = ["A", "B", "AB", "O", "TIDAK TAHU"]


@dataclass
class Kata:
    teks: str
    vx: float
    vy: float
    ukuran: float


@dataclass
class Baris:
    vy: float
    kata: list[Kata]


@dataclass
class HasilHalaman:
    metode: str
    nomor_kk: str | None = None
    kepala_keluarga: str | None = None
    alamat: str | None = None
    rt: str | None = None
    rw: str | None = None
    desa_kelurahan: str | None = None
    kecamatan: str | None = None
    kabupaten_kota: str | None = None
    provinsi: str | None = None
    kode_pos: str | None = None
    tanggal_dikeluarkan: str | None = None
    anggota: list[dict] = field(default_factory=list)
    catatan: list[str] = field(default_factory=list)
    skor: float = 0.0

    def ke_dict(self) -> dict:
        return {
            "metode": self.metode,
            "nomor_kk": self.nomor_kk,
            "kepala_keluarga": self.kepala_keluarga,
            "alamat": self.alamat,
            "rt": self.rt,
            "rw": self.rw,
            "desa_kelurahan": self.desa_kelurahan,
            "kecamatan": self.kecamatan,
            "kabupaten_kota": self.kabupaten_kota,
            "provinsi": self.provinsi,
            "kode_pos": self.kode_pos,
            "tanggal_dikeluarkan": self.tanggal_dikeluarkan,
            "anggota": self.anggota,
            "catatan": self.catatan,
            "skor": round(self.skor, 3),
        }


def normal(teks: str) -> str:
    teks = unicodedata.normalize("NFKD", teks).lower()
    return re.sub(r"[^a-z0-9]", "", teks)


def mirip(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def rapi(teks: str) -> str:
    teks = re.sub(r"\s+", " ", teks).strip(" :;,-.")
    return teks


def tanggal_iso(teks: str) -> str | None:
    teks = teks.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", teks):
        return teks
    m = TANGGAL.search(teks)
    if not m:
        return None
    hari, bulan, tahun = (int(x) for x in m.groups())
    if not (1 <= hari <= 31 and 1 <= bulan <= 12 and 1900 <= tahun <= 2100):
        return None
    return f"{tahun:04d}-{bulan:02d}-{hari:02d}"


def jenis_kelamin(teks: str) -> str | None:
    n = normal(teks)
    if "perempuan" in n or "wanita" in n:
        return "PEREMPUAN"
    if "laki" in n:
        return "LAKI-LAKI"
    return None


def bersihkan_nama(teks: str) -> str | None:
    bagian = []
    for token in teks.split():
        token = re.sub(r"[^A-Za-z.'-]", "", token).strip(".'-")
        if len(token) > 1:
            bagian.append(token)
    hasil = rapi(" ".join(bagian)).upper()
    return hasil or None


# --------------------------------------------------------------------------- #
# Jalur 1: dokumen digital dengan urutan baris yang sudah benar
# --------------------------------------------------------------------------- #

def parse_baris_teks(teks: str) -> HasilHalaman:
    hasil = HasilHalaman(metode="baris_teks")
    baris = [b.strip() for b in teks.splitlines()]

    _header_dari_baris(baris, hasil)

    awal = _indeks_setelah_penanda(baris, 9)
    if awal is None:
        hasil.catatan.append("penanda kolom (9) tidak ditemukan; tabel anggota dilewati")
        return hasil

    baris_tabel = _potong_sampai_header_kedua(baris[awal:])
    hasil.anggota = _tabel_teks(baris_tabel)

    awal2 = _indeks_setelah_penanda(baris, 17)
    if awal2 is not None:
        _lengkapi_tabel_kedua(hasil.anggota, _tabel_kedua_teks(baris[awal2:]))

    _nomor_kk_dari_baris(baris, hasil)
    _finalisasi(hasil)
    return hasil


def _header_dari_baris(baris: list[str], hasil: HasilHalaman) -> None:
    for i, isi in enumerate(baris):
        if not isi.startswith(":"):
            continue
        nilai = rapi(isi[1:])
        label = normal(baris[i - 1]) if i else ""
        field = _cocokkan_label(label)
        if field and nilai:
            _set_header(hasil, field, nilai)


def _cocokkan_label(label: str) -> str | None:
    for kunci, nama_kolom in LABEL_HEADER.items():
        if label == kunci or mirip(label, kunci) >= 0.85:
            return nama_kolom
    return None


def _set_header(hasil: HasilHalaman, field: str, nilai: str) -> None:
    if field == "rt_rw":
        bagian = nilai.split("/")
        hasil.rt = bagian[0].strip() or None
        hasil.rw = bagian[1].strip() if len(bagian) > 1 else None
    elif field == "kepala_keluarga":
        hasil.kepala_keluarga = bersihkan_nama(nilai)
    else:
        setattr(hasil, field, nilai)


def _indeks_setelah_penanda(baris: list[str], nomor: int) -> int | None:
    for i, isi in enumerate(baris):
        if isi in (f"({nomor})", f"[{nomor}]", str(nomor)):
            return i + 1
    return None


def _potong_sampai_header_kedua(baris: list[str]) -> list[str]:
    for i, isi in enumerate(baris):
        if normal(isi).startswith("statusperkawinan") or normal(isi) == "status":
            return baris[:i]
    return baris


def _tabel_posisional(baris: list[str], jumlah_field: int, nama_field: list[str]) -> list[dict]:
    hasil: list[dict] = []
    i = 0
    while i < len(baris):
        if not ANGKA.match(baris[i]):
            i += 1
            continue
        nilai = [b for b in baris[i + 1: i + 1 + jumlah_field]]
        if len(nilai) < jumlah_field:
            break
        entri = {n: (None if v in ("-", "") else v) for n, v in zip(nama_field, nilai)}
        entri.setdefault("urutan", int(baris[i]))
        hasil.append(entri)
        i += 1 + jumlah_field
    return hasil


def _tabel_teks(baris: list[str]) -> list[dict]:
    """Tabel anggota dari baris teks; batas baris = nomor urut berikutnya."""
    hasil: list[dict] = []
    i = 0
    while i < len(baris) and len(hasil) < 10:
        kepala = normal(baris[i])
        if kepala == "no" or kepala.startswith("statusperkawinan"):
            break
        if not ANGKA.match(baris[i]) or not 1 <= int(baris[i]) <= 10:
            i += 1
            continue
        nomor = int(baris[i])
        nilai: list[str] = []
        j = i + 1
        while j < len(baris) and not (ANGKA.match(baris[j]) and 1 <= int(baris[j]) <= 10):
            nilai.append(baris[j])
            j += 1
        entri = _anggota_dari_nilai(nilai)
        nama = entri.get("nama") or ""
        if entri.get("nik") or (any(c.isalpha() for c in nama) and normal(nama) not in ("no", "nama")):
            entri["urutan"] = nomor
            hasil.append(entri)
        i = j
    return hasil


def _anggota_dari_nilai(nilai: list[str]) -> dict:
    hasil: dict[str, str] = {}
    sisa: list[str] = []
    harap_tempat = False
    for mentah in nilai:
        teks = mentah.strip()
        if not teks or teks == "-":
            continue
        if NIK.match(teks):
            hasil.setdefault("nik", teks)
            continue
        iso = tanggal_iso(teks)
        if iso:
            hasil.setdefault("tanggal_lahir", iso)
            harap_tempat = False
            continue
        jk = jenis_kelamin(teks)
        if jk and "jenis_kelamin" not in hasil:
            hasil["jenis_kelamin"] = jk
            sisa_jk = [t for t in teks.split() if not jenis_kelamin(t)]
            if sisa_jk:
                hasil.setdefault("tempat_lahir", " ".join(sisa_jk))
                harap_tempat = False
            else:
                harap_tempat = True
            continue
        gol = _kanonik(teks, KANONIK_GOL_DARAH, 0.8)
        if gol and len(teks) <= 12 and (sisa or "nama" in hasil):
            hasil.setdefault("golongan_darah", gol)
            continue
        agama = _kanonik(teks, KANONIK_AGAMA, 0.72)
        if agama:
            hasil.setdefault("agama", agama)
            continue
        if harap_tempat and "tempat_lahir" not in hasil:
            hasil["tempat_lahir"] = teks
            harap_tempat = False
            continue
        sisa.append(teks)

    if sisa:
        hasil.setdefault("nama", sisa.pop(0))
    if sisa:
        pecah = next(
            (i for i, t in enumerate(sisa) if _kanonik(t, KANONIK_PEKERJAAN, 0.72)),
            None,
        )
        if pecah:
            hasil["pendidikan"] = " ".join(sisa[:pecah])
            hasil["pekerjaan"] = " ".join(sisa[pecah:])
        elif len(sisa) == 1:
            hasil["pendidikan"] = sisa[0]
        else:
            hasil["pendidikan"] = sisa[0]
            hasil["pekerjaan"] = " ".join(sisa[1:])
    return hasil


def _nomor_kk_dari_baris(baris: list[str], hasil: HasilHalaman) -> None:
    nik_anggota = {a["nik"] for a in hasil.anggota if a.get("nik")}
    kandidat: list[tuple[bool, str]] = []
    for isi in baris:
        dekat_header = any(kunci in normal(isi) for kunci in ("kartu", "keluarga", "no"))
        for token in isi.split():
            if NIK.match(token) and token not in nik_anggota:
                kandidat.append((dekat_header, token))
    if len(kandidat) == 1:
        hasil.nomor_kk = kandidat[0][1]
    elif kandidat:
        hasil.nomor_kk = next((t for dekat, t in kandidat if dekat), kandidat[0][1])
        hasil.catatan.append("lebih dari satu kandidat nomor KK; dipilih yang dekat header")


def _kanonik(teks: str, daftar: list[str], ambang: float = 0.72) -> str | None:
    n = normal(teks)
    if not n:
        return None
    terbaik, skor = None, 0.0
    for kandidat in daftar:
        rasio = mirip(n, normal(kandidat))
        if rasio > skor:
            terbaik, skor = kandidat, rasio
    return terbaik if skor >= ambang else None


def _lengkapi_tabel_kedua(anggota: list[dict], tabel2: list[dict]) -> None:
    peta = {a.get("urutan"): a for a in anggota if a.get("urutan")}
    for i, tambahan in enumerate(tabel2):
        target = peta.get(tambahan.get("urutan")) or (anggota[i] if i < len(anggota) else None)
        if target is not None:
            target.update({k: v for k, v in tambahan.items() if v and k not in target})


# --------------------------------------------------------------------------- #
# Jalur 2: scan dengan text layer berorientasi 90°
# --------------------------------------------------------------------------- #

def parse_koordinat(halaman: fitz.Page) -> HasilHalaman:
    return parse_kata(_kata_visual(halaman), "koordinat")


def parse_kata(kata: list[Kata], metode: str = "koordinat") -> HasilHalaman:
    """Parse KK dari daftar kata berkoordinat (hasil text layer maupun OCR)."""
    hasil = HasilHalaman(metode)
    if not kata:
        hasil.catatan.append("tidak ada kata terbaca")
        return hasil
    baris = _susun_baris(kata, _toleransi_ocr(kata) if metode.startswith("ocr") else None)
    posisi_nik = [k.vx for b in baris for k in b.kata if NIK.match(k.teks)]
    pusat = _pilih_penanda(baris, posisi_nik)

    _header_dari_koordinat(baris, hasil)
    _nomor_kk_dari_koordinat(baris, hasil)
    _anggota_dari_koordinat(baris, pusat, hasil)

    if hasil.anggota and not hasil.kepala_keluarga:
        kepala = next(
            (a["nama"] for a in hasil.anggota if normal(a.get("status_hubungan") or "") == "kepalakeluarga"),
            None,
        )
        if kepala:
            hasil.kepala_keluarga = kepala
            hasil.catatan.append("kepala keluarga diambil dari status hubungan anggota")

    if not hasil.nomor_kk:
        hasil.catatan.append("nomor KK tidak terbaca")
    if not pusat:
        hasil.catatan.append("penanda kolom tidak lengkap; sebagian field memakai urutan kata")
    if not hasil.anggota:
        hasil.catatan.append("tidak ada baris anggota ber-NIK yang terbaca")

    _finalisasi(hasil)
    return hasil


def _kata_visual(halaman: fitz.Page) -> list[Kata]:
    mentah = halaman.get_text("words")
    if not mentah:
        return []
    vertikal = _vertikal(mentah)
    hasil = []
    for x0, y0, x1, y1, teks, *_ in mentah:
        if vertikal:
            hasil.append(Kata(teks, vx=(y0 + y1) / 2, vy=(x0 + x1) / 2, ukuran=min(y1 - y0, x1 - x0)))
        else:
            hasil.append(Kata(teks, vx=(x0 + x1) / 2, vy=(y0 + y1) / 2, ukuran=min(x1 - x0, y1 - y0)))
    return hasil


def _toleransi_ocr(kata: list[Kata]) -> float:
    """Jarak baris adaptif dari jarak antar-NIK (kotak OCR lebih renggang)."""
    posisi = sorted({round(k.vy, 1) for k in kata if NIK.match(k.teks)})
    if len(posisi) < 2:
        return 8.0
    jarak = statistics.median(b - a for a, b in zip(posisi, posisi[1:]))
    return max(5.0, min(14.0, jarak * 0.45))


def _susun_baris(kata: list[Kata], toleransi: float | None = None) -> list[Baris]:
    if toleransi is None:
        ukuran = statistics.median(k.ukuran for k in kata)
        toleransi = max(3.0, ukuran * 0.7)
    hasil: list[Baris] = []
    kini: list[Kata] = []
    acuan: float | None = None
    for k in sorted(kata, key=lambda z: z.vy):
        if acuan is None or abs(k.vy - acuan) <= toleransi:
            kini.append(k)
            acuan = k.vy if acuan is None else (acuan * (len(kini) - 1) + k.vy) / len(kini)
        else:
            hasil.append(Baris(acuan, sorted(kini, key=lambda z: z.vx)))
            kini, acuan = [k], k.vy
    if kini:
        hasil.append(Baris(acuan or 0.0, sorted(kini, key=lambda z: z.vx)))
    return hasil


def _kandidat_penanda(baris: list[Baris]) -> list[list[float]]:
    kandidat: list[list[float]] = []
    for b in baris:
        posisi: dict[int, list[float]] = {}
        for k in b.kata:
            m = PENANDA.match(k.teks)
            if m:
                nomor = int(m.group(1))
                if 1 <= nomor <= 18:
                    posisi.setdefault(nomor, []).append(k.vx)
        if len(posisi) >= 5:
            kandidat.append(sorted(statistics.median(v) for _, v in sorted(posisi.items())))
    return kandidat


def _pilih_penanda(baris: list[Baris], posisi_nik: list[float]) -> list[float]:
    kandidat = _kandidat_penanda(baris)
    if not kandidat:
        return []
    if not posisi_nik:
        return max(kandidat, key=len)

    def jarak(pusat: list[float]) -> float:
        return statistics.median(min(abs(x - n) for n in pusat) for x in posisi_nik)

    return min(kandidat, key=jarak)


def _header_dari_koordinat(baris: list[Baris], hasil: HasilHalaman) -> None:
    for b in baris:
        _pindai_label(b, hasil)
    _tanggal_dikeluarkan(baris, hasil)


def _pindai_label(b: Baris, hasil: HasilHalaman) -> None:
    teks = [k for k in b.kata if not SAMPAH.match(k.teks)]
    i = 0
    while i < len(teks):
        field = None
        akhir = None
        for j in range(i, min(i + 4, len(teks))):
            gabung = normal(" ".join(t.teks for t in teks[i: j + 1]))
            cocok = _cocokkan_label(gabung)
            if cocok:
                field, akhir = cocok, j
        if field is None:
            i += 1
            continue
        nilai = []
        for t in teks[akhir + 1:]:
            if _cocokkan_label(normal(t.teks)):
                break
            nilai.append(t.teks)
        bersih = rapi(" ".join(x.lstrip(":") for x in nilai))
        if bersih:
            _set_header(hasil, field, bersih)
        i = akhir + 1


def _tanggal_dikeluarkan(baris: list[Baris], hasil: HasilHalaman) -> None:
    kandidat = []
    for b in baris:
        teks = " ".join(k.teks for k in b.kata)
        if any(NIK.match(k.teks) for k in b.kata):
            continue
        iso = tanggal_iso(teks)
        if iso:
            kandidat.append((any("keluar" in normal(k.teks) for k in b.kata), iso))
    if kandidat:
        hasil.tanggal_dikeluarkan = kandidat[0][1]


def _nomor_kk_dari_koordinat(baris: list[Baris], hasil: HasilHalaman) -> None:
    kandidat: list[tuple[Baris, str]] = []
    for b in baris:
        if _baris_anggota_kandidat(b) is not None:
            continue
        for k in b.kata:
            if NIK.match(k.teks):
                kandidat.append((b, k.teks))
    if len(kandidat) == 1:
        hasil.nomor_kk = kandidat[0][1]
    elif kandidat:
        dekat = [t for b, t in kandidat if "kartu" in normal(" ".join(x.teks for x in b.kata))]
        hasil.nomor_kk = (dekat or [t for _, t in kandidat])[0]
        hasil.catatan.append("lebih dari satu kandidat nomor KK; dipilih yang paling dekat header")


def _baris_anggota_kandidat(b: Baris) -> Kata | None:
    nik = next((k for k in b.kata if NIK.match(k.teks)), None)
    if nik is None:
        return None
    teks = [k for k in b.kata if not SAMPAH.match(k.teks)]
    if any(jenis_kelamin(k.teks) for k in b.kata) or len(teks) >= 8:
        return nik
    return None


def _nomor_baris(b: Baris) -> int | None:
    for k in b.kata[:3]:
        angka = re.sub(r"\D", "", k.teks)
        if angka and 1 <= int(angka) <= 10:
            return int(angka)
    return None


def _anggota_dari_koordinat(baris: list[Baris], pusat: list[float], hasil: HasilHalaman) -> None:
    tabel1: list[dict] = []
    tabel2: dict[int, dict] = {}
    for b in baris:
        nik = _baris_anggota_kandidat(b)
        if nik is not None:
            if nik.teks == hasil.nomor_kk:
                continue
            tabel1.append(_baris_anggota(b, nik, pusat))
        elif _baris_tabel_kedua(b):
            nomor = _nomor_baris(b)
            if nomor is not None:
                tabel2.setdefault(nomor, _baris_keluarga(b))

    for i, data in enumerate(tabel1):
        data.setdefault("urutan", i + 1)
        tambahan = tabel2.get(data["urutan"])
        if tambahan:
            data.update({k: v for k, v in tambahan.items() if v and k not in data})
    hasil.anggota = tabel1


def _baris_anggota(b: Baris, nik: Kata, pusat: list[float]) -> dict:
    data = {"nik": nik.teks}
    kiri = [k for k in b.kata if k.vx < nik.vx - 2 and not NIK.match(k.teks)]
    if kiri and ANGKA.match(kiri[0].teks):
        data["urutan"] = int(kiri[0].teks)
        kiri = kiri[1:]
    data["nama"] = bersihkan_nama(" ".join(k.teks for k in kiri))
    kanan = [k for k in b.kata if k.vx > nik.vx + 2]

    if pusat:
        indeks_nik = min(range(len(pusat)), key=lambda i: abs(pusat[i] - nik.vx))
        kanan_pusat = pusat[indeks_nik + 1:]
        if len(kanan_pusat) >= len(FIELD_TABEL1) - 1:
            data.update(_petakan_kolom(kanan, kanan_pusat, FIELD_TABEL1[1:]))
        else:
            data.update(_tebak_urutan(kanan))
            data["_metode_kolom"] = "urutan"
    else:
        data.update(_tebak_urutan(kanan))
        data["_metode_kolom"] = "urutan"
    return data


def _petakan_kolom(kata: list[Kata], pusat: list[float], nama_field: list[str]) -> dict:
    batas = [(pusat[i] + pusat[i + 1]) / 2 for i in range(len(pusat) - 1)]
    hasil: dict[str, str] = {n: "" for n in nama_field}
    for k in kata:
        if SAMPAH.match(k.teks):
            continue
        indeks = 0
        while indeks < len(batas) and k.vx > batas[indeks]:
            indeks += 1
        if indeks < len(nama_field) and k.vx <= pusat[-1] + 40:
            hasil[nama_field[indeks]] = (hasil[nama_field[indeks]] + " " + k.teks).strip()
    return {n: (v or "") for n, v in hasil.items()}


def _tebak_urutan(kata: list[Kata]) -> dict:
    teks = [k.teks for k in kata if not SAMPAH.match(k.teks)]
    hasil: dict[str, str] = {}
    if not teks:
        return hasil
    if jenis_kelamin(teks[0]):
        hasil["jenis_kelamin"] = teks[0]
        teks = teks[1:]
    sisa = []
    for t in teks:
        iso = tanggal_iso(t)
        if iso and "tanggal_lahir" not in hasil:
            hasil["tanggal_lahir"] = iso
        elif normal(t) in AGAMA and "agama" not in hasil:
            hasil["agama"] = AGAMA[normal(t)]
        else:
            sisa.append(t)
    if sisa:
        hasil["tempat_lahir"] = sisa[0]
        sisa = sisa[1:]
    pecah = next(
        (i for i, t in enumerate(sisa) if any(k in normal(t) for k in PEKERJAAN_KATA)),
        None,
    )
    if pecah is not None:
        hasil["pendidikan"] = " ".join(sisa[:pecah])
        hasil["pekerjaan"] = " ".join(sisa[pecah:])
    elif sisa:
        hasil["pendidikan"] = " ".join(sisa)
    if sisa:
        kandidat_gol = sisa[-1].upper()
        if kandidat_gol in ("A", "B", "AB", "O", "TIDAK TAHU"):
            hasil["golongan_darah"] = kandidat_gol
    return hasil


def _baris_tabel_kedua(b: Baris) -> bool:
    teks = [k.teks for k in b.kata if not SAMPAH.match(k.teks)]
    if not teks or not ANGKA.match(teks[0]) or not (1 <= int(teks[0]) <= 10):
        return False
    n = normal(" ".join(teks))
    return any(kunci in n for kunci in ("wni", "wna", "kawin", "cerai", "kepala", "istri", "anak"))


KATA_STRUKTUR = {
    "belum", "kawin", "tercatat", "cerai", "hidup", "mati", "kepala", "keluarga",
    "istri", "isteri", "anak", "menantu", "cucu", "orang", "tua", "mertua",
    "famili", "lain", "lainnya", "wni", "wna", "tidak", "tahu",
}


def _struktur(teks: str) -> bool:
    n = normal(teks)
    if not n:
        return True
    if n in KATA_STRUKTUR or n in AGAMA:
        return True
    return any(normal(frasa) == n for frasa in (*STATUS_KAWIN, *HUBUNGAN))


def _keluarga_nilai(nilai: list[str]) -> dict:
    """Ambil field tabel kedua dari deretan nilai (tanpa bergantung posisi)."""
    bersih = [v for v in nilai if v and v != "-"]
    gabung = normal(" ".join(bersih))
    hasil: dict[str, str] = {}

    for frasa in status_kawin_urut():
        if normal(frasa) in gabung:
            hasil["status_perkawinan"] = frasa.upper()
            break
    iso = tanggal_iso(" ".join(bersih))
    if iso:
        hasil["tanggal_perkawinan"] = iso
    for frasa in HUBUNGAN:
        if normal(frasa) in gabung:
            hasil["status_hubungan"] = frasa.upper()
            break
    if "wni" in gabung:
        hasil["kewarganegaraan"] = "WNI"
    elif "wna" in gabung:
        hasil["kewarganegaraan"] = "WNA"

    sisa = [v for v in bersih if not _struktur(v) and not tanggal_iso(v)]
    if len(sisa) >= 2:
        hasil["nama_ayah"] = bersihkan_nama(sisa[0]) or ""
        hasil["nama_ibu"] = bersihkan_nama(" ".join(sisa[1:])) or ""
    elif len(sisa) == 1:
        hasil["nama_ayah"] = bersihkan_nama(sisa[0]) or ""
    return {k: v for k, v in hasil.items() if v}


def _tabel_kedua_teks(baris: list[str]) -> list[dict]:
    hasil: list[dict] = []
    i = 0
    while i < len(baris):
        if not ANGKA.match(baris[i]):
            i += 1
            continue
        nilai: list[str] = []
        j = i + 1
        while j < len(baris) and not ANGKA.match(baris[j]) and len(nilai) < 9:
            nilai.append(baris[j])
            j += 1
        entri = _keluarga_nilai(nilai)
        entri["urutan"] = int(baris[i])
        hasil.append(entri)
        i = j
    return hasil


def _baris_keluarga(b: Baris) -> dict:
    kata = [k for k in b.kata if not SAMPAH.match(k.teks) and not ANGKA.match(k.teks)]
    hasil = _keluarga_nilai([k.teks for k in kata])
    hasil.pop("nama_ayah", None)
    hasil.pop("nama_ibu", None)

    sisa = [
        k for k in kata
        if not _struktur(k.teks) and not tanggal_iso(k.teks) and len(k.teks) > 1
    ]
    if len(sisa) >= 2:
        celah, posisi = max(
            ((sisa[i + 1].vx - sisa[i].vx, i) for i in range(len(sisa) - 1)),
            default=(0.0, 0),
        )
        belah = posisi + 1 if celah >= 10 else 1
        hasil["nama_ayah"] = bersihkan_nama(" ".join(k.teks for k in sisa[:belah])) or ""
        hasil["nama_ibu"] = bersihkan_nama(" ".join(k.teks for k in sisa[belah:])) or ""
    elif len(sisa) == 1:
        hasil["nama_ayah"] = bersihkan_nama(sisa[0].teks) or ""
    return {k: v for k, v in hasil.items() if v}


def status_kawin_urut() -> list[str]:
    return sorted(STATUS_KAWIN, key=len, reverse=True)


# --------------------------------------------------------------------------- #
# Finalisasi: normalisasi field + skor
# --------------------------------------------------------------------------- #

def _finalisasi(hasil: HasilHalaman) -> None:
    for a in hasil.anggota:
        a.pop("_metode_kolom", None)
        a["nama"] = bersihkan_nama(a.get("nama") or "")
        a["nik"] = a["nik"] if a.get("nik") and NIK.match(a["nik"]) else None
        a["jenis_kelamin"] = jenis_kelamin(a.get("jenis_kelamin") or "")
        a["tanggal_lahir"] = tanggal_iso(a.get("tanggal_lahir") or "")

        gabung = " ".join(
            str(a.get(k) or "") for k in ("agama", "pendidikan", "pekerjaan", "golongan_darah")
        )
        a["agama"] = _pulih(a.get("agama"), gabung, "agama", KANONIK_AGAMA, 0.72, 2) or _teks_bersih(a.get("agama"))
        a["pendidikan"] = _pulih(a.get("pendidikan"), gabung, "pendidikan", KANONIK_PENDIDIKAN, 0.78, 3) or _teks_bersih(a.get("pendidikan"))
        a["pekerjaan"] = _pulih(a.get("pekerjaan"), gabung, "pekerjaan", KANONIK_PEKERJAAN, 0.78, 4) or _teks_bersih(a.get("pekerjaan"))
        a["golongan_darah"] = _pulih(a.get("golongan_darah"), gabung, "golongan_darah", KANONIK_GOL_DARAH, 0.9, 2) or _teks_bersih(a.get("golongan_darah"))

        for kunci in ("tempat_lahir", "status_hubungan", "status_perkawinan",
                      "kewarganegaraan", "nama_ayah", "nama_ibu"):
            a[kunci] = _teks_bersih(a.get(kunci))
        a["tanggal_perkawinan"] = tanggal_iso(a.get("tanggal_perkawinan") or "")
    hasil.anggota = [a for a in hasil.anggota if a.get("nama") or a.get("nik")]
    hasil.skor = _hitung_skor(hasil)


def _pulih(nilai, gabung: str, kunci: str, daftar: list[str], ambang: float, maks: int) -> str | None:
    """Tentukan nilai kanonik: nilai sendiri dulu, lalu seluruh teks baris."""
    kandidat = [str(nilai)] if nilai else []
    kandidat.append(gabung)
    for teks in kandidat:
        hasil = _alias(kunci, teks) or _kanonik(teks, daftar, ambang)
        if hasil:
            return hasil
    return _cari_frasa(gabung, daftar, maks, ambang)


def _alias(kunci: str, teks: str) -> str | None:
    n = normal(teks)
    if kunci == "agama":
        if "slam" in n or "islm" in n:
            return "ISLAM"
        if "katholik" in n or "katolik" in n:
            return "KATHOLIK"
        if "kristen" in n:
            return "KRISTEN"
        if "hindu" in n:
            return "HINDU"
        if "buddha" in n or "budha" in n:
            return "BUDDHA"
        if "konghucu" in n:
            return "KONGHUCU"
    elif kunci == "golongan_darah":
        if "tahu" in n:
            return "TIDAK TAHU"
        if n in ("a", "b", "ab", "o"):
            return n.upper()
    elif kunci == "pendidikan":
        if "sekolah" in n and any(x in n for x in ("belum", "blm", "tidak", "tloak", "beu")):
            return "TIDAK/BELUM SEKOLAH"
    elif kunci == "pekerjaan":
        if "bekerja" in n and any(x in n for x in ("belum", "tidak", "blm", "beu")):
            return "BELUM/TIDAK BEKERJA"
        if "mengurus" in n:
            return "MENGURUS RUMAH TANGGA"
        if "pelajar" in n or "mahasiswa" in n:
            return "PELAJAR/MAHASISWA"
        if "karyawan" in n and "swasta" in n:
            return "KARYAWAN SWASTA"
    return None


def _cari_frasa(teks: str, daftar: list[str], maks_kata: int, ambang: float) -> str | None:
    kata = [k for k in re.split(r"\s+", teks) if k]
    terbaik, skor = None, 0.0
    for i in range(len(kata)):
        for j in range(i + 1, min(i + maks_kata, len(kata)) + 1):
            jendela = normal(" ".join(kata[i:j]))
            for kandidat in daftar:
                rasio = mirip(jendela, normal(kandidat))
                if rasio > skor:
                    terbaik, skor = kandidat, rasio
    return terbaik if skor >= ambang else None


def _teks_bersih(nilai: str | None) -> str | None:
    if not nilai:
        return None
    teks = rapi(nilai).upper()
    return teks or None


def _hitung_skor(hasil: HasilHalaman) -> float:
    if not hasil.anggota:
        return 0.0
    inti = ("nama", "nik", "jenis_kelamin", "tempat_lahir", "tanggal_lahir", "agama")
    terisi = sum(1 for a in hasil.anggota for f in inti if a.get(f))
    rasio = terisi / (len(hasil.anggota) * len(inti))
    if hasil.nomor_kk:
        rasio = min(1.0, rasio + 0.1)
    return round(rasio, 3)


def _vertikal(mentah: list[tuple]) -> bool:
    """Mayoritas kata berorientasi vertikal (text layer hasil scan diputar 90°)."""
    alfa = [w for w in mentah if len(w[4]) >= 3 and any(c.isalpha() for c in w[4])]
    sampel = alfa or mentah
    if not sampel:
        return False
    horizontal = sum(1 for w in sampel if (w[2] - w[0]) >= (w[3] - w[1]))
    return horizontal * 2 < len(sampel)


def parse_halaman(halaman: fitz.Page) -> HasilHalaman:
    """Pilih jalur parsing berdasarkan struktur text layer halaman."""
    mentah = halaman.get_text("words")
    teks = halaman.get_text("text")
    baris_berlabel = sum(1 for ln in teks.splitlines() if ln.strip().startswith(":"))
    if not _vertikal(mentah) and baris_berlabel >= 3:
        return parse_baris_teks(teks)
    return parse_koordinat(halaman)
