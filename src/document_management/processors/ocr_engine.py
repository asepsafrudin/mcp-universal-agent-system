#!/usr/bin/env python3
"""
Document Management System - OCR Engine
=======================================
OCR processor menggunakan PaddleOCR untuk PDF dan gambar.
"""

import io
from pathlib import Path
from typing import Dict, Optional, List
from dataclasses import dataclass
import time


@dataclass
class OCRResult:
***REMOVED***OCR processing result"""
    text: str
    confidence: float
    language: str
    engine: str
    processing_time: float
    page_count: int = 1


class OCREngine:
***REMOVED***OCR engine using Mindee docTR (Unified Adapter)"""
    
    def __init__(self, lang: str = 'id'):
        self.lang = lang
        self._initialized = False
        self.adapter = None
    
    def _init_engine(self):
    ***REMOVED***Initialize docTR engine via Universal Adapter"""
        if self._initialized:
            return
        
***REMOVED***
            # Menggunakan adapter universal dari core/mcp-unified
            import sys
            sys.path.append('/home/aseps/MCP/core/mcp-unified')
            from services.ocr.doctr_engine import DoctrUniversalAdapter
            
            self.adapter = DoctrUniversalAdapter()
            self._initialized = True
            print(f"✅ docTR Universal Adapter initialized")
            
        except ImportError:
            print("❌ DoctrUniversalAdapter not found. Ensure core/mcp-unified is in PYTHONPATH")
            raise
    
    def process_image(self, image_path: Path) -> Optional[OCRResult]:
    ***REMOVED***Process single image file using docTR layout mode"""
        self._init_engine()
        
        start_time = time.time()
        
***REMOVED***
            # Menggunakan mode layout untuk mempertahankan struktur paragraf
            full_text = self.adapter.extract_layout_blocks(str(image_path))
            
            # Estimate confidence (docTR doesn't give a single page confidence easily in the high-level export)
            # but we can assume high confidence for now or parse the detailed export if needed.
            # For simplicity, we use 0.95 as a default for success.
            
            processing_time = time.time() - start_time
            
            return OCRResult(
                text=full_text,
                confidence=0.95,
                language=self.lang,
                engine='doctr',
                processing_time=round(processing_time, 2),
                page_count=1
            )
            
        except Exception as e:
            print(f"❌ OCR error for {image_path}: {e}")
            return None
    
    def process_pdf(self, pdf_path: Path, dpi: int = 300) -> Optional[OCRResult]:
    ***REMOVED***Process PDF file using docTR (native PDF support)"""
        self._init_engine()
        
        start_time = time.time()
        
***REMOVED***
            # docTR's DocumentFile.from_pdf handles PDFs natively
            # We use the same extract_layout_blocks which handles multi-page docs
            full_text = self.adapter.extract_layout_blocks(str(pdf_path))
            
            processing_time = time.time() - start_time
            
            return OCRResult(
                text=full_text,
                confidence=0.95,
                language=self.lang,
                engine='doctr',
                processing_time=round(processing_time, 2),
                page_count=full_text.count('Page') or 1 # Rough estimate
            )
            
        except Exception as e:
            print(f"❌ PDF OCR error for {pdf_path}: {e}")
            return None
    
    def process_bytes(self, file_bytes: bytes, file_ext: str) -> Optional[OCRResult]:
    ***REMOVED***Process file from bytes"""
        import tempfile
        
        with tempfile.NamedTemporaryFile(suffix=file_ext, delete=False) as tmp:
            tmp.write(file_bytes)
            tmp_path = Path(tmp.name)
        
***REMOVED***
            if file_ext.lower() in ['.pdf']:
                result = self.process_pdf(tmp_path)
            elif file_ext.lower() in ['.png', '.jpg', '.jpeg', '.tiff', '.bmp', '.webp']:
                result = self.process_image(tmp_path)
            else:
                result = None
        finally:
            tmp_path.unlink(missing_ok=True)
        
        return result


class TextExtractor:
***REMOVED***Extract text from various document formats"""
    
    @staticmethod
    def extract_pdf_text(pdf_path: Path) -> Optional[str]:
    ***REMOVED***Extract text from PDF using pdfplumber (faster than OCR for text PDFs)"""
