"""
pdf_vector_adapter.py
---------------------
Adapter Ekstraksi Berpresisi Tinggi untuk Dokumen PDF Vektor Digital Murni.
Mengekstrak teks dengan pemeliharaan geometri layout, batas koordinat sel tabel,
dan anotasi visual (merah untuk norma baru, strikethrough untuk norma dicabut, dsb).
"""

import re
import sys
from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional

import fitz  # PyMuPDF

# Import modul internal skill
SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from color_detector import ColorDetector
from cross_boundary_stitcher import CrossBoundaryStitcher
from table_fuser import TableDeFragmenter


class PDFVectorAdapter:
    """Adapter ekstraksi presisi tinggi untuk PDF Vektor digital."""

    # Toleransi (dalam poin PDF) saat menguji apakah blok teks berada di dalam bbox tabel.
    TABLE_BBOX_TOLERANCE = 2.0
    # Zona margin atas/bawah (fraksi tinggi halaman) tempat header/footer berjalan berada.
    MARGIN_ZONE_RATIO = 0.06
    # Blok margin dengan kata <= batas ini pada halaman bertabel dianggap header/footer berjalan.
    MARGIN_MAX_WORDS = 6

    def __init__(self, pdf_path: str):
        self.pdf_path = Path(pdf_path)
        if not self.pdf_path.exists():
            raise FileNotFoundError(f"File PDF tidak ditemukan: {pdf_path}")
        self.doc = fitz.open(str(self.pdf_path))
        self.total_pages = len(self.doc)

    # ------------------------------------------------------------------
    # Manajemen resource
    # ------------------------------------------------------------------
    def close(self) -> None:
        """Menutup dokumen PyMuPDF. Aman dipanggil berulang kali."""
        doc = getattr(self, "doc", None)
        if doc is not None:
            try:
                if not doc.is_closed:
                    doc.close()
            except Exception:
                pass

    def __enter__(self) -> "PDFVectorAdapter":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    # ------------------------------------------------------------------
    # Deteksi layout
    # ------------------------------------------------------------------
    def is_landscape(self) -> bool:
        """Deteksi apakah orientasi dominan dokumen adalah landscape."""
        if self.total_pages == 0:
            return False
        landscape_count = 0
        for page in self.doc:
            rect = page.rect
            if rect.width > rect.height:
                landscape_count += 1
        return landscape_count > (self.total_pages / 2)

    # ------------------------------------------------------------------
    # Helper ekstraksi
    # ------------------------------------------------------------------
    def _flush_table(
        self,
        headers: List[str],
        rows: List[List[str]],
        accumulated_markdown: List[str],
    ) -> None:
        """Menyambung baris terpotong lalu menambahkan tabel Markdown ke akumulator."""
        if not rows:
            return
        stitched = CrossBoundaryStitcher.stitch_table_rows(rows, len(headers))
        accumulated_markdown.append(TableDeFragmenter.table_to_markdown(headers, stitched))

    def _format_text_block(self, block: Dict[str, Any]) -> Tuple[str, bool]:
        """
        Format satu blok teks PyMuPDF menjadi satu paragraf Markdown.

        Returns:
            Tuple (teks_terformat, mengandung_teks_merah).
        """
        has_red = False
        block_text_parts: List[str] = []
        for line in block.get("lines", []):
            line_spans: List[str] = []
            for span in line.get("spans", []):
                text = span.get("text", "")
                if not text:
                    continue
                color = span.get("color", 0)
                flags = span.get("flags", 0)
                font = span.get("font", "")

                if ColorDetector.is_red(color):
                    has_red = True

                line_spans.append(
                    ColorDetector.format_span(
                        text=text,
                        flags=flags,
                        font=font,
                        color=color,
                    )
                )

            line_str = "".join(line_spans).strip()
            if line_str:
                block_text_parts.append(line_str)

        return " ".join(block_text_parts), has_red

    def _is_running_margin_block(self, block: Dict[str, Any], page_height: float) -> bool:
        """
        Deteksi header/footer berjalan (mis. nomor halaman) di margin atas/bawah.
        Hanya dipakai pada halaman bertabel agar tidak memutus penyambungan tabel lintas halaman.
        """
        x0, y0, x1, y1 = block["bbox"]
        in_top = y1 <= page_height * self.MARGIN_ZONE_RATIO
        in_bottom = y0 >= page_height * (1.0 - self.MARGIN_ZONE_RATIO)
        if not (in_top or in_bottom):
            return False
        words: List[str] = []
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                words.extend(span.get("text", "").split())
        return len(words) <= self.MARGIN_MAX_WORDS

    def _inside_any_table(self, bbox: Tuple[float, float, float, float], table_bboxes: List[Tuple[float, ...]]) -> bool:
        """Uji apakah titik tengah blok teks berada di dalam salah satu bbox tabel."""
        cx = (bbox[0] + bbox[2]) / 2.0
        cy = (bbox[1] + bbox[3]) / 2.0
        tol = self.TABLE_BBOX_TOLERANCE
        for tb in table_bboxes:
            if (tb[0] - tol) <= cx <= (tb[2] + tol) and (tb[1] - tol) <= cy <= (tb[3] + tol):
                return True
        return False

    # ------------------------------------------------------------------
    # Ekstraksi utama
    # ------------------------------------------------------------------
    def extract_with_styles(self) -> Dict[str, Any]:
        """
        Ekstraksi seluruh halaman PDF dengan menjaga semantik visual dan struktur tabel.

        Halaman campuran (narasi + tabel) diproses sebagai urutan elemen vertikal:
        teks di luar bbox tabel (judul lampiran, catatan kaki, tanda tangan) tetap
        diekstrak dan disisipkan secara kronologis terhadap tabel.
        """
        pages_content: List[Dict[str, Any]] = []
        has_red_text_global = False
        all_tables_extracted: List[Dict[str, Any]] = []

        current_table_rows: List[List[str]] = []
        current_table_headers: List[str] = []
        accumulated_markdown: List[str] = []
        image_only_pages: List[int] = []

        for page_idx, page in enumerate(self.doc):
            page_num = page_idx + 1
            page_has_red = False

            # Cek tabel di halaman menggunakan PyMuPDF find_tables()
            tab_finder = page.find_tables()
            tables_in_page = list(tab_finder.tables) if tab_finder else []
            table_bboxes = [tuple(t.bbox) for t in tables_in_page]

            # Kumpulkan elemen halaman: ("table", y0, tabel) dan ("text", y0, blok)
            elements: List[Tuple[str, float, Any]] = []
            for t in tables_in_page:
                elements.append(("table", t.bbox[1], t))

            page_dict = page.get_text("dict")
            page_height = page.rect.height
            for block in page_dict.get("blocks", []):
                if block.get("type") != 0:  # hanya blok teks
                    continue
                bbox = block["bbox"]
                if tables_in_page:
                    if self._inside_any_table(bbox, table_bboxes):
                        continue  # teks sel sudah diwakili oleh t.extract()
                    if self._is_running_margin_block(block, page_height):
                        continue  # header/footer berjalan pada halaman bertabel
                elements.append(("text", bbox[1], block))

            # Penanda batas halaman + deteksi halaman yang hanya berisi gambar.
            # Halaman tanpa teks/tabel tidak diberi penanda; halaman bergambar dicatat agar
            # kehilangan konten tidak bersifat diam-diam (perlu OCR/vision).
            if not elements:
                if page.get_images(full=True):
                    image_only_pages.append(page_num)
                    accumulated_markdown.append(
                        f"\n*[Halaman {page_num} berupa gambar tanpa layer teks — perlu OCR/vision]*"
                    )
                continue
            accumulated_markdown.append(f"\n<!-- halaman {page_num} -->")

            # Urutan baca vertikal; tabel diprioritaskan bila y0 sama
            elements.sort(key=lambda e: (e[1], 0 if e[0] == "table" else 1))

            for kind, _y0, payload in elements:
                if kind == "table":
                    extracted_table = payload.extract()
                    if not extracted_table or len(extracted_table) < 1:
                        continue

                    headers = [str(h or "").strip() for h in extracted_table[0]]
                    rows = extracted_table[1:]

                    # Jika tabel baru atau skema kolom berubah
                    if not current_table_headers or len(headers) != len(current_table_headers):
                        self._flush_table(current_table_headers, current_table_rows, accumulated_markdown)
                        current_table_headers = headers
                        current_table_rows = list(rows)
                    else:
                        # Baris tabel berlanjut dari halaman/segmen sebelumnya
                        first_row = [str(c or "").strip() for c in rows[0]] if rows else []
                        if first_row == current_table_headers:
                            rows = rows[1:]
                        current_table_rows.extend(rows)

                    all_tables_extracted.append({
                        "page": page_num,
                        "columns": len(headers),
                        "row_count": len(rows),
                    })
                else:
                    block_text, block_red = self._format_text_block(payload)
                    if not block_text:
                        continue
                    if block_red:
                        page_has_red = True
                        has_red_text_global = True
                    # Teks naratif memutus kontinuitas tabel: flush tabel yang berjalan
                    if current_table_rows:
                        self._flush_table(current_table_headers, current_table_rows, accumulated_markdown)
                        current_table_headers = []
                        current_table_rows = []
                    accumulated_markdown.append(block_text)

            pages_content.append({
                "page": page_num,
                "has_red": page_has_red,
                "has_table": bool(tables_in_page),
            })

        # Flush sisa tabel terakhir jika ada
        self._flush_table(current_table_headers, current_table_rows, accumulated_markdown)

        final_markdown = "\n\n".join(accumulated_markdown)
        # Bersihkan noise markdown berulang
        final_markdown = ColorDetector.clean_adjacent_markdown(final_markdown)

        return {
            "success": True,
            "total_pages": self.total_pages,
            "is_landscape": self.is_landscape(),
            "has_red_text": has_red_text_global,
            "table_count": len(all_tables_extracted),
            "markdown_content": final_markdown,
            "pages_summary": pages_content,
            "image_only_pages": image_only_pages,
        }
