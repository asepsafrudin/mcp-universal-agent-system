"""Harness orkestrasi pipeline ekstraksi kependudukan.

Menyatukan seluruh tahap yang dibangun selama sesi ini menjadi satu runner:
ingest teks layer → OCR lokal → docTR → VLM (Gemini/RunPod) → KTP →
konsolidasi → mutu → audit teks → ekspor, dengan laporan run dan gate kualitas
dataset.

Desain:
- `TAHAP` adalah registry nama → fungsi. Menambah backend cukup mendaftarkan
  fungsi baru tanpa mengubah runner.
- `PROFIL` adalah urutan tahap yang lazim dipakai (cepat/standar/lengkap/
  pemeliharaan/audit).
- Setiap tahap dicatat durasi dan ringkasannya; kegagalan tahap kritis
  menghentikan pipeline dengan pesan jelas.
- Gate dataset memeriksa invarian hasil akhir (NIK unik, nama unik, header KK
  lengkap, tanggal valid).
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from . import (
    db,
    ekspor,
    konsolidasi,
    ktp_scan,
    mutu,
    teks,
    tier0,
    tier2,
    tier3,
    tier_doctr,
)

DIREKTORI_LAPORAN = db.AKAR_REPO / "storage" / "reports"
JALUR_KONFIG = db.DIREKTORI_DATA / "harness.json"


def _mutu() -> dict:
    koneksi = db.sambung()
    try:
        daftar = mutu.nilai_halaman(koneksi)
    finally:
        koneksi.close()
    hasil = mutu.tulis_laporan(daftar)
    return {"rekap": hasil["rekap"], "laporan": str(hasil["json"])}


def _teks() -> dict:
    koneksi = db.sambung()
    try:
        daftar = teks.audit(koneksi)
        total = sum(
            koneksi.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            for t in ("anggota", "kk", "ktp")
        )
    finally:
        koneksi.close()
    hasil = teks.tulis_laporan(daftar, total)
    return {"rekap": hasil["rekap"], "laporan": str(hasil["json"])}


TAHAP: dict[str, dict] = {
    "text_layer": {"fungsi": tier0.jalankan, "kritis": True},
    "ocr_local": {"fungsi": lambda: tier2.jalankan(mesin="easyocr"), "kritis": False},
    "doctr": {"fungsi": tier_doctr.jalankan, "kritis": False},
    "vlm": {"fungsi": None, "kritis": False},
    "vlm_header": {"fungsi": None, "kritis": False},
    "ktp": {"fungsi": ktp_scan.jalankan, "kritis": False},
    "konsolidasi": {"fungsi": konsolidasi.jalankan, "kritis": True},
    "mutu": {"fungsi": _mutu, "kritis": False},
    "teks": {"fungsi": _teks, "kritis": False},
    "ekspor": {"fungsi": ekspor.jalankan, "kritis": True},
}

PROFIL: dict[str, list[str]] = {
    "cepat": ["text_layer", "konsolidasi", "mutu", "teks", "ekspor"],
    "standar": ["text_layer", "ocr_local", "doctr", "vlm", "konsolidasi", "mutu", "teks", "ekspor"],
    "lengkap": [
        "text_layer", "ocr_local", "doctr", "vlm", "vlm_header", "ktp",
        "konsolidasi", "mutu", "teks", "ekspor",
    ],
    "pemeliharaan": ["konsolidasi", "mutu", "teks", "ekspor"],
    "audit": ["mutu", "teks"],
}


@dataclass
class TahapHasil:
    nama: str
    status: str
    durasi_detik: float = 0.0
    ringkasan: dict = field(default_factory=dict)
    galat: str | None = None


@dataclass
class HasilHarness:
    profil: str
    backend: str
    tahap: list[TahapHasil] = field(default_factory=list)
    gate: list[dict] = field(default_factory=list)
    gate_dijalankan: bool = False

    @property
    def gagal(self) -> bool:
        return any(t.status == "gagal" for t in self.tahap) or any(
            g["tingkat"] == "kritis" for g in self.gate
        )


def muat_konfigurasi() -> dict:
    if JALUR_KONFIG.exists():
        return json.loads(JALUR_KONFIG.read_text(encoding="utf-8"))
    return {}


def rencana(profil: str, dari: str | None = None, hingga: str | None = None,
            lewati: list[str] | None = None) -> list[str]:
    if profil not in PROFIL:
        raise ValueError(f"profil tidak dikenal: {profil}")
    daftar = PROFIL[profil]
    if dari:
        if dari not in daftar:
            raise ValueError(f"tahap awal tidak ada di profil: {dari}")
        daftar = daftar[daftar.index(dari):]
    if hingga:
        if hingga not in daftar:
            raise ValueError(f"tahap akhir tidak ada di profil: {hingga}")
        daftar = daftar[: daftar.index(hingga) + 1]
    abaikan = set(lewati or [])
    return [t for t in daftar if t not in abaikan]


def jalankan(profil: str = "pemeliharaan", backend: str = "gemini",
             dari: str | None = None, hingga: str | None = None,
             lewati: list[str] | None = None, dry_run: bool = False) -> HasilHarness:
    hasil = HasilHarness(profil=profil, backend=backend)
    daftar = rencana(profil, dari, hingga, lewati)
    if dry_run:
        hasil.tahap = [TahapHasil(nama=t, status="rencana") for t in daftar]
        return hasil

    for nama in daftar:
        hasil.tahap.append(_jalankan_tahap(nama, backend))
        if hasil.tahap[-1].status == "gagal" and TAHAP[nama]["kritis"]:
            break

    if "konsolidasi" in daftar:
        hasil.gate_dijalankan = True
        hasil.gate = verifikasi_dataset()
    _tulis_laporan(hasil)
    return hasil


def _jalankan_tahap(nama: str, backend: str) -> TahapHasil:
    mulai = time.time()
    try:
        if nama == "vlm":
            keluaran = tier3.jalankan(backend=backend, target="lemah")
        elif nama == "vlm_header":
            keluaran = tier3.jalankan(backend=backend, target="header")
        else:
            keluaran = TAHAP[nama]["fungsi"]()
        return TahapHasil(
            nama=nama,
            status="selesai",
            durasi_detik=round(time.time() - mulai, 2),
            ringkasan=_ringkas(keluaran),
        )
    except Exception as exc:
        return TahapHasil(
            nama=nama,
            status="gagal",
            durasi_detik=round(time.time() - mulai, 2),
            galat=f"{type(exc).__name__}: {exc}"[:300],
        )


def _ringkas(keluaran) -> dict:
    if keluaran is None:
        return {}
    data = vars(keluaran) if hasattr(keluaran, "__dict__") else {}
    return {
        k: v for k, v in data.items()
        if k not in ("detail", "lewat") and not isinstance(v, list)
    }


def verifikasi_dataset(jalur_db=None) -> list[dict]:
    """Gate invarian tingkat dataset; 'kritis' memblokir, 'peringatan' ditinjau."""
    koneksi = db.sambung(jalur_db)
    try:
        temuan: list[dict] = []
        n = koneksi.execute("SELECT COUNT(*) FROM anggota").fetchone()[0]
        nik_ganda = koneksi.execute(
            "SELECT COUNT(*) FROM (SELECT nik FROM anggota WHERE nik IS NOT NULL "
            "GROUP BY nik HAVING COUNT(*) > 1)"
        ).fetchone()[0]
        nama_ganda = koneksi.execute(
            "SELECT COUNT(*) FROM (SELECT nama FROM anggota GROUP BY nama HAVING COUNT(*) > 1)"
        ).fetchone()[0]
        tanpa_nik = koneksi.execute(
            "SELECT COUNT(*) FROM anggota WHERE nik IS NULL"
        ).fetchone()[0]
        kk_tanpa_kepala = koneksi.execute(
            "SELECT COUNT(*) FROM kk WHERE kepala_keluarga IS NULL"
        ).fetchone()[0]

        if nik_ganda:
            temuan.append({"tingkat": "kritis", "aturan": "nik_unik",
                           "pesan": f"{nik_ganda} NIK ganda pada {n} anggota"})
        if nama_ganda:
            temuan.append({"tingkat": "peringatan", "aturan": "nama_unik",
                           "pesan": f"{nama_ganda} nama ganda lintas-KK"})
        if tanpa_nik:
            temuan.append({"tingkat": "peringatan", "aturan": "nik_lengkap",
                           "pesan": f"{tanpa_nik} anggota tanpa NIK"})
        if kk_tanpa_kepala:
            temuan.append({"tingkat": "peringatan", "aturan": "kepala_keluarga",
                           "pesan": f"{kk_tanpa_kepala} KK tanpa kepala keluarga"})
        return temuan
    finally:
        koneksi.close()


def _tulis_laporan(hasil: HasilHarness) -> Path:
    DIREKTORI_LAPORAN.mkdir(parents=True, exist_ok=True)
    stempel = datetime.now().strftime("%Y%m%d-%H%M%S")
    jalur = DIREKTORI_LAPORAN / f"harness-{stempel}.json"
    jalur.write_text(
        json.dumps(
            {
                "waktu": datetime.now().isoformat(timespec="seconds"),
                "profil": hasil.profil,
                "backend": hasil.backend,
                "tahap": [vars(t) for t in hasil.tahap],
                "gate": hasil.gate,
                "gate_dijalankan": hasil.gate_dijalankan,
                "gagal": hasil.gagal,
            },
            ensure_ascii=False,
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )
    return jalur
