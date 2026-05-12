#!/usr/bin/env python3
import json
import sys
from pathlib import Path
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

def set_font(run, name='Arial', size=11, bold=False):
    run.font.name = name
    run.font.size = Pt(size)
    run.font.bold = bold

def get_box_height(box):
    vertices = box.get('vertices', [])
    if len(vertices) < 4:
        return 0
    # Average height
    h1 = abs(vertices[3].get('y', 0) - vertices[0].get('y', 0))
    h2 = abs(vertices[2].get('y', 0) - vertices[1].get('y', 0))
    return (h1 + h2) / 2

def get_box_width(box):
    vertices = box.get('vertices', [])
    if len(vertices) < 4:
        return 0
    w1 = abs(vertices[1].get('x', 0) - vertices[0].get('x', 0))
    w2 = abs(vertices[2].get('x', 0) - vertices[3].get('x', 0))
    return (w1 + w2) / 2

def get_box_left(box):
    vertices = box.get('vertices', [])
    if not vertices:
        return 0
    return min(v.get('x', 0) for v in vertices)

def get_box_top(box):
    vertices = box.get('vertices', [])
    if not vertices:
        return 0
    return min(v.get('y', 0) for v in vertices)

def process_page(doc, page_data):
    # Sort blocks by vertical position
    blocks = page_data.get('blocks', [])
    blocks.sort(key=lambda b: get_box_top(b['boundingBox']))
    
    # Simple row-based grouping
    rows = []
    current_row = []
    last_y = -1
    threshold = 15 # pixels tolerance for same line
    
    for block in blocks:
        top = get_box_top(block['boundingBox'])
        if last_y == -1 or abs(top - last_y) < threshold:
            current_row.append(block)
        else:
            rows.append(sorted(current_row, key=lambda b: get_box_left(b['boundingBox'])))
            current_row = [block]
        last_y = top
    if current_row:
        rows.append(sorted(current_row, key=lambda b: get_box_left(b['boundingBox'])))
        
    for row in rows:
        if len(row) == 1:
            block = row[0]
            para_text = ""
            for p in block.get('paragraphs', []):
                for w in p.get('words', []):
                    for s in w.get('symbols', []):
                        para_text += s.get('text', '')
                        if s.get('property', {}).get('detectedBreak', {}).get('type') == 'SPACE':
                            para_text += " "
                para_text += "\n"
            
            p = doc.add_paragraph()
            left = get_box_left(block['boundingBox'])
            
            # Estimate alignment/indentation
            if left > 500: # Right side
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            elif left > 200: # Indented
                p.paragraph_format.left_indent = Inches(left / 1000 * 6.5)
            
            run = p.add_run(para_text.strip())
            
            # Estimate font size from block height
            height = get_box_height(block['boundingBox'])
            size = max(8, min(24, height * 0.4)) # Heuristic scaling
            set_font(run, size=size)
            
            # Detect bold (if block height is significantly larger than normal)
            if height > 35:
                run.bold = True
                
        else:
            # Multi-column row (likely a form field or table row)
            table = doc.add_table(rows=1, cols=len(row))
            table.autofit = True
            for i, block in enumerate(row):
                cell = table.cell(0, i)
                cell_text = ""
                for p in block.get('paragraphs', []):
                    for w in p.get('words', []):
                        for s in w.get('symbols', []):
                            cell_text += s.get('text', '')
                            if s.get('property', {}).get('detectedBreak', {}).get('type') == 'SPACE':
                                cell_text += " "
                
                cell.text = cell_text.strip()
                # Set font for cell
                for para in cell.paragraphs:
                    for run in para.runs:
                        height = get_box_height(block['boundingBox'])
                        size = max(8, min(14, height * 0.4))
                        set_font(run, size=size)
            
            # Make table borders invisible for "layout" tables
            # (unless it's a real table like in CV - but for now keep it simple)
            pass 

def convert_json_to_docx(json_path, output_path):
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    doc = Document()
    
    # Set default styles
    style = doc.styles['Normal']
    font = style.font
    font.name = 'Arial'
    font.size = Pt(11)
    
    for i, resp in enumerate(data.get('full_responses', [])):
        if i > 0:
            doc.add_page_break()
        
        # Each response can have multiple pages (but Vision usually returns 1 per image)
        for page in resp.get('fullTextAnnotation', {}).get('pages', []):
            process_page(doc, page)
            
    doc.save(output_path)
    print(f"✅ Document successfully reconstructed at {output_path}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python formulir_to_docx_v4.py <json_path> <output_docx>")
        sys.exit(1)
    
    convert_json_to_docx(sys.argv[1], sys.argv[2])
