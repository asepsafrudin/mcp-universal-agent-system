"""
docx_adapter.py
---------------
Adapter Ekstraksi Berpresisi Tinggi untuk Dokumen Microsoft Word (DOCX).
Mengekstrak naskah dinas, regulasi, dan laporan berbasis Word dengan preservasi
gaya teks (merah, coret, tebal, miring), struktur tabel, dan hierarki heading.
"""

import sys
from pathlib import Path
from typing import Dict, Any, List, Optional

import docx
from docx.table import Table
from docx.text.paragraph import Paragraph

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from color_detector import ColorDetector
from table_fuser import TableDeFragmenter


class DOCXAdapter:
    """Adapter ekstraksi dokumen DOCX."""

    def __init__(self, docx_path: str):
        self.docx_path = Path(docx_path)
        if not self.docx_path.exists():
            raise FileNotFoundError(f"File DOCX tidak ditemukan: {docx_path}")
        self.doc = docx.Document(str(self.docx_path))

    def _format_paragraph(self, p: Paragraph) -> str:
        """Format satu paragraf dengan preservasi gaya run (warna, tebal, coret)."""
        runs_text: List[str] = []
        for run in p.runs:
            text = run.text
            if not text:
                continue

            # Cek font color
            is_red = False
            if run.font.color and run.font.color.rgb:
                rgb_str = str(run.font.color.rgb)
                # Format RGB hex: FF0000, C00000, etc.
                if len(rgb_str) == 6:
                    r = int(rgb_str[0:2], 16)
                    g = int(rgb_str[2:4], 16)
                    b = int(rgb_str[4:6], 16)
                    is_red = ColorDetector.is_red((r, g, b))

            formatted = text
            if run.font.strike:
                formatted = f"~~{formatted}~~"
            if is_red:
                formatted = f'<span style="color:red">{formatted}</span>'
            if run.bold and text.strip() and not formatted.startswith("**"):
                formatted = f"**{formatted}**"
            if run.italic and text.strip() and not formatted.startswith("*") and not formatted.startswith("**"):
                formatted = f"*{formatted}*"
            if run.font.underline and text.strip() and not formatted.startswith("<u>"):
                formatted = f"<u>{formatted}</u>"

            runs_text.append(formatted)

        line = "".join(runs_text).strip()
        if not line:
            return ""

        # Tangani Heading Styles
        style_name = p.style.name.lower() if p.style else ""
        if "heading 1" in style_name:
            line = f"# {line}"
        elif "heading 2" in style_name:
            line = f"## {line}"
        elif "heading 3" in style_name:
            line = f"### {line}"
        elif "heading 4" in style_name:
            line = f"#### {line}"
        elif "title" in style_name:
            line = f"# {line}"

        return line

    def _extract_table(self, table: Table) -> str:
        """Ekstraksi tabel Word menjadi tabel Markdown standar."""
        raw_rows: List[List[str]] = []
        for row in table.rows:
            row_cells: List[str] = []
            # python-docx mengembalikan sel yang sama untuk setiap kolom hasil merge
            # horizontal (gridSpan). Lacak identitas elemen XML <w:tc> agar teks hanya
            # dimuat sekali; kolom sisa dibiarkan kosong (jumlah kolom tetap selaras).
            seen_tcs = set()
            for cell in row.cells:
                tc = cell._tc
                if tc in seen_tcs:
                    row_cells.append("")
                    continue
                seen_tcs.add(tc)
                cell_text = "\n".join([p.text.strip() for p in cell.paragraphs if p.text.strip()])
                row_cells.append(cell_text)
            if any(row_cells):
                raw_rows.append(row_cells)

        if not raw_rows:
            return ""

        headers = raw_rows[0]
        data_rows = raw_rows[1:]
        return TableDeFragmenter.table_to_markdown(headers, data_rows)

    def extract(self) -> Dict[str, Any]:
        """Ekstraksi seluruh konten naskah DOCX."""
        md_elements: List[str] = []
        table_count = 0

        # Iterasi elemen berurutan (paragraf dan tabel)
        for child in self.doc.element.body:
            tag = child.tag
            if tag.endswith("p"):  # Paragraph
                p = Paragraph(child, self.doc)
                formatted_p = self._format_paragraph(p)
                if formatted_p:
                    md_elements.append(formatted_p)
            elif tag.endswith("tbl"):  # Table
                t = Table(child, self.doc)
                table_md = self._extract_table(t)
                if table_md:
                    md_elements.append(table_md)
                    table_count += 1

        final_md = "\n\n".join(md_elements)
        final_md = ColorDetector.clean_adjacent_markdown(final_md)

        return {
            "success": True,
            "table_count": table_count,
            "markdown_content": final_md,
            "char_count": len(final_md),
        }
