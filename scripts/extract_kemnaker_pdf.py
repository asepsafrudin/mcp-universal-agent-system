import fitz
import json
import os

pdf_path = '/home/aseps/MCP/storage/raw_documents/gdrive_data/Kementerian Ketenagakerjaan/Surat Penyampaian Usulan Tim dan Rekomendasi Perubahan UU Nomor 23 Tahun 2014.pdf'
doc = fitz.open(pdf_path)

results = {
    'total_pages': len(doc),
    'metadata': doc.metadata,
    'gdrive_url': 'https://drive.google.com/file/d/18UwGj666XA0-1FJjmN735ZRppQ1PVrJp/view?usp=drivesdk',
    'pages': []
}

for page_idx in range(len(doc)):
    page = doc[page_idx]
    
    # 1. Hyperlinks
    links = page.get_links()
    
    # 2. Text blocks
    text = page.get_text('text')
    
    # 3. Vector drawings
    drawings = page.get_drawings()
    
    # 4. Spans / font formatting
    text_page = page.get_text('dict')
    formatted_spans = []
    
    for block in text_page.get('blocks', []):
        if 'lines' in block:
            for line in block['lines']:
                for span in line.get('spans', []):
                    flags = span.get('flags', 0) # bit 0: superscript, bit 1: italic, bit 2: serif, bit 3: monospaced, bit 4: bold
                    is_bold = bool(flags & 2**4) or ('bold' in span.get('font', '').lower()) or ('black' in span.get('font', '').lower())
                    is_italic = bool(flags & 2**1) or ('italic' in span.get('font', '').lower()) or ('oblique' in span.get('font', '').lower())
                    color = span.get('color', 0)
                    
                    # Convert color int to RGB
                    r = (color >> 16) & 255
                    g = (color >> 8) & 255
                    b = color & 255
                    
                    stext = span.get('text', '').strip()
                    if stext and (is_bold or is_italic or (r > 150 and g < 100 and b < 100)):
                        formatted_spans.append({
                            'text': stext,
                            'bold': is_bold,
                            'italic': is_italic,
                            'color_rgb': [r, g, b],
                            'font': span.get('font', ''),
                            'size': span.get('size', 0),
                            'bbox': span.get('bbox', [])
                        })
                        
    results['pages'].append({
        'page_number': page_idx + 1,
        'links': links,
        'raw_text': text,
        'total_drawings': len(drawings),
        'formatted_spans_count': len(formatted_spans),
        'sample_formatted_spans': formatted_spans[:30]
    })

out_json = '/home/aseps/MCP/storage/reports/kemnaker_extracted_raw.json'
with open(out_json, 'w', encoding='utf-8') as f:
    json.dump(results, f, indent=2, ensure_ascii=False)

print(f'Successfully extracted Kemnaker PDF ({len(doc)} pages) into {out_json}')
