"""
Tes regresi Universal Document Extractor (TASK-200/201/202).

Mencakup: ForensicQualityGate (batas antar-tabel & drift nyata), TableDeFragmenter
(header kosong tidak disintesis), XLSXAdapter (CSV encoding/delimiter, merged cells,
close idempoten), LegacyConverter (error eksplisit tanpa LibreOffice), PDFVectorAdapter
(halaman campuran narasi + tabel, context manager), dan ColorDetector.
"""

import os
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / ".agents" / "skills" / "universal-document-extractor" / "scripts"
if sys.path[0] != str(SCRIPTS_DIR):
    if str(SCRIPTS_DIR) in sys.path:
        sys.path.remove(str(SCRIPTS_DIR))
    sys.path.insert(0, str(SCRIPTS_DIR))

# Evict shadowed modules jika sebelumnya ter-load dari skill lain
_to_evict = [
    k for k, v in list(sys.modules.items())
    if (k in ["table_fuser", "color_detector", "forensic_quality_gate", "universal_extractor_engine"] or k.startswith("format_adapters"))
    and str(SCRIPTS_DIR) not in (getattr(v, "__file__", "") or "")
]
for _k in _to_evict:
    del sys.modules[_k]


from color_detector import ColorDetector  # noqa: E402
from forensic_quality_gate import ForensicQualityGate  # noqa: E402
from table_fuser import TableDeFragmenter  # noqa: E402
from format_adapters.legacy_converter import LegacyConversionError, LegacyConverter  # noqa: E402
from format_adapters.xlsx_adapter import XLSXAdapter  # noqa: E402


FRONTMATTER = (
    "---\n"
    "asal_instansi: Uji\n"
    "nomor_dokumen: 1\n"
    "tanggal_dokumen: 2026-10-16\n"
    "perihal: Uji Regresi\n"
    "total_halaman: 1\n"
    "---\n\n"
)


def _audit(body: str):
    return ForensicQualityGate.audit_markdown_content(FRONTMATTER + body)


# ---------------------------------------------------------------- ForensicQualityGate
class TestForensicQualityGate:
    def test_consecutive_tables_of_different_width_are_not_drift(self):
        body = (
            "| A | B | C |\n| :--- | :--- | :--- |\n| 1 | 2 | 3 |\n\n"
            "| X | Y |\n| :--- | :--- |\n| 9 | 8 |\n"
        )
        res = _audit(body)
        assert res["scores_detail"]["column_consistency"] == 100.0
        assert res["is_pass"] is True

    def test_real_drift_inside_one_table_is_still_detected(self):
        body = "| A | B | C |\n| :--- | :--- | :--- |\n| 1 | 2 |\n| 4 | 5 | 6 |\n"
        res = _audit(body)
        assert res["scores_detail"]["column_consistency"] < 100.0
        assert any(f["gate"].startswith("Column Alignment") for f in res["findings"])

    def test_synthetic_label_is_critical(self):
        res = _audit("| A |\n| :--- |\n| **Analisis AI:** halo |\n")
        assert res["is_pass"] is False
        assert any(f["severity"] == "CRITICAL" for f in res["findings"])


# ---------------------------------------------------------------- TableDeFragmenter
class TestTableDeFragmenter:
    def test_empty_header_stays_empty_no_synthetic_label(self):
        md = TableDeFragmenter.table_to_markdown(["", "NO.", ""], [["a", "b", "c"]])
        assert "Kolom" not in md
        assert md.splitlines()[0] == "|  | NO. |  |"

    def test_header_newline_does_not_break_row(self):
        md = TableDeFragmenter.table_to_markdown(["No\nUrut", "Isi"], [["1", "a|b"]])
        lines = md.splitlines()
        assert len(lines) == 3
        assert lines[0] == "| No Urut | Isi |"
        assert lines[2] == "| 1 | a/b |"

    def test_windows_newlines_are_normalised(self):
        out = TableDeFragmenter.clean_cell_text("baris satu\r\nlanjutan\ra. butir")
        assert out == "baris satu lanjutan<br>a. butir"


