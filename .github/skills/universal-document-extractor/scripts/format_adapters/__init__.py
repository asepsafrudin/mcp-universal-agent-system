"""Format Adapters for Universal Document Extractor."""
from .pdf_vector_adapter import PDFVectorAdapter
from .docx_adapter import DOCXAdapter
from .pptx_adapter import PPTXAdapter
from .xlsx_adapter import XLSXAdapter
from .ocr_scan_adapter import OCRScanAdapter

__all__ = [
    "PDFVectorAdapter",
    "DOCXAdapter",
    "PPTXAdapter",
    "XLSXAdapter",
    "OCRScanAdapter",
]
