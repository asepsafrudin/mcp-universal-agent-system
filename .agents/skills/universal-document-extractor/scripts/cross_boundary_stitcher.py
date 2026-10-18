"""
cross_boundary_stitcher.py
--------------------------
Penyambung Batas Halaman Vertikal (Cross-Boundary Stitcher).
Menyambungkan baris tabel dan teks narasi yang terbelah oleh batas halaman (page break)
secara mulus dan kontinu tanpa jeda atau header berulang.
"""

import re
from typing import List, Dict, Any, Optional


class CrossBoundaryStitcher:
    """Mesin penyambung teks dan tabel terpotong lintas batas halaman fisik."""

    TERMINAL_PUNCTUATION = (".", "!", "?", ":", ";", ")", "”", '"')
    DANGLING_CONJUNCTIONS = (
        "dan", "atau", "serta", "yang", "dalam", "untuk", "dengan", "atas", "pada",
        "bahwa", "sebagaimana", "dimaksud", "terhadap", "melalui", "karena", "sehingga",
        "antara", "oleh", "dari", "ke", "di", "maka", "tentang", "yaitu", "yakni"
    )

    @classmethod
    def stitch_table_rows(cls, raw_rows: List[List[str]], num_cols: int) -> List[List[str]]:
        """
        Menyambungkan baris-baris tabel yang terpotong antarhalaman.
        Kriteria baris kelanjutan:
        1. Kolom 0 (Nomor urut) kosong.
        2. Teks pada kolom isi dimulai dengan huruf kecil atau melanjutkan kalimat baris sebelumnya.
        3. Sel sebelumnya tidak diakhiri tanda baca terminal.
        """
        stitched: List[List[str]] = []

        for row in raw_rows:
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
            c1 = clean_r[1] if num_cols > 1 else ""

            is_continuation = False

            # Kasus 1: Kolom nomor urut kosong
            if not c0:
                # Periksa apakah ada isi kolom yang jelas-jelas menyambung
                for col_idx in range(1, num_cols):
                    curr_val = clean_r[col_idx]
                    prev_val = prev[col_idx]
                    if curr_val:
                        # Huruf kecil pembuka
                        if curr_val[0].islower():
                            is_continuation = True
                            break
                        # Baris sebelumnya tidak berakhir dengan tanda baca terminal
                        if prev_val and not prev_val.endswith(cls.TERMINAL_PUNCTUATION):
                            is_continuation = True
                            break

            if is_continuation:
                # Gabungkan teks ke baris sebelumnya
                for col_idx in range(num_cols):
                    curr_val = clean_r[col_idx]
                    if curr_val:
                        if prev[col_idx]:
                            # Jika dipisahkan tanda hyphen di ujung
                            if prev[col_idx].endswith("-"):
                                prev[col_idx] = prev[col_idx].rstrip("-") + curr_val
                            else:
                                prev[col_idx] = f"{prev[col_idx]} {curr_val}".strip()
                        else:
                            prev[col_idx] = curr_val
            else:
                stitched.append(clean_r)

        return stitched

    @classmethod
    def stitch_narrative_pages(cls, pages_text: List[str]) -> str:
        """
        Menyambungkan teks naratif berurutan lintas halaman.
        Menangani pemenggalan suku kata dengan tanda hubung ('penye- \\n nggaraan' -> 'penyelenggaraan')
        dan kalimat menggantung di dasar halaman.
        """
        if not pages_text:
            return ""

        stitched_text = ""
        for i, page in enumerate(pages_text):
            page_clean = page.strip()
            if not page_clean:
                continue

            if not stitched_text:
                stitched_text = page_clean
                continue

            # Cek pemenggalan tanda hubung di akhir halaman sebelumnya
            last_line = stitched_text.splitlines()[-1] if stitched_text.splitlines() else ""
            first_line = page_clean.splitlines()[0] if page_clean.splitlines() else ""

            if last_line.endswith("-"):
                # Cek kata ulang seperti 'Undang-' + 'Undang'
                word_before = last_line.rstrip("-").split()[-1] if last_line.rstrip("-").split() else ""
                first_word = first_line.split()[0] if first_line.split() else ""

                if word_before.lower() == first_word.lower():
                    # Kata ulang: gabungkan dengan tanda minus
                    stitched_text = stitched_text.rstrip() + first_line
                    # Tambahkan sisa halaman
                    rest_page = "\n".join(page_clean.splitlines()[1:])
                    if rest_page:
                        stitched_text += "\n" + rest_page
                    continue
                else:
                    # Pemenggalan suku kata biasa
                    stitched_text = stitched_text.rstrip("-").rstrip() + first_line
                    rest_page = "\n".join(page_clean.splitlines()[1:])
                    if rest_page:
                        stitched_text += "\n" + rest_page
                    continue

            # Cek kalimat menggantung (tidak diakhiri terminal punctuation atau berakhiran konjungsi)
            ends_open = not last_line.endswith(cls.TERMINAL_PUNCTUATION)
            ends_conjunction = any(last_line.lower().endswith(" " + c) for c in cls.DANGLING_CONJUNCTIONS)
            starts_lower = first_line and first_line[0].islower()

            if ends_open or ends_conjunction or starts_lower:
                # Sambungkan langsung sebagai kelanjutan paragraf
                stitched_text = stitched_text + " " + page_clean
            else:
                # Pisahkan dengan newline ganda (paragraf baru)
                stitched_text = stitched_text + "\n\n" + page_clean

        return stitched_text
