#!/usr/bin/env python3
"""Impor kejadian laporan SIKERJA dari basis data korespondensi SRIKANDI.

Sumber: ``storage/admin_data/srikandi_korespondensi.db`` (dibuka **read-only**).

Aturan yang disetujui pemilik data (2026-11-29):

1. Hanya ``module_source = 'surat_masuk'`` yang dihitung sebagai pekerjaan harian
   (``verifikasi_naskah`` dicadangkan — massal, bukan peristiwa harian).
2. Tanggal kerja = ``tanggal_diterima``; bila kosong → ``tanggal_naskah``.
   Kolom tanggal di DB berupa teks natural ("Selasa, 15 September 2026 pukul 12:26").
3. Tanpa ``raw_text`` → uraian hanya ``perihal``; isi surat tidak dikarang.

Keluaran: ``storage/sikerja/source/<slug>-raw/srikandi-events.json`` dengan skema
kejadian yang sama seperti ``index.json``.
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "workspace" / "sikerja_kemendagri"))

from core.guard import normalize_whitespace  # noqa: E402

WIB = timezone(timedelta(hours=7))
DB_DEFAULT = REPO_ROOT / "storage" / "admin_data" / "srikandi_korespondensi.db"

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
_RE_TANGGAL = re.compile(
    r"(\d{1,2})\s+(Januari|Februari|Maret|April|Mei|Juni|Juli|Agustus|September|Oktober|"
    r"November|Desember)\s+(20\d{2})",
    re.IGNORECASE,
)
_RE_ISO = re.compile(r"(20\d{2})-(\d{2})-(\d{2})")


@dataclass
class HasilImpor:
    """Ringkasan proses impor untuk dilaporkan ke pengguna."""

    total_baris: int = 0
    tanggal_terbaca: int = 0
    tanggal_gagal: list[str] = field(default_factory=list)
    di_luar_periode: int = 0
    tanpa_uraian: int = 0
    duplikat: int = 0
    kejadian: list[dict] = field(default_factory=list)


def parse_tanggal(teks: str) -> date | None:
    """Urai tanggal Indonesia ("Selasa, 5 November 2026 pukul 09:00") atau ISO."""

    rapi = normalize_whitespace(teks)
    if not rapi:
        return None
    iso = _RE_ISO.search(rapi)
    if iso:
        try:
            return date(int(iso.group(1)), int(iso.group(2)), int(iso.group(3)))
        except ValueError:
            pass
    cocok = _RE_TANGGAL.search(rapi)
    if not cocok:
        return None
    bulan = BULAN.get(cocok.group(2).lower())
    if not bulan:
        return None
    try:
        return date(int(cocok.group(3)), bulan, int(cocok.group(1)))
    except ValueError:
        return None


def rentang_bulan(periode: str) -> tuple[date, date]:
    """Ubah ``"November 2026"`` menjadi (awal, akhir) bulan."""

    cocok = re.search(r"([A-Za-z]+)\s+(20\d{2})", periode)
    if not cocok or cocok.group(1).lower() not in BULAN:
        raise SystemExit(f"periode tidak dikenali: {periode!r}")
    bulan, tahun = BULAN[cocok.group(1).lower()], int(cocok.group(2))
    awal = date(tahun, bulan, 1)
    berikutnya = date(tahun + (bulan == 12), (bulan % 12) + 1, 1)
    return awal, date.fromordinal(berikutnya.toordinal() - 1)


def impor(db: Path, periode: str, sumber_modul: tuple[str, ...]) -> HasilImpor:
    """Baca tabel ``srikandi_surat`` tanpa menulis apa pun ke basis data."""

    hasil = HasilImpor()
    if not db.is_file():
        raise SystemExit(f"basis data SRIKANDI tidak ditemukan: {db}")
    awal, akhir = rentang_bulan(periode)

    tempat = ",".join("?" for _ in sumber_modul)
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        baris = con.execute(
            "select id, nomor_naskah, tanggal_naskah, tanggal_diterima, pengirim,"
            " perihal, status_disposisi, raw_text, module_source"
            f" from srikandi_surat where module_source in ({tempat}) order by id",
            sumber_modul,
        ).fetchall()
    finally:
        con.close()

    hasil.total_baris = len(baris)
    terlihat: set[tuple[str, str]] = set()

    for item in baris:
        nomor = normalize_whitespace(item["nomor_naskah"])
        perihal = normalize_whitespace(item["perihal"])
        tanggal = parse_tanggal(item["tanggal_diterima"] or "") or parse_tanggal(
            item["tanggal_naskah"] or ""
        )
        if tanggal is None:
            hasil.tanggal_gagal.append(f"id={item['id']}")
            continue
        hasil.tanggal_terbaca += 1

        if not (awal <= tanggal <= akhir):
            hasil.di_luar_periode += 1
            continue

        uraian = perihal
        catatan: list[str] = []
        if not uraian:
            mentah = normalize_whitespace(item["raw_text"] or "")
            if mentah:
                uraian = mentah[:240]
                catatan.append("uraian dari raw_text (perihal kosong)")
        if not uraian:
            hasil.tanpa_uraian += 1
            continue

        kunci = (nomor.lower(), tanggal.isoformat())
        if kunci in terlihat:
            hasil.duplikat += 1
            continue
        terlihat.add(kunci)

        catatan.append(
            f"sumber={normalize_whitespace(item['module_source'])}; "
            f"tanggal_naskah={normalize_whitespace(item['tanggal_naskah'])[:40]!r}; "
            f"diterima={normalize_whitespace(item['tanggal_diterima'])[:32]!r}; "
            f"status={normalize_whitespace(item['status_disposisi'])[:20]!r}"
        )
        hasil.kejadian.append(
            {
                "id": f"SRI-{len(hasil.kejadian) + 1:04d}",
                "tanggal": tanggal.isoformat(),
                "jam_mulai": None,
                "jam_selesai": None,
                "kegiatan": uraian,
                "jenis_naskah": "surat_masuk",
                "kategori": "surat_masuk",
                "nomor_surat": nomor,
                "pengirim": normalize_whitespace(item["pengirim"]),
                "sumber": [
                    {
                        "file": str(db.relative_to(REPO_ROOT)),
                        "lokasi": f"srikandi_surat id={item['id']}",
                        "kutipan": uraian[:240],
                        "confidence": 1.0,
                    }
                ],
                "status": "SIAP",
                "catatan": "; ".join(catatan),
            }
        )
    return hasil


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Impor kejadian SIKERJA dari DB SRIKANDI (read-only)")
    parser.add_argument("--db", default=str(DB_DEFAULT), help="Path basis data SRIKANDI")
    parser.add_argument("--periode", default="November 2026", help="Periode target")
    parser.add_argument("--keluaran", default="", help="Path keluaran JSON")
    parser.add_argument(
        "--module-source",
        default="surat_masuk,verifikasi_naskah",
        help="Daftar module_source yang dihitung (pisahkan koma). Bawaan: surat_masuk+verifikasi_naskah",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    sumber_modul = tuple(item.strip() for item in args.module_source.split(",") if item.strip())
    if not sumber_modul:
        raise SystemExit("--module-source tidak boleh kosong")
    slug = re.sub(r"[^a-z0-9]+", "-", args.periode.lower()).strip("-")
    keluaran = (
        Path(args.keluaran)
        if args.keluaran
        else REPO_ROOT / "storage" / "sikerja" / "source" / f"{slug}-raw" / "srikandi-events.json"
    )

    hasil = impor(Path(args.db), args.periode, sumber_modul)
    keluaran.parent.mkdir(parents=True, exist_ok=True)
    muatan = {
        "periode": args.periode,
        "dibuat": datetime.now(WIB).isoformat(timespec="seconds"),
        "sumber_db": str(Path(args.db).relative_to(REPO_ROOT)),
        "filter": {
            "module_source": list(sumber_modul),
            "tanggal": "tanggal_diterima || tanggal_naskah",
        },
        "ringkasan": {
            "baris_surat_masuk": hasil.total_baris,
            "tanggal_terbaca": hasil.tanggal_terbaca,
            "tanggal_gagal": len(hasil.tanggal_gagal),
            "di_luar_periode": hasil.di_luar_periode,
            "tanpa_uraian": hasil.tanpa_uraian,
            "duplikat": hasil.duplikat,
            "kejadian": len(hasil.kejadian),
        },
        "events": hasil.kejadian,
    }
    sementara = keluaran.with_suffix(".json.tmp")
    sementara.write_text(json.dumps(muatan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    sementara.replace(keluaran)

    print(f"Baris surat_masuk    : {hasil.total_baris}")
    print(f"Tanggal terbaca      : {hasil.tanggal_terbaca}")
    print(f"Tanggal gagal diurai : {len(hasil.tanggal_gagal)}")
    print(f"Di luar periode      : {hasil.di_luar_periode}")
    print(f"Tanpa uraian         : {hasil.tanpa_uraian}")
    print(f"Duplikat             : {hasil.duplikat}")
    print(f"Kejadian siap        : {len(hasil.kejadian)}")
    print(f"Keluaran             : {keluaran}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

