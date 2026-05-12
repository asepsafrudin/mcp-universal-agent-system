#!/usr/bin/env python3
"""
Process PUU 2026 Files Recursively to Vision Database

Script untuk memproses SEMUA file PDF dan DOCX dari folder OneDrive_PUU/PUU_2026
dan seluruh subdirektori menggunakan sistem hybrid storage.

Author: AI Assistant
Date: 2026-03-03
"""

import asyncio
import sys
import os
import hashlib
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional

# Add project root to path
sys.path.insert(0, '/home/aseps/MCP/mcp-unified')

from core.vision_config import get_config, classify_document_type, calculate_content_quality
from memory.vision_repository import save_vision_result, check_duplicate
from core.vision_config import ProcessingResult

# Import Centralized OCR Skill
from skills.ocr.processor import OCRProcessor


class PUU2026RecursiveProcessor:
***REMOVED***Processor untuk file PUU 2026 dengan pencarian rekursif"""
    
    def __init__(self, input_dir: str = "OneDrive_PUU/PUU_2026", 
                 namespace: str = "PUU_2026"):
        self.input_dir = Path(input_dir)
        self.namespace = namespace
        self.config = get_config()
        
        self.ocr = OCRProcessor()
        
        # Statistics
        self.stats = {
            'total_files': 0,
            'pdf_files': 0,
            'docx_files': 0,
            'processed': 0,
            'saved_to_sql': 0,
            'saved_to_ltm': 0,
            'rejected': 0,
            'skipped': 0,
            'errors': 0
        }
        
        # Track processed files
        self.processed_files = []
        
    def find_all_files(self) -> List[Path]:
    ***REMOVED***Find all PDF and DOCX files recursively"""
        pdf_files = list(self.input_dir.rglob("*.pdf"))
        docx_files = list(self.input_dir.rglob("*.docx"))
        doc_files = list(self.input_dir.rglob("*.doc"))
        
        all_files = pdf_files + docx_files + doc_files
        
        self.stats['pdf_files'] = len(pdf_files)
        self.stats['docx_files'] = len(docx_files)
        self.stats['total_files'] = len(all_files)
        
        return sorted(all_files)
    
    async def extract_content(self, file_path: Path) -> tuple:
    ***REMOVED***Extract text, pages and hash using shared skill"""
***REMOVED***
            return await self.ocr.process_file(file_path)
        except Exception as e:
            print(f"❌ OCR Skill Error: {e}")
            return "", 0, ""
    
    def calculate_confidence(self, text: str, file_type: str) -> float:
    ***REMOVED***Calculate confidence score based on content quality"""
        base_confidence = 0.6
        
        # Content length factor
        text_length = len(text)
        if text_length > 5000:
            base_confidence += 0.15
        elif text_length > 1000:
            base_confidence += 0.10
        elif text_length > 500:
            base_confidence += 0.05
        
        # Content quality metrics
        quality = calculate_content_quality(text)
        base_confidence += quality['quality_score'] * 0.2
        
        # File type bonus
        if file_type == 'pdf':
            base_confidence += 0.05
        
        # Document classification bonus
        doc_type, boost = classify_document_type(text)
        base_confidence += boost
        
        return min(1.0, max(0.0, base_confidence))
    
    async def process_file(self, file_path: Path, index: int, total: int) -> Dict[str, Any]:
    ***REMOVED***Process single file"""
        relative_path = file_path.relative_to(self.input_dir)
        print(f"\n[{index}/{total}] 📄 {relative_path}")
        
        # Extract content using Shared Skill
        text, page_count, file_hash = await self.extract_content(file_path)
        
        if not file_hash:
            self.stats['errors'] += 1
            return {'success': False, 'reason': 'hash_failed'}

        # Check for duplicates
        dup_check = await check_duplicate(file_hash, self.namespace)
        if dup_check.get('exists'):
            print(f"   ⚠️  Duplicate found (ID: {dup_check.get('id')})")
            self.stats['skipped'] += 1
            return {'success': False, 'reason': 'duplicate'}
        
        # Determine mime type
        file_ext = file_path.suffix.lower()
        if file_ext == '.pdf':
            mime_type = 'application/pdf'
        else:
            mime_type = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        
        if not text:
            print(f"   ⚠️  No text extracted")
            self.stats['errors'] += 1
            return {'success': False, 'reason': 'no_text'}
        
        print(f"   📊 {len(text)} chars | {page_count} pages | ", end="")
        
        # Calculate confidence
        confidence = self.calculate_confidence(text, file_ext.replace('.', ''))
        print(f"Confidence: {confidence:.2f} | ", end="")
        
        # Classify document
        doc_type, _ = classify_document_type(text)
        print(f"Type: {doc_type}")
        
        # Get storage decision
        storage_decision = self.config.get_storage_decision(confidence)
        print(f"   💾 {storage_decision}", end="")
        
        # Prepare entities
        entities = {
            "dates": self._extract_dates(text),
            "amounts": self._extract_amounts(text),
            "document_type": doc_type,
            "page_count": page_count,
            "char_count": len(text)
        }
        
        # Create processing result
        result = ProcessingResult(
            file_name=file_path.name,
            file_path=str(file_path),
            file_hash=file_hash,
            file_size_bytes=file_path.stat().st_size,
            mime_type=mime_type,
            extracted_text=text,
            confidence_score=confidence,
            processing_method="ocr_skill",
            model_used="shared_skill/ocr_processor",
            processing_time_ms=0,
            document_type=doc_type,
            status="success",
            extracted_entities=entities,
            processing_metadata={
                "source": "PUU_2026_recursive",
                "relative_path": str(relative_path),
                "file_ext": file_ext,
                "processed_at": datetime.now().isoformat()
            },
            namespace=self.namespace,
            tenant_id="default",
            ltm_key=""
        )
        
        # Save to database
        save_result = await save_vision_result(result, self.config)
        
        if save_result['saved_to_sql']:
            self.stats['saved_to_sql'] += 1
            print(f" → SQL ✓", end="")
            
            if save_result.get('storage_decision') == 'sql+ltm':
                self.stats['saved_to_ltm'] += 1
                print(f" + LTM ✓", end="")
        
        if save_result['storage_decision'] == 'reject':
            self.stats['rejected'] += 1
            print(f" → Rejected", end="")
        
        print()  # New line
        
        self.stats['processed'] += 1
        
        # Track for report
        self.processed_files.append({
            'file': str(relative_path),
            'confidence': confidence,
            'doc_type': doc_type,
            'storage': storage_decision,
            'sql_id': save_result.get('id')
        })
        
        return {
            'success': True,
            'confidence': confidence,
            'storage_decision': storage_decision,
            'document_type': doc_type
        }
    
    def _extract_dates(self, text: str) -> List[str]:
    ***REMOVED***Extract dates from text"""
        import re
        patterns = [
            r'\d{1,2}[/-]\d{1,2}[/-]\d{2,4}',
            r'\d{4}[/-]\d{1,2}[/-]\d{1,2}',
        ]
        dates = []
        for pattern in patterns:
            dates.extend(re.findall(pattern, text))
        return dates[:10]
    
    def _extract_amounts(self, text: str) -> List[str]:
    ***REMOVED***Extract monetary amounts"""
        import re
        patterns = [
            r'Rp\s*[\d.,]+',
            r'IDR\s*[\d.,]+',
        ]
        amounts = []
        for pattern in patterns:
            amounts.extend(re.findall(pattern, text))
        return amounts[:10]
    
    async def process_directory(self):
    ***REMOVED***Process all files recursively"""
        print("="*80)
        print("🚀 PUU 2026 RECURSIVE FILE PROCESSOR")
        print("   Hybrid Vision Storage with Confidence-Based Filtering")
        print("="*80)
        print(f"📁 Root Directory: {self.input_dir}")
        print(f"🏷️  Namespace: {self.namespace}")
        print(f"⚙️  SQL Threshold: {self.config.get_threshold('high')}")
        print(f"⚙️  LTM Threshold: {self.config.get_threshold('medium')}")
        print("="*80)
        
        # Find all files recursively
        print("\n🔍 Scanning for files...")
        all_files = self.find_all_files()
        
        print(f"\n📊 Found {self.stats['total_files']} files:")
        print(f"   📄 PDF: {self.stats['pdf_files']}")
        print(f"   📝 DOCX: {self.stats['docx_files']}")
        
        # Process files
        print("\n" + "="*80)
        print("🔄 Processing files...")
        print("="*80)
        
        for i, file_path in enumerate(all_files, 1):
    ***REMOVED***
                await self.process_file(file_path, i, len(all_files))
            except Exception as e:
                print(f"   ❌ Error: {e}")
                self.stats['errors'] += 1
        
        # Print summary
        self.print_summary()
        
        # Save report
        self.save_report()
    
    def print_summary(self):
    ***REMOVED***Print processing summary"""
        print("\n" + "="*80)
        print("📊 PROCESSING SUMMARY")
        print("="*80)
        print(f"📁 Total files found: {self.stats['total_files']}")
        print(f"   📄 PDF files: {self.stats['pdf_files']}")
        print(f"   📝 DOCX files: {self.stats['docx_files']}")
        print(f"✅ Successfully processed: {self.stats['processed']}")
        print(f"💾 Saved to SQL: {self.stats['saved_to_sql']}")
        print(f"🧠 Saved to LTM: {self.stats['saved_to_ltm']}")
        print(f"❌ Rejected (low confidence): {self.stats['rejected']}")
        print(f"⏭️  Skipped (duplicates): {self.stats['skipped']}")
        print(f"💥 Errors: {self.stats['errors']}")
        print("="*80)
        
        if self.stats['total_files'] > 0:
            success_rate = (self.stats['processed'] / self.stats['total_files']) * 100
            print(f"📈 Success rate: {success_rate:.1f}%")
        
        print("\n✨ Processing complete!")
    
    def save_report(self):
    ***REMOVED***Save processing report to JSON"""
        report = {
            "processing_date": datetime.now().isoformat(),
            "namespace": self.namespace,
            "root_directory": str(self.input_dir),
            "statistics": self.stats,
            "processed_files": self.processed_files
        }
        
        report_path = Path("PUU_2026_RECURSIVE_REPORT.json")
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        print(f"\n📝 Detailed report saved to: {report_path}")


async def main():
***REMOVED***Main entry point"""
    processor = PUU2026RecursiveProcessor()
    await processor.process_directory()


if __name__ == "__main__":
    asyncio.run(main())
