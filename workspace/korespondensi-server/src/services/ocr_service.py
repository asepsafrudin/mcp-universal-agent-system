"""OCR Service for document extraction - Migrated from PaddleOCR to docTR."""

from typing import Dict, List, Tuple
import os
import sys
import json
from pathlib import Path

# Add MCP root to path so we can import the Universal Adapter
MCP_ROOT = "/home/aseps/MCP"
if MCP_ROOT not in sys.path:
    sys.path.insert(0, MCP_ROOT)

try:
    from core.mcp_unified.services.ocr.doctr_engine import DoctrUniversalAdapter
except ImportError:
    print("Warning: DoctrUniversalAdapter not found. Please ensure it is implemented.")
    DoctrUniversalAdapter = None

def extract_document_text(image_path: str) -> str:
    """
    Extracts text from a document image, structured into layout blocks.
    Replaces the old PaddleOCR + RecoveryToDoc pipeline.
    """
    if DoctrUniversalAdapter is None:
        raise ImportError("DoctrUniversalAdapter is not available in the system.")
        
    adapter = DoctrUniversalAdapter()
    print(f"Extracting structured layout from {image_path} using docTR...")
    return adapter.extract_layout_blocks(image_path)

def extract_handwriting_geometry(image_path: str, img_width: int, img_height: int) -> List[Dict]:
    """
    Extracts text with absolute bounding boxes for spatial handwriting detection.
    Replaces paddleocr() raw inference.
    """
    if DoctrUniversalAdapter is None:
        raise ImportError("DoctrUniversalAdapter is not available in the system.")
        
    adapter = DoctrUniversalAdapter()
    print(f"Extracting absolute geometry from {image_path} using docTR...")
    return adapter.extract_absolute_geometry(image_path, img_width, img_height)

if __name__ == "__main__":
    # Simple self-test
    print("OCR Service is ready using DoctrUniversalAdapter.")