***REMOVED***
            import pdfplumber
            
            texts = []
            with pdfplumber.open(str(pdf_path)) as pdf:
                for page in pdf.pages:
                    text = page.extract_text()
                    if text:
                        texts.append(text)
            
            return '\n'.join(texts) if texts else None
            
        except ImportError:
            print("❌ pdfplumber not installed. Install with: pip install pdfplumber")
            return None
        except Exception as e:
            print(f"❌ PDF extraction error: {e}")
            return None
    
    @staticmethod
    def extract_docx_text(docx_path: Path) -> Optional[str]:
    ***REMOVED***Extract text from DOCX"""
***REMOVED***
            from docx import Document
            
            doc = Document(str(docx_path))
            texts = [paragraph.text for paragraph in doc.paragraphs if paragraph.text]
            
            return '\n'.join(texts) if texts else None
            
        except ImportError:
            print("❌ python-docx not installed. Install with: pip install python-docx")
            return None
        except Exception as e:
            print(f"❌ DOCX extraction error: {e}")
            return None
    
    @staticmethod
    def extract_xlsx_text(xlsx_path: Path) -> Optional[str]:
    ***REMOVED***Extract text from XLSX"""
***REMOVED***
            import openpyxl
            
            wb = openpyxl.load_workbook(str(xlsx_path))
            texts = []
            
            for sheet in wb.sheetnames:
                ws = wb[sheet]
                texts.append(f"--- Sheet: {sheet} ---")
                
                for row in ws.iter_rows():
                    row_text = ' '.join([str(cell.value) for cell in row if cell.value])
                    if row_text.strip():
                        texts.append(row_text)
            
            return '\n'.join(texts) if texts else None
            
        except ImportError:
            print("❌ openpyxl not installed. Install with: pip install openpyxl")
            return None
        except Exception as e:
            print(f"❌ XLSX extraction error: {e}")
            return None
    
    @staticmethod
    def extract_txt_text(txt_path: Path) -> Optional[str]:
    ***REMOVED***Extract text from TXT"""
***REMOVED***
            with open(txt_path, 'r', encoding='utf-8', errors='ignore') as f:
                return f.read()
        except Exception as e:
            print(f"❌ TXT extraction error: {e}")
            return None


def process_document(file_path: Path, use_ocr: bool = True) -> Optional[OCRResult]:
***REMOVED***
    Process document with smart extraction:
    1. Try native text extraction first (faster)
    2. Fall back to OCR if needed or if image-based
***REMOVED***
    ext = file_path.suffix.lower()
    extractor = TextExtractor()
    
    # For images, always use OCR
    if ext in ['.png', '.jpg', '.jpeg', '.tiff', '.bmp', '.webp']:
        if use_ocr:
            ocr = OCREngine()
            return ocr.process_image(file_path)
        return None
    
    # For PDFs, try text extraction first
    if ext == '.pdf':
        text = extractor.extract_pdf_text(file_path)
        
        if text and len(text.strip()) > 100:
            # Text extraction succeeded
            return OCRResult(
                text=text,
                confidence=1.0,
                language='id',
                engine='pdfplumber',
                processing_time=0,
                page_count=text.count('--- Page') + 1
            )
        elif use_ocr:
            # Fall back to OCR
            ocr = OCREngine()
            return ocr.process_pdf(file_path)
    
    # For Office documents
    if ext == '.docx':
        text = extractor.extract_docx_text(file_path)
    elif ext in ['.xlsx', '.xls']:
        text = extractor.extract_xlsx_text(file_path)
    elif ext == '.txt':
        text = extractor.extract_txt_text(file_path)
    else:
        text = None
    
    if text:
        return OCRResult(
            text=text,
            confidence=1.0,
            language='id',
            engine='native',
            processing_time=0,
            page_count=1
        )
    
    return None


def main():
***REMOVED***Test OCR engine"""
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python ocr_engine.py <file_path>")
        sys.exit(1)
    
    file_path = Path(sys.argv[1])
    
    if not file_path.exists():
        print(f"❌ File not found: {file_path}")
        sys.exit(1)
    
    print(f"📝 Processing: {file_path}")
    print("=" * 60)
    
    result = process_document(file_path, use_ocr=True)
    
    if result:
        print(f"\n✅ Engine: {result.engine}")
        print(f"✅ Confidence: {result.confidence}")
        print(f"✅ Pages: {result.page_count}")
        print(f"✅ Time: {result.processing_time}s")
        print(f"\n📝 Text Preview (first 500 chars):")
        print("-" * 60)
        print(result.text[:500])
        print("..." if len(result.text) > 500 else "")
    else:
        print("❌ Failed to process document")


if __name__ == "__main__":
    main()