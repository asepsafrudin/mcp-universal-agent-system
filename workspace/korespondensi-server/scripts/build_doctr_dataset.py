#!/usr/bin/env python3
import os
import json
import base64
import cv2
import shutil
import numpy as np
import requests
import zipfile
from pathlib import Path
from dotenv import load_dotenv

# Konfigurasi path lokal
BASE_DIR = Path("/home/aseps/MCP/korespondensi-server")
TARGET_DIR = BASE_DIR / "dataset" / "doctr_finetune"
DET_IMG_DIR = TARGET_DIR / "detection" / "images"
REC_IMG_DIR = TARGET_DIR / "recognition" / "images"
ZIP_FILE = BASE_DIR / "doctr_finetune.zip"

def init_folders():
    """Bersihkan dan siapkan struktur folder docTR"""
    if TARGET_DIR.exists():
        shutil.rmtree(TARGET_DIR)
    DET_IMG_DIR.mkdir(parents=True, exist_ok=True)
    REC_IMG_DIR.mkdir(parents=True, exist_ok=True)

def fetch_data_from_supabase():
    """Menarik seluruh dataset anotasi YOLO dari Supabase"""
    load_dotenv(BASE_DIR.parent / ".env")
    url = os.environ.get("SUPABASE_YOLO_URL") + "/rest/v1/yolo_datasets?select=*"
    headers = {
        "apikey": os.environ.get("SUPABASE_YOLO_KEY"),
        "Authorization": f"Bearer {os.environ.get('SUPABASE_YOLO_KEY')}"
    }
    print("⏳ Menarik data dari Supabase (ini mungkin membutuhkan beberapa saat)...")
    response = requests.get(url, headers=headers)
    response.raise_for_status()
    return response.json()

def build_dataset():
    init_folders()
    data = fetch_data_from_supabase()
    print(f"📦 Ditemukan {len(data)} dokumen di Supabase.")
    
    det_labels = {}
    rec_labels = {}
    crop_counter = 0
    
    for row in data:
        filename = row.get("doc_name")
        if not filename:
            continue
            
        print(f"   Memproses {filename}...")
        # 1. Dekode gambar dari Base64
        b64_data = row.get("image_src", "")
        # Buang prefix data URI jika ada (misal: data:image/png;base64,)
        if "," in b64_data:
            b64_data = b64_data.split(",")[1]
            
        try:
            img_bytes = base64.b64decode(b64_data)
            nparr = np.frombuffer(img_bytes, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        except Exception as e:
            print(f"      ❌ Gagal mendekode base64 untuk {filename}: {e}")
            continue
        
        if img is None:
            print(f"      ❌ OpenCV gagal membaca gambar {filename}")
            continue
            
        # 2. Simpan gambar utuh untuk dataset Detection
        cv2.imwrite(str(DET_IMG_DIR / filename), img)
        height, width = img.shape[:2]
        
        polygons = []
        annotations = row.get("annotations", [])
        
        for idx, ann in enumerate(annotations):
            box = ann.get("box_2d") # Format YOLO Custom: [xmin, ymin, xmax, ymax]
            label = ann.get("label", "unknown")
            
            if not box or len(box) != 4:
                continue
                
            x_min, y_min, x_max, y_max = [int(v) for v in box]
            
            # Format poligon yang diminta docTR: [[x1,y1], [x2,y1], [x2,y2], [x1,y2]]
            polygon = [
                [x_min, y_min],
                [x_max, y_min],
                [x_max, y_max],
                [x_min, y_max]
            ]
            polygons.append(polygon)
            
            # 3. Potong area box untuk dataset Recognition (CRNN)
            y_start, y_end = max(0, y_min), min(height, y_max)
            x_start, x_end = max(0, x_min), min(width, x_max)
            
            crop_img = img[y_start:y_end, x_start:x_end]
            if crop_img.size > 0:
                crop_name = f"crop_{Path(filename).stem}_{idx:03d}.png"
                cv2.imwrite(str(REC_IMG_DIR / crop_name), crop_img)
                # Label untuk OCR recognition adalah label tata letaknya (misal: 'kop_surat')
                rec_labels[crop_name] = label
                crop_counter += 1
                
        # Simpan metada spasial per halaman dokumen
        det_labels[filename] = {
            "img_dimensions": [height, width],
            "polygons": polygons
        }
        
    # Tulis labels.json akhir
    with open(TARGET_DIR / "detection" / "labels.json", "w") as f:
        json.dump(det_labels, f, indent=2)
    with open(TARGET_DIR / "recognition" / "labels.json", "w") as f:
        json.dump(rec_labels, f, indent=2)
        
    print("\n⏳ Mengompres dataset menjadi zip...")
    # shutil.make_archive membuat target.zip
    shutil.make_archive(str(TARGET_DIR), 'zip', str(TARGET_DIR))
    zip_source = str(TARGET_DIR) + ".zip"
    
    if os.path.exists(ZIP_FILE):
        os.remove(ZIP_FILE)
    shutil.move(zip_source, ZIP_FILE)
    
    print(f"\n🎉 SELESAI! Dataset berhasil dibuat dan dikompres di:")
    print(f"   👉 {ZIP_FILE}")
    print(f"   - Dataset Deteksi: {len(det_labels)} halaman dokumen")
    print(f"   - Dataset Rekognisi: {crop_counter} potongan anotasi label")

if __name__ == "__main__":
    build_dataset()
