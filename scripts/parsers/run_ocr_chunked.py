import sys
import os
import cv2
import tempfile
from pdf2image import convert_from_path

sys.path.insert(0, '/home/aseps/MCP')
sys.path.insert(0, '/home/aseps/MCP/core/mcp-unified')
from services.ocr.doctr_engine import DoctrUniversalAdapter

pdf_path = '/home/aseps/MCP/workspace/SIP-DADES/storage/raw/regulasi/Perbup ADD No 1 Tahun 2026.pdf'
out_path = '/home/aseps/MCP/workspace/SIP-DADES/storage/processed/regulasi/Perbup ADD No 1 Tahun 2026_doctr_bbox.md'

print(f"Converting {pdf_path} to images...")
images = convert_from_path(pdf_path, dpi=200)
print(f"Got {len(images)} pages.")

adapter = DoctrUniversalAdapter()
full_md = f"# OCR Result with BBox: {os.path.basename(pdf_path)}\n\n"

for i, img in enumerate(images):
    print(f"Processing page {i+1}/{len(images)}...")
    tmp_path = f"/tmp/page_{i}.jpg"
    img.save(tmp_path, "JPEG")
    try:
        res = adapter.extract_layout_with_bbox(tmp_path)
        full_md += res + "\n\n--- Page Break ---\n\n"
    except Exception as e:
        print(f"Error on page {i+1}: {e}")
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

with open(out_path, 'w', encoding='utf-8') as f:
    f.write(full_md)
print(f"Done! Saved to {out_path}")
