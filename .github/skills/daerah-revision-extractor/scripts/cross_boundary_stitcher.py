"""
cross_boundary_stitcher.py
--------------------------
Penyambung Baris Tabel dan Teks Narasi Terpotong Antarhalaman Fisik.
Menghubungkan teks yang terbelah batas halaman (page break) tanpa kehilangan struktur sel.
"""

import sys
import re
from typing import List, Dict, Any


class CrossBoundaryRowStitcher:
    """Mesin penyambung baris tabel terpotong lintas batas halaman fisik."""

    TERMINAL_PUNCTUATION = (".", "!", "?", ":", ";", ")", "”", '"')

    @classmethod
    def stitch_table_rows(cls, raw_rows: List[List[str]], num_cols: int = 5) -> List[List[str]]:
        """
        Menyambungkan baris-baris tabel yang terpotong antarhalaman.
        Kriteria baris sambungan:
        1. Kolom Nomor kosong dan kolom Sub-Urusan kosong, sedangkan kolom isi memiliki teks.
        2. Teks pada kolom isi dimulai dengan huruf kecil atau melanjutkan kalimat baris sebelumnya.
        3. Teks sebelumnya tidak berakhir dengan tanda baca terminal.
        """
        stitched: List[List[str]] = []

        for row in raw_rows:
            # Pastikan panjang baris sesuai target kolom
            clean_r = [str(c or "").strip() for c in row]
            if len(clean_r) < num_cols:
                clean_r += [""] * (num_cols - len(clean_r))
            clean_r = clean_r[:num_cols]

            if not any(clean_r):
                continue

            if not stitched:
                stitched.append(clean_r)
                continue

            prev = stitched[-1]
            c0 = clean_r[0]
            c1 = clean_r[1]

            is_continuation = False

            # Kasus 1: Kolom nomor urut dan sub-urusan kosong
            if not c0 and not c1:
                # Periksa apakah ada isi di kolom berikutnya yang menyambung
                for col_idx in range(2, num_cols):
                    curr_val = clean_r[col_idx]
                    prev_val = prev[col_idx]
                    if curr_val:
                        # Jika diawali huruf kecil
                        if curr_val[0].islower():
                            is_continuation = True
                            break
                        # Jika baris sebelumnya belum selesai (tidak diakhiri tanda baca)
                        if prev_val and not prev_val.endswith(cls.TERMINAL_PUNCTUATION):
                            is_continuation = True
                            break

            # Kasus 2: Kolom 0 kosong dan kolom 1 diawali huruf kecil (kata sambungan)
            elif not c0 and c1 and c1[0].islower():
                # Bukan merupakan judul Bab/Pasal baru
                if not bool(re.match(r'^(Pasal|BAB|Bagian|Paragraf)\b', c1, re.IGNORECASE)):
                    is_continuation = True

            if is_continuation:
                # Satukan teks ke baris sebelumnya
                for col_idx in range(num_cols):
                    if clean_r[col_idx]:
                        if prev[col_idx]:
                            prev[col_idx] = f"{prev[col_idx]} {clean_r[col_idx]}".strip()
                        else:
                            prev[col_idx] = clean_r[col_idx]
            else:
                stitched.append(clean_r)

        return stitched

    @classmethod
    def format_cells_to_markdown(cls, headers: List[str], rows: List[List[str]]) -> str:
        """Mengonversi baris-baris hasil stitching ke format tabel Markdown rapi."""
        clean_headers = [h.replace("|", "/").strip() for h in headers]
        md_lines = [
            "| " + " | ".join(clean_headers) + " |",
            "| " + " | ".join(["---"] * len(clean_headers)) + " |"
        ]

        for r in rows:
            clean_r = []
            for col_idx in range(len(clean_headers)):
                val = r[col_idx] if col_idx < len(r) else ""
                # Ganti newline internal sel menjadi <br> agar tidak merusak baris tabel markdown
                lines = [ln.strip() for ln in str(val).splitlines() if ln.strip()]
                cell_text = "<br>".join(lines).replace("|", "/")
                clean_r.append(cell_text)
            md_lines.append("| " + " | ".join(clean_r) + " |")

        return "\n".join(md_lines)


def main():
    """Self-test harness saat dijalankan via CLI."""
    print("=== CrossBoundaryRowStitcher Self-Test ===")

    # Test case 1: Dua baris terpotong antarhalaman
    row_p1 = ["1", "Kelautan dan Perikanan", "Pemerintah Pusat berwenang menetapkan kebijakan", "Provinsi mengelola", "Kabupaten membina"]
    row_p2 = ["", "", "pengelolaan ruang laut sampai dengan 12 mil di luar kewenangan provinsi.", "wilayah pesisir.", "nelayan kecil."]

    raw_data = [row_p1, row_p2]
    stitched = CrossBoundaryRowStitcher.stitch_table_rows(raw_data, num_cols=5)

    print(f"Original row count: {len(raw_data)} | Stitched row count: {len(stitched)}")
    passed_stitch = (len(stitched) == 1 and "kebijakan pengelolaan ruang laut" in stitched[0][2])
    print(f"Test 1 (Stitching Continuation): {'PASS' if passed_stitch else 'FAIL'}")

    # Test case 2: Markdown formatting with <br>
    headers = ["NO", "SUB URUSAN", "PUSAT", "PROVINSI", "KAB/KOTA"]
    md = CrossBoundaryRowStitcher.format_cells_to_markdown(headers, stitched)
    passed_md = ("| 1 | Kelautan dan Perikanan |" in md and "---" in md)
    print(f"Test 2 (Markdown Generation): {'PASS' if passed_md else 'FAIL'}")

    all_passed = (passed_stitch and passed_md)
    print(f"\nFinal Result: {'ALL TESTS PASSED ✅' if all_passed else 'SOME TESTS FAILED ❌'}")
    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
