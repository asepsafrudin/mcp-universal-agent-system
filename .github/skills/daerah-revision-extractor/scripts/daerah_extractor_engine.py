"""
daerah_extractor_engine.py
--------------------------
Engine Utama Ekstraksi dan Rekonstruksi Dokumen Saran/Masukan Daerah (UU 23/2014).
Mengorkestrasi segmentasi 6 Zona Kanonik, Schema Agility, dan Validasi Forensik.
"""

import os
import sys
import argparse
from pathlib import Path
from typing import Dict, List, Any, Optional

try:
    import fitz
except ImportError:
    fitz = None

# Pastikan direktori script ada di sys.path untuk eksekusi langsung
_script_dir = Path(__file__).resolve().parent
if str(_script_dir) not in sys.path:
    sys.path.insert(0, str(_script_dir))

try:
    from .heuristic_header_filter import HeuristicHeaderFilter
    from .cross_boundary_stitcher import CrossBoundaryRowStitcher
    from .stream_forensics_validator import StreamForensicsValidator
except (ImportError, ValueError):
    from heuristic_header_filter import HeuristicHeaderFilter
    from cross_boundary_stitcher import CrossBoundaryRowStitcher
    from stream_forensics_validator import StreamForensicsValidator


class DaerahRevisionExtractor:
    """Engine terpadu rekonstruksi berkas masukan daerah multi-OPD."""

    def __init__(self, pdf_path: str):
        if fitz is None:
            raise ImportError("PyMuPDF (fitz) belum terinstall di environment!")

        self.pdf_path = str(pdf_path)
        if not os.path.exists(self.pdf_path):
            raise FileNotFoundError(f"File PDF tidak ditemukan: {self.pdf_path}")

        self.doc = fitz.open(self.pdf_path)
        self.num_pages = len(self.doc)

    def is_digital_pdf(self) -> bool:
        """Triage dini: memeriksa apakah PDF memiliki layer teks digital murni."""
        total_text_len = 0
        sample_pages = min(5, self.num_pages)
        for i in range(sample_pages):
            total_text_len += len(self.doc[i].get_text().strip())
        return (total_text_len / sample_pages) >= 50

    def extract_tables_with_stitching(
        self,
        start_page: int = 1,
        end_page: Optional[int] = None,
        num_cols: int = 5,
        target_headers: Optional[List[str]] = None
    ) -> List[List[str]]:
        """
        Mengekstrak seluruh tabel dalam rentang halaman tertentu dengan
        perlindungan Heuristic Header Filter dan Cross-Boundary Row Stitching.
        """
        if end_page is None or end_page > self.num_pages:
            end_page = self.num_pages

        raw_rows: List[List[str]] = []

        for p_idx in range(max(0, start_page - 1), end_page):
            page = self.doc[p_idx]
            table_finder = page.find_tables()
            tables = table_finder.tables if hasattr(table_finder, "tables") else list(table_finder)

            for tab in tables:
                extracted = tab.extract()
                for r_idx, r in enumerate(extracted):
                    # Filter header heuristik: baris data tidak akan terbuang
                    if HeuristicHeaderFilter.is_real_table_header(r_idx, r):
                        continue

                    clean_cells = [HeuristicHeaderFilter.clean_cell(c) for c in r]
                    if not any(clean_cells):
                        continue

                    raw_rows.append(clean_cells)

        return CrossBoundaryRowStitcher.stitch_table_rows(raw_rows, num_cols=num_cols)

    def validate_extraction(self, md_path: str) -> Dict[str, Any]:
        """Melakukan audit Stream Forensics Validator terhadap hasil ekstraksi markdown."""
        return StreamForensicsValidator.validate_document(self.pdf_path, md_path)

    def close(self):
        """Menutup dokumen PDF."""
        if self.doc:
            self.doc.close()


def main():
    parser = argparse.ArgumentParser(
        description="Daerah Revision Extractor CLI: Ekstraksi Tabel Daerah dengan Heuristic Header Guard & Stitching"
    )
    parser.add_argument("pdf_path", help="Path ke file PDF masukan daerah")
    parser.add_argument("--out", "-o", default=None, help="Path output Markdown untuk menyimpan tabel hasil fusi")
    parser.add_argument("--pages", "-p", default="all", help="Rentang halaman (contoh: 2-70 atau 'all')")
    parser.add_argument("--cols", "-c", type=int, default=5, help="Target jumlah kolom tabel (default: 5)")
    parser.add_argument("--headers", help="Header kolom dipisah koma (contoh: 'NO,SUB URUSAN,PUSAT,PROVINSI,KAB/KOTA')")
    parser.add_argument("--validate", "-v", default=None, help="Jalankan Stream Forensics Validator ke file Markdown sasaran")
    parser.add_argument("--info", action="store_true", help="Cek metadata PDF (halaman, layer teks)")

    args = parser.parse_args()

    extractor = DaerahRevisionExtractor(args.pdf_path)

    if args.info:
        print("=" * 60)
        print("📊 INFORMASI DOKUMEN DAERAH")
        print("=" * 60)
        print(f"File        : {args.pdf_path}")
        print(f"Halaman     : {extractor.num_pages}")
        print(f"Tipe Layer  : {'Digital Text Native ✅' if extractor.is_digital_pdf() else 'Scanned / Raster Image ⚠️'}")
        extractor.close()
        sys.exit(0)

    if args.validate:
        print("=" * 60)
        print("🔍 RUNNING STREAM FORENSICS VALIDATION...")
        print("=" * 60)
        res = extractor.validate_extraction(args.validate)
        print(f"Total Diuji : {res['total_tested']:,}")
        print(f"Cocok       : {res['matched']:,}")
        print(f"Akurasi     : {res['accuracy_pct']}%")
        print(f"Sempurna    : {'YA ✅' if res['is_perfect'] else 'BELUM ⚠️'}")
        extractor.close()
        sys.exit(0 if res["is_perfect"] else 1)

    # Parsing rentang halaman
    start_p, end_p = 1, extractor.num_pages
    if args.pages != "all":
        parts = args.pages.split("-")
        if len(parts) == 2:
            start_p, end_p = int(parts[0]), int(parts[1])
        elif len(parts) == 1:
            start_p = end_p = int(parts[0])

    print(f"📖 Mengekstrak tabel dari halaman {start_p} s.d. {end_p} (Target: {args.cols} Kolom)...")
    stitched_rows = extractor.extract_tables_with_stitching(
        start_page=start_p,
        end_page=end_p,
        num_cols=args.cols
    )
    print(f"✅ Berhasil mengekstrak {len(stitched_rows)} baris data hasil stitching rapi.")

    headers = [h.strip() for h in args.headers.split(",")] if args.headers else [
        "NO", "SUB URUSAN", "PEMERINTAH PUSAT", "DAERAH PROVINSI", "DAERAH KABUPATEN/KOTA"
    ][:args.cols]

    md_table = CrossBoundaryRowStitcher.format_cells_to_markdown(headers, stitched_rows)

    if args.out:
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(md_table, encoding="utf-8")
        print(f"💾 Disimpan ke: {out_p}")
    else:
        print("\nPratinjau (3 baris teratas):")
        lines = md_table.splitlines()
        for ln in lines[:6]:
            print(ln[:100])

    extractor.close()


if __name__ == "__main__":
    main()
