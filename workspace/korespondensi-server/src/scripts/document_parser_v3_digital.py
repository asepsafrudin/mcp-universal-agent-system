#!/usr/bin/env python3
"""
Advanced Document Parser v3.2 - Multi-Page + Digital Signature (QR) Support
==========================================================
Detects digital signatures (QR Codes) and uses Groq + Google Vision for extraction.
"""

import os
import sys
import re
import json
import argparse
import logging
from pathlib import Path
from datetime import datetime
from collections import defaultdict
from dotenv import load_dotenv

import cv2
import numpy as np
from groq import Groq
from google.cloud import vision

# Load environment
# TASK-154: config/env is the single source; the root .env was retired to
# .env.deprecated.20260929. Local relative paths stay first, then the
# consolidated domains holding GROQ/GEMINI and infra credentials.
env_paths = [
    ".env",
    "../.env",
    "../../.env",
    "/home/aseps/MCP/config/env/.env.ai",
    "/home/aseps/MCP/config/env/.env.core",
    "/home/aseps/MCP/config/env/.env.cloud",
]
for p in env_paths:
    if os.path.exists(p):
        load_dotenv(p)
        if os.getenv("GROQ_API_KEY"): break

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("parser_v3_digital")

class DigitalSignatureScanner:
    """Scans for QR Codes as digital signatures"""
    def __init__(self):
        self.detector = cv2.QRCodeDetector()

    def scan(self, image_path: str) -> list:
        img = cv2.imread(image_path)
        if img is None: return []
        
        results = []
        # Multi-QR detection
        retval, decoded_info, points, straight_qrcode = self.detector.detectAndDecodeMulti(img)
        if retval:
            for info in decoded_info:
                if info.strip():
                    results.append({
                        "type": "QR_CODE",
                        "data": info,
                        "is_digital_signature": "tte" in info.lower() or "signature" in info.lower() or "kominfo" in info.lower()
                    })
        return results

class GoogleVisionOCR:
    def __init__(self):
        creds_path = os.getenv("GOOGLE_WORKSPACE_CREDENTIALS_PATH", "/home/aseps/MCP/config/credentials/google")
        creds_file = os.getenv("GOOGLE_WORKSPACE_SERVICE_ACCOUNT_FILE", "mcp-gmail-482015-682b788ee191.json")
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = os.path.join(creds_path, creds_file)
        self.client = vision.ImageAnnotatorClient()

    def process(self, image_path: str) -> str:
        with open(image_path, "rb") as f: content = f.read()
        image = vision.Image(content=content)
        response = self.client.document_text_detection(image=image)
        return response.full_text_annotation.text

class GroqRefiner:
    def __init__(self):
        self.model = os.getenv("GROQ_MODEL", "qwen/qwen3-32b")
        self.client = Groq(api_key=os.getenv("GROQ_API_KEY"))

    def refine(self, combined_text: str, digital_sigs: list) -> dict:
        sig_context = ""
        if digital_sigs:
            sig_context = "\nDIGITAL SIGNATURES DETECTED:\n"
            for s in digital_sigs:
                sig_context += f"- Type: {s['type']}, Data: {s['data']}\n"

        prompt = f"""
Analyze the Indonesian official document text and detected digital signatures.
Extracted QR data often contains information about the signer (e.g. from tte.kominfo.go.id).

COMBINED TEXT:
---
{combined_text}
---
{sig_context}

SCHEMA:
{{
  "metadata_global": {{ "judul_dokumen": "str", "tanggal_dokumen": "YYYY-MM-DD", "nomor_dokumen": "str", "instansi": "str" }},
  "nd_attributes": {{ "nd_dari": "str", "nd_tujuan": "str", "nd_sifat": "str", "nd_lampiran": "str", "nd_hal": "str" }},
  "body_entities": {{ "ref_surat_masuk": "str", "content_summary": "str" }},
  "footer_annotations": {{ 
     "signer_role": "str", 
     "signer_name": "str", 
     "signer_nip": "str",
     "is_digitally_signed": "bool",
     "digital_signature_data": "str"
  }}
}}
Return ONLY JSON.
"""
        response = self.client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model=self.model,
            temperature=0.1
        )
        content = response.choices[0].message.content
        try:
            return json.loads(content)
        except:
            match = re.search(r'\{.*\}', content, re.DOTALL)
            return json.loads(match.group(0)) if match else {"error": "Invalid LLM JSON", "raw": content}

def group_files(directory: Path):
    groups = defaultdict(list)
    for f in directory.glob("*.png"):
        match = re.match(r"(.*)_p(\d+)\.png", f.name)
        if match:
            doc_id, page_num = match.groups()
            groups[doc_id].append((int(page_num), f))
        else:
            groups[f.stem].append((1, f))
    for doc_id in groups: groups[doc_id].sort()
    return groups

def main():
    parser = argparse.ArgumentParser(description="Digital Signature Parser v3.2")
    parser.add_argument("dir", help="Directory containing page images")
    parser.add_argument("--out", default="test_results/parser_v3_digital")
    args = parser.parse_args()

    in_dir, out_dir = Path(args.dir), Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    groups = group_files(in_dir)
    ocr = GoogleVisionOCR()
    qr_scanner = DigitalSignatureScanner()
    refiner = GroqRefiner()

    for doc_id, pages in groups.items():
        logger.info(f"Document: {doc_id} ({len(pages)} pages)")
        combined_text = ""
        digital_sigs = []
        
        for num, path in pages:
            # 1. QR Scanning
            page_qrs = qr_scanner.scan(str(path))
            if page_qrs:
                logger.info(f"  Found {len(page_qrs)} QR codes on page {num}")
                digital_sigs.extend(page_qrs)
            
            # 2. OCR
            try:
                page_text = ocr.process(str(path))
                combined_text += f"\n--- PAGE {num} ---\n{page_text}\n"
            except Exception as e:
                logger.error(f"  OCR Failed: {e}")

        # 3. LLM Refinement
        try:
            entities = refiner.refine(combined_text, digital_sigs)
        except Exception as e:
            entities = {"error": str(e)}

        final_result = {
            "document_id": doc_id,
            "processed_at": datetime.now().isoformat(),
            "digital_signatures": digital_sigs,
            "annotations": entities
        }

        json_path = out_dir / f"{doc_id}_digital_parsed.json"
        json_path.write_text(json.dumps(final_result, indent=2, ensure_ascii=False))
        logger.info(f"  Saved: {json_path}")

if __name__ == "__main__":
    main()
