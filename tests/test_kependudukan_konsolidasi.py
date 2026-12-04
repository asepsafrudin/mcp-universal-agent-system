"""Uji konsolidasi KK/anggota/KTP dan validasi NIK."""

from __future__ import annotations

import json
import sys
from pathlib import Path

AKAR_REPO = Path(__file__).resolve().parents[1]
if str(AKAR_REPO) not in sys.path:
    sys.path.insert(0, str(AKAR_REPO))

from scripts.ops.kependudukan import db, konsolidasi  # noqa: E402


def _dokumen(koneksi, dok_id: str, nama: str, metode: str, payload: dict, skor: float) -> None:
    koneksi.execute(
        "INSERT INTO dokumen (dokumen_id, nama_berkas, mime_type, jenis, metode_ekstraksi, status_ekstraksi) "
        "VALUES (?, ?, 'application/pdf', 'KK', ?, 'selesai')",
        (dok_id, nama, metode),
    )
    koneksi.execute(
        "INSERT INTO ekstraksi_raw (dokumen_id, halaman, jenis_konten, metode, payload_json, skor_kualitas) "
        "VALUES (?, 1, 'kk', ?, ?, ?)",
        (dok_id, metode, json.dumps(payload), skor),
    )


def _anggota(nama: str, nik: str, **tambahan) -> dict:
    data = {"nama": nama, "nik": nik, "jenis_kelamin": tambahan.pop("jk", "LAKI-LAKI")}
    data.update(tambahan)
    return data


def test_periksa_nik_valid_dan_konflik() -> None:
    assert konsolidasi.periksa_nik("3201011501900001", "LAKI-LAKI", "1990-01-15") == []

    temuan = konsolidasi.periksa_nik("3201011501900002", "LAKI-LAKI", "1991-05-20")
    kategori = {t[0] for t in temuan}
    assert "konflik_nilai" in kategori
    # Perbedaan NIK vs tanggal lahir KK sah secara administratif → hanya info.
    assert all(t[1] == "info" for t in temuan if t[0] == "konflik_nilai")
    assert any("keduanya sah" in t[2] for t in temuan)

    assert konsolidasi.periksa_nik("12345", "LAKI-LAKI", None)[0][0] == "nik_tidak_valid"


def test_urai_nik_wilayah_tanggal_dan_urut() -> None:
    urai = konsolidasi.urai_nik("3216096402250003")

    assert urai["valid"] is True
    assert urai["kode_wilayah"] == "321609"
    assert urai["provinsi"] == "32"
    assert urai["jenis_wilayah"] == "KABUPATEN"
    assert urai["tanggal_lahir"] == "2025-02-24"
    assert urai["jenis_kelamin"] == "PEREMPUAN"
    assert urai["nomor_urut"] == "0003"

    laki = konsolidasi.urai_nik("3201011501900001")
    assert laki["tanggal_lahir"] == "1990-01-15"
    assert laki["jenis_kelamin"] == "LAKI-LAKI"

    assert "kabupaten/kota 70" in " ".join(
        konsolidasi.urai_nik("3270011501900001")["masalah"]
    )


def test_urai_nomor_kk_membaca_wilayah_dan_tanggal() -> None:
    urai = konsolidasi.urai_nomor_kk("3216082903180008")

    assert urai["valid"] is True
    assert urai["kode_wilayah"] == "321608"
    assert urai["provinsi"] == "32"
    assert urai["jenis_wilayah"] == "KABUPATEN"
    assert urai["tanggal_terbit"] == "2018-03-29"
    assert urai["nomor_urut"] == "0008"

    assert konsolidasi.urai_nomor_kk("3216082913180008")["tanggal_terbit"] is None
    assert "kode provinsi" in " ".join(konsolidasi.urai_nomor_kk("0216082903180008")["masalah"])


def test_verifikasi_manual_menggabung_dan_mengoreksi(tmp_path: Path, monkeypatch) -> None:
    jalur = tmp_path / "kependudukan.db"
    db.inisialisasi(jalur)
    with db.sambung(jalur) as koneksi:
        _dokumen(koneksi, "d1", "kk-a.pdf", "text_layer", {
            "nomor_kk": "3201010101010001",
            "kepala_keluarga": "BUDI",
            "anggota": [_anggota("BUDI", "3201010101010001")],
        }, 0.9)
        _dokumen(koneksi, "d2", "kk-b.pdf", "ocr_easyocr", {
            "nomor_kk": "3201010101010002",
            "anggota": [_anggota("BUDI", "3201010101010099")],
        }, 0.5)
        koneksi.commit()

    verifikasi = tmp_path / "verifikasi.json"
    verifikasi.write_text(json.dumps({
        "gabung_kk": {"3201010101010002": "3201010101010001"},
        "anggota": [{
            "nomor_kk": "3201010101010001",
            "nama": "BUDI",
            "nik": "3201010101010001",
        }],
    }), encoding="utf-8")
    monkeypatch.setattr(konsolidasi, "JALUR_VERIFIKASI", verifikasi)

    ringkasan = konsolidasi.jalankan(jalur_db=jalur)

    assert ringkasan.kk_kanonik == 1
    assert ringkasan.anggota == 1
    with db.sambung(jalur) as koneksi:
        nomor = [r[0] for r in koneksi.execute("SELECT nomor_kk FROM kk")]
        nik = koneksi.execute("SELECT nik FROM anggota").fetchone()[0]
    assert nomor == ["3201010101010001"]
    assert nik == "3201010101010001"


