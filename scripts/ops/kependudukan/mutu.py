"""Penilaian mutu ekstraksi per halaman.

Diadopsi dari pipeline paparan (`workspace/paparan-uu23-2026/scripts/fidelity_checks.py`
dan `vision_gaps.py`): halaman dinilai lemah bila tidak ada anggota, nomor KK
tanpa tabel, atau skor ekstraksi rendah, sehingga prioritas tinjauan bisa jelas.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date

from . import db

AMBANG_SKOR = 0.6
DIREKTORI_LAPORAN = db.AKAR_REPO / "storage" / "reports"


@dataclass
class Halaman:
    dokumen_id: str
    nama_berkas: str
    halaman: int
    metode: str
    anggota: int
    nik_valid: int
    nomor_kk: str | None
    skor: float
    status: str


def nilai_halaman(koneksi) -> list[Halaman]:
    baris = koneksi.execute(
        """
        SELECT r.dokumen_id, d.nama_berkas, r.halaman, r.metode, r.payload_json,
               r.skor_kualitas
        FROM ekstraksi_raw r
        JOIN dokumen d ON d.dokumen_id = r.dokumen_id
        ORDER BY d.nama_berkas, r.halaman
        """
    ).fetchall()

    terbaik: dict[tuple, tuple] = {}
    for r in baris:
        payload = json.loads(r["payload_json"])
        anggota = payload.get("anggota") or []
        nilai = (len(anggota), bool(payload.get("nomor_kk")), r["skor_kualitas"] or 0.0)
        kunci = (r["dokumen_id"], r["halaman"])
        if kunci not in terbaik or nilai > terbaik[kunci][0]:
            terbaik[kunci] = (nilai, r, payload)

    hasil: list[Halaman] = []
    for (_, _), (_, r, payload) in terbaik.items():
        anggota = payload.get("anggota") or []
        nomor = payload.get("nomor_kk")
        skor = float(r["skor_kualitas"] or payload.get("skor") or 0.0)
        nik_valid = sum(1 for a in anggota if _nik_valid(a.get("nik")))
        if payload.get("jenis") == "ktp":
            status = (
                "baik" if payload.get("nik") and skor >= AMBANG_SKOR
                else ("skor_rendah" if payload.get("nik") else "kosong")
            )
        else:
            status = _status(len(anggota), nomor, skor)
        hasil.append(
            Halaman(
                dokumen_id=r["dokumen_id"],
                nama_berkas=r["nama_berkas"],
                halaman=r["halaman"],
                metode=r["metode"],
                anggota=len(anggota),
                nik_valid=nik_valid,
                nomor_kk=nomor,
                skor=skor,
                status=status,
            )
        )
    return hasil


def _nik_valid(nik: str | None) -> bool:
    if not nik or not re.fullmatch(r"\d{16}", nik):
        return False
    return 11 <= int(nik[:2]) <= 94


def _status(anggota: int, nomor: str | None, skor: float) -> str:
    if anggota == 0:
        return "header_only" if nomor else "kosong"
    if skor < AMBANG_SKOR:
        return "skor_rendah"
    return "baik"


def rekap(daftar: list[Halaman]) -> dict:
    hitung: dict[str, int] = {}
    for h in daftar:
        hitung[h.status] = hitung.get(h.status, 0) + 1
    return {
        "halaman": len(daftar),
        "anggota": sum(h.anggota for h in daftar),
        "nik_valid": sum(h.nik_valid for h in daftar),
        "status": hitung,
        "lemah": [h for h in daftar if h.status != "baik"],
    }


def tulis_laporan(daftar: list[Halaman]) -> dict:
    DIREKTORI_LAPORAN.mkdir(parents=True, exist_ok=True)
    rekap_data = rekap(daftar)
    lembah = rekap_data["lemah"]

    json_path = DIREKTORI_LAPORAN / "kependudukan-fidelity.json"
    json_path.write_text(
        json.dumps(
            {
                "tanggal": date.today().isoformat(),
                "rekap": {k: v for k, v in rekap_data.items() if k != "lemah"},
                "lemah": [
                    {
                        "berkas": h.nama_berkas,
                        "halaman": h.halaman,
                        "status": h.status,
                        "metode": h.metode,
                        "anggota": h.anggota,
                        "skor": h.skor,
                    }
                    for h in lembah
                ],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    md_path = DIREKTORI_LAPORAN / f"kependudukan-fidelity-{date.today().isoformat()}.md"
    baris = [
        f"# Laporan Mutu Halaman Kependudukan — {date.today().isoformat()}",
        "",
        f"- Halaman dinilai: **{rekap_data['halaman']}**",
        f"- Anggota per halaman (termasuk duplikat antar-halaman): **{rekap_data['anggota']}** (NIK valid: {rekap_data['nik_valid']})",
        "",
        "## Sebaran status",
    ]
    for status, jumlah in sorted(rekap_data["status"].items()):
        baris.append(f"- {status}: {jumlah}")
    baris += ["", "## Halaman perlu tinjauan"]
    for h in lembah:
        baris.append(
            f"- `{h.nama_berkas}` hlm {h.halaman} — {h.status}, anggota {h.anggota}, skor {h.skor:.2f} ({h.metode})"
        )
    md_path.write_text("\n".join(baris) + "\n", encoding="utf-8")
    return {"json": json_path, "markdown": md_path, "rekap": rekap_data}
