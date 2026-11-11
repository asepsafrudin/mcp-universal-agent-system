#!/usr/bin/env python3
"""
Advanced Document Parser v3.0 - Hybrid AI Pipeline
==========================================================
Integrated with Groq LLM and Google Cloud Vision API.
"""

import os
import sys
import re
import json
import argparse
import logging
from pathlib import Path
from datetime import datetime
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
        if os.getenv("GROQ_API_KEY"):
            break

# Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("parser_v3")

class GoogleVisionOCR:
    def __init__(self):
        creds_path = os.getenv("GOOGLE_WORKSPACE_CREDENTIALS_PATH", "/home/aseps/MCP/config/credentials/google")
        creds_file = os.getenv("GOOGLE_WORKSPACE_SERVICE_ACCOUNT_FILE", "mcp-gmail-482015-682b788ee191.json")
        creds_full = os.path.join(creds_path, creds_file)
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = creds_full
        self.client = vision.ImageAnnotatorClient()

    def process(self, image_path: str) -> dict:
        with open(image_path, "rb") as image_file:
            content = image_file.read()
        image = vision.Image(content=content)
        response = self.client.document_text_detection(image=image)
        if response.error.message:
            raise Exception(f"Google Vision API Error: {response.error.message}")
        return {"text": response.full_text_annotation.text}

class GroqRefiner:
    def __init__(self):
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key: raise ValueError("GROQ_API_KEY not found")
        # Use full model name from .env if available
        self.model = os.getenv("GROQ_MODEL", "qwen/qwen3-32b")
        self.client = Groq(api_key=api_key)

    def refine(self, raw_text: str) -> dict:
        prompt = f"""
Analyze this raw OCR text from an Indonesian Official Document (Nota Dinas or Surat Dinas).
You are a legal document expert. Extract high-fidelity structured data based on the following rules:

### 1. DOCUMENT TYPE & INTENT
- Detect if it's 'Nota Dinas' (Internal) or 'Surat Dinas' (External/Cross-unit).
- Identify 'Intent': 
  - 'Follow-up' (Menindaklanjuti/Merujuk)
  - 'Initiative' (Dalam rangka/Sehubungan)
  - 'Reporting' (Bersama ini disampaikan/dilaporkan)

### 2. LEGAL & TECHNICAL ENTITIES
- **References**: Extract all mentioned letter numbers, dates, and senders (especially in the opening).
- **Legal Objects**: Identify 'Rancangan Permendagri', 'Keputusan Menteri', 'Inpres', or 'MOU/PKS'.
- **Fiscal Context**: Capture 'DIPA', 'RAB', and 'Tahun Anggaran'.
- **Legal Basis**: Capture specific 'Pasal' or 'Ayat' mentioned.

### 3. COORDINATION AUDIT
- Extract mentioned Units/Ministries (e.g., Biro Hukum, Itjen, Kemenpora).
- Capture event details (e.g., Zoom meeting, Date of coordination).

### 4. CLOSING ACTION
- Identify the specific request: 'Harmonisasi', 'Paraf', 'Tanda Tangan', 'Arahan', or 'Proses lebih lanjut'.

RAW OCR TEXT:
---
{raw_text}
---

### JSON SCHEMA:
{{
  "metadata_global": {{ 
    "jenis_naskah": "Nota Dinas | Surat Dinas",
    "judul_dokumen": "str", 
    "nomor_dokumen": "str",
    "tanggal_dokumen": "YYYY-MM-DD"
  }},
  "body_entities": {{
    "intent": "Follow-up | Initiative | Reporting",
    "referensi_utama": [
       {{ "nomor": "str", "pengirim": "str", "tanggal": "str", "perihal": "str" }}
    ],
    "objek_kerja": {{
      "tipe": "Permendagri | Kepmen | Inpres | PKS | MOU",
      "judul_objek": "str",
      "status_saat_ini": "str (e.g. Draft/Net/Konsep)"
    }},
    "konteks_teknis": {{
       "fiscal": ["DIPA", "RAB", "TA 2026"],
       "pasal_rujukan": ["str"],
       "unit_terkait": ["str"]
    }},
    "riwayat_koordinasi": [
       {{ "kegiatan": "str", "tanggal": "str", "media": "str (e.g. Zoom)" }}
    ],
    "instruksi_akhir": {{
       "tipe_aksi": "Harmonisasi | Paraf | Tanda Tangan | Arahan",
       "deskripsi": "str"
    }}
  }},
  "footer_annotations": {{ 
    "signer_name": "str", 
    "signer_nip": "str"
  }}
}}

Return ONLY valid JSON.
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

def main():
    parser = argparse.ArgumentParser(description="Advanced Document Parser v3.0")
    parser.add_argument("source")
    parser.add_argument("--out", default=".")
    args = parser.parse_args()

    source, out_dir = Path(args.source), Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    logger.info(f"Vision Stage (Google): {source.name}")
    try:
        gvision = GoogleVisionOCR()
        raw_text = gvision.process(str(source))["text"]
    except Exception as e:
        logger.error(f"Vision failed: {e}")
        return

    logger.info(f"Semantic Stage (Groq): {os.getenv('GROQ_MODEL')}")
    try:
        refiner = GroqRefiner()
        entities = refiner.refine(raw_text)
    except Exception as e:
        logger.error(f"Semantic failed: {e}")
        entities = {"error": str(e)}

    final_result = {
        "source": source.name,
        "processed_at": datetime.now().isoformat(),
        "raw_ocr_text": raw_text,
        "annotations": entities
    }

    json_path = out_dir / f"{source.stem}_parsed_v3.json"
    json_path.write_text(json.dumps(final_result, indent=2, ensure_ascii=False))
    logger.info(f"Saved: {json_path}")

if __name__ == "__main__":
    main()