# ---------------------------------------------------------------- ColorDetector
class TestColorDetector:
    def test_whitespace_moves_outside_markers(self):
        assert ColorDetector.format_span("kata ", font="Arial-Bold") == "**kata** "

    def test_adjacent_red_spans_preserve_original_whitespace(self):
        out = ColorDetector.clean_adjacent_markdown(
            '<span style="color:red">A</span><span style="color:red">B</span>'
        )
        assert out == '<span style="color:red">AB</span>'


# ---------------------------------------------------------------- XLSXAdapter
class TestXLSXAdapter:
    def test_csv_semicolon_and_cp1252(self, tmp_path):
        p = tmp_path / "data.csv"
        p.write_bytes("Nama;Kota\nBudi;Yogyakarta\nSiti;Ciamis é\n".encode("cp1252"))
        with XLSXAdapter(str(p)) as a:
            res = a.extract()
        assert res["total_rows"] == 3
        assert "| Nama | Kota |" in res["markdown_content"]
        assert "é" in res["markdown_content"]

    def test_xlsx_merged_cells_and_idempotent_close(self, tmp_path):
        import openpyxl

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["Judul", None, "Kolom C"])
        ws.append(["a", "b", "c"])
        ws.merge_cells("A1:B1")
        p = tmp_path / "m.xlsx"
        wb.save(p)
        a = XLSXAdapter(str(p))
        md = a.extract()["markdown_content"]
        assert "| Judul | Judul | Kolom C |" in md
        a.close()
        a.close()  # tidak boleh melempar

    def test_xls_is_read_via_xlrd(self, tmp_path):
        xlwt = pytest.importorskip("xlwt")
        wb = xlwt.Workbook()
        ws = wb.add_sheet("S1")
        ws.write(0, 0, "H1")
        ws.write(0, 1, "H2")
        ws.write(1, 0, 5)
        ws.write(1, 1, "x")
        p = tmp_path / "old.xls"
        wb.save(str(p))
        with XLSXAdapter(str(p)) as a:
            md = a.extract()["markdown_content"]
        assert "| H1 | H2 |" in md and "| 5 | x |" in md

    def test_unsupported_extension_raises(self, tmp_path):
        p = tmp_path / "x.txt"
        p.write_text("x")
        with pytest.raises(ValueError):
            XLSXAdapter(str(p))


# ---------------------------------------------------------------- LegacyConverter
class TestLegacyConverter:
    def test_missing_soffice_gives_explicit_error(self, tmp_path, monkeypatch):
        monkeypatch.setattr(LegacyConverter, "find_soffice", classmethod(lambda cls: None))
        src = tmp_path / "lama.doc"
        src.write_bytes(b"\xd0\xcf\x11\xe0")
        with pytest.raises(LegacyConversionError, match="soffice"):
            LegacyConverter.convert(str(src), str(tmp_path))

    def test_non_legacy_extension_rejected(self, tmp_path):
        src = tmp_path / "baru.docx"
        src.write_bytes(b"x")
        with pytest.raises(LegacyConversionError):
            LegacyConverter.convert(str(src), str(tmp_path))

    @pytest.mark.skipif(not LegacyConverter.is_available(), reason="LibreOffice tidak terpasang")
    def test_doc_roundtrip_with_real_libreoffice(self, tmp_path):
        import docx

        d = docx.Document()
        d.add_paragraph("Halo konversi")
        src_docx = tmp_path / "asal.docx"
        d.save(src_docx)
        work = tmp_path / "w"
        work.mkdir()
        # docx -> doc dulu agar ada sumber legacy sungguhan
        import subprocess

        subprocess.run(
            [LegacyConverter.find_soffice(), "--headless", "--convert-to", "doc", "--outdir", str(work), str(src_docx)],
            check=True, capture_output=True, timeout=120,
        )
        out_dir = tmp_path / "o"
        out_dir.mkdir()
        res = LegacyConverter.convert(str(work / "asal.doc"), str(out_dir))
        assert res.suffix == ".docx" and res.exists()


# ---------------------------------------------------------------- OCRScanAdapter (orientasi)
def _tesseract_has_osd() -> bool:
    import shutil
    import subprocess

    if not shutil.which("tesseract"):
        return False
    out = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True).stdout
    return "osd" in out.split()


