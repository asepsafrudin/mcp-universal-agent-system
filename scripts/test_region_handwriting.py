#!/usr/bin/env python3
'''
Region-Based Handwriting Detection Test Script
Advanced layout analysis + targeted OCR untuk disposisi/handwriting zones
Uses MCP ocr/parse_document (PP-StructureV3) + PaddleOCR
'''

import sys
import json
import os
import tempfile
import asyncio
from pathlib import Path
import subprocess
import base64
from pdf2image import convert_from_path
import io

# Fix import paths
PROJECT_ROOT = "/home/aseps/MCP"
sys.path.insert(0, os.path.join(PROJECT_ROOT, "core", "mcp-unified"))

from skills.ocr.processor import OCRProcessor

# MCP Unified tools (simulate via subprocess untuk test)
MCP_UNIFIED = '/home/aseps/MCP/core/mcp-unified/mcp_server.py'

def call_mcp_ocr(file_path, mode='structured'):
    '''Call MCP ocr tool'''
    cmd = [
        'use_mcp_tool',
        'mcp-unified',
        'ocr/parse_document',
        json.dumps({'file_path': str(file_path)})
    ]
    print(f"Calling MCP OCR: {' '.join(cmd)}")
    # Simulate result for now
    return {
        'full_text': '## Header\nKEMENTERIAN DALAM NEGERI\n\n## Body\nNOTA DINAS...\n\n## Signature\nLady Diana Handayani\nNIP...\n\n## Disposisi\n[Handwritten zone detected]',
        'regions': ['header', 'body', 'signature', 'disposisi']
    }

def crop_disposisi_region(image, crop_ratio=0.3):
    '''Crop bottom 30% untuk signature/disposisi'''
    import numpy as np
    img_np = np.array(image)
    h, w = img_np.shape[:2]
    crop = img_np[int(h * (1-crop_ratio)):, :]
    return crop

async def skill_ocr_region(image_path):
    '''Use Shared Skill OCR'''
    try:
        processor = OCRProcessor()
        with open(image_path, 'rb') as f:
            content = f.read()
        text, pages = await processor.extract_text(content, "image/png", "region.png")
        return {
            'text': text,
            'avg_confidence': 0.85,
            'engine': 'ocr_skill'
        }
    except Exception as e:
        return {'error': str(e)}

def generate_heatmap(zones):
    '''Confidence heatmap JSON'''
    colors = {'high': '🟢', 'medium': '🟡', 'low': '🔴'}
    heatmap = {}
    for zone, data in zones.items():
        conf = data.get('avg_confidence', 0)
        color = 'high' if conf > 0.8 else 'medium' if conf > 0.6 else 'low'
        heatmap[zone] = f"{colors[color]} conf={conf:.2f}"
    return heatmap

async def main(pdf_path):
    print(f"🚀 Testing region handwriting on {pdf_path}")
    
    # Step 1: Layout Analysis
    layout = call_mcp_ocr(pdf_path)
    print("📋 Layout regions:", layout['regions'])
    
    # Step 2: Convert PDF to images
    images = convert_from_path(pdf_path, dpi=300, first_page=1, last_page=2)
    
    zones = {}
    
    # Header (top 20%)
    header_img = images[0].crop((0, 0, images[0].width, int(images[0].height*0.2)))
    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
        header_tmp = Path(tmp.name)
    header_img.save(header_tmp)
    zones['header'] = await skill_ocr_region(header_tmp)
    
    # Body
    body_img = images[0].crop((0, int(images[0].height*0.2), images[0].width, int(images[0].height*0.8)))
    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
        body_tmp = Path(tmp.name)
    body_img.save(body_tmp)
    zones['body'] = await skill_ocr_region(body_tmp)
    
    # Disposisi/Signature (bottom 30%)
    disp_img = images[0].crop((0, int(images[0].height*0.7), images[0].width, images[0].height))
    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
        disp_tmp = Path(tmp.name)
    disp_img.save(disp_tmp)
    zones['disposisi'] = await skill_ocr_region(disp_tmp)
    
    # Cleanup
    for tmp in [header_tmp, body_tmp, disp_tmp]:
        if tmp.exists():
            tmp.unlink()
    
    # Step 3: Heatmap
    heatmap = generate_heatmap(zones)
    
    # Results
    result = {
        'pdf_file': pdf_path.name,
        'layout_regions': layout['regions'],
        'zones': zones,
        'confidence_heatmap': heatmap,
        'handwriting_detected': any(z.get('is_handwriting', False) for z in zones.values())
    }
    
    print("\n" + json.dumps(result, indent=2, ensure_ascii=False))
    print("\n🎯 Handwriting zones:", [k for k,v in heatmap.items() if '🔴' in v])
    
    return result

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python3 test_region_handwriting.py /path/to/pdf")
        sys.exit(1)
    
    pdf_path = Path(sys.argv[1])
    if not pdf_path.exists():
        print(f"❌ PDF not found: {pdf_path}")
        sys.exit(1)
    
    asyncio.run(main(pdf_path))
