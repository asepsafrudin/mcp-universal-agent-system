import os
import sys
import json
import logging
from pathlib import Path
from tqdm import tqdm

# Ensure correct path for imports
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MCP_UNIFIED_DIR = os.path.join(BASE_DIR, 'core', 'mcp-unified')
if MCP_UNIFIED_DIR not in sys.path:
    sys.path.append(MCP_UNIFIED_DIR)

from services.ocr.doctr_engine import DoctrUniversalAdapter
from services.ocr.context_refiner import get_context_refiner

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

TARGET_DIR = os.path.join(BASE_DIR, 'data', 'downloads', 'gdrive_data')
ALLOWED_EXTENSIONS = {'.pdf', '.png', '.jpg', '.jpeg'}

def process_file(filepath: str, adapter: DoctrUniversalAdapter, refiner):
    file_path = Path(filepath)
    md_output_path = file_path.with_suffix('.md')

    # Jika file markdown sudah ada, skip
    if md_output_path.exists():
        logger.info(f"Skipping {file_path.name} (Markdown already exists)")
        return

    logger.info(f"Processing: {file_path.name}")
    try:
        # 1. Ekstrak Teks menggunakan Doctr (Mode: Layout Blocks)
        extracted_text = adapter.extract_layout_blocks(str(file_path))
        
        # 2. Refinasi Konteks menggunakan AI/LLM
        doc_type = refiner.classify_document(extracted_text)
        context_data = refiner.extract_context(extracted_text)
        
        # Format context to readable bullet points
        context_md = ""
        for key, value in context_data.items():
            if isinstance(value, dict):
                context_md += f"- **{key.replace('_', ' ').title()}**:\n"
                for k, v in value.items():
                    context_md += f"  - {k}: {v}\n"
            else:
                context_md += f"- **{key.replace('_', ' ').title()}**: {value}\n"
        
        # 3. Bentuk File Markdown
        markdown_content = f"""# Hasil Ekstraksi: {file_path.name}

## Metadata & Konteks
- **Jenis Dokumen**: {doc_type}
{context_md}

---

## Teks Dokumen
{extracted_text}
"""
        
        # 4. Tulis ke file
        with open(md_output_path, 'w', encoding='utf-8') as f:
            f.write(markdown_content)
            
        logger.info(f"Successfully processed {file_path.name}")
        
    except Exception as e:
        logger.error(f"Failed to process {file_path.name}: {e}")

def main():
    if not os.path.exists(TARGET_DIR):
        logger.error(f"Target directory {TARGET_DIR} does not exist.")
        return

    logger.info("Initializing AI Models (docTR & ContextRefiner)...")
    adapter = DoctrUniversalAdapter()
    refiner = get_context_refiner()
    
    # Kumpulkan semua file yang valid
    files_to_process = []
    for root, dirs, files in os.walk(TARGET_DIR):
        # Abaikan folder yang berakhiran _processed untuk menghindari duplikasi gambar PDF
        dirs[:] = [d for d in dirs if not d.endswith('_processed')]
        
        for file in files:
            ext = os.path.splitext(file)[1].lower()
            if ext in ALLOWED_EXTENSIONS:
                files_to_process.append(os.path.join(root, file))
    
    logger.info(f"Found {len(files_to_process)} documents to process.")
    
    # Eksekusi dengan progress bar
    for file_path in tqdm(files_to_process, desc="Processing Documents"):
        process_file(file_path, adapter, refiner)
        
    logger.info("All processing completed.")

if __name__ == "__main__":
    main()
