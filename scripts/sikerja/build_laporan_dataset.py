#!/usr/bin/env python3
"""Susun ``data/<periode>.json`` (5 kolom SIKERJA) dari index kejadian + taksonomi.

Aturan yang diterapkan (disetujui pemilik data, 2026-11-29):

- **R1/R2 blok kerja**: 2 baris per hari kerja — PAGI 08:00–12:00, SIANG 13:00–16:00.
  Kegiatan pelaksanaan ditempatkan menurut jam dokumen (< 12:00 → PAGI, ≥ 12:00 → SIANG).
- **R3 taksonomi**: kolom A = opsi kanonik (teks persis) hasil ``config/sikerja/taksonomi-skp.json``.
- **R4 sumber tanggal**: pelaksanaan → tanggal acara; dokumentasi → tanggal dokumen.
- **R5 multi-hari**: satu baris per hari kerja.
- **R6 maksimal 2 baris/hari**; pelaksanaan menang atas dokumentasi; sisanya ``TANPA_SLOT``.
- **R7 kolom E**: kalimat formal gabungan A + D (EYD), dengan guardrail token —
  tidak boleh memunculkan akronim/angka yang tidak ada di A atau D.

Keluaran: ``workspace/sikerja_kemendagri/data/<periode>.json`` + ``penempatan.json``
(jejak keputusan per baris). Tidak menyentuh portal.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "workspace" / "sikerja_kemendagri"))

from core.guard import normalize_whitespace  # noqa: E402

WIB = timezone(timedelta(hours=7))
TAKSONOMI_DEFAULT = REPO_ROOT / "config" / "sikerja" / "taksonomi-skp.json"
HEADER = [
    "Uraian Tugas",
    "Tanggal, Jam Mulai",
    "Tanggal, Jam Selesai",
    "Keterangan Pekerjaan",
    "Perbaikan Keterangan Pekerjaan",
]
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

# Perluasan singkatan EYD (hanya yang sudah lazim pada naskah dinas Bangda).
EYD = {
    "RUU": "Rancangan Undang-Undang",
    "UU": "Undang-Undang",
    "Perpres": "Peraturan Presiden",
    "Perppu": "Peraturan Pemerintah Pengganti Undang-Undang",
    "Permendagri": "Peraturan Menteri Dalam Negeri",
    "Kemendagri": "Kementerian Dalam Negeri",
    "DIM": "Daftar Inventarisasi Masalah",
    "ND": "Nota Dinas",
    "Rakor": "rapat koordinasi",
    "K/L": "kementerian/lembaga",
    "SOP": "prosedur operasional standar",
}
_RE_EYD = re.compile(
    r"\b(" + "|".join(sorted((re.escape(k) for k in EYD), key=len, reverse=True)) + r")\b"
)

POLA_E = {
    1: "Memeriksa, mengagendakan, dan menyimpan {d}.",
    2: "Menyusun laporan {d}.",
    3: "Mengumpulkan, menganalisis, dan mengevaluasi data {d}.",
    4: "Meminta data dan informasi terkait {d}.",
    5: "Menentukan teknis penyusunan laporan pelaksanaan tugas terkait {d}.",
    6: "Melakukan tata kelola layanan teknis berupa {d}.",
    7: "Melaksanakan {d} sesuai penugasan pimpinan.",
    8: "Melaksanakan {d} sesuai perintah pimpinan.",
}


def muat_taksonomi(path: Path) -> dict:
    """Baca manifest taksonomi dan siapkan peta nomor -> teks kanonik."""

    data = json.loads(path.read_text(encoding="utf-8"))
    data["_teks"] = {item["no"]: item["teks_kanonik"] for item in data["opsi"]}
    data["_kategori"] = {item["no"]: item["kategori"] for item in data["opsi"]}
    return data


def pilih_opsi(jenis_naskah: str, kegiatan: str, taksonomi: dict) -> tuple[int, str, str]:
    """Tentukan nomor opsi kanonik: default jenis naskah, lalu override kata kunci."""

    jenis = (jenis_naskah or "").strip().lower()
    nomor = taksonomi["pemetaan_default"].get(jenis)
    alasan = f"jenis_naskah '{jenis}'"
    if nomor is None:
        nomor = 7
        alasan = f"jenis_naskah '{jenis}' tidak terdaftar → fallback opsi 7"

    rendah = kegiatan.lower()
    for aturan in taksonomi.get("override", []):
        syarat = aturan.get("syarat", {})
        if syarat.get("bukti_kehadiran"):
            continue
        berlaku = [j.lower() for j in syarat.get("berlaku_untuk", [])]
        if berlaku and jenis not in berlaku:
            continue
        kunci = syarat.get("kata_kunci_isi") or []
        cocok = next((kata for kata in kunci if kata in rendah), None)
        if cocok:
            nomor = aturan["opsi"]
            alasan = f"override '{aturan['nama']}': kata kunci {cocok!r}"
            break

    return nomor, taksonomi["_teks"][nomor], alasan


def perluas_eyd(teks: str) -> str:
    """Jabarkan singkatan baku tanpa menambah fakta baru."""

    return _RE_EYD.sub(lambda cocok: EYD[cocok.group(1)], teks)


def kalimat_baku(teks: str) -> str:
    """Jadikan sentence case; akronim, angka, dan kutipan dipertahankan apa adanya."""

    hasil: list[str] = []
    for segmen in re.split(r'("[^"]*")', _rapikan(teks)):
        if not segmen.strip():
            continue
        if segmen.startswith('"'):
            hasil.append(segmen)
            continue
        for kata in segmen.split():
            inti = re.sub(r"[^A-Za-z]", "", kata)
            if inti and inti.isupper() and len(inti) >= 2:
                hasil.append(kata)
            elif inti.lower() in BULAN:
                hasil.append(kata[:1].upper() + kata[1:].lower())
            elif not hasil:
                hasil.append(kata[:1].upper() + kata[1:].lower() if inti else kata)
            else:
                hasil.append(kata.lower() if inti else kata)
    return " ".join(hasil)


def token_fakta(teks: str) -> set[str]:
    """Akronim + angka yang dianggap fakta (bukan kata biasa)."""

    return set(re.findall(r"\b[A-Z]{2,}\b|\d+", teks))


def _rapikan(teks: str) -> str:
    """Rapikan spasi & tanda hubung ganda tanpa mengubah kata."""

    rapi = normalize_whitespace(teks)
    return re.sub(r"(\w)-\s+(\w)", r"\1-\2", rapi)


def _buang_prefiks(teks: str) -> str:
    """Buang prefiks generik ('Kegiatan …') agar tidak jadi 'laporan kegiatan'."""

    return re.sub(r"^(?:Kegiatan|Acara)\s+", "", teks, flags=re.IGNORECASE)


def _huruf_kecil_awal(teks: str) -> str:
    """Huruf kecil pada kata pertama (akronim tetap huruf besar)."""

    kata, _, sisa = teks.partition(" ")
    if kata.isupper() and len(kata) >= 2:
        return teks
    return kata.lower() + (f" {sisa}" if sisa else "")


_UNIT_PENYELENGGARA = re.compile(
    r"^(direktorat|sekretariat|biro|inspektorat|kementerian|badan|deputi|asisten)\b", re.IGNORECASE
)


def unit_pengirim(nilai: str) -> str:
    """Ambil nama unit (bukan nama orang) untuk frasa 'dari …' pada kolom E."""

    rapi = normalize_whitespace(nilai)
    if not rapi:
        return ""
    bagian = [item.strip() for item in re.split(r"\s+-\s+", rapi) if item.strip()]
    for calon in bagian:
        if _UNIT_PENYELENGGARA.match(calon):
            return calon
    return rapi if _UNIT_PENYELENGGARA.match(rapi) else ""


_RE_TENTANG = re.compile(r"\btentang\s+([^.;]{8,170})", re.IGNORECASE)


_KATA_GANTUNG = {
    "dan", "atau", "dalam", "ke", "dari", "untuk", "yang", "pada", "dengan",
    "serta", "di", "sebagai", "terhadap", "bagi", "oleh", "antara",
}


def pecah_keterangan(keterangan: str) -> tuple[str, str]:
    """Pisahkan kalimat pertama (acara) dari kalimat substansi berikutnya."""

    bersih = _rapikan(keterangan)
    bagian = [b.strip(" .;:") for b in re.split(r"(?<=\.)\s+", bersih) if b.strip(" .;:")]
    if not bagian:
        return "", ""
    return bagian[0], ". ".join(bagian[1:])


def lengkapi_tentang(kegiatan: str, substansi: str) -> str:
    """Lengkapi perihal yang menggantung ('… Surat Edaran Menteri Dalam Negeri')
    dengan klausa 'tentang …' dari body surat.
    """

    if re.search(r"\btentang\b", kegiatan, re.IGNORECASE):
        return kegiatan
    cocok = _RE_TENTANG.search(substansi or "")
    if not cocok:
        return kegiatan
    klausa = re.sub(r"\s*sebagaimana terlampir.*$", "", cocok.group(1), flags=re.IGNORECASE)
    klausa = klausa.strip(" ,;:")
    if len(klausa) > 170:
        potong = klausa[:170]
        koma = potong.rfind(",")
        klausa = potong[:koma] if koma >= 100 else potong.rsplit(" ", 1)[0]
    kata = klausa.split()
    while kata and kata[-1].lower().strip(",.;:") in _KATA_GANTUNG:
        kata.pop()
    klausa = " ".join(kata).strip(" ,;:")
    if len(klausa) < 8:
        return kegiatan
    return f"{kegiatan.rstrip(' .;:')} tentang {klausa}"


def substansi_berguna(kegiatan: str, substansi: str) -> bool:
    """True bila substansi menambah informasi (bukan sekadar mengulang uraian acara)."""

    if not substansi:
        return False
    kata_acara = {k for k in re.findall(r"[a-z]{4,}", kegiatan.lower())}
    if not kata_acara:
        return True
    kata_substansi = {k for k in re.findall(r"[a-z]{4,}", substansi.lower())}
    return len(kata_acara & kata_substansi) / len(kata_acara) < 0.6


def buat_e(
    nomor: int,
    uraian_a: str,
    keterangan_d: str,
    peran: str | None = None,
    nomor_surat: str = "",
    penyelenggara: str = "",
) -> tuple[str, str]:
    """Susun kolom E dari A + D, lalu uji guardrail token fakta.

    ``peran``/``nomor_surat``/``penyelenggara`` hanya diisi dari keputusan pemilik
    data atau isi surat (data dukung), bukan tambahan fakta dari mesin.
    """

    utama, lanjutan = pecah_keterangan(keterangan_d)
    inti = _huruf_kecil_awal(
        kalimat_baku(perluas_eyd(_buang_prefiks(utama))).rstrip(" .;:")
    )
    e = POLA_E[nomor].format(d=inti)
    if peran:
        e = e.rstrip(".") + f" sebagai {peran}."
    if lanjutan:
        kalimat_lanjutan = kalimat_baku(perluas_eyd(lanjutan)).rstrip(" .;:")
        if kalimat_lanjutan:
            e = e.rstrip(".") + ". " + kalimat_lanjutan + "."
    unit = unit_pengirim(penyelenggara)
    if nomor_surat and "xxx" in nomor_surat.lower():
        ekor = " berdasarkan dokumen draf (nomor belum ditetapkan)"
        if unit:
            ekor += f" dari {unit}"
        e = e.rstrip(".") + ekor + "."
    elif nomor_surat:
        ekor = f" sesuai surat Nomor {nomor_surat}"
        if unit:
            ekor += f" dari {unit}"
        e = e.rstrip(".") + ekor + "."
    e = re.sub(r"\bjum'at\b", "Jumat", e, flags=re.IGNORECASE).replace("'", "")
    semesta = (
        token_fakta(perluas_eyd(uraian_a))
        | token_fakta(perluas_eyd(keterangan_d))
        | token_fakta(nomor_surat)
        | token_fakta(penyelenggara)
    )
    sisa = token_fakta(e) - semesta
    if sisa:
        return keterangan_d, "E jatuh ke D (token baru: " + ", ".join(sorted(sisa)) + ")"
    return e, "E dari template A+D + data dukung (EYD, tanpa fakta baru)"


def _normal(teks: object) -> str:
    return normalize_whitespace(teks).lower()


def _slug(teks: str, lebar: int = 45) -> str:
    return re.sub(r"[^a-z0-9]+", "-", _normal(teks))[:lebar].strip("-")


def ekspansi_multi_hari(catatan: str, tanggal: date, maks_hari: int = 5) -> list[date]:
    """Ambil rentang MULTI_HARI dari catatan index; default satu hari.

    Rentang lebih dari ``maks_hari`` dianggap salah baca (mis. pindaian yang
    memuat beberapa tanggal acara sekaligus) sehingga hanya hari pertama dipakai.
    """

    cocok = re.search(
        r"MULTI_HARI\s+(\d{4}-\d{2}-\d{2})\s+s\.d\.\s+(\d{4}-\d{2}-\d{2})", catatan or ""
    )
    if not cocok:
        return [tanggal]
    awal = date.fromisoformat(cocok.group(1))
    akhir = date.fromisoformat(cocok.group(2))
    if akhir < awal or (akhir - awal).days + 1 > maks_hari:
        return [tanggal]
    return [date.fromordinal(o) for o in range(awal.toordinal(), akhir.toordinal() + 1)]


def cocokkan_dokumentasi(item: dict, daftar: list[dict]) -> dict | None:
    """Cocokkan kejadian dengan keputusan 'dokumentasi saja' (tidak dihadiri).

    Bila aturan menyebut ``berkas`` dan ``penanda``, **keduanya** harus cocok agar
    frasa umum (mis. "Pengelolaan Keuangan Daerah") tidak menyeret dokumen lain.
    """

    for aturan in daftar:
        penanda = (aturan.get("penanda") or "").lower()
        berkas = (aturan.get("berkas") or "").lower()
        if not penanda and not berkas:
            continue
        cocok_berkas = bool(berkas) and berkas == item["file"].lower()
        cocok_penanda = bool(penanda) and penanda in item["kegiatan"].lower()
        if (berkas and penanda and cocok_berkas and cocok_penanda) or (
            berkas and not penanda and cocok_berkas
        ) or (penanda and not berkas and cocok_penanda):
            return aturan
    return None


def normalkan(
    muatan: dict,
    asal: str,
    dokumentasi_saja: list[dict] | None = None,
    jam_per_hari: list[dict] | None = None,
) -> list[dict]:
    """Ubah event index/SRIKANDI menjadi struktur internal per hari."""

    keluar: list[dict] = []
    for item in muatan.get("events", []):
        tanggal = item.get("tanggal")
        if not tanggal:
            continue
        hari_ini = date.fromisoformat(tanggal)
        jenis = (item.get("jenis_naskah") or item.get("kategori") or "").strip()
        sumber = (item.get("sumber") or [{}])[0]
        aturan = cocokkan_dokumentasi(
            {
                "kegiatan": item.get("kegiatan", ""),
                "file": sumber.get("file", ""),
            },
            dokumentasi_saja or [],
        )
        if aturan:
            hari_list = [date.fromisoformat(aturan["tanggal"])]
            jenis = "surat_masuk"
            jam_mulai = None
            catatan = f"{item.get('catatan', '')}; DOKUMENTASI_SAJA: {aturan.get('catatan', '')}"
        else:
            hari_list = ekspansi_multi_hari(item.get("catatan", ""), hari_ini)
            jam_mulai = item.get("jam_mulai")
            catatan = item.get("catatan", "")
        for hari in hari_list:
            jam = jam_mulai
            peran = None
            for aturan_jam in jam_per_hari or []:
                if (
                    aturan_jam.get("berkas", "").lower() in sumber.get("file", "").lower()
                    and aturan_jam.get("tanggal") == hari.isoformat()
                ):
                    jam = aturan_jam["jam"]
                    peran = aturan_jam.get("peran")
            keluar.append(
                {
                    "sumber_id": item.get("id", ""),
                    "asal": asal,
                    "tanggal": hari,
                    "jam_mulai": jam,
                    "peran": peran,
                    "jenis_naskah": jenis,
                    "kegiatan": normalize_whitespace(item.get("kegiatan")),
                    "nomor": normalize_whitespace(item.get("nomor_surat")),
                    "pengirim": normalize_whitespace(item.get("pengirim")),
                    "file": sumber.get("file", ""),
                    "lokasi": sumber.get("lokasi", ""),
                    "confidence": sumber.get("confidence", 1.0),
                    "catatan": catatan,
                    "penyelenggara": normalize_whitespace(
                        item.get("penyelenggara") or item.get("pengirim")
                    ),
                    "substansi": normalize_whitespace(item.get("substansi")),
                    "status_dokumen": (
                        "draf"
                        if "xxx" in normalize_whitespace(item.get("nomor_surat")).lower()
                        else "final"
                    ),
                }
            )
    return keluar


def acara_tambahan(daftar: list[dict]) -> list[dict]:
    """Bangun kejadian dari keputusan manusia (acara yang dibuktikan pemilik data).

    Dipakai untuk kegiatan yang buktinya di luar folder/DB (mis. undangan yang
    hanya tercatat di SRIKANDI) dan ditetapkan sendiri tanggal serta jamnya.
    """

    keluar: list[dict] = []
    for indeks, aturan in enumerate(daftar, start=1):
        if not aturan.get("tanggal"):
            continue
        keluar.append(
            {
                "sumber_id": aturan.get("id") or f"MAN-{indeks:03d}",
                "asal": "manual",
                "tanggal": date.fromisoformat(aturan["tanggal"]),
                "jam_mulai": aturan.get("jam"),
                "jenis_naskah": aturan.get("jenis_naskah", "undangan"),
                "kegiatan": normalize_whitespace(
                    aturan.get("kegiatan") or aturan.get("penanda", "")
                ),
                "nomor": normalize_whitespace(aturan.get("nomor", "")),
                "pengirim": "",
                "file": aturan.get("berkas", ""),
                "lokasi": "keputusan pemilik data",
                "confidence": 1.0,
                "catatan": aturan.get("catatan", ""),
                "paksa_opsi": aturan.get("opsi"),
                "peran": aturan.get("peran"),
                "perbaikan": normalize_whitespace(aturan.get("perbaikan", "")),
            }
        )
    return keluar


def gabung(daftar_per_asal: list[list[dict]]) -> tuple[list[dict], list[dict]]:
    """Gabungkan sumber (M1/M2): folder menang, SRIKANDI melengkapi metadata."""

    utama: dict[str, dict] = {}
    peta_isi: dict[str, dict] = {}
    dibuang: list[dict] = []
    urutan = sorted(daftar_per_asal, key=lambda isi: 0 if isi and isi[0]["asal"] == "folder" else 1)

    for isi in urutan:
        for item in isi:
            if item["asal"] == "manual":
                utama[f"manual|{item['sumber_id']}"] = item
                continue
            kunci = (
                f"{item['tanggal']}|{item['nomor'].lower()}"
                if item["nomor"]
                else f"{item['tanggal']}|{_slug(item['kegiatan'])}"
            )
            kunci_isi = f"{item['tanggal']}|{_slug(item['kegiatan'])}"
            ada = utama.get(kunci)
            if ada is None:
                kembar_isi = peta_isi.get(kunci_isi)
                if kembar_isi is not None and kembar_isi["sumber_id"] != item["sumber_id"]:
                    dibuang.append(
                        {
                            "sumber_id": item["sumber_id"],
                            "file": item["file"],
                            "alasan": "DUPLIKAT_KONTEN",
                            "kutipan": item["kegiatan"][:160],
                            "catatan": f"uraian sama dengan {kembar_isi['sumber_id']} (nomor berbeda)",
                        }
                    )
                    continue
                utama[kunci] = item
                peta_isi.setdefault(kunci_isi, item)
                continue
            if item["asal"] != ada["asal"]:
                ada["nomor"] = ada["nomor"] or item["nomor"]
                ada["pengirim"] = ada["pengirim"] or item["pengirim"]
                dibuang.append(
                    {
                        "sumber_id": item["sumber_id"],
                        "file": item["file"],
                        "alasan": "DUPLIKAT_LINTAS_SUMBER",
                        "kutipan": item["kegiatan"][:160],
                        "catatan": f"digabung ke {ada['sumber_id']} ({ada['asal']})",
                    }
                )
            else:
                dibuang.append(
                    {
                        "sumber_id": item["sumber_id"],
                        "file": item["file"],
                        "alasan": "DUPLIKAT",
                        "kutipan": item["kegiatan"][:160],
                        "catatan": f"kembar dalam sumber sama dengan {ada['sumber_id']}",
                    }
                )
    return list(utama.values()), dibuang


def blok_untuk(jam: str | None, blok_kerja: list[dict]) -> dict | None:
    """Pilih blok kerja dari jam dokumen; None bila jam tidak ada."""

    if not jam:
        return None
    return blok_kerja[0] if jam < "12:00" else blok_kerja[1]


def _dipilih(item: dict, penanda: str) -> bool:
    """Cocokkan keputusan manusia dengan kejadian: id ATAU potongan uraian.

    ID kejadian (``EV-xxxx``) dapat bergeser ketika index dibangun ulang, sehingga
    penanda berbasis uraian lebih tahan lama.
    """

    if not penanda:
        return False
    return item["sumber_id"] == penanda or penanda.lower() in item["kegiatan"].lower()


def susun(
    kejadian: list[dict],
    taksonomi: dict,
    awal: date,
    akhir: date,
    sekarang: datetime,
    pilihan: dict[str, str] | None = None,
):
    """Tempatkan kejadian ke slot blok kerja (maks 2/hari) dan siapkan baris.

    ``pilihan`` memuat keputusan manusia: ``{"2026-11-19": "Harmonisasi Kemenkum"}`` —
    kejadian yang cocok (id atau potongan uraian) didahulukan pada blok yang sama.
    """

    pilihan = pilihan or {}
    aturan = taksonomi["aturan"]
    blok_kerja = aturan["blok_kerja"]
    maks = int(aturan["maks_baris_per_hari"])
    diterima: list[dict] = []
    ditolak: list[dict] = []

    per_hari: dict[date, list[dict]] = defaultdict(list)
    for item in kejadian:
        if not (awal <= item["tanggal"] <= akhir):
            ditolak.append({**item, "alasan": "DI_LUAR_PERIODE"})
            continue
        if item["tanggal"].weekday() >= 5:
            ditolak.append({**item, "alasan": "AKHIR_PEKAN"})
            continue
        if not item["kegiatan"]:
            ditolak.append({**item, "alasan": "TANPA_KEGIATAN"})
            continue
        if item["jam_mulai"]:
            jam = datetime.strptime(item["jam_mulai"], "%H:%M").time()
            if datetime.combine(item["tanggal"], jam, WIB) > sekarang:
                ditolak.append({**item, "alasan": "MASA_DEPAN"})
                continue
        per_hari[item["tanggal"]].append(item)

    for hari in sorted(per_hari):
        isi = per_hari[hari]
        dipilih = pilihan.get(hari.isoformat(), "")
        pelaksanaan = sorted(
            (e for e in isi if e["jam_mulai"]),
            key=lambda e: (
                0 if _dipilih(e, dipilih) else 1,
                0 if e.get("asal") == "manual" else 1,
                e["jam_mulai"],
                e["nomor"],
                e["sumber_id"],
            ),
        )
        dokumentasi = sorted(
            (e for e in isi if not e["jam_mulai"]),
            key=lambda e: (0 if _dipilih(e, dipilih) else 1, e["nomor"], e["sumber_id"]),
        )
        slot: dict[str, dict] = {}
        for item in pelaksanaan + dokumentasi:
            blok = blok_untuk(item["jam_mulai"], blok_kerja)
            if blok is None:
                blok = next((b for b in blok_kerja if b["nama"] not in slot), None)
            if blok is None or blok["nama"] in slot or len(slot) >= maks:
                ditolak.append({**item, "alasan": "TANPA_SLOT"})
                continue
            slot[blok["nama"]] = {**item, "blok": blok}
        diterima.extend(slot.values())

    diterima.sort(key=lambda e: (e["tanggal"], e["blok"]["mulai"]))
    return diterima, ditolak


def rentang_bulan(periode: str) -> tuple[date, date]:
    """Ubah ``"November 2026"`` menjadi (awal, akhir) bulan."""

    cocok = re.search(r"([A-Za-z]+)\s+(20\d{2})", periode)
    if not cocok or cocok.group(1).lower() not in BULAN:
        raise SystemExit(f"periode tidak dikenali: {periode!r} (contoh: 'November 2026')")
    bulan, tahun = BULAN[cocok.group(1).lower()], int(cocok.group(2))
    awal = date(tahun, bulan, 1)
    berikutnya = date(tahun + (bulan == 12), (bulan % 12) + 1, 1)
    return awal, date.fromordinal(berikutnya.toordinal() - 1)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Susun data/<periode>.json (5 kolom SIKERJA) dari index kejadian"
    )
    parser.add_argument("--index", required=True, help="Path index.json (sumber folder)")
    parser.add_argument(
        "--tambahan", action="append", default=[], help="JSON kejadian tambahan (mis. SRIKANDI)"
    )
    parser.add_argument("--taksonomi", default=str(TAKSONOMI_DEFAULT), help="Manifest taksonomi SKP")
    parser.add_argument("--periode", default="November 2026", help="Periode target")
    parser.add_argument("--keluaran", required=True, help="Path data/<periode>.json")
    parser.add_argument("--penempatan", default="", help="Path jejak keputusan penempatan")
    parser.add_argument(
        "--pilihan",
        default="",
        help='JSON keputusan slot manusia, mis. {"2026-11-19": "EV-0009"}',
    )
    parser.add_argument("--dry-run", action="store_true", help="Hitung saja, tanpa menulis berkas")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    taksonomi = muat_taksonomi(Path(args.taksonomi))
    awal, akhir = rentang_bulan(args.periode)
    sekarang = datetime.now(WIB)
    pilihan: dict[str, str] = {}
    dokumentasi_saja: list[dict] = []
    jam_per_hari: list[dict] = []
    tambahan_acara: list[dict] = []
    perbaikan_kalimat: dict[str, str] = {}
    if args.pilihan:
        muatan_pilihan = json.loads(Path(args.pilihan).read_text(encoding="utf-8"))
        pilihan = muatan_pilihan.get("pilihan", muatan_pilihan)
        dokumentasi_saja = muatan_pilihan.get("dokumentasi_saja", [])
        jam_per_hari = muatan_pilihan.get("jam_per_hari", [])
        tambahan_acara = muatan_pilihan.get("tambahan_acara", [])
        perbaikan_kalimat = muatan_pilihan.get("perbaikan_kalimat", {})

    berkas_sumber = [(Path(args.index), "folder")] + [(Path(p), "srikandi") for p in args.tambahan]
    per_asal: list[list[dict]] = []
    for path, asal in berkas_sumber:
        if not path.is_file():
            raise SystemExit(f"berkas sumber tidak ditemukan: {path}")
        per_asal.append(
            normalkan(
                json.loads(path.read_text(encoding="utf-8")),
                asal,
                dokumentasi_saja,
                jam_per_hari,
            )
        )
    if tambahan_acara:
        per_asal.append(acara_tambahan(tambahan_acara))

    kejadian, dibuang = gabung(per_asal)
    diterima, ditolak = susun(kejadian, taksonomi, awal, akhir, sekarang, pilihan)

    baris: list[list[str]] = []
    penempatan: list[dict] = []
    hitung_opsi: dict[int, int] = {}
    for item in diterima:
        paksa = item.get("paksa_opsi")
        if paksa:
            nomor = int(paksa)
            teks_a = taksonomi["_teks"][nomor]
            alasan = "ditetapkan pemilik data (acara tambahan)"
        else:
            nomor, teks_a, alasan = pilih_opsi(
                item["jenis_naskah"], item["kegiatan"], taksonomi
            )
        asal_kegiatan = item["kegiatan"]
        keterangan = lengkapi_tentang(asal_kegiatan, item.get("substansi", ""))
        tentang_ditambah = keterangan != asal_kegiatan
        if not tentang_ditambah and substansi_berguna(
            keterangan, item.get("substansi", "")
        ):
            keterangan = f"{keterangan}. {item['substansi']}".strip()
        kunci_blok = f"{item['tanggal'].isoformat()}|{item['blok']['nama']}"
        override_e = item.get("perbaikan") or perbaikan_kalimat.get(kunci_blok, "")
        if override_e:
            teks_e = re.sub(r"\bjum'at\b", "Jumat", override_e, flags=re.IGNORECASE).replace("'", "")
            catatan_e = "disempurnakan pemilik data"
        else:
            teks_e, catatan_e = buat_e(
                nomor,
                teks_a,
                keterangan,
                item.get("peran"),
                item.get("nomor", ""),
                item.get("penyelenggara", ""),
            )
        hitung_opsi[nomor] = hitung_opsi.get(nomor, 0) + 1
        baris.append(
            [
                teks_a,
                f"{item['tanggal'].isoformat()} {item['blok']['mulai']}:00",
                f"{item['tanggal'].isoformat()} {item['blok']['selesai']}:00",
                keterangan,
                teks_e,
            ]
        )
        penempatan.append(
            {
                "sumber_id": item["sumber_id"],
                "asal": item["asal"],
                "file": item["file"],
                "lokasi": item["lokasi"],
                "tanggal": item["tanggal"].isoformat(),
                "blok": item["blok"]["nama"],
                "jam": f"{item['blok']['mulai']}-{item['blok']['selesai']}",
                "opsi_skp": nomor,
                "kategori_taksonomi": taksonomi["_kategori"][nomor],
                "alasan_mapping": alasan,
                "kolom_e": catatan_e,
                "substansi": item.get("substansi", ""),
                "status_dokumen": item.get("status_dokumen", "final"),
                "confidence": item["confidence"],
            }
        )

    muatan = {"values": [HEADER] + baris}
    ringkas = {
        "periode": args.periode,
        "dibuat": sekarang.isoformat(timespec="seconds"),
        "taksonomi": str(Path(args.taksonomi).relative_to(REPO_ROOT)),
        "baris": len(baris),
        "per_opsi": dict(sorted(hitung_opsi.items())),
        "tanpa_slot": [
            {"sumber_id": d["sumber_id"], "tanggal": d["tanggal"].isoformat(), "kegiatan": d["kegiatan"][:120]}
            for d in ditolak
            if d["alasan"] == "TANPA_SLOT"
        ],
        "ditolak": {
            alasan: sum(1 for d in ditolak if d["alasan"] == alasan)
            for alasan in sorted({d["alasan"] for d in ditolak})
        },
        "digabung": len(dibuang),
        "pilihan_slot": pilihan,
    }

    if not args.dry_run:
        keluaran = Path(args.keluaran)
        keluaran.parent.mkdir(parents=True, exist_ok=True)
        sementara = keluaran.with_suffix(".json.tmp")
        sementara.write_text(json.dumps(muatan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        sementara.replace(keluaran)

        jejak = (
            Path(args.penempatan)
            if args.penempatan
            else REPO_ROOT / "storage" / "sikerja" / "source" / "november-2026-raw" / "penempatan.json"
        )
        jejak.parent.mkdir(parents=True, exist_ok=True)
        jejak_sementara = jejak.with_suffix(".json.tmp")
        jejak_sementara.write_text(
            json.dumps(
                {**ringkas, "blok_kerja": taksonomi["aturan"]["blok_kerja"],
                 "baris_detail": penempatan,
                 "dibuang": dibuang, "ditolak_detail": [
                     {
                         "sumber_id": d["sumber_id"],
                         "tanggal": d["tanggal"].isoformat(),
                         "alasan": d["alasan"],
                         "kegiatan": d["kegiatan"][:160],
                     }
                     for d in ditolak
                 ]},
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        jejak_sementara.replace(jejak)

        daftar_tanpa_slot = [
            {
                "sumber_id": d["sumber_id"],
                "asal": d["asal"],
                "file": d["file"],
                "lokasi": d["lokasi"],
                "tanggal": d["tanggal"].isoformat(),
                "jam_dokumen": d["jam_mulai"],
                "jenis_naskah": d["jenis_naskah"],
                "nomor": d["nomor"],
                "kegiatan": d["kegiatan"],
            }
            for d in ditolak
            if d["alasan"] == "TANPA_SLOT"
        ]
        berkas_tanpa_slot = jejak.parent / "tanpa-slot.json"
        sementara_ts = berkas_tanpa_slot.with_suffix(".json.tmp")
        sementara_ts.write_text(
            json.dumps(
                {
                    "periode": args.periode,
                    "dibuat": sekarang.isoformat(timespec="seconds"),
                    "keterangan": (
                        "Kejadian yang tidak mendapat slot blok (maksimal 2 baris/hari kerja). "
                        "Dipisahkan agar tidak hilang; bukan bagian data/november.json."
                    ),
                    "jumlah": len(daftar_tanpa_slot),
                    "item": daftar_tanpa_slot,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        sementara_ts.replace(berkas_tanpa_slot)
        ringkas["keluaran"] = str(keluaran)
        ringkas["penempatan"] = str(jejak)
        ringkas["tanpa_slot_berkas"] = str(berkas_tanpa_slot)

    print(json.dumps(ringkas, ensure_ascii=False, indent=2))
    return 0 if baris else 2


if __name__ == "__main__":
    raise SystemExit(main())
