"""
Cross-Page Stitcher and Nested Indentation Formatter.
Menyambungkan kalimat terpotong batas halaman dan menata hierarki indentasi teks hukum.
"""

import re
from typing import List, Tuple


class CrossPageStitcher:
    """Penyambung kalimat lintas halaman dan penata indentasi bertingkat."""

    TERMINAL_PUNCTUATION = (".", "!", "?", ":", ";")
    LIST_ITEM_RE = re.compile(r"^([a-z0-9]+[\.\)]|\([a-z0-9]+\)|[-•–])\s+(.*)$", re.IGNORECASE)

    @classmethod
    def should_stitch(cls, prev_text: str, next_text: str) -> bool:
        """
        Menentukan apakah teks akhir halaman sebelumnya bersambung ke awal halaman baru.
        """
        prev_clean = prev_text.strip()
        next_clean = next_text.strip()

        if not prev_clean or not next_clean:
            return False

        # Jika halaman sebelumnya berakhir dengan tanda baca akhir yang tegas
        if prev_clean.endswith(cls.TERMINAL_PUNCTUATION):
            return False

        # Jika halaman baru dimulai dengan judul bab atau penomoran baru (termasuk dibungkus bold/heading)
        clean_prefix = re.sub(r"^(\*+|#{1,6}\s*)", "", next_clean).strip()
        if re.match(r"^(\d+\.\s+[A-Z\s]{3,}|BAB\s+[IVXLCDM]+)", clean_prefix):
            return False

        # Jika halaman baru diawali huruf kecil atau kata sambung
        first_word = next_clean.split()[0] if next_clean.split() else ""
        if first_word and first_word[0].islower():
            return True

        # Jika teks sebelumnya berakhir dengan kata penghubung
        last_word = prev_clean.split()[-1].lower() if prev_clean.split() else ""
        conjunctions = ("dan", "atau", "serta", "yaitu", "yakni", "sebagaimana", "berupa", "untuk", "pada", "dalam")
        if last_word in conjunctions:
            return True

        return True

    @classmethod
    def format_nested_indent(cls, text: str) -> str:
        """
        Menata indentasi bertingkat untuk teks narasi hukum.
        Tingkat 1: BAB / Nomor Utama (1., 2.) & Huruf (a., b.) -> 0 spasi / Heading
        Tingkat 2: Bullet (-), Romawi ((i), (ii)), Angka kurung (1), 2)) -> 4 spasi
        Tingkat 3: Huruf kurung (a), b)) -> 8 spasi
        """
        lines = text.split("\n")
        formatted_lines: List[str] = []

        for line in lines:
            stripped = line.strip()
            if not stripped:
                formatted_lines.append("")
                continue

            # Bersihkan prefix pembungkus bold sementara untuk evaluasi pola
            unwrapped = re.sub(r"^\*+", "", stripped).strip()

            # Romawi kecil dalam kurung: (i), (ii), (iii), (iv) -> Tingkat 2 (4 spasi)
            if re.match(r"^\([ivxlcdm]+\)\s+", unwrapped, re.IGNORECASE):
                formatted_lines.append("    " + stripped)
            # a) atau b) -> Tingkat 3 (8 spasi)
            elif re.match(r"^[a-z]\)\s+", unwrapped):
                formatted_lines.append("        " + stripped)
            # 1) atau 2) -> Tingkat 2 (4 spasi)
            elif re.match(r"^\d+\)\s+", unwrapped):
                formatted_lines.append("    " + stripped)
            # Bullet strip (-) -> Tingkat 2 (4 spasi)
            elif stripped.startswith("- "):
                formatted_lines.append("    " + stripped)
            # Sub-bullet lingkaran kecil (o ) -> Tingkat 2 (4 spasi)
            elif stripped.startswith("o "):
                formatted_lines.append("    " + stripped)
            # a. atau b. -> Tingkat 1
            elif re.match(r"^[a-z]\.\s+", unwrapped):
                formatted_lines.append(stripped)
            # 1. atau 2. -> Tingkat 1
            elif re.match(r"^\d+\.\s+", unwrapped):
                formatted_lines.append(stripped)
            else:
                formatted_lines.append(line)

        return "\n".join(formatted_lines)
