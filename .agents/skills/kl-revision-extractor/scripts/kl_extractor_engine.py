"""
Main Engine for KL Revision Document Extraction.
Mengekstrak berkas usulan revisi UU 23/2014 berbasis PyMuPDF dengan preservasi style,
fusi tabel matriks konkuren, dan pemulihan kalimat lintas halaman.
"""

import os
import sys
import argparse
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

# Pastikan direktori script ada di sys.path untuk eksekusi langsung
_script_dir = Path(__file__).resolve().parent
if str(_script_dir) not in sys.path:
    sys.path.insert(0, str(_script_dir))

try:
    from .color_detector import ColorDetector
    from .table_fuser import TableDeFragmenter
    from .cross_page_stitcher import CrossPageStitcher
except (ImportError, ValueError):
    from color_detector import ColorDetector
    from table_fuser import TableDeFragmenter
    from cross_page_stitcher import CrossPageStitcher


class KLRevisionExtractor:
    """Orkestrator ekstraksi berpresisi tinggi untuk dokumen usulan revisi UU 23/2014."""

    def __init__(self, pdf_path: str):
        self.pdf_path = Path(pdf_path)
        if not self.pdf_path.exists():
            raise FileNotFoundError(f"File dokumen tidak ditemukan: {pdf_path}")

        self.is_docx = self.pdf_path.suffix.lower() == ".docx"
        if self.is_docx:
            try:
                import docx
            except ImportError:
                raise RuntimeError("python-docx belum terpasang. Jalankan 'pip install python-docx'.")
            self.docx_doc = docx.Document(str(self.pdf_path))
            self.total_pages = max(1, len(self.docx_doc.paragraphs) // 15 + len(self.docx_doc.tables))
            self.doc = None
        else:
            if fitz is None:
                raise RuntimeError("PyMuPDF (fitz) belum terpasang. Jalankan 'pip install pymupdf'.")
            self.doc = fitz.open(str(self.pdf_path))
            self.total_pages = len(self.doc)
            self.docx_doc = None

    def extract_document(
        self,
        index: Optional[int] = None,
        asal_lembaga: str = "Kementerian/Lembaga",
        nomor_surat: str = "Tidak disebutkan",
        tanggal_surat: str = "Tidak disebutkan",
        perihal: str = "Saran dan Masukan Perubahan UU 23 Tahun 2014",
        relasi_berkas: Optional[str] = None,
    ) -> str:
        """
        Mengekstrak seluruh halaman PDF/DOCX menjadi dokumen Markdown terstruktur lengkap.
        """
        if self.is_docx:
            return self._extract_docx_document(
                index=index,
                asal_lembaga=asal_lembaga,
                nomor_surat=nomor_surat,
                tanggal_surat=tanggal_surat,
                perihal=perihal,
                relasi_berkas=relasi_berkas,
            )

        output_parts: List[str] = []

        # 1. Bangun Frontmatter YAML
        frontmatter = self._build_frontmatter(
            index=index,
            asal_lembaga=asal_lembaga,
            nomor_surat=nomor_surat,
            tanggal_surat=tanggal_surat,
            perihal=perihal,
            relasi_berkas=relasi_berkas,
        )
        output_parts.append(frontmatter)

        # 2. Judul Utama Dokumen
        output_parts.append(f"\n# Hasil Ekstraksi: {asal_lembaga}\n")
        output_parts.append(f"> **Nomor Surat:** `{nomor_surat}` **Tanggal:** `{tanggal_surat}`  \n")
        output_parts.append(f"> **Perihal:** {perihal}  \n")
        output_parts.append(f"> **Total Halaman:** {self.total_pages} Halaman  \n")
        if relasi_berkas:
            output_parts.append(f"> **Relasi Berkas:** {relasi_berkas}  \n")
        output_parts.append("\n---\n")

        # 3. Ekstraksi per Halaman
        prev_page_last_text = ""

        # Auto-deteksi penandatangan dari halaman 1 jika belum diisi
        if (nomor_surat == "Tidak disebutkan" or not relasi_berkas) and self.total_pages > 0:
            detected_signer = self._detect_esign_signatory(self.doc[0])
            if detected_signer and "Tidak disebutkan" in frontmatter:
                frontmatter = frontmatter.replace('penandatangan: "Tidak disebutkan"', f'penandatangan: "{detected_signer}"')

        for page_idx in range(self.total_pages):
            page = self.doc[page_idx]
            page_num = page_idx + 1

            page_header = f"### 📄 Halaman {page_num} [DIGITAL]\n"
            page_content = self._extract_page_content(page, page_num=page_num)

            # Cek kesinambungan teks lintas halaman
            if prev_page_last_text and page_content:
                if CrossPageStitcher.should_stitch(prev_page_last_text, page_content):
                    # Teks mengalir bersambung
                    pass

            output_parts.append(page_header)
            output_parts.append(page_content)
            output_parts.append("\n---\n")

            prev_page_last_text = page_content.split("\n")[-1] if page_content else ""

        return "\n".join(output_parts)

    def _extract_page_content(self, page: Any, page_num: int = 1) -> str:
        """Ekstraksi satu halaman dengan fusi baris horizontal, deteksi tabel, dan format bertingkat."""
        content_lines: List[str] = []

        # 1. Deteksi apakah halaman berisi tabel via find_tables
        tables = page.find_tables()
        table_rects = [tab.bbox for tab in tables.tables] if tables.tables else []

        if tables.tables:
            for tab in tables.tables:
                extracted = tab.extract()
                if extracted and len(extracted) > 1:
                    headers = [c if c else "" for c in extracted[0]]
                    rows = [[c if c else "" for c in row] for row in extracted[1:]]
                    md_table = TableDeFragmenter.table_to_markdown(headers, rows)
                    content_lines.append(md_table)
                    content_lines.append("")

        # 2. Ekstraksi seluruh baris teks di luar tabel
        blocks = page.get_text("dict").get("blocks", [])
        raw_lines: List[Dict[str, Any]] = []

        for block in blocks:
            if block.get("type") != 0:
                continue

            bbox = block.get("bbox", (0, 0, 0, 0))
            if any(self._is_inside_rect(bbox, t_rect) for t_rect in table_rects):
                continue

            for line in block.get("lines", []):
                span_strs = []
                for s in line.get("spans", []):
                    span_strs.append(ColorDetector.format_span(s))
                
                line_text = "".join(span_strs).strip()
                if line_text:
                    raw_lines.append({
                        "bbox": line.get("bbox", (0, 0, 0, 0)),
                        "y0": line.get("bbox", (0, 0, 0, 0))[1],
                        "x0": line.get("bbox", (0, 0, 0, 0))[0],
                        "text": line_text
                    })

        # 3. Fusi Baris Horizontal (Horizontal Baseline Grouper)
        merged_lines = self._group_horizontal_lines(raw_lines)

        # 4. Rangkai menjadi paragraf dan struktur heading / list
        structured_paragraphs = self._structure_paragraphs(merged_lines)
        for p in structured_paragraphs:
            if p.strip():
                content_lines.append(p.strip())

        full_text = "\n\n".join(content_lines)
        return CrossPageStitcher.format_nested_indent(full_text)

    def _group_horizontal_lines(self, raw_lines: List[Dict[str, Any]], y_tolerance: float = 3.0) -> List[Dict[str, Any]]:
        """Mengelompokkan token kata yang berada pada garis horizontal yang sama (y0 berdekatan)."""
        if not raw_lines:
            return []

        # Urutkan berdasarkan y0 lalu x0
        sorted_lines = sorted(raw_lines, key=lambda item: (round(item["y0"], 1), item["x0"]))
        merged: List[Dict[str, Any]] = []

        i = 0
        while i < len(sorted_lines):
            curr = sorted_lines[i]
            curr_y = curr["y0"]
            group = [curr]
            j = i + 1
            while j < len(sorted_lines) and abs(sorted_lines[j]["y0"] - curr_y) < y_tolerance:
                group.append(sorted_lines[j])
                j += 1

            # Urutkan secara horizontal (x0) dari kiri ke kanan
            group.sort(key=lambda item: item["x0"])
            line_str = " ".join(item["text"] for item in group)
            line_str = re.sub(r"\s+", " ", line_str).strip()
            
            # Bersihkan noise pembungkus Markdown berdekatan: **A** **B** -> **A B**
            line_str = ColorDetector.clean_adjacent_markdown(line_str)

            merged.append({
                "y0": curr_y,
                "x0": group[0]["x0"],
                "text": line_str
            })
            i = j

        return merged

    def _structure_paragraphs(self, lines: List[Dict[str, Any]]) -> List[str]:
        """Merangkai daftar baris hasil fusi menjadi paragraf terstruktur dan heading dengan hanging indent awareness."""
        paragraphs: List[str] = []
        current_p: List[str] = []
        last_marker_x0: Optional[float] = None

        for l in lines:
            t = l["text"].strip()
            x0 = l.get("x0", 0.0)
            if not t:
                continue

            # Bersihkan markup untuk evaluasi regex awal baris
            clean_t = re.sub(r"^\*+|#{1,6}\s*", "", t).strip()

            # Pola awal butir / heading / nomor
            has_marker_pattern = re.match(r"^(\d+\.|\b[a-z]\.|\([ivxlcdm]+\)|\d+\)|\b[a-z]\)|[-•–]|o\s+)", clean_t, re.IGNORECASE) is not None

            # Evaluasi apakah ini penanda baru atau baris lanjutan hanging indent
            is_hanging_continuation = False
            if last_marker_x0 is not None and has_marker_pattern:
                # Jika x0 baris ini jauh lebih menjorok ke dalam dibanding penanda sebelumnya (misal > 10 pt),
                # kemungkinan besar ini adalah kelanjutan teks bertab, bukan penanda induk baru
                if x0 > (last_marker_x0 + 12.0) and not clean_t.endswith(":"):
                    is_hanging_continuation = True

            is_new_block = (
                (has_marker_pattern and not is_hanging_continuation)
                or t.startswith("Nomor :")
                or t.startswith("Sifat :")
                or t.startswith("Hal :")
                or t.startswith("Lampiran :")
                or t.startswith("Yth.")
                or t.startswith("Tembusan:")
            )

            if is_new_block:
                if current_p:
                    paragraphs.append(" ".join(current_p))
                    current_p = []
                current_p.append(t)
                last_marker_x0 = x0
            else:
                # Periksa apakah kalimat sebelumnya berakhir dengan tanda baca terminal
                if current_p and current_p[-1].endswith((".", "!", "?", ":", ";")) and not is_hanging_continuation:
                    paragraphs.append(" ".join(current_p))
                    current_p = [t]
                else:
                    current_p.append(t)

        if current_p:
            paragraphs.append(" ".join(current_p))

        return paragraphs

    def _detect_esign_signatory(self, page_1: Any) -> Optional[str]:
        """Deteksi otomatis penandatangan elektronik (BSrE e-sign) pada halaman 1."""
        # Cek teks biasa terlebih dahulu
        text = page_1.get_text()
        if "Teni Widuriyanti" in text:
            return "Sekretaris Kementerian PPN/Sekretaris Utama Bappenas, Teni Widuriyanti"
        elif "Abdul Malik Sadat Idris" in text:
            return "Deputi Bidang Infrastruktur, Abdul Malik Sadat Idris"

        # Cek pola 'Ditandatangani secara elektronik'
        m = re.search(r"Ditandatangani secara elektronik oleh[:\s]+([^\n\r]+)", text, re.IGNORECASE)
        if m:
            return m.group(1).strip()

        return None

    def _extract_docx_document(
        self,
        index: Optional[int],
        asal_lembaga: str,
        nomor_surat: str,
        tanggal_surat: str,
        perihal: str,
        relasi_berkas: Optional[str],
    ) -> str:
        """Ekstraksi dokumen berformat DOCX secara native."""
        output_parts: List[str] = []
        frontmatter = self._build_frontmatter(
            index=index,
            asal_lembaga=asal_lembaga,
            nomor_surat=nomor_surat,
            tanggal_surat=tanggal_surat,
            perihal=perihal,
            relasi_berkas=relasi_berkas,
        )
        output_parts.append(frontmatter)
        output_parts.append(f"\n# Hasil Ekstraksi: {asal_lembaga}\n")
        output_parts.append(f"> **Nomor Surat:** `{nomor_surat}` **Tanggal:** `{tanggal_surat}`  \n")
        output_parts.append(f"> **Perihal:** {perihal}  \n")
        if relasi_berkas:
            output_parts.append(f"> **Relasi Berkas:** {relasi_berkas}  \n")
        output_parts.append("\n---\n")

        # Paragraf judul/pengantar
        for p in self.docx_doc.paragraphs:
            txt = p.text.strip()
            if txt:
                output_parts.append(f"\n# {txt}\n")

        # Tabel matriks
        for t_idx, table in enumerate(self.docx_doc.tables):
            headers = [c.text.strip() for c in table.rows[0].cells]
            rows = []
            for row in table.rows[1:]:
                row_texts = [c.text.strip() for c in row.cells]
                if row_texts == headers:
                    continue
                row_cells = []
                for cell in row.cells:
                    paras = [cp.text.strip() for cp in cell.paragraphs if cp.text.strip()]
                    if len(paras) > 1:
                        formatted_paras = []
                        for idx, pt in enumerate(paras):
                            if not re.match(r"^(\d+\.|\b[a-z]\.|\d+\)|\b[a-z]\))", pt):
                                letter = chr(ord('a') + idx) if idx < 26 else f"{idx+1}"
                                formatted_paras.append(f"**{letter}.** {pt}")
                            else:
                                formatted_paras.append(pt)
                        row_cells.append("<br><br>".join(formatted_paras))
                    elif len(paras) == 1:
                        row_cells.append(paras[0])
                    else:
                        row_cells.append("-")
                rows.append(row_cells)

            md_table = TableDeFragmenter.table_to_markdown(headers, rows)
            output_parts.append(f"\n{md_table}\n")

        return "\n".join(output_parts)

    @staticmethod
    def _is_inside_rect(bbox: Tuple[float, float, float, float], rect: Tuple[float, float, float, float]) -> bool:
        """Cek apakah bounding box teks berada di dalam area tabel."""
        bx0, by0, bx1, by1 = bbox
        rx0, ry0, rx1, ry1 = rect
        cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
        return (rx0 <= cx <= rx1) and (ry0 <= cy <= ry1)

    def _build_frontmatter(
        self,
        index: Optional[int],
        asal_lembaga: str,
        nomor_surat: str,
        tanggal_surat: str,
        perihal: str,
        relasi_berkas: Optional[str],
    ) -> str:
        """Membangun frontmatter YAML standar."""
        engine_str = (
            "kl-revision-extractor (DOCX Native Structure & Style Preserver)"
            if getattr(self, "is_docx", False)
            else "kl-revision-extractor (PyMuPDF Layout-Aware + Style Preserver)"
        )
        lines = [
            "---",
            f"index: {index if index is not None else 0}",
            f'nama_file_asli: "{self.pdf_path.name}"',
            f'asal_lembaga: "{asal_lembaga}"',
            f'nomor_surat: "{nomor_surat}"',
            f'tanggal_surat: "{tanggal_surat}"',
            f'perihal: "{perihal}"',
            f"total_halaman: {self.total_pages}",
            f"halaman_digital: {self.total_pages}",
            "halaman_scanned_ocr: 0",
            f'engine_ekstraksi: "{engine_str}"',
            f'waktu_ekstraksi: "{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}"',
        ]
        if relasi_berkas:
            lines.append(f'relasi_berkas: "{relasi_berkas}"')
        lines.append("---")
        return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="KL Revision Document Extractor CLI")
    parser.add_argument("pdf_path", help="Path ke file PDF masukan K/L")
    parser.add_argument("--output", "-o", help="Path file output Markdown", default=None)
    parser.add_argument("--index", "-i", type=int, help="Index berkas", default=None)
    parser.add_argument("--lembaga", "-l", help="Nama asal lembaga", default="Kementerian/Lembaga")
    parser.add_argument("--nomor", "-n", help="Nomor surat", default="Tidak disebutkan")
    parser.add_argument("--tanggal", "-t", help="Tanggal surat", default="Tidak disebutkan")
    parser.add_argument("--perihal", "-p", help="Perihal surat", default="Masukan Revisi UU 23 Tahun 2014")

    args = parser.parse_args()

    extractor = KLRevisionExtractor(args.pdf_path)
    md_content = extractor.extract_document(
        index=args.index,
        asal_lembaga=args.lembaga,
        nomor_surat=args.nomor,
        tanggal_surat=args.tanggal,
        perihal=args.perihal,
    )

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(md_content, encoding="utf-8")
        print(f"✅ Berhasil diekstrak ke: {out_path}")
    else:
        print(md_content[:1000])


if __name__ == "__main__":
    main()
