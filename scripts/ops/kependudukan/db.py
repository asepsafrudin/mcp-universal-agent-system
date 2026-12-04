"""Fondasi database kependudukan: lokasi, koneksi, inisialisasi skema, verifikasi.

Fase 0 hanya menyiapkan wadah; pengisian data dilakukan pada fase ekstraksi.
Semua artefak data berada di `storage/`, bukan di direktori kode.
"""

from __future__ import annotations

import re
import shutil
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

AKAR_REPO = Path(__file__).resolve().parents[3]
DIREKTORI_DATA = AKAR_REPO / "storage" / "admin_data" / "kependudukan"
JALUR_DB = DIREKTORI_DATA / "kependudukan.db"
JALUR_SKEMA = Path(__file__).resolve().parent / "skema.sql"

DIREKTORI_CACHE = AKAR_REPO / "storage" / "admin_data" / "gdrive_kk_cache"
DIREKTORI_RAW = DIREKTORI_CACHE / "raw"
JALUR_MANIFEST = DIREKTORI_CACHE / "manifest.json"

VERSI_SKEMA = "0.5.0"

TABEL_WAJIB = ("meta", "dokumen", "ekstraksi_raw", "kk", "anggota", "kk_sumber", "ktp", "temuan_kualitas")
VIEW_WAJIB = ("v_anggota_lengkap", "v_ringkasan_kecamatan", "v_duplikat_nik")


@dataclass(frozen=True)
class HasilInisialisasi:
    jalur_db: Path
    dibuat_baru: bool
    jumlah_tabel: int
    jumlah_view: int
    versi_skema: str


def sambung(jalur_db: Path | None = None) -> sqlite3.Connection:
    """Buka koneksi SQLite dengan foreign key aktif dan row factory."""
    jalur = Path(jalur_db) if jalur_db else JALUR_DB
    jalur.parent.mkdir(parents=True, exist_ok=True)
    koneksi = sqlite3.connect(jalur)
    koneksi.row_factory = sqlite3.Row
    koneksi.execute("PRAGMA foreign_keys = ON")
    koneksi.execute("PRAGMA journal_mode = WAL")
    return koneksi


def inisialisasi(jalur_db: Path | None = None, reset: bool = False) -> HasilInisialisasi:
    """Buat atau lengkapi skema. Idempoten: aman dijalankan berulang."""
    jalur = Path(jalur_db) if jalur_db else JALUR_DB
    if reset:
        for sisa in (jalur, Path(f"{jalur}-wal"), Path(f"{jalur}-shm")):
            sisa.unlink(missing_ok=True)
    dibuat_baru = not jalur.exists()

    koneksi = sambung(jalur)
    try:
        _migrasi_dokumen(koneksi, jalur)
        koneksi.executescript(JALUR_SKEMA.read_text(encoding="utf-8"))
        _migrasi_anggota(koneksi)
        koneksi.execute(
            "INSERT INTO meta (kunci, nilai) VALUES ('versi_skema', ?) "
            "ON CONFLICT(kunci) DO UPDATE SET nilai = excluded.nilai, "
            "diperbarui_pada = datetime('now')",
            (VERSI_SKEMA,),
        )
        koneksi.execute(f"PRAGMA user_version = {int(VERSI_SKEMA.split('.')[0])}")
        koneksi.commit()

        tabel = _objek_skema(koneksi, "table")
        view = _objek_skema(koneksi, "view")
        baris = koneksi.execute("SELECT nilai FROM meta WHERE kunci = 'versi_skema'").fetchone()
    finally:
        koneksi.close()

    return HasilInisialisasi(
        jalur_db=jalur,
        dibuat_baru=dibuat_baru,
        jumlah_tabel=len([t for t in tabel if not t.startswith("sqlite_")]),
        jumlah_view=len(view),
        versi_skema=baris["nilai"] if baris else VERSI_SKEMA,
    )


def _skema_tabel(nama: str) -> str:
    teks = JALUR_SKEMA.read_text(encoding="utf-8")
    pola = rf"CREATE TABLE IF NOT EXISTS {nama} \(.*?\n\);"
    cocok = re.search(pola, teks, re.S)
    if not cocok:
        raise RuntimeError(f"DDL tabel {nama} tidak ditemukan di {JALUR_SKEMA}")
    return cocok.group(0)


def _migrasi_dokumen(koneksi: sqlite3.Connection, jalur: Path) -> bool:
    """Selaraskan CHECK `metode_ekstraksi` pada database lama tanpa menghapus data."""
    baris = koneksi.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'dokumen'"
    ).fetchone()
    if baris is None or all(
        nilai in (baris["sql"] or "") for nilai in ("ocr_easyocr", "ocr_runpod", "ocr_gemini")
    ):
        return False

    cadangan = jalur.with_name(f"{jalur.name}.bak-{datetime.now():%Y%m%d%H%M%S}")
    shutil.copy2(jalur, cadangan)
    ddl = _skema_tabel("dokumen").replace(
        "CREATE TABLE IF NOT EXISTS dokumen", "CREATE TABLE dokumen_baru", 1
    )
    koneksi.execute("PRAGMA foreign_keys = OFF")
    koneksi.executescript(
        "BEGIN;\n"
        f"{ddl}\n"
        "INSERT INTO dokumen_baru SELECT * FROM dokumen;\n"
        "DROP TABLE dokumen;\n"
        "ALTER TABLE dokumen_baru RENAME TO dokumen;\n"
        "COMMIT;"
    )
    koneksi.execute("PRAGMA foreign_keys = ON")
    return True


def _migrasi_anggota(koneksi: sqlite3.Connection) -> None:
    """Tambahkan kolom provenance bila database lama belum memilikinya."""
    kolom = {baris[1] for baris in koneksi.execute("PRAGMA table_info(anggota)")}
    for nama in ("sumber_jenis_kelamin", "sumber_tanggal_lahir"):
        if nama not in kolom:
            koneksi.execute(f"ALTER TABLE anggota ADD COLUMN {nama} TEXT")


def _objek_skema(koneksi: sqlite3.Connection, tipe: str) -> list[str]:
    return [
        r["name"]
        for r in koneksi.execute("SELECT name FROM sqlite_master WHERE type = ?", (tipe,))
    ]


def verifikasi(jalur_db: Path | None = None) -> list[str]:
    """Periksa integritas fisik, foreign key, dan kelengkapan objek skema."""
    masalah: list[str] = []
    koneksi = sambung(jalur_db)
    try:
        integritas = koneksi.execute("PRAGMA integrity_check").fetchone()[0]
        if integritas != "ok":
            masalah.append(f"integrity_check: {integritas}")

        for baris in koneksi.execute("PRAGMA foreign_key_check"):
            masalah.append(f"foreign_key_check: tabel={baris[0]} baris={baris[1]} induk={baris[2]}")

        tabel = set(_objek_skema(koneksi, "table"))
        view = set(_objek_skema(koneksi, "view"))
        masalah.extend(f"tabel hilang: {n}" for n in TABEL_WAJIB if n not in tabel)
        masalah.extend(f"view hilang: {n}" for n in VIEW_WAJIB if n not in view)
    finally:
        koneksi.close()
    return masalah


def ringkasan(jalur_db: Path | None = None) -> dict[str, int]:
    """Jumlah baris per tabel data (meta tidak dihitung)."""
    koneksi = sambung(jalur_db)
    try:
        return {
            nama: koneksi.execute(f"SELECT COUNT(*) FROM {nama}").fetchone()[0]
            for nama in TABEL_WAJIB
            if nama != "meta"
        }
    finally:
        koneksi.close()
