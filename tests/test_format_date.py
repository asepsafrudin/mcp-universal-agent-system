from datetime import datetime
import pytest
from scripts.helpers.format_date import (
    parse_tanggal,
    validasi_tanggal,
    format_tanggal_indonesia,
    jalankan_pengujian_mandiri,
)


def test_parse_tanggal_iso():
    res = parse_tanggal("2026-01-01")
    assert res == datetime(2026, 1, 1)


def test_parse_tanggal_indonesia():
    res = parse_tanggal("1 Januari 2026")
    assert res == datetime(2026, 1, 1)
    res2 = parse_tanggal("11 November 2026")
    assert res2 == datetime(2026, 11, 11)


def test_parse_tanggal_numerik_slash_dan_dash():
    res_slash = parse_tanggal("15/08/2026")
    assert res_slash == datetime(2026, 8, 15)
    res_dash = parse_tanggal("20-05-2026")
    assert res_dash == datetime(2026, 5, 20)


def test_parse_tanggal_kabisat():
    # Tahun kabisat valid
    res = parse_tanggal("29 Februari 2024")
    assert res == datetime(2024, 2, 29)

    # Bukan kabisat harus gagal
    with pytest.raises(ValueError):
        parse_tanggal("29 Februari 2023")


def test_parse_tanggal_invalid_format():
    with pytest.raises(ValueError):
        parse_tanggal("tanggal-salah")

    with pytest.raises(ValueError):
        parse_tanggal("")

    with pytest.raises(TypeError):
        parse_tanggal(12345)  # type: ignore


def test_validasi_tanggal():
    assert validasi_tanggal("2026-11-11") is True
    assert validasi_tanggal("11 November 2026") is True
    assert validasi_tanggal("31 April 2026") is False  # April hanya 30 hari
    assert validasi_tanggal("teks sembarang") is False
    assert validasi_tanggal("") is False


def test_format_tanggal_indonesia():
    dt = datetime(2026, 11, 11)
    assert format_tanggal_indonesia(dt) == "11 November 2026"

    with pytest.raises(TypeError):
        format_tanggal_indonesia("bukan-datetime")  # type: ignore


def test_pengujian_mandiri():
    hasil = jalankan_pengujian_mandiri()
    assert hasil["total"] > 0
    assert hasil["gagal"] == 0
    assert hasil["lulus"] == hasil["total"]
