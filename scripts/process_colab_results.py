#!/usr/bin/env python3
"""
Process OCR results from Colab locally using LLM ContextRefiner.
"""

import os
import sys
import json
import zipfile
import logging
from pathlib import Path
from tqdm import tqdm

BASE_DIR = Path("/home/aseps/MCP")
MCP_UNIFIED_DIR = BASE_DIR / 'core' / 'mcp-unified'
if str(MCP_UNIFIED_DIR) not in sys.path:
    sys.path.append(str(MCP_UNIFIED_DIR))

from services.ocr.context_refiner import get_context_refiner

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("colab_results_processor")

COLAB_OUTPUT_ZIP = BASE_DIR / "scratch" / "batch_ocr_output.zip"
EXTRACT_DIR = BASE_DIR / "scratch" / "colab_ocr_extracted"
FINAL_OUTPUT_DIR = BASE_DIR / "data" / "downloads" / "gdrive_data"

def extract_colab_results():
    if not COLAB_OUTPUT_ZIP.exists():
        logger.error(f"File {COLAB_OUTPUT_ZIP} not found. Please download it from Google Drive first!")
        sys.exit(1)
        
    logger.info("Extracting OCR results...")
    EXTRACT_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(COLAB_OUTPUT_ZIP, 'r') as zip_ref:
        zip_ref.extractall(EXTRACT_DIR)
    logger.info("Extraction complete.")

def process_results():
    refiner = get_context_refiner()
    
    txt_files = list(EXTRACT_DIR.glob("**/*.txt"))
    logger.info(f"Found {len(txt_files)} OCR text files to refine.")
    
    for txt_file in tqdm(txt_files, desc="Context Refining Progress"):
***REMOVED***
            with open(txt_file, 'r', encoding='utf-8') as f:
                extracted_text = f.read()
                
            # Run LLM Models
            doc_type = refiner.classify_document(extracted_text)
            context_data = refiner.extract_context(extracted_text)
            
            # Format Context
            context_md = ""
            for key, value in context_data.items():
                if isinstance(value, dict):
                    context_md += f"- **{key.replace('_', ' ').title()}**:\n"
                    for k, v in value.items():
                        context_md += f"  - {k}: {v}\n"
                else:
                    context_md += f"- **{key.replace('_', ' ').title()}**: {value}\n"
            
            # Build Markdown
            original_stem = txt_file.name.replace('_ocr.txt', '')
            markdown_content = f"""# Hasil Ekstraksi: {original_stem}

## Metadata & Konteks
- **Jenis Dokumen**: {doc_type}
{context_md}

---

## Teks Dokumen
{extracted_text}
"""
            # Find the original file location to put the .md alongside it
            # We search in FINAL_OUTPUT_DIR
            original_candidates = list(FINAL_OUTPUT_DIR.rglob(f"{original_stem}.*"))
            if original_candidates:
                target_md = original_candidates[0].with_suffix('.md')
            else:
                target_md = FINAL_OUTPUT_DIR / f"{original_stem}.md"
                
            with open(target_md, 'w', encoding='utf-8') as f:
                f.write(markdown_content)
                
        except Exception as e:
            logger.error(f"Error processing {txt_file.name}: {e}")

if __name__ == "__main__":
    extract_colab_results()
    process_results()
    logger.info("🎉 All Colab results successfully processed into Markdown!")
