"""
pptx_adapter.py
---------------
Adapter Ekstraksi Berpresisi Tinggi untuk Dokumen Paparan (Presentation Slide Deck PPTX).
Mengekstrak slide presentasi, kartu visual (shapes), tabel paparan, dan catatan presenter (speaker notes)
ke dalam struktur Markdown yang rapi dan terorganisir per slide.
"""

import sys
from pathlib import Path
from typing import Dict, Any, List, Optional

import pptx
from pptx.enum.shapes import MSO_SHAPE_TYPE

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from table_fuser import TableDeFragmenter


class PPTXAdapter:
    """Adapter ekstraksi dokumen paparan PPTX."""

    def __init__(self, pptx_path: str):
        self.pptx_path = Path(pptx_path)
        if not self.pptx_path.exists():
            raise FileNotFoundError(f"File PPTX tidak ditemukan: {pptx_path}")
        self.prs = pptx.Presentation(str(self.pptx_path))
        self.total_slides = len(self.prs.slides)

    def extract(self) -> Dict[str, Any]:
        """Ekstraksi seluruh slide deck presentasi."""
        slides_md: List[str] = []

        for idx, slide in enumerate(self.prs.slides):
            slide_num = idx + 1
            title_text = f"Slide {slide_num}"
            body_elements: List[str] = []
            tables_md: List[str] = []

            # 1. Ekstraksi Judul Slide (jika ada shape judul khusus)
            if slide.shapes.title and slide.shapes.title.text:
                title_text = slide.shapes.title.text.strip().replace("\n", " ")

            slide_md = [f"## Slide {slide_num}: {title_text}\n"]

            # 2. Iterasi seluruh shape di dalam slide
            for shape in slide.shapes:
                # Lewati shape judul utama agar tidak dobel
                if shape == slide.shapes.title:
                    continue

                # A. Shape memuat tabel
                if shape.has_table:
                    table = shape.table
                    raw_rows: List[List[str]] = []
                    for row in table.rows:
                        row_cells = [cell.text.strip() for cell in row.cells]
                        if any(row_cells):
                            raw_rows.append(row_cells)
                    if raw_rows:
                        headers = raw_rows[0]
                        data = raw_rows[1:]
                        table_md = TableDeFragmenter.table_to_markdown(headers, data)
                        tables_md.append(table_md)

                # B. Shape memuat text frame (kotak kartu teks / bullet)
                elif shape.has_text_frame:
                    tf = shape.text_frame
                    paragraphs_md: List[str] = []
                    for p in tf.paragraphs:
                        text = p.text.strip()
                        if not text:
                            continue
                        level = p.level
                        indent = "  " * level
                        # Jika memiliki level indentasi atau format bullet
                        if level > 0:
                            paragraphs_md.append(f"{indent}- {text}")
                        else:
                            paragraphs_md.append(f"- {text}")

                    if paragraphs_md:
                        body_elements.append("\n".join(paragraphs_md))

            if body_elements:
                slide_md.append("\n\n".join(body_elements))

            if tables_md:
                slide_md.append("\n\n".join(tables_md))

            # 3. Ekstraksi Catatan Presenter (Speaker Notes)
            if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
                notes_text = slide.notes_slide.notes_text_frame.text.strip()
                if notes_text:
                    slide_md.append(f"\n> **Speaker Notes:** {notes_text}")

            slides_md.append("\n".join(slide_md))

        final_md = "\n\n---\n\n".join(slides_md)
        return {
            "success": True,
            "total_slides": self.total_slides,
            "markdown_content": final_md,
            "char_count": len(final_md),
        }
