from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse
import os
import shutil
import tempfile
import torch
from doctr.io import DocumentFile
from doctr.models import ocr_predictor, db_resnet50, crnn_vgg16_bn

import numpy as np

app = FastAPI(title="Mindee docTR Microservice")

def convert_numpy(obj):
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, dict):
        return {k: convert_numpy(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_numpy(v) for v in obj]
    elif isinstance(obj, np.generic):
        return obj.item()
    return obj

predictor = None

@app.on_event("startup")
async def startup_event():
    global predictor
    print("Loading docTR model into memory...")
    
    device = torch.device("cpu") # Paksa CPU untuk kompatibilitas
    
    # Path ke model weights (akan dimigrasi dari Bangda_PUU)
    det_model_path = "/home/aseps/MCP/mcp-data/models/doctr/detection/db_resnet50.pt"
    reco_model_path = "/home/aseps/MCP/mcp-data/models/doctr/recognition/crnn_vgg16_bn.pt"
    
    if False: # os.path.exists(det_model_path) and os.path.exists(reco_model_path):
        print(f"Loading custom weights from local disk...")
        det_model = db_resnet50(pretrained=False, pretrained_backbone=False)
        det_model.load_state_dict(torch.load(det_model_path, map_location=device, weights_only=True))
        
        reco_model = crnn_vgg16_bn(pretrained=False, pretrained_backbone=False)
        reco_model.load_state_dict(torch.load(reco_model_path, map_location=device, weights_only=True))
        
        predictor = ocr_predictor(det_arch=det_model, reco_arch=reco_model, assume_straight_pages=False)
    else:
        print("Using official pretrained weights from docTR...")
        predictor = ocr_predictor(det_arch='db_resnet50', reco_arch='crnn_vgg16_bn', pretrained=True, assume_straight_pages=False)
        
    print("docTR model loaded successfully!")

@app.post("/extract")
async def extract_document(file: UploadFile = File(...)):
    if predictor is None:
        raise HTTPException(status_code=500, detail="Model not loaded yet.")
        
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ['.pdf', '.jpg', '.jpeg', '.png']:
        raise HTTPException(status_code=400, detail="Unsupported file format")
        
    # Simpan file sementara
    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = tmp.name
        
    try:
        # Load dokumen ke docTR
        if ext == '.pdf':
            doc = DocumentFile.from_pdf(tmp_path)
        else:
            doc = DocumentFile.from_images(tmp_path)
            
        # Prediksi
        result = predictor(doc)
        
        # Ekstraksi Layout Blocks
        export = result.export()
        full_text = []
        for page in export.get('pages', []):
            page_text = []
            for block in page.get('blocks', []):
                block_text = []
                for line in block.get('lines', []):
                    line_text = " ".join(word['value'] for word in line.get('words', []))
                    block_text.append(line_text)
                page_text.append("\\n".join(block_text))
            full_text.append("\\n\\n".join(page_text))
            
        extracted_string = "\\n\\n--- Page Break ---\\n\\n".join(full_text)
        
        return JSONResponse({
            "success": True,
            "filename": file.filename,
            "text": extracted_string,
            "raw_export": convert_numpy(export)
        })
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OCR Processing failed: {str(e)}")
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
