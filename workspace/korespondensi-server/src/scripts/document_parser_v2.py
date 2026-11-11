#!/usr/bin/env python3
"""
Advanced Document Parser v2.4 - Full Annotation Schema
==========================================================
Granular document annotation and extraction as per user requirements.
"""

import sys
import re
import json
import argparse
import logging
from pathlib import Path
from datetime import datetime

import cv2
import numpy as np

# docTR imports
from doctr.io import DocumentFile
from doctr.models import ocr_predictor

# Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("parser_v2")

class LayoutSegmenter:
    def __init__(self, page_dimensions, ocr_result):
        self.H, self.W = page_dimensions
        self.words = self._flatten_words(ocr_result)
        
    def _flatten_words(self, ocr_result):
        words = []
        export = ocr_result.export()
        for page in export.get("pages", []):
            for block in page.get("blocks", []):
                for line in block.get("lines", []):
                    for word in line.get("words", []):
                        geom = word["geometry"]
                        words.append({
                            "text": word.get("value", ""),
                            "conf": word.get("confidence", 0.0),
                            "box": [
                                int(geom[0][0] * self.W),
                                int(geom[0][1] * self.H),
                                int(geom[1][0] * self.W),
                                int(geom[1][1] * self.H)
                            ]
                        })
        return words

    def _get_bbox(self, word_list):
        if not word_list: return None
        x0 = min(w["box"][0] for w in word_list)
        y0 = min(w["box"][1] for w in word_list)
        x1 = max(w["box"][2] for w in word_list)
        y1 = max(w["box"][3] for w in word_list)
        return [x0, y0, x1, y1]

    def get_layout(self) -> dict:
        raw_zones = {
            "Header": [],
            "Meta": [],
            "Body": [],
            "Footer": []
        }
        for w in self.words:
            y_mid = (w["box"][1] + w["box"][3]) / 2
            if y_mid < self.H * 0.15: raw_zones["Header"].append(w)
            elif self.H * 0.15 <= y_mid < self.H * 0.40: raw_zones["Meta"].append(w)
            elif self.H * 0.40 <= y_mid < self.H * 0.80: raw_zones["Body"].append(w)
            else: raw_zones["Footer"].append(w)

        layout = {}
        for zone, words in raw_zones.items():
            sorted_words = sorted(words, key=lambda x: (x["box"][1], x["box"][0]))
            layout[zone] = {
                "text": " ".join(w["text"] for w in sorted_words),
                "words": words,
                "bbox": self._get_bbox(words)
            }
        return layout

