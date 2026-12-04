"""
Table De-Fragmenter and Markdown Table Reconstructor.
Memulihkan fragmentasi teks dalam sel tabel sempit dan menghasilkan tabel Markdown standar.
"""

import re
from typing import List, Dict, Any, Tuple


class TableDeFragmenter:
    """Rekonstruksi dan fusi teks dalam sel tabel matriks hukum."""

    LIST_MARKER_PATTERN = re.compile(
        r"^(\d+\.|\b[a-z]\.|\d+\)|\b[a-z]\)|[-•–]|(\([a-z0-9]+\)))\s+"
    )

    @classmethod
    def clean_cell_text(cls, text: str) -> str:
        """
        Membersihkan teks sel yang terpotong per baris menjadi kalimat utuh.
        Mempertahankan pemisahan baris untuk pointer/sub-butir (a., b., 1., 2.).
        """
        if not text:
            return ""

        lines = [line.strip() for line in text.split("\n") if line.strip()]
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
            # Cek penanganan hyphen di ujung baris
            if result.endswith("-"):
                # Cek kata ulang seperti 'Undang-' + 'Undang'
                word_before = result.rstrip("-").split()[-1] if result.rstrip("-").split() else ""
                first_word_next = next_line.split()[0] if next_line.split() else ""
                
                if word_before.lower() == first_word_next.lower():
                    result = result + next_line
                elif word_before and len(word_before) <= 4:
                    # Kemungkinan pemenggalan suku kata (misal penye- + lenggaraan)
                    result = result.rstrip("-") + next_line
                else:
                    result = result + next_line
            else:
                result = result + " " + next_line

        # Bersihkan spasi ganda
        return re.sub(r"\s+", " ", result).strip()

    @classmethod
    def table_to_markdown(cls, headers: List[str], rows: List[List[str]]) -> str:
        """Konversi daftar header dan baris menjadi tabel Markdown standar."""
        if not headers and not rows:
            return ""

        # Hitung jumlah kolom
        col_count = max(len(headers), max((len(r) for r in rows), default=0))
        if col_count == 0:
            return ""

        # Normalisasi header
        norm_headers = [headers[i].strip() if i < len(headers) else f"Kolom {i+1}" for i in range(col_count)]
        
        md_lines: List[str] = []
        # Header line
        md_lines.append("| " + " | ".join(norm_headers) + " |")
        # Separator line
        md_lines.append("| " + " | ".join([":---"] * col_count) + " |")

        # Rows
        for r in rows:
            cleaned_row = []
            for i in range(col_count):
                cell_val = r[i] if i < len(r) else ""
                cleaned = cls.clean_cell_text(cell_val).replace("|", "\\|")
                cleaned_row.append(cleaned)
            md_lines.append("| " + " | ".join(cleaned_row) + " |")

        return "\n".join(md_lines)

    @classmethod
    def slice_columns_by_coords(
        cls,
        text_blocks: List[Dict[str, Any]],
        col_x_ranges: List[Tuple[float, float]],
    ) -> List[List[str]]:
        """
        Memetakan blok teks berdasarkan rentang koordinat x (Coordinate-Based Column Slicing).
        Menangani tabel landscape multi-halaman saat grid detector visual gagal.
        """
        cols: List[List[str]] = [[] for _ in col_x_ranges]
        for b in sorted(text_blocks, key=lambda x: (x.get("y0", 0), x.get("x0", 0))):
            bx0 = b.get("x0", 0)
            text = b.get("text", "").strip()
            if not text:
                continue
            for idx, (x_min, x_max) in enumerate(col_x_ranges):
                if x_min <= bx0 < x_max:
                    cols[idx].append(text)
                    break
        return cols

    @classmethod
    def stitch_cross_page_cells(cls, prev_cell: str, next_cell: str) -> str:
        """
        Menyambungkan teks dalam sel tabel yang terpotong antarhalaman (Cross-Page Table Cell Stitching).
        """
        if not prev_cell:
            return next_cell
        if not next_cell:
            return prev_cell

        # Cek apakah cell berakhir dengan tanda pemisah atau kalimat belum tuntas
        if prev_cell.endswith("-"):
            return prev_cell[:-1] + next_cell
        return prev_cell + " " + next_cell