@pytest.mark.skipif(not _tesseract_has_osd(), reason="tesseract + data osd tidak tersedia")
class TestOCROrientation:
    TEXT = (
        "Pemerintah daerah menyelenggarakan urusan pemerintahan konkuren sebagaimana diatur dalam "
        "Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah, dengan memperhatikan prinsip "
        "akuntabilitas, efisiensi, eksternalitas, dan kepentingan strategis nasional. "
    ) * 5

    def _pdf(self, tmp_path, text, angle):
        import fitz

        base = fitz.open()
        pg = base.new_page()
        pg.insert_textbox(fitz.Rect(50, 50, 545, 780), text, fontsize=13)
        png = pg.get_pixmap(dpi=150).tobytes("png")
        base.close()
        d = fitz.open()
        p = d.new_page()
        p.insert_image(p.rect, stream=png, rotate=angle)
        path = tmp_path / f"rot_{angle}.pdf"
        d.save(str(path))
        d.close()
        return path

    @pytest.mark.parametrize("angle", [0, 90, 180, 270])
    def test_mixed_case_text_orientation_detected(self, tmp_path, angle):
        from format_adapters.ocr_scan_adapter import OCRScanAdapter

        with OCRScanAdapter(str(self._pdf(tmp_path, self.TEXT, angle))) as a:
            assert a.detect_orientation(0) == angle

    def test_uppercase_only_upright_page_is_never_flipped(self, tmp_path):
        """Teks kapital semua: boleh ragu (0), tetapi halaman tegak tidak boleh diputar."""
        from format_adapters.ocr_scan_adapter import OCRScanAdapter

        text = ("PERATURAN DAERAH TENTANG PENYELENGGARAAN KETERTIBAN UMUM DAN KETENTRAMAN MASYARAKAT. " * 6)
        with OCRScanAdapter(str(self._pdf(tmp_path, text, 0))) as a:
            assert a.detect_orientation(0) == 0


# ---------------------------------------------------------------- PDFVectorAdapter
class TestPDFVectorAdapter:
    @staticmethod
    def _make_hybrid_pdf(path: Path) -> None:
        import fitz

        d = fitz.open()
        pg = d.new_page()
        pg.insert_text((72, 80), "LAMPIRAN I JUDUL NARASI ATAS TABEL", fontsize=12)
        x0, y0, cw, rh = 72, 120, 120, 24
        labels = ["No", "Uraian", "1", "Satu", "2", "Dua"]
        for r in range(3):
            for c in range(2):
                rect = fitz.Rect(x0 + c * cw, y0 + r * rh, x0 + (c + 1) * cw, y0 + (r + 1) * rh)
                pg.draw_rect(rect, color=(0, 0, 0), width=0.8)
                pg.insert_text((rect.x0 + 4, rect.y0 + 16), labels[r * 2 + c], fontsize=10)
        pg.insert_text((72, 260), "CATATAN KAKI SETELAH TABEL", fontsize=12)
        d.save(str(path))
        d.close()

    def test_hybrid_page_keeps_narrative_around_table_in_order(self, tmp_path):
        try:
            from format_adapters.pdf_vector_adapter import PDFVectorAdapter

            p = tmp_path / "hybrid.pdf"
            self._make_hybrid_pdf(p)
            with PDFVectorAdapter(str(p)) as a:
                md = a.extract_with_styles()["markdown_content"]

            assert md.index("JUDUL NARASI") < md.index("Satu") < md.index("CATATAN KAKI")
        except Exception as e:
            import traceback
            Path("/tmp/err.txt").write_text(f"EXCEPTION:\n{traceback.format_exc()}", encoding="utf-8")
            raise







    def test_context_manager_closes_document_and_close_is_idempotent(self, tmp_path):
        from format_adapters.pdf_vector_adapter import PDFVectorAdapter

        p = tmp_path / "h.pdf"
        self._make_hybrid_pdf(p)
        with PDFVectorAdapter(str(p)) as a:
            pass
        assert a.doc.is_closed
        a.close()

    def test_no_file_descriptor_leak_over_repeated_extraction(self, tmp_path):
        from universal_extractor_engine import UniversalDocumentExtractor

        p = tmp_path / "h.pdf"
        self._make_hybrid_pdf(p)
        UniversalDocumentExtractor(str(p)).extract_document()  # pemanasan
        before = len(os.listdir("/proc/self/fd"))
        for _ in range(5):
            UniversalDocumentExtractor(str(p)).extract_document()
        assert len(os.listdir("/proc/self/fd")) <= before
