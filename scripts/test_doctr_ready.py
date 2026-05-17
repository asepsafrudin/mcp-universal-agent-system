#!/usr/bin/env python3
import sys
import os
from pathlib import Path

# Add core/mcp-unified to sys.path
mcp_root = Path(__file__).parent.parent
sys.path.append(str(mcp_root / "core" / "mcp-unified"))

try:
    from services.ocr.service import OCREngine
    from services.ocr.doctr_engine import DoctrUniversalAdapter
    print("✅ Successfully imported docTR components")
except ImportError as e:
    print(f"❌ Import failed: {e}")
    sys.exit(1)

def test_doctr_init():
    print("\n--- Testing docTR Initialization ---")
    try:
        adapter = DoctrUniversalAdapter()
        print(f"✅ Adapter initialized on device: {getattr(adapter, 'device', 'unknown')}")
        return True
    except Exception as e:
        print(f"❌ docTR Init failed: {e}")
        return False

def test_ocr_service_integration():
    print("\n--- Testing OCREngine Service Integration ---")
    try:
        engine = OCREngine.get_instance()
        ocr_instance = engine.get_ocr()
        if ocr_instance and isinstance(ocr_instance, DoctrUniversalAdapter):
            print("✅ OCREngine is correctly using DoctrUniversalAdapter")
            return True
        else:
            print("❌ OCREngine is NOT using docTR")
***REMOVED***
    except Exception as e:
        print(f"❌ OCREngine test failed: {e}")
        return False

if __name__ == "__main__":
    s1 = test_doctr_init()
    s2 = test_ocr_service_integration()
    
    if s1 and s2:
        print("\n🚀 docTR Environment is READY for use!")
    else:
        print("\n⚠️ docTR Environment has issues.")
        sys.exit(1)
