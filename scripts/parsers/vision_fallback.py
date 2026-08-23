import os
import re
import cv2
import base64
import numpy as np
import fitz  # PyMuPDF
from groq import Groq

def call_groq_vision(image_bytes, api_key, model_name="qwen/qwen3.6-27B"):
    try:
        client = Groq(api_key=api_key)
        base64_image = base64.b64encode(image_bytes).decode('utf-8')
        
        response = client.chat.completions.create(
            model=model_name,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "What is the text in this cropped image? Reply with only the text exactly as it appears. If it is a stamp or signature, reply with '[STAMP]' or '[SIGNATURE]'."},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_image}"
                            }
                        }
                    ]
                }
            ],
            temperature=0.1
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"Warning: Groq API call failed: {e}")
        return None

def verify_and_repair_context(pdf_path, text_context, api_key, threshold=0.8, is_yolo=False):
    """
    Parses the text context, finds lines with confidence < threshold,
    crops the image at the given bounding box, and calls Groq Vision to repair it.
    """
    if not api_key:
        print("No Groq API key provided. Skipping fallback.")
        return text_context

    try:
        doc = fitz.open(pdf_path)
    except Exception as e:
        print(f"Failed to open PDF for cropping: {e}")
        return text_context

    lines = text_context.split('\n')
    repaired_lines = []
    
    # Regex to match DocTR: [x1, y1, x2, y2, conf] Text
    doctr_pattern = re.compile(r'^\[([\d\.]+),\s*([\d\.]+),\s*([\d\.]+),\s*([\d\.]+),\s*([\d\.]+)\]\s*(.*)$')
    # Regex to match YOLO: - Halaman X: `[x1, y1, x2, y2]` - label (conf: conf)
    yolo_pattern = re.compile(r'^\-\s*Halaman\s*(\d+):\s*`\[([\d\.]+),\s*([\d\.]+),\s*([\d\.]+),\s*([\d\.]+)\]`\s*\-\s*([a-zA-Z_]+)\s*\(conf:\s*([\d\.]+)\)')

    for line in lines:
        if not line.strip():
            repaired_lines.append(line)
            continue
            
        if is_yolo:
            match = yolo_pattern.match(line)
            if match:
                page_num = int(match.group(1)) - 1
                x1, y1, x2, y2 = float(match.group(2)), float(match.group(3)), float(match.group(4)), float(match.group(5))
                label = match.group(6)
                conf = float(match.group(7))
                
                if conf < threshold:
                    print(f"[YOLO Fallback] Low confidence ({conf}) for {label}. Requesting Vision AI...")
                    # YOLO gives normalized coords (0-1)
                    page = doc.load_page(page_num)
                    pix = page.get_pixmap(dpi=150)
                    h, w = pix.h, pix.w
                    
                    px1, py1 = int(x1 * w), int(y1 * h)
                    px2, py2 = int(x2 * w), int(y2 * h)
                    
                    img_array = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)
                    crop = img_array[py1:py2, px1:px2]
                    
                    if crop.size > 0:
                        success, encoded_image = cv2.imencode('.jpg', crop)
                        if success:
                            repaired_text = call_groq_vision(encoded_image.tobytes(), api_key)
                            if repaired_text:
                                print(f"Vision AI returned: {repaired_text}")
                                line = f"- Halaman {page_num+1}: `[{x1:.3f}, {y1:.3f}, {x2:.3f}, {y2:.3f}]` - {label} (verified: {repaired_text})"
            repaired_lines.append(line)
            
    # If not is_yolo, we process DocTR with page tracking
    if not is_yolo:
        page_idx = 0
        repaired_lines = []
        for line in lines:
            if "--- Page Break ---" in line:
                page_idx += 1
                repaired_lines.append(line)
                continue
                
            match = doctr_pattern.match(line)
            if match:
                x1, y1, x2, y2 = float(match.group(1)), float(match.group(2)), float(match.group(3)), float(match.group(4))
                conf = float(match.group(5))
                text = match.group(6)
                
                if conf < threshold:
                    print(f"[DocTR Fallback] Low confidence ({conf}) for text: '{text}'. Requesting Vision AI...")
                    try:
                        page = doc.load_page(min(page_idx, len(doc)-1))
                        pix = page.get_pixmap(dpi=150)
                        h, w = pix.h, pix.w
                        
                        px1, py1 = int(x1 * w), int(y1 * h)
                        px2, py2 = int(x2 * w), int(y2 * h)
                        
                        img_array = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)
                        crop = img_array[max(0, py1):min(h, py2), max(0, px1):min(w, px2)]
                        
                        if crop.size > 0:
                            success, encoded_image = cv2.imencode('.jpg', crop)
                            if success:
                                repaired_text = call_groq_vision(encoded_image.tobytes(), api_key)
                                if repaired_text:
                                    print(f"Vision AI returned: {repaired_text}")
                                    text = repaired_text
                    except Exception as e:
                        print(f"Error cropping page {page_idx}: {e}")
                
                # Reconstruct line without conf score to keep it clean for Gemini
                repaired_lines.append(f"[{x1:.3f}, {y1:.3f}, {x2:.3f}, {y2:.3f}] {text}")
            else:
                repaired_lines.append(line)

    return "\n".join(repaired_lines)
