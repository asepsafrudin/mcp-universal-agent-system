#!/usr/bin/env python3
"""
Advanced Document Parser v3.1 - Multi-Page Support
==========================================================
Groups pages by document ID and performs cross-page analysis.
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
logger = logging.getLogger("parser_v3_multi")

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

    def refine(self, combined_text: str) -> dict:
        prompt = f"""
You are an expert legal document analyzer. 
The following text is combined from MULTIPLE PAGES of an Indonesian official document.
- Page 1 usually contains the Header (KOP) and Metadata (Nomor, Hal).
- The last page usually contains the Signature (Tanda Tangan) and NIP.
- The middle pages contain the Body/Substance.

Analyze the combined text and extract the entities.

COMBINED TEXT:
---
{combined_text}
---

SCHEMA:
{{
  "metadata_global": {{ "judul_dokumen": "str", "tanggal_dokumen": "YYYY-MM-DD", "nomor_dokumen": "str", "instansi": "str" }},
  "nd_attributes": {{ "nd_dari": "str", "nd_tujuan": "str", "nd_sifat": "str", "nd_lampiran": "str", "nd_hal": "str" }},
  "body_entities": {{ "ref_surat_masuk": "str", "content_summary": "str", "content_status": "str", "content_action": "str" }},
  "footer_annotations": {{ "signer_role": "str", "signer_name": "str", "signer_rank": "str", "signer_nip": "str" }}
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
    """Groups files by document prefix (e.g. PUU03022026_0001 from PUU03022026_0001_p1.png)"""
    groups = defaultdict(list)
    for f in directory.glob("*.png"):
        # Match pattern _pX.png
        match = re.match(r"(.*)_p(\d+)\.png", f.name)
        if match:
            doc_id, page_num = match.groups()
            groups[doc_id].append((int(page_num), f))
        else:
            # Treat as single page doc if no _pX pattern
            groups[f.stem].append((1, f))
    
    # Sort pages within each group
    for doc_id in groups:
        groups[doc_id].sort()
    return groups

def main():
    parser = argparse.ArgumentParser(description="Multi-Page Document Parser v3.1")
    parser.add_argument("dir", help="Directory containing page images")
    parser.add_argument("--out", default="test_results/parser_v3_multi")
    args = parser.parse_args()

    in_dir, out_dir = Path(args.dir), Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    groups = group_files(in_dir)
    logger.info(f"Found {len(groups)} unique documents in {in_dir}")

    ocr = GoogleVisionOCR()
    refiner = GroqRefiner()

    for doc_id, pages in groups.items():
        logger.info(f"Processing Document: {doc_id} ({len(pages)} pages)")
        
        combined_text = ""
        page_details = []
        
        for num, path in pages:
            logger.info(f"  OCR Page {num}: {path.name}")
            try:
                page_text = ocr.process(str(path))
                combined_text += f"\n--- PAGE {num} ---\n{page_text}\n"
                page_details.append({"page": num, "file": path.name})
            except Exception as e:
                logger.error(f"    OCR Failed for {path.name}: {e}")

        logger.info(f"  Refining Document: {doc_id}")
        try:
            entities = refiner.refine(combined_text)
        except Exception as e:
            logger.error(f"  Semantic Refinement Failed for {doc_id}: {e}")
            entities = {"error": str(e)}

        final_result = {
            "document_id": doc_id,
            "processed_at": datetime.now().isoformat(),
            "page_count": len(pages),
            "pages": page_details,
            "combined_raw_text": combined_text,
            "annotations": entities
        }

        json_path = out_dir / f"{doc_id}_multi_parsed.json"
        json_path.write_text(json.dumps(final_result, indent=2, ensure_ascii=False))
        logger.info(f"  Saved: {json_path}")

if __name__ == "__main__":
    main()
