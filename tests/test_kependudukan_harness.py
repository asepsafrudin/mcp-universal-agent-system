"""Uji harness orkestrasi: rencana, dry-run, dan gate dataset."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

AKAR_REPO = Path(__file__).resolve().parents[1]
if str(AKAR_REPO) not in sys.path:
    sys.path.insert(0, str(AKAR_REPO))

from scripts.ops.kependudukan import db, harness  # noqa: E402


def test_profil_dan_rencana_lengkap() -> None:
    daftar = harness.rencana("lengkap")

    assert daftar[0] == "text_layer"
    assert daftar[-1] == "ekspor"
    assert "konsolidasi" in daftar and "ktp" in daftar


def test_rencana_memotong_dari_hingga_dan_lewati() -> None:
    potong = harness.rencana("lengkap", dari="doctr", hingga="konsolidasi")

    assert potong[0] == "doctr"
    assert potong[-1] == "konsolidasi"
    assert "text_layer" not in potong

    tanpa = harness.rencana("standar", lewati=["ocr_local", "doctr"])
    assert "ocr_local" not in tanpa and "doctr" not in tanpa

    with pytest.raises(ValueError):
        harness.rencana("tidak-ada")


def test_dry_run_tidak_mengeksekusi_tahap(monkeypatch) -> None:
    dipanggil: list[str] = []
    monkeypatch.setitem(harness.TAHAP, "konsolidasi", {
        "fungsi": lambda: dipanggil.append("konsolidasi"),
        "kritis": True,
    })

    hasil = harness.jalankan(profil="pemeliharaan", dry_run=True)

    assert dipanggil == []
    assert [t.status for t in hasil.tahap] == ["rencana"] * len(hasil.tahap)


def test_gate_dataset_bersih(tmp_path: Path) -> None:
    jalur = tmp_path / "kependudukan.db"
    db.inisialisasi(jalur)
    with db.sambung(jalur) as koneksi:
        koneksi.execute(
            "INSERT INTO kk (nomor_kk, kepala_keluarga) VALUES ('3201010101010001', 'BUDI')"
        )
        koneksi.execute(
            "INSERT INTO anggota (nama, nik, nomor_kk, urutan) VALUES "
            "('BUDI', '3201010101010001', '3201010101010001', 1)"
        )
        koneksi.commit()

    assert harness.verifikasi_dataset(jalur) == []


def test_gate_dataset_menemukan_nik_ganda_dan_kepala_kosong(tmp_path: Path) -> None:
    jalur = tmp_path / "kependudukan.db"
    db.inisialisasi(jalur)
    with db.sambung(jalur) as koneksi:
        for nomor in ("3201010101010001", "3201010101010002"):
            koneksi.execute(
                "INSERT INTO kk (nomor_kk, kepala_keluarga) VALUES (?, NULL)", (nomor,)
            )
        for nomor in ("3201010101010001", "3201010101010002"):
            koneksi.execute(
                "INSERT INTO anggota (nama, nik, nomor_kk, urutan) VALUES "
                "('BUDI', '3201010101010003', ?, 1)",
                (nomor,),
            )
        koneksi.commit()

    temuan = harness.verifikasi_dataset(jalur)
    aturan = {t["aturan"]: t["tingkat"] for t in temuan}

    assert aturan["nik_unik"] == "kritis"
    assert aturan["kepala_keluarga"] == "peringatan"