def test_verifikasi_manual_menghapus_anggota(tmp_path: Path, monkeypatch) -> None:
    jalur = tmp_path / "kependudukan.db"
    db.inisialisasi(jalur)
    with db.sambung(jalur) as koneksi:
        _dokumen(koneksi, "d1", "kk-a.pdf", "text_layer", {
            "nomor_kk": "3201010101010001",
            "kepala_keluarga": "BUDI",
            "anggota": [
                _anggota("BUDI", "3201010101010001"),
                _anggota("SARI", "3201010101010002"),
            ],
        }, 0.9)
        koneksi.commit()

    verifikasi = tmp_path / "verifikasi.json"
    verifikasi.write_text(json.dumps({
        "hapus_anggota": [{"nomor_kk": "3201010101010001", "nama": "SARI"}],
    }), encoding="utf-8")
    monkeypatch.setattr(konsolidasi, "JALUR_VERIFIKASI", verifikasi)

    konsolidasi.jalankan(jalur_db=jalur)

    with db.sambung(jalur) as koneksi:
        nama = [r[0] for r in koneksi.execute("SELECT nama FROM anggota")]
    assert nama == ["BUDI"]


def test_sudah_ada_mengenali_nik_mirip_dan_nama_mirip() -> None:
    anggota = [{"nama": "ESTI YUNITA", "nik": "3216095506950008"}]

    assert konsolidasi._sudah_ada(anggota, {"nama": "ESII YUNIIA", "nik": "3218095506950008"})
    assert konsolidasi._sudah_ada(anggota, {"nama": "ESTI YUNITA", "nik": "3216095506950010"})
    assert not konsolidasi._sudah_ada(anggota, {"nama": "BUDI SANTOSO", "nik": "3201010101010099"})


def test_konsolidasi_menggabungkan_sumber_dan_csv(tmp_path: Path) -> None:
    jalur = tmp_path / "kependudukan.db"
    db.inisialisasi(jalur)

    kk_utama = {
        "nomor_kk": "3201010101010001",
        "kepala_keluarga": "BUDI",
        "desa_kelurahan": "SUKAASIH",
        "kecamatan": "SUKATANI",
        "anggota": [
            _anggota("BUDI", "3201010101010001", status_hubungan="KEPALA KELUARGA"),
            _anggota("SARI", "3201010101010002", jk="PEREMPUAN", status_hubungan="ISTRI"),
        ],
    }
    kk_duplikat = {
        "nomor_kk": "3201010101010001",
        "kepala_keluarga": "BUDI",
        "anggota": [
            _anggota("BUDI", "3201010101010001", status_hubungan="KEPALA KELUARGA"),
            _anggota("SARI", "3201010101010009", jk="PEREMPUAN"),
            _anggota("ANAK", "3201010101010003"),
        ],
    }
    csv_payload = {
        "metode": "csv",
        "rumah_tangga": [
            {
                "kepala_keluarga": "BUDI",
                "anggota": [
                    _anggota("BUDI", "3201010101010001", status_hubungan="KEPALA KELUARGA"),
                    _anggota("CUCI", "3201010101010004", status_hubungan="ANAK"),
                ],
            }
        ],
    }

    with db.sambung(jalur) as koneksi:
        _dokumen(koneksi, "d1", "kk-a.pdf", "text_layer", kk_utama, 0.9)
        _dokumen(koneksi, "d2", "kk-a-ocr.pdf", "ocr_easyocr", kk_duplikat, 0.7)
        _dokumen(koneksi, "d3", "data.csv", "csv", csv_payload, 0.9)
        koneksi.commit()

    ringkasan = konsolidasi.jalankan(jalur_db=jalur)

    assert ringkasan.kk_kanonik == 1
    assert ringkasan.anggota == 4
    assert ringkasan.csv_terhubung == 1

    with db.sambung(jalur) as koneksi:
        nama = [r[0] for r in koneksi.execute("SELECT nama FROM anggota ORDER BY urutan")]
        peran = {r[0] for r in koneksi.execute("SELECT peran FROM kk_sumber")}

    assert nama == ["BUDI", "SARI", "ANAK", "CUCI"]
    assert peran == {"utama", "duplikat", "pembanding"}

    ulang = konsolidasi.jalankan(jalur_db=jalur)
    assert (ulang.kk_kanonik, ulang.anggota) == (1, 4)
