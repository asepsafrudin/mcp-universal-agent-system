import os
import cv2
import numpy as np
import json
from datetime import datetime
import sys

# Add path to skills
sys.path.append("/home/aseps/MCP/core/mcp-unified/")
from skills.ocr.processor import OCRProcessor

class SignatureDatasetGenerator:
    def __init__(self, output_dir="/home/aseps/MCP/mcp-data/datasets/signatures/"):
        self.output_dir = output_dir
        self.processor = OCRProcessor()
        os.makedirs(self.output_dir, exist_ok=True)

    def process_document(self, img_path, signer_name="unknown", doc_id="unnamed"):
        """
        Process a document image, find signatures, crop them and save with improved naming.
        """
        if not os.path.exists(img_path):
            print(f"Error: {img_path} not found")
            return

        with open(img_path, "rb") as f:
            img_data = f.read()

        visuals = self.processor.analyze_visuals(img_data)
        bboxes = visuals.get("bboxes", [])

        if not bboxes:
            return

        nparr = np.frombuffer(img_data, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        # Active Learning Configuration
        CONFIDENCE_THRESHOLD_REVIEW = 0.65  # Objek dengan skor di bawah ini masuk folder review
        CONFIDENCE_THRESHOLD_IGNORE = 0.20  # Objek dengan skor di bawah ini diabaikan (noise)

        saved_files = []
        for i, item in enumerate(bboxes):
            label = item["label"]
            confidence = item.get("confidence", 0.5) # Default to 0.5 if not provided
            x, y, w, h = item["box"]
            
            # Filtering noise
            if confidence < CONFIDENCE_THRESHOLD_IGNORE:
                continue
            
            # Padding adjustment
            padding = 15
            h_img, w_img = img.shape[:2]
            y1, y2 = max(0, y - padding), min(h_img, y + h + padding)
            x1, x2 = max(0, x - padding), min(w_img, x + w + padding)
            crop = img[y1:y2, x1:x2]
            
            # Smart Folder Selection
            clean_signer = "".join([c if c.isalnum() else "_" for c in signer_name]).strip("_")
            
            # Map Label to Base Folder
            label_map = {
                "logo": "logo_instansi",
                "paraf": "paraf_koordinasi",
                "notes": "handwritten_notes",
                "checkbox": "checkbox_mark",
                "qr": "qr_code",
                "stamp": "stamp_utama",
                "signature": "wet_signature"
            }
            
            base_folder = "unknown"
            for key, folder in label_map.items():
                if key in label.lower():
                    base_folder = folder
                    break
            
            # Active Learning: Separate Review Folder
            if confidence < CONFIDENCE_THRESHOLD_REVIEW:
                target_dir = os.path.join(self.output_dir, base_folder, "needs_review")
            else:
                target_dir = os.path.join(self.output_dir, base_folder, "verified_auto")
            
            os.makedirs(target_dir, exist_ok=True)

            timestamp = datetime.now().strftime("%Y%m%d")
            # Improved Filename: {Label}_{Conf}_{Signer}_{DocID}_{Timestamp}
            conf_str = f"{int(confidence*100)}"
            filename = f"{label}_c{conf_str}_{clean_signer}_{doc_id}_{timestamp}_{i}.png"
            filepath = os.path.join(target_dir, filename)
            
            cv2.imwrite(filepath, crop)
            saved_files.append(filepath)
            print(f"✅ Saved ({'REVIEW' if confidence < CONFIDENCE_THRESHOLD_REVIEW else 'AUTO'}): {filename}")

        return saved_files

if __name__ == "__main__":
    # Test on one of the existing images if available
    # Usage: python signature_dataset_generator.py <path_to_img> <signer_name>
    if len(sys.argv) > 1:
        img_path = sys.argv[1]
        name = sys.argv[2] if len(sys.argv) > 2 else "unknown"
        generator = SignatureDatasetGenerator()
        generator.process_document(img_path, name)
    else:
        print("Usage: python signature_dataset_generator.py <path_to_img> <signer_name>")
