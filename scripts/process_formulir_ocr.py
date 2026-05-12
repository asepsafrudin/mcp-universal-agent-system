import os
import sys
import json
import asyncio
from pathlib import Path
from datetime import datetime
from google.protobuf.json_format import MessageToDict
from pdf2image import convert_from_path

# Add project root to path
PROJECT_ROOT = "/home/aseps/MCP"
sys.path.insert(0, os.path.join(PROJECT_ROOT, "mcp-unified"))

from skills.ocr.processor import OCRProcessor

class FormulirProcessor:
    def __init__(self):
        self.ocr = OCRProcessor()
        # Set up Google Application Credentials fallback
        creds_path = os.getenv("GOOGLE_WORKSPACE_CREDENTIALS_PATH", "/home/aseps/MCP/config/credentials/google")
        creds_file = os.getenv("GOOGLE_WORKSPACE_SERVICE_ACCOUNT_FILE", "mcp-gmail-482015-682b788ee191.json")
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = os.path.join(creds_path, creds_file)

    async def process_pdf(self, pdf_path: Path):
        print(f"🔄 Processing Formulir PDF: {pdf_path}")
        
        # Convert PDF to images
        images = convert_from_path(str(pdf_path), dpi=300)
        
        full_responses = []
        page_texts = []
        combined_text = ""

        for idx, pil_img in enumerate(images, start=1):
            print(f"   OCR page {idx}/{len(images)}")
            
            # Use buffer instead of temp file
            img_byte_arr = io.BytesIO()
            pil_img.save(img_byte_arr, format='PNG')
            content = img_byte_arr.getvalue()
            
            # Use Shared Skill for Vision OCR
            vision_res = await self.ocr.extract_text_vision(content)
            
            full_responses.append(vision_res['raw_response'])
            page_text = vision_res['text']
            page_texts.append(page_text)
            combined_text += f"\n--- PAGE {idx} ---\n{page_text}\n"

        result = {
            "file_path": str(pdf_path),
            "processed_at": datetime.utcnow().isoformat() + "Z",
            "page_count": len(images),
            "text": combined_text.strip(),
            "pages": page_texts,
            "full_responses": full_responses,
            "engine": "shared_skill/ocr_processor/google_vision"
        }

        # Save JSON next to the original PDF
        out_path = pdf_path.with_name(pdf_path.stem + "_vision_ocr.json")
        out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False))
        print(f"✅ Full OCR result saved to {out_path}")

if __name__ == "__main__":
    import io
    if len(sys.argv) < 2:
        print("Usage: python scripts/process_formulir_ocr.py <pdf_path>")
        sys.exit(1)
    
    pdf_path = Path(sys.argv[1])
    processor = FormulirProcessor()
    asyncio.run(processor.process_pdf(pdf_path))