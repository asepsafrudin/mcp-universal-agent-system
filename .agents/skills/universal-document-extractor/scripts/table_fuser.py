"""
table_fuser.py
--------------
De-Fragmentasi Token Kolom Sempit & Rekonstruksi Tabel Markdown Standar.
Memastikan teks dalam sel kolom tabel tidak terfragmentasi per kata dan
menghasilkan tabel Markdown yang valid dan rapi.
"""

import re
from typing import List, Dict, Any, Optional


class TableDeFragmenter:
    """Rekonstruksi dan fusi teks dalam sel tabel matriks."""

    LIST_MARKER_PATTERN = re.compile(
        r"^(\d+[\.\)]|\b[a-z][\.\)]|[-•–]|(\([a-z0-9]+\)))\s+"
    )

    @classmethod
    def clean_cell_text(cls, text: str) -> str:
        """
        Membersihkan teks sel yang terpotong per baris menjadi kalimat utuh.
        Mempertahankan pemisahan baris untuk pointer/sub-butir (a., b., 1., 2.).
        """
        if not text:
            return ""

        normalized = str(text).replace("\r\n", "\n").replace("\r", "\n")
        lines = [line.strip() for line in normalized.split("\n") if line.strip()]
        if not lines:
            return ""

        processed_parts: List[str] = []
        current_part: List[str] = []

        for line in lines:
            # Cek apakah baris baru merupakan penanda daftar/sub-butir
            if cls.LIST_MARKER_PATTERN.match(line):
                if current_part:
                    processed_parts.append(cls._join_lines(current_part))
                    current_part = []
                current_part.append(line)
            else:
                current_part.append(line)

        if current_part:
            processed_parts.append(cls._join_lines(current_part))

        # Gabungkan sub-butir dengan tag <br> agar rapi di Markdown table
        return "<br>".join(processed_parts)

    @staticmethod
    def _join_lines(lines: List[str]) -> str:
        """Menggabungkan serangkaian baris potongan menjadi satu kalimat utuh."""
        if not lines:
            return ""

        result = lines[0]
        for next_line in lines[1:]:
            if result.endswith("-"):
                word_before = result.rstrip("-").split()[-1] if result.rstrip("-").split() else ""
                first_word_next = next_line.split()[0] if next_line.split() else ""

                if word_before.lower() == first_word_next.lower():
                    result = result + next_line
                elif word_before and len(word_before) <= 4:
                    result = result.rstrip("-") + next_line
                else:
                    result = result + next_line
            else:
                result = result + " " + next_line

        return re.sub(r"\s+", " ", result).strip()

    @classmethod
    def table_to_markdown(cls, headers: List[str], rows: List[List[str]]) -> str:
        """Konversi daftar header dan baris menjadi tabel Markdown standar."""
        if not headers and not rows:
            return ""

        col_count = max(len(headers), max((len(r) for r in rows), default=0))
        if col_count == 0:
            return ""

        norm_headers = []
        for i in range(col_count):
            raw_header = headers[i] if i < len(headers) and headers[i] else ""
            clean_header = cls.clean_cell_text(str(raw_header)).replace("|", "/").strip()
            # Header kosong dibiarkan kosong: label buatan (mis. 'Kolom 1') melanggar
            # hukum zero-synthetic-label dan tidak ada di dokumen sumber.
            norm_headers.append(clean_header)

        md_lines: List[str] = []
        md_lines.append("| " + " | ".join(norm_headers) + " |")
        md_lines.append("| " + " | ".join([":---"] * col_count) + " |")

        for r in rows:
            cleaned_row = []
            for i in range(col_count):
                cell_val = r[i] if i < len(r) else ""
                # Bersihkan newline internal dan karakter pipe
                clean_val = cls.clean_cell_text(str(cell_val)).replace("|", "/")
                cleaned_row.append(clean_val)
            md_lines.append("| " + " | ".join(cleaned_row) + " |")

        return "\n".join(md_lines)
