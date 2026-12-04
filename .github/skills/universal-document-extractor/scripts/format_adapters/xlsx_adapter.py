"""
xlsx_adapter.py
---------------
Adapter Ekstraksi Berpresisi Tinggi untuk Dokumen Lembar Kerja Spreadsheet (XLSX/XLS/CSV).
Mengekstrak seluruh sheet, memecahkan merged cells (unmerge & propagate value),
serta menghasilkan representasi tabel Markdown bersih per sheet.

Format yang didukung:
- .xlsx / .xlsm : openpyxl (data_only=True, nilai hasil evaluasi formula)
- .xls          : xlrd (formatting_info=True agar merged cells terbaca)
- .csv          : modul csv standar (deteksi delimiter & encoding)
"""

import csv
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

import openpyxl

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from table_fuser import TableDeFragmenter


class XLSXAdapter:
    """Adapter ekstraksi dokumen spreadsheet (XLSX, XLS, CSV)."""

    OPENPYXL_EXTENSIONS = (".xlsx", ".xlsm")
    XLS_EXTENSIONS = (".xls",)
    CSV_EXTENSIONS = (".csv",)
    # Urutan percobaan encoding untuk CSV hasil ekspor Windows/Excel lama
    CSV_ENCODINGS = ("utf-8-sig", "cp1252", "latin-1")

    def __init__(self, xlsx_path: str):
        self.xlsx_path = Path(xlsx_path)
        if not self.xlsx_path.exists():
            raise FileNotFoundError(f"File spreadsheet tidak ditemukan: {xlsx_path}")

        self.suffix = self.xlsx_path.suffix.lower()
        self.wb = None  # workbook openpyxl / xlrd (None untuk CSV)
        self._csv_grid: List[List[str]] = []

        if self.suffix in self.OPENPYXL_EXTENSIONS:
            # data_only=True mengambil nilai hasil evaluasi formula, bukan rumus mentah
            self.wb = openpyxl.load_workbook(str(self.xlsx_path), data_only=True)
            self.sheet_names = list(self.wb.sheetnames)
        elif self.suffix in self.XLS_EXTENSIONS:
            import xlrd  # impor lambat: hanya dibutuhkan untuk .xls

            # formatting_info=True wajib agar sheet.merged_cells terisi
            self.wb = xlrd.open_workbook(str(self.xlsx_path), formatting_info=True)
            self.sheet_names = list(self.wb.sheet_names())
        elif self.suffix in self.CSV_EXTENSIONS:
            self._csv_grid = self._read_csv(self.xlsx_path)
            self.sheet_names = [self.xlsx_path.stem]
        else:
            raise ValueError(f"Ekstensi spreadsheet tidak didukung: {self.suffix}")

    # ------------------------------------------------------------------
    # Manajemen resource
    # ------------------------------------------------------------------
    def close(self) -> None:
        """Menutup workbook. Aman dipanggil berulang kali."""
        wb = getattr(self, "wb", None)
        if wb is not None:
            try:
                if hasattr(wb, "release_resources"):  # xlrd
                    wb.release_resources()
                else:  # openpyxl
                    wb.close()
            except Exception:
                pass

    def __enter__(self) -> "XLSXAdapter":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    # ------------------------------------------------------------------
    # Pembacaan per format -> grid 2D string
    # ------------------------------------------------------------------
    @classmethod
    def _read_csv(cls, path: Path) -> List[List[str]]:
        """Baca CSV dengan fallback encoding dan deteksi delimiter."""
        raw = path.read_bytes()
        text: Optional[str] = None
        for enc in cls.CSV_ENCODINGS:
            try:
                text = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if text is None:  # tidak tercapai (latin-1 selalu berhasil), pengaman saja
            text = raw.decode("utf-8", errors="replace")

        sample = text[:8192]
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        reader = csv.reader(text.splitlines(), dialect)
        grid = [[(c or "").strip() for c in row] for row in reader]
        width = max((len(r) for r in grid), default=0)
        return [r + [""] * (width - len(r)) for r in grid if any(r)]

    @staticmethod
    def _xls_cell_to_str(book, cell) -> str:
        """Konversi sel xlrd ke string tanpa artefak float (5.0 -> 5)."""
        import xlrd

        if cell.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK):
            return ""
        if cell.ctype == xlrd.XL_CELL_DATE:
            try:
                dt = xlrd.xldate.xldate_as_datetime(cell.value, book.datemode)
                has_time = dt.hour or dt.minute or dt.second
                return dt.strftime("%Y-%m-%d %H:%M:%S" if has_time else "%Y-%m-%d")
            except Exception:
                return str(cell.value)
        if cell.ctype == xlrd.XL_CELL_NUMBER:
            val = cell.value
            return str(int(val)) if float(val).is_integer() else str(val)
        if cell.ctype == xlrd.XL_CELL_BOOLEAN:
            return "TRUE" if cell.value else "FALSE"
        return str(cell.value).strip()

    def _grid_openpyxl(self, sheet) -> List[List[str]]:
        """Membongkar merged cells dan menduplikasi nilai induk ke seluruh sel gabungan."""
        max_row = sheet.max_row or 0
        max_col = sheet.max_column or 0
        if max_row == 0 or max_col == 0:
            return []

        grid: List[List[Any]] = [[None for _ in range(max_col)] for _ in range(max_row)]
        for r in range(1, max_row + 1):
            for c in range(1, max_col + 1):
                val = sheet.cell(row=r, column=c).value
                grid[r - 1][c - 1] = str(val).strip() if val is not None else ""

        for rng in list(sheet.merged_cells.ranges):
            min_col, min_row, max_c, max_r = rng.bounds
            # Guard batas grid: merged range bisa melebihi max_row/max_column terbaca
            if min_row < 1 or min_col < 1 or min_row > max_row or min_col > max_col:
                continue
            top_left_val = grid[min_row - 1][min_col - 1]
            for r in range(min_row, min(max_r, max_row) + 1):
                for c in range(min_col, min(max_c, max_col) + 1):
                    grid[r - 1][c - 1] = top_left_val
        return grid

    def _grid_xls(self, sheet) -> List[List[str]]:
        """Grid sheet xlrd, dengan propagasi nilai merged cells."""
        if sheet.nrows == 0 or sheet.ncols == 0:
            return []
        grid = [
            [self._xls_cell_to_str(self.wb, sheet.cell(r, c)) for c in range(sheet.ncols)]
            for r in range(sheet.nrows)
        ]
        # xlrd: (rlo, rhi, clo, chi) dengan batas atas eksklusif
        for rlo, rhi, clo, chi in getattr(sheet, "merged_cells", []):
            top_left_val = grid[rlo][clo]
            for r in range(rlo, min(rhi, sheet.nrows)):
                for c in range(clo, min(chi, sheet.ncols)):
                    grid[r][c] = top_left_val
        return grid

    def _unmerge_and_fill(self, sheet) -> List[List[str]]:
        """Grid sheet (apa pun formatnya) tanpa baris yang seluruhnya kosong."""
        if self.suffix in self.CSV_EXTENSIONS:
            grid = self._csv_grid
        elif self.suffix in self.XLS_EXTENSIONS:
            grid = self._grid_xls(sheet)
        else:
            grid = self._grid_openpyxl(sheet)
        return [row for row in grid if any(row)]

    def _get_sheet(self, name: str):
        if self.suffix in self.CSV_EXTENSIONS:
            return None
        if self.suffix in self.XLS_EXTENSIONS:
            return self.wb.sheet_by_name(name)
        return self.wb[name]

    # ------------------------------------------------------------------
    # Ekstraksi utama
    # ------------------------------------------------------------------
    def extract(self) -> Dict[str, Any]:
        """Ekstraksi seluruh sheet dalam workbook."""
        sheets_md: List[str] = []
        total_rows_all = 0

        for name in self.sheet_names:
            rows = self._unmerge_and_fill(self._get_sheet(name))
            if not rows:
                continue

            total_rows_all += len(rows)
            headers = rows[0]
            data_rows = rows[1:]

            table_md = TableDeFragmenter.table_to_markdown(headers, data_rows)
            sheets_md.append(f"## Sheet: {name}\n\n{table_md}")

        final_md = "\n\n---\n\n".join(sheets_md)
        return {
            "success": True,
            "sheet_count": len(self.sheet_names),
            "total_rows": total_rows_all,
            "markdown_content": final_md,
            "char_count": len(final_md),
        }
