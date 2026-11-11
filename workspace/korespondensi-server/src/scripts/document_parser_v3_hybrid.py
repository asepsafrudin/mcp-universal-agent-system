#!/usr/bin/env python3
"""
Advanced Document Parser v3.3 - Hybrid Signature Analysis (Manual + Digital)
========================================================================
Supports pyzbar for robust QR detection and distinguishes between manual paraf and digital signs.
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
from pyzbar.pyzbar import decode
from groq import Groq
from google.cloud import vision
from ocr_service_doctr import detect_hw_bboxes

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
logger = logging.getLogger("parser_v3_hybrid")

class SignatureAnalyzer:
    """Analyzes both Digital (QR) and Manual (Color) signatures"""
    def __init__(self):
        pass

    def scan_qr(self, image_path: str) -> list:
        img = cv2.imread(image_path)
        if img is None: return []
        
        # pyzbar is better for QRs with logos
        decoded_objs = decode(img)
        results = []
        for obj in decoded_objs:
            data = obj.data.decode('utf-8')
            results.append({
                "type": "QR_CODE_TTE",
                "data": data,
                "rect": str(obj.rect)
            })
        return results

    def detect_manual_paraf(self, image_path: str) -> bool:
        """Detects blue-colored manual initials (checkmark/paraf)"""
        img = cv2.imread(image_path)
        if img is None: return False
        
        # Convert to HSV to detect Blue
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        lower_blue = np.array([100, 50, 50])
        upper_blue = np.array([130, 255, 255])
        mask = cv2.inRange(hsv, lower_blue, upper_blue)
        
        # Check if enough blue pixels exist (indicating a paraf)
        blue_pixels = cv2.countNonZero(mask)
        return blue_pixels > 50  # Threshold for small paraf/checkmark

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

    def refine(self, combined_text: str, sig_evidence: dict, spatial_hints: dict = None) -> dict:
        sig_context = f"\nSIGNATURE EVIDENCE:\n- Digital QRs: {json.dumps(sig_evidence['qrs'])}\n- Manual Blue Paraf Detected: {sig_evidence['manual_paraf']}\n"
        
        spatial_context = ""
        if spatial_hints:
            spatial_context = "\nSPATIAL ANCHOR HINTS (Page 1 Header):\n"
            for det in spatial_hints.get("detections", []):
                spatial_context += f"- Anchored {det['label'].upper()}: {det.get('text', 'detected')}\n"
            spatial_context += "NOTE: If these anchored values exist, they are HIGH CONFIDENCE and should override body text.\n"

        prompt = f"""
Analyze this Indonesian official document.
- Manual Blue Paraf: Blue checkmarks/initials by subordinates indicating draft approval.
- Digital Sign (TTE): Large QR Code (often with logo) representing official electronic signature.
- Atas Nama (a.n.): Signature delegated to another official.

COMBINED TEXT:
---
{combined_text}
---
{sig_context}
{spatial_context}

SCHEMA:
{{
  "metadata_global": {{ "judul_dokumen": "str", "tanggal_dokumen": "YYYY-MM-DD", "nomor_dokumen": "str" }},
  "nd_attributes": {{ "nd_dari": "str", "nd_tujuan": "str", "nd_hal": "str" }},
  "signature_analysis": {{
     "is_digitally_signed": "bool",
     "digital_sign_data": "str",
     "has_manual_paraf": "bool",
     "signer_name": "str",
     "signer_nip": "str",
     "is_delegated_an": "bool",
     "delegated_to": "str"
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
    parser = argparse.ArgumentParser(description="Hybrid Signature Parser v3.3")
    parser.add_argument("dir", help="Directory containing page images")
    parser.add_argument("--out", default="test_results/parser_v3_hybrid")
    args = parser.parse_args()

    in_dir, out_dir = Path(args.dir), Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    groups = group_files(in_dir)
    ocr = GoogleVisionOCR()
    sig_analyzer = SignatureAnalyzer()
    refiner = GroqRefiner()

    for doc_id, pages in groups.items():
        logger.info(f"Document: {doc_id}")
        combined_text = ""
        sig_evidence = {"qrs": [], "manual_paraf": False}
        
        spatial_evidence = None
        for num, path in pages:
            # 1. Signature Analysis
            qrs = sig_analyzer.scan_qr(str(path))
            if qrs: sig_evidence["qrs"].extend(qrs)
            
            if not sig_evidence["manual_paraf"]:
                sig_evidence["manual_paraf"] = sig_analyzer.detect_manual_paraf(str(path))
            
            # 2. OCR
            try:
                # We need the full response for spatial mapping
                with open(str(path), "rb") as f: content = f.read()
                image = vision.Image(content=content)
                response = ocr.client.document_text_detection(image=image)
                page_text = response.full_text_annotation.text
                combined_text += f"\n--- PAGE {num} ---\n{page_text}\n"
                
                # 2b. Spatial Anchoring on Page 1
                if num == 1:
                    logger.info(f"  Running spatial anchoring on Page 1...")
                    img_cv = cv2.imread(str(path))
                    if img_cv is not None:
                        spatial_res = detect_hw_bboxes(img_cv)
                        
                        # Map bboxes back to Google Vision text for high accuracy
                        for det in spatial_res.get("detections", []):
                            bbox = det["bbox"] # [x0, y0, x1, y1]
                            hit_text = ""
                            for page in response.full_text_annotation.pages:
                                for block in page.blocks:
                                    for paragraph in block.paragraphs:
                                        for word in paragraph.words:
                                            # Simple overlap check
                                            v = word.bounding_box.vertices
                                            wx0, wy0 = min(v[0].x, v[3].x), min(v[0].y, v[1].y)
                                            wx1, wy1 = max(v[1].x, v[2].x), max(v[2].y, v[3].y)
                                            if wx0 >= bbox[0] and wx1 <= bbox[2] and wy0 >= bbox[1] and wy1 <= bbox[3]:
                                                hit_text += "".join([symbol.text for symbol in word.symbols]) + " "
                            
                            det["text"] = hit_text.strip()
                            logger.info(f"    Anchored {det['label']}: {det['text']}")
                            
                        spatial_evidence = spatial_res
            except Exception as e:
                logger.error(f"  OCR Failed: {e}")

        # 3. LLM Refinement
        try:
            entities = refiner.refine(combined_text, sig_evidence, spatial_hints=spatial_evidence)
        except Exception as e:
            entities = {"error": str(e)}

        final_result = {
            "document_id": doc_id,
            "processed_at": datetime.now().isoformat(),
            "evidence": sig_evidence,
            "annotations": entities
        }

        json_path = out_dir / f"{doc_id}_hybrid_parsed.json"
        json_path.write_text(json.dumps(final_result, indent=2, ensure_ascii=False))
        logger.info(f"  Saved: {json_path}")

if __name__ == "__main__":
    main()