class EntityExtractor:
    def __init__(self, layout: dict):
        self.layout = layout

    def extract(self) -> dict:
        header = self.layout["Header"]["text"]
        meta = self.layout["Meta"]["text"]
        body = self.layout["Body"]["text"]
        footer = self.layout["Footer"]["text"]

        # 1. Metadata Dokumen (Global)
        global_meta = {
            "judul_dokumen": self._extract_regex(meta, r"(?:Hal|Perihal)\s*[:\.\s]*([^;]{5,})"),
            "tanggal_dokumen": self._extract_date(meta),
            "nomor_dokumen": self._extract_nomor(meta),
            "instansi": self._extract_instansi(header)
        }

        # 2. Anotasi Struktur Header
        header_annot = {
            "header_logo": "Detected" if self.layout["Header"]["bbox"] else "Not Found",
            "header_address": self._extract_regex(header, r"Jalan\s+([A-Za-z\s]+\d+)"),
            "header_contact": self._extract_regex(header, r"(Telp|Telepon|Faksimile|Laman)\s*[:\.\s]*([^,]+)")
        }

        # 3. Anotasi Atribut Nota Dinas
        nd_attr = {
            "nd_dari": self._extract_regex(meta, r"Dari\s*[:\.\s]*([^;]+)"),
            "nd_tujuan": self._extract_regex(meta, r"Yth\.\s*([^;]+)"),
            "nd_sifat": self._extract_regex(meta, r"Sifat\s*[:\.\s]*(\w+)"),
            "nd_lampiran": self._extract_regex(meta, r"Lampiran\s*[:\.\s]*([^;]+)"),
            "nd_hal": global_meta["judul_dokumen"]
        }

        # 4. Anotasi Entitas Isi (Body)
        body_annot = {
            "ref_surat_masuk": self._extract_regex(body, r"(?:surat|Nomor)\s+([0-9./-]+|[^;]{10,})"),
            "content_item_1": self._extract_regex(body, r"Rancangan\s+([A-Za-z\s]+tentang\s+[A-Z\s]+)"),
            "content_status": "Telah dilakukan proses pembahasan" if "pembahasan" in body.lower() else "Unknown",
            "content_action": "Permohonan tanda tangan" if "tangan" in body.lower() else "Unknown"
        }

        # 5. Anotasi Tanda Tangan (Footer)
        footer_annot = {
            "signer_role": self._extract_regex(footer, r"([A-Z][a-z]+\s+[A-Z][a-z]+\s+Ahli\s+Madya)"),
            "signer_name": self._extract_name(footer),
            "signer_rank": self._extract_regex(footer, r"(Pembina\s+Tk\.\s+I\s+\(IV/b\))"),
            "signer_nip": self._extract_regex(footer, r"NIP\.?[\s:]*(\d[\d\s]+)")
        }

        return {
            "metadata_global": global_meta,
            "header_analysis": header_annot,
            "nd_attributes": nd_attr,
            "body_entities": body_annot,
            "footer_annotations": footer_annot
        }

    def _extract_date(self, text):
        m = re.search(r"(\d{1,2}\s+[A-Za-z]+\s+\d{4})", text)
        return m.group(1) if m else "Not Found"

    def _extract_nomor(self, text):
        m = re.search(r"(\d{2,3}\.[0-9./-]+|[\d\w.-]+/PUU/[\d\w.-]+)", text)
        return m.group(1) if m else "Not Found"

    def _extract_instansi(self, text):
        m = re.search(r"(KEMENTERIAN|DIREKTORAT|BIRO|BAGIAN)\s+[A-Z\s]+", text.upper())
        return m.group(0).strip() if m else "Not Found"

    def _extract_name(self, text):
        # Specific search for names like Lady Diana
        m = re.search(r"([A-Z][a-z]+\s+[A-Z][a-z]+\s+[A-Z][a-z]+,?\s+[A-Z]{2})", text)
        return m.group(1) if m else "Not Found"

    def _extract_regex(self, text, pattern):
        m = re.search(pattern, text, re.IGNORECASE)
        return m.group(1).strip() if m else "Not Found"

def main():
    parser = argparse.ArgumentParser(description="Advanced Document Parser v2.4")
    parser.add_argument("source")
    parser.add_argument("--out", default=".")
    args = parser.parse_args()

    source, out_dir = Path(args.source), Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    predictor = ocr_predictor(pretrained=True)
    if source.suffix.lower() == ".pdf": doc = DocumentFile.from_pdf(str(source))
    else: doc = DocumentFile.from_images(str(source))

    result = predictor(doc)
    img = cv2.imread(str(source))
    if img is None: return

    output_pages = []
    for i, page in enumerate(result.pages):
        segmenter = LayoutSegmenter(page.dimensions, result)
        layout = segmenter.get_layout()
        extractor = EntityExtractor(layout)
        
        output_pages.append({
            "page": i + 1,
            "annotations": extractor.extract()
        })

    json_path = out_dir / f"{source.stem}_parsed_v2.json"
    json_path.write_text(json.dumps({"source": source.name, "pages": output_pages}, indent=2, ensure_ascii=False))
    logger.info(f"Parsed data saved to: {json_path}")

if __name__ == "__main__":
    main()
