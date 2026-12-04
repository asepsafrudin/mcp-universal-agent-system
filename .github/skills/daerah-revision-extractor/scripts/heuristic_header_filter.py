"""
heuristic_header_filter.py
--------------------------
Filter Pendeteksi Header Tabel Heuristik Anti-Data-Drop.
Menjaga agar baris data substantif pada halaman sambungan tanpa header fisik
tidak terbuang secara salah (False-Positive Header Drop).
"""

import sys
from typing import List, Any


class HeuristicHeaderFilter:
    """Filter heuristik untuk membedakan baris header tabel vs baris data substantif."""

    HEADER_KEYWORDS = (
        "NO", "NO.", "#", "SUB URUSAN", "SUB-URUSAN", "MATERI",
        "PEMERINTAH PUSAT", "DAERAH PROVINSI", "DAERAH KABUPATEN/ KOTA",
        "DAERAH KABUPATEN/KOTA", "SARAN DAN MASUKAN", "PENGATURAN EKSISTING",
        "UU NOMOR 23 TAHUN 2014", "ANALISIS & HAL YANG HARUS DIPERHATIKAN",
        "KEWENANGAN PEMERINTAH PUSAT", "KEWENANGAN PEMERINTAH PROVINSI",
        "SUBSTANSI UNDANG", "REKOMENDASI/USUL PERUBAHAN"
    )

    @staticmethod
    def clean_cell(text: Any) -> str:
        """Membersihkan isi sel dari newline berlebih dan karakter pemisah pipa."""
        if not text:
            return ""
        lines = [ln.strip() for ln in str(text).splitlines() if ln.strip()]
        cleaned = " ".join(lines)
        return cleaned.replace("|", "/")

    @classmethod
    def is_real_table_header(cls, row_index: int, row: List[Any], max_header_cell_len: int = 35) -> bool:
        """
        Menentukan apakah suatu baris tabel adalah header tabel asli atau baris data substantif.
        
        ATURAN EMAS:
        1. Jika ada sel mana pun yang panjang teksnya > max_header_cell_len (default 35 karakter),
           maka 100% baris tersebut adalah BARIS DATA SUBSTANTIF, BUKAN HEADER!
        2. Hanya baris pada indeks awal (row_index <= 1) dengan teks sel yang sangat singkat
           dan memuat kata kunci header resmi yang dapat diklasifikasikan sebagai header.
        """
        cleaned_cells = [cls.clean_cell(c) for c in row if cls.clean_cell(c)]
        if not cleaned_cells:
            return False

        # Proteksi Utama: Sel panjang pasti baris data
        if any(len(c) > max_header_cell_len for c in cleaned_cells):
            return False

        # Cek baris pertama (row_index == 0)
        if row_index == 0:
            c0 = cls.clean_cell(row[0]).upper()
            if c0 in ["NO", "NO.", "#", "SUB URUSAN", "MATERI", "SUBSTANSI"]:
                return True
            row_str = " ".join(cleaned_cells).upper()
            if any(kw in row_str for kw in cls.HEADER_KEYWORDS):
                return True

        # Cek baris kedua (row_index == 1) pada tabel dengan sub-header / multi-level header
        if row_index == 1:
            row_str = " ".join(cleaned_cells).upper()
            sub_keywords = ["UNDANG PERUBAHAN", "EKSISTING", "USULAN", "KOTA", "PROVINSI", "PUSAT"]
            if all(len(c) < 20 for c in cleaned_cells) and any(kw in row_str for kw in sub_keywords):
                return True

        return False


def main():
    """Self-test harness saat dijalankan via CLI."""
    print("=== HeuristicHeaderFilter Self-Test ===")
    
    # Test case 1: Header baris 0
    h0 = ["NO", "SUB URUSAN", "PEMERINTAH PUSAT", "DAERAH PROVINSI", "DAERAH KAB/KOTA"]
    res0 = HeuristicHeaderFilter.is_real_table_header(0, h0)
    print(f"Test 1 (True Header, row 0): {'PASS' if res0 is True else 'FAIL'}")

    # Test case 2: Data row at row 0 (sambungan halaman tanpa header)
    d0 = ["", "", "Pemerintah Pusat menetapkan norma standar prosedur dan kriteria (NSPK) pengelolaan perikanan tangkap nasional.", "Provinsi melaksanakan pengawasan.", "Kabupaten/Kota melakukan pendampingan nelayan kecil."]
    res_d0 = HeuristicHeaderFilter.is_real_table_header(0, d0)
    print(f"Test 2 (Data row at page break, row 0): {'PASS' if res_d0 is False else 'FAIL'} (Detected as data: {not res_d0})")

    # Test case 3: Row with long text (> 35 chars) containing keyword "PEMERINTAH PUSAT"
    d_kw = ["1", "Kelautan", "Kewenangan PEMERINTAH PUSAT dalam penetapan zona konservasi laut nasional sesuai UU 23/2014.", "Pengelolaan kawasan pesisir.", "Pemberdayaan nelayan tradisional."]
    res_dkw = HeuristicHeaderFilter.is_real_table_header(0, d_kw)
    print(f"Test 3 (Data row with keyword + long text): {'PASS' if res_dkw is False else 'FAIL'} (Protected from drop: {not res_dkw})")

    # Test case 4: Sub-header row 1
    h1 = ["", "", "KEWENANGAN PUSAT", "PROVINSI", "KAB/KOTA"]
    res1 = HeuristicHeaderFilter.is_real_table_header(1, h1)
    print(f"Test 4 (Sub-header, row 1): {'PASS' if res1 is True else 'FAIL'}")

    all_passed = (res0 is True and res_d0 is False and res_dkw is False and res1 is True)
    print(f"\nFinal Result: {'ALL TESTS PASSED ✅' if all_passed else 'SOME TESTS FAILED ❌'}")
    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
