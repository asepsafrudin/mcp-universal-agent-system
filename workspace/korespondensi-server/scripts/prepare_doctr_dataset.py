#!/usr/bin/env python3
"""
docTR Dataset Preparator
========================================================================
Converts standard layout annotations to Mindee docTR native formats
for both Detection (DBNet) and Recognition (CRNN) model fine-tuning.
"""

import os
import cv2
import json
import shutil
import logging
from pathlib import Path

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("doctr_dataset_preparator")

# Source directories
BASE_DIR = Path("/home/aseps/MCP/korespondensi-server")
TRAIN_DATA_DIR = BASE_DIR / "training_data"
IMAGES_SRC_DIR = TRAIN_DATA_DIR / "images"
ANNOTATIONS_SRC_DIR = TRAIN_DATA_DIR / "annotations"

# Target directories for docTR fine-tuning
TARGET_DIR = BASE_DIR / "dataset" / "doctr_finetune"
DET_IMG_DIR = TARGET_DIR / "detection" / "images"
REC_IMG_DIR = TARGET_DIR / "recognition" / "images"

def init_folders():
    """Create clean target directories."""
    if TARGET_DIR.exists():
        logger.info(f"Target directory {TARGET_DIR} exists. Cleaning it first...")
        shutil.rmtree(TARGET_DIR)
    
    DET_IMG_DIR.mkdir(parents=True, exist_ok=True)
    REC_IMG_DIR.mkdir(parents=True, exist_ok=True)
    logger.info("✅ Target directories initialized successfully.")

def convert_bbox_to_polygon(bbox):
    """Convert [x, y, w, h] to [[x1, y1], [x2, y1], [x2, y2], [x1, y2]] polygon vertices."""
    x, y, w, h = bbox
    return [
        [int(x), int(y)],          # Top-left
        [int(x + w), int(y)],      # Top-right
        [int(x + w), int(y + h)],  # Bottom-right
        [int(x), int(y + h)]       # Bottom-left
    ]

def prepare_datasets():
    init_folders()
    
    detection_labels = {}
    recognition_labels = {}
    
    crop_counter = 0
    full_pages_processed = 0
    crop_pages_processed = 0
    
    annotation_files = list(ANNOTATIONS_SRC_DIR.glob("*.json"))
    logger.info(f"🔍 Found {len(annotation_files)} annotation files to process.")
    
    for ann_path in annotation_files:
        try:
            with open(ann_path, "r") as f:
                data = json.load(f)
                
            source_file = data.get("source_file")
            if not source_file:
                logger.warning(f"Skipping {ann_path.name} - No source_file defined.")
                continue
                
            img_path = IMAGES_SRC_DIR / source_file
            if not img_path.exists():
                logger.warning(f"Skipping {ann_path.name} - Image file {source_file} not found in {IMAGES_SRC_DIR}.")
                continue
                
            # Load image dimensions using CV2
            img = cv2.imread(str(img_path))
            if img is None:
                logger.warning(f"Skipping {ann_path.name} - Failed to load image using CV2.")
                continue
                
            height, width = img.shape[:2]
            annotations = data.get("annotations", [])
            
            # Decide if this is a cropped word annotation (e.g. 0001.png) or a full page
            # Full pages typically have multiple annotations or represent full page coordinates
            is_word_crop = len(annotations) == 1 and source_file.replace(".png", "").isdigit()
            
            if is_word_crop:
                # 1. Processing pre-cropped label images (e.g. 0001.png)
                target_filename = f"label_{source_file}"
                shutil.copy(img_path, REC_IMG_DIR / target_filename)
                
                # The text transcription is the annotated text
                text_label = annotations[0].get("text", "").strip()
                if text_label:
                    recognition_labels[target_filename] = text_label
                    crop_pages_processed += 1
            else:
                # 2. Processing full document pages (e.g., PUU31032026_0001_p1.png)
                # Copy full image to detection images
                shutil.copy(img_path, DET_IMG_DIR / source_file)
                
                polygons = []
                for idx, ann in enumerate(annotations):
                    bbox = ann.get("bbox")
                    text_label = ann.get("text", "").strip()
                    
                    if not bbox or len(bbox) != 4:
                        continue
                        
                    # Add to detection polygons list
                    polygons.append(convert_bbox_to_polygon(bbox))
                    
                    # Generate dynamic recognition crop for this word/line block
                    if text_label:
                        x, y, w, h = [int(v) for v in bbox]
                        # Safe bounding box cropping
                        x_start, x_end = max(0, x), min(width, x + w)
                        y_start, y_end = max(0, y), min(height, y + h)
                        
                        crop_img = img[y_start:y_end, x_start:x_end]
                        if crop_img.size > 0:
                            crop_name = f"crop_{ann_path.stem}_{idx:03d}.png"
                            cv2.imwrite(str(REC_IMG_DIR / crop_name), crop_img)
                            recognition_labels[crop_name] = text_label
                            crop_counter += 1
                            
                # Save to detection mapping
                detection_labels[source_file] = {
                    "img_dimensions": [height, width],
                    "polygons": polygons
                }
                full_pages_processed += 1
                
        except Exception as e:
            logger.error(f"Error processing {ann_path.name}: {e}")
            
    # Write detection labels JSON
    det_labels_path = TARGET_DIR / "detection" / "labels.json"
    with open(det_labels_path, "w") as f:
        json.dump(detection_labels, f, indent=2)
        
    # Write recognition labels JSON
    rec_labels_path = TARGET_DIR / "recognition" / "labels.json"
    with open(rec_labels_path, "w") as f:
        json.dump(recognition_labels, f, indent=2)
        
    logger.info("\n🎉 docTR Dataset Preparation Complete!")
    logger.info(f"   - Processed {full_pages_processed} Full Pages for Text Detection.")
    logger.info(f"   - Processed {crop_pages_processed} Pre-cropped Word Images.")
    logger.info(f"   - Dynamically Sliced {crop_counter} New Word Crops from Full Pages for Text Recognition.")
    logger.info(f"   - Detection labels saved to: {det_labels_path}")
    logger.info(f"   - Recognition labels saved to: {rec_labels_path}")

if __name__ == "__main__":
    prepare_datasets()
