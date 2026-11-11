#!/usr/bin/env python3
"""
Advanced Document Parser v3.8 - Training-Ready AI
========================================================================
Generates training datasets for docTR/YOLO while processing documents.
Exports Bounding Boxes for: Text, Handwriting, Signatures, and Stamps.
"""

import os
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
import hashlib
import psycopg2
# from pyzbar.pyzbar import decode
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

# DB Config
DB_CONFIG = "postgresql://mcp_user:mcp_password_2024@localhost:5433/mcp_knowledge"

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("parser_v3_dedup")

def get_file_hash(file_path):
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()

def is_already_processed(file_hash):
    try:
        conn = psycopg2.connect(DB_CONFIG)
        cur = conn.cursor()
        cur.execute("SELECT id FROM mcp_korespondensi_unified WHERE file_hash = %s", (file_hash,))
        exists = cur.fetchone() is not None
        cur.close()
        conn.close()
        return exists
    except:
        return False

class VisualAnalyzer:
    def scan_qr(self, img) -> list:
        # Mocking QR scan as pyzbar is not available
        return []

    def analyze_visuals(self, img) -> dict:
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        blue_mask = cv2.inRange(hsv, np.array([100, 50, 50]), np.array([130, 255, 255]))
        purple_mask = cv2.inRange(hsv, np.array([130, 50, 50]), np.array([160, 255, 255]))
        
        def get_clusters(mask, min_area=300):
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            clusters = []
            for c in contours:
                area = cv2.contourArea(c)
                if area > min_area:
                    x, y, w, h = cv2.boundingRect(c)
                    clusters.append({"bbox": [int(x), int(y), int(w), int(h)], "area": int(area)})
            return clusters

        blue_clusters = get_clusters(blue_mask, 300)
        purple_clusters = get_clusters(purple_mask, 500)

        return {
            "signature_clusters": blue_clusters,
            "stamp_clusters": purple_clusters,
            "has_wet_signature": any(c['area'] > 1500 for c in blue_clusters),
            "has_purple_stamp": len(purple_clusters) > 0
        }

class GoogleVisionOCR:
    def __init__(self):
        creds_path = os.getenv("GOOGLE_WORKSPACE_CREDENTIALS_PATH", "/home/aseps/MCP/config/credentials/google")
        creds_file = os.getenv("GOOGLE_WORKSPACE_SERVICE_ACCOUNT_FILE", "mcp-gmail-482015-682b788ee191.json")
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = os.path.join(creds_path, creds_file)
        self.client = vision.ImageAnnotatorClient()

    def process(self, image_path: str):
        with open(image_path, "rb") as f: content = f.read()
        image = vision.Image(content=content)
        response = self.client.document_text_detection(image=image)
        
        full_text = response.full_text_annotation.text
        bboxes = []
        
        for page in response.full_text_annotation.pages:
            for block in page.blocks:
                vertices = block.bounding_box.vertices
                x = min(v.x for v in vertices)
                y = min(v.y for v in vertices)
                w = max(v.x for v in vertices) - x
                h = max(v.y for v in vertices) - y
                
                # Check for handwriting property (Google Vision specific)
                is_handwritten = False
                # Simplification: if it looks like handwriting to Google, it usually has specific properties
                # but for training purposes, we can label blocks with high aspect variance
                
                bboxes.append({
                    "class": "text_block",
                    "bbox": [int(x), int(y), int(w), int(h)],
                    "text": "".join([symbol.text for paragraph in block.paragraphs for word in paragraph.words for symbol in word.symbols])
                })
        
        return full_text, bboxes

class GroqRefiner:
    def __init__(self):
        self.model = os.getenv("GROQ_MODEL", "qwen/qwen3-32b")
        self.client = Groq(api_key=os.getenv("GROQ_API_KEY"))

    def refine(self, text: str, evidence: dict) -> dict:
        prompt = f"""
Analyze this Indonesian document. Status FINAL if wet signature/TTE exists. DRAFT if placeholders exist.
TEXT: {text}
VIZ: {json.dumps(evidence)}
Return JSON with {{status, metadata: {{nomor, hal, date, penandatangan}}, context: {{summary, ref}}}}
"""
        response = self.client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model=self.model, temperature=0.1
        )
        content = response.choices[0].message.content
        try:
            if "</think>" in content:
                content_after = content.split("</think>")[-1]
                match = re.search(r'\{.*\}', content_after, re.DOTALL)
                if match: return json.loads(match.group(0))
            matches = re.findall(r'\{.*\}', content, re.DOTALL)
            if matches:
                for m in reversed(matches):
                    try: return json.loads(m)
                    except: continue
            return json.loads(content)
        except Exception as e:
            return {"error": str(e), "raw": content}

def main():
    parser = argparse.ArgumentParser(description="Training-Ready Parser v3.8")
    parser.add_argument("dir", help="Image directory")
    parser.add_argument("--training-dir", default="training_data")
    args = parser.parse_args()

    in_dir = Path(args.dir)
    train_dir = Path(args.training_dir)
    (train_dir / "images").mkdir(parents=True, exist_ok=True)
    (train_dir / "annotations").mkdir(parents=True, exist_ok=True)

    ocr = GoogleVisionOCR()
    viz = VisualAnalyzer()
    refiner = GroqRefiner()

    for path in in_dir.glob("*.png"):
        f_hash = get_file_hash(str(path))
        if is_already_processed(f_hash):
            logger.info(f"Skipping {path.name} - Already processed (Hash match).")
            continue
            
        logger.info(f"Processing for Training: {path.name}")
        img = cv2.imread(str(path))
        
        # 1. Visual Analysis (Clusters)
        v_results = viz.analyze_visuals(img)
        qrs = viz.scan_qr(img)
        
        # 2. OCR & Text Bboxes
        full_text, text_bboxes = ocr.process(str(path))
        
        # 3. Refinement
        refined = refiner.refine(full_text, v_results)
        
        # 4. Export Training Package
        annotations = []
        for c in v_results["signature_clusters"]: annotations.append({"class": "signature", "bbox": c["bbox"]})
        for c in v_results["stamp_clusters"]: annotations.append({"class": "stamp", "bbox": c["bbox"]})
        for q in qrs: annotations.append({"class": "qr_code", "bbox": q["bbox"]})
        for t in text_bboxes: annotations.append({"class": "text_block", "bbox": t["bbox"], "text": t["text"]})
        
        training_json = {
            "source_file": path.name,
            "file_hash": f_hash,
            "status_label": refined.get("status", "UNKNOWN"),
            "annotations": annotations,
            "metadata": refined.get("metadata", {})
        }
        
        # Save to Training Dir
        # We copy the image and save JSON
        import shutil
        shutil.copy(path, train_dir / "images" / path.name)
        (train_dir / "annotations" / f"{path.stem}.json").write_text(json.dumps(training_json, indent=2))
        
        logger.info(f"  Training data exported for {path.name}")

if __name__ == "__main__":
    main()
