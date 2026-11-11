"""Helper penanganan dan pemformatan tanggal bahasa Indonesia dan standar ISO."""

from datetime import datetime
import re
from typing import Any, Dict

BULAN_INDONESIA = {
    1: "Januari",
    2: "Februari",
    3: "Maret",
    4: "April",
    5: "Mei",
    6: "Juni",
    7: "Juli",
    8: "Agustus",
    9: "September",
    10: "Oktober",
    11: "November",
    12: "Desember",
}

BULAN_KE_ANGKA = {nama.lower(): angka for angka, nama in BULAN_INDONESIA.items()}

# Pola regex tanggal teks Indonesia: misal "1 Januari 2026", "29 Februari 2024"
RE_TANGGAL_ID = re.compile(r"^(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})$")

# Pola DD/MM/YYYY dan DD-MM-YYYY
RE_TANGGAL_SLASH = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")
RE_TANGGAL_DASH = re.compile(r"^(\d{1,2})-(\d{1,2})-(\d{4})$")


def parse_tanggal(teks: str) -> datetime:
    """Parse string tanggal ke objek datetime.

    Mendukung format:
    - ISO 8601: YYYY-MM-DD
    - Teks Indonesia: DD Bulan YYYY (misal '1 Januari 2026')
    - Numerik: DD/MM/YYYY dan DD-MM-YYYY
    """
    if not isinstance(teks, str):
        raise TypeError(f"Input harus berupa string, bukan {type(teks).__name__}")

    teks_clean = teks.strip()
    if not teks_clean:
        raise ValueError("String tanggal tidak boleh kosong")

    # 1. Coba format ISO (YYYY-MM-DD)
    if re.match(r"^\d{4}-\d{2}-\d{2}$", teks_clean):
        try:
            return datetime.strptime(teks_clean, "%Y-%m-%d")
        except ValueError as err:
            raise ValueError(f"Tanggal ISO tidak valid: {teks_clean}") from err

    # 2. Coba format teks Indonesia (misal: "1 Januari 2026")
    m_id = RE_TANGGAL_ID.match(teks_clean)
    if m_id:
        hari_str, bulan_str, tahun_str = m_id.groups()
        bulan_key = bulan_str.lower()
        if bulan_key in BULAN_KE_ANGKA:
            hari = int(hari_str)
            bulan = BULAN_KE_ANGKA[bulan_key]
            tahun = int(tahun_str)
            try:
                return datetime(tahun, bulan, hari)
            except ValueError as err:
                raise ValueError(f"Tanggal Indonesia tidak valid: {teks_clean}") from err

    # 3. Coba format slash numerik (DD/MM/YYYY)
    m_slash = RE_TANGGAL_SLASH.match(teks_clean)
    if m_slash:
        hari_str, bulan_str, tahun_str = m_slash.groups()
        try:
            return datetime.strptime(
                f"{int(hari_str):02d}/{int(bulan_str):02d}/{tahun_str}", "%d/%m/%Y"
            )
        except ValueError as err:
            raise ValueError(f"Tanggal DD/MM/YYYY tidak valid: {teks_clean}") from err

    # 4. Coba format dash numerik (DD-MM-YYYY)
    m_dash = RE_TANGGAL_DASH.match(teks_clean)
    if m_dash:
        hari_str, bulan_str, tahun_str = m_dash.groups()
        try:
            return datetime.strptime(
                f"{int(hari_str):02d}-{int(bulan_str):02d}-{tahun_str}", "%d-%m-%Y"
            )
        except ValueError as err:
            raise ValueError(f"Tanggal DD-MM-YYYY tidak valid: {teks_clean}") from err

    raise ValueError(f"Format tanggal tidak dikenali: '{teks}'")


def validasi_tanggal(teks: Any) -> bool:
    """Validasi apakah string tanggal valid dan dapat di-parse."""
    if not isinstance(teks, str):
        return False
    try:
        parse_tanggal(teks)
        return True
    except (ValueError, TypeError):
        return False


def format_tanggal_indonesia(dt: datetime) -> str:
    """Format objek datetime menjadi string tanggal format bahasa Indonesia.

    Contoh: datetime(2026, 11, 11) -> '11 November 2026'
    """
    if not isinstance(dt, datetime):
        raise TypeError(f"Argumen harus bertipe datetime, bukan {type(dt).__name__}")

    nama_bulan = BULAN_INDONESIA.get(dt.month, "")
    return f"{dt.day} {nama_bulan} {dt.year}"


def jalankan_pengujian_mandiri() -> Dict[str, int]:
    """Menjalankan verifikasi mandiri terhadap seluruh fungsionalitas helper."""
    uji_kasus = [
        ("2026-01-01", True, datetime(2026, 1, 1)),
        ("1 Januari 2026", True, datetime(2026, 1, 1)),
        ("11 November 2026", True, datetime(2026, 11, 11)),
        ("15/08/2026", True, datetime(2026, 8, 15)),
        ("20-05-2026", True, datetime(2026, 5, 20)),
        ("29 Februari 2024", True, datetime(2024, 2, 29)),
        ("29 Februari 2023", False, None),
        ("31 April 2026", False, None),
        ("format-salah", False, None),
    ]

    total = len(uji_kasus)
    lulus = 0
    gagal = 0

    for teks, diharapkan_valid, diharapkan_dt in uji_kasus:
        is_valid = validasi_tanggal(teks)
        if is_valid == diharapkan_valid:
            if diharapkan_valid:
                try:
                    dt = parse_tanggal(teks)
                    if dt == diharapkan_dt:
                        lulus += 1
                    else:
                        gagal += 1
                except Exception:
                    gagal += 1
            else:
                lulus += 1
        else:
            gagal += 1

    # Verifikasi format_tanggal_indonesia
    try:
        sample_dt = datetime(2026, 11, 11)
        if format_tanggal_indonesia(sample_dt) == "11 November 2026":
            total += 1
            lulus += 1
        else:
            total += 1
            gagal += 1
    except Exception:
        total += 1
        gagal += 1

    return {"total": total, "lulus": lulus, "gagal": gagal}


if __name__ == "__main__":
    hasil = jalankan_pengujian_mandiri()
    print(f"Hasil Pengujian Mandiri format_date: {hasil}")
