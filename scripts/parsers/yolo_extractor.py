import fitz  # PyMuPDF
from ultralytics import YOLO
import numpy as np

YOLO_MODEL_PATH = '/home/aseps/MCP/storage/models/yolo11/best.pt'

def extract_yolo_signatures(pdf_path):
    print(f"Loading YOLO model from {YOLO_MODEL_PATH}...")
    try:
        model = YOLO(YOLO_MODEL_PATH)
    except Exception as e:
        print(f"Error loading YOLO model: {e}")
        return ""

    doc = fitz.open(pdf_path)
    output_lines = ["\n## Hasil Deteksi YOLO11 (Autentifikasi)\n"]
    
    found_any = False
    for page_num in range(len(doc)):
        page = doc.load_page(page_num)
        
        # Convert page to an image
        pix = page.get_pixmap(dpi=150)
        img_array = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)
        
        # Run inference
        results = model(img_array, verbose=False)
        
        page_h, page_w = pix.h, pix.w
        
        for r in results:
            boxes = r.boxes
            for box in boxes:
                # bounding box in absolute pixels (xyxy)
                x1, y1, x2, y2 = box.xyxy[0]
                conf = float(box.conf[0])
                cls = int(box.cls[0])
                cls_name = model.names[cls]
                
                # We only care about signatures and stamps
                if cls_name in ['wet_signature', 'stamp_official']:
                    # Normalize bounding box (0.0 to 1.0)
                    nx1 = float(x1) / page_w
                    ny1 = float(y1) / page_h
                    nx2 = float(x2) / page_w
                    ny2 = float(y2) / page_h
                    
                    found_any = True
                    output_lines.append(
                        f"- Halaman {page_num + 1}: `[{nx1:.3f}, {ny1:.3f}, {nx2:.3f}, {ny2:.3f}]` - {cls_name} (conf: {conf:.2f})"
                    )
    
    if not found_any:
        output_lines.append("- Tidak ada stempel atau tanda tangan yang terdeteksi.")
        
    return "\n".join(output_lines)

if __name__ == '__main__':
    # Test script
    import sys
    pdf = sys.argv[1] if len(sys.argv) > 1 else '/home/aseps/MCP/workspace/SIP-DADES/storage/raw/regulasi/ADD 2026 1-1.pdf'
    res = extract_yolo_signatures(pdf)
    print(res)
