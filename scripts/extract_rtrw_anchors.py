#!/usr/bin/env python3
"""
Ekstraksi teks dan tabel dari berkas evaluasi RTRW Jateng & DIY
menjadi format Markdown dan JSON Ground Truth terstruktur.
"""
import os
import sys
import json
import re
from pathlib import Path
import zipfile
import xml.etree.ElementTree as ET

DATA_DIR = Path("/home/aseps/MCP/storage/admin_data/eval_anchors/domain_representative/rtrw_evaluasi")

def extract_text_from_docx(docx_path):
    """Ekstraksi teks dari file docx tanpa ketergantungan wajib pada python-docx."""
    try:
        import docx
        doc = docx.Document(docx_path)
        full_text = []
        for para in doc.paragraphs:
            if para.text.strip():
                full_text.append(para.text)
        for table in doc.tables:
            full_text.append("\n--- TABEL EVALUASI ---")
            for row in table.rows:
                row_cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
                # Filter duplikat cell jika ada merge
                dedup = []
                for c in row_cells:
                    if not dedup or c != dedup[-1]:
                        dedup.append(c)
                full_text.append(" | ".join(dedup))
        return "\n\n".join(full_text)
    except Exception as e:
        # Fallback via zipfile & word/document.xml
        try:
            with zipfile.ZipFile(docx_path) as z:
                xml_content = z.read("word/document.xml")
            tree = ET.fromstring(xml_content)
            namespaces = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
            paragraphs = []
            for p in tree.iterfind('.//w:p', namespaces):
                texts = [node.text for node in p.iterfind('.//w:t', namespaces) if node.text]
                if texts:
                    paragraphs.append("".join(texts))
            return "\n\n".join(paragraphs)
        except Exception as e2:
            return f"Error extracting DOCX: {e2}"

def extract_text_from_pdf(pdf_path):
    """Ekstraksi teks dari PDF menggunakan PyMuPDF / pypdf."""
    try:
        import fitz  # PyMuPDF
        doc = fitz.open(pdf_path)
        pages = []
        for i, page in enumerate(doc):
            t = page.get_text()
            if t.strip():
                pages.append(f"<!-- Halaman {i+1} -->\n" + t)
        return "\n\n".join(pages)
    except Exception:
        try:
            import pypdf
            reader = pypdf.PdfReader(pdf_path)
            pages = []
            for i, page in enumerate(reader.pages):
                t = page.extract_text() or ""
                if t.strip():
                    pages.append(f"<!-- Halaman {i+1} -->\n" + t)
            return "\n\n".join(pages)
        except Exception as e:
            return f"Error extracting PDF: {e}"

def parse_and_process():
    if not DATA_DIR.exists():
        print(f"Directory {DATA_DIR} does not exist.")
        return
        
    files = list(DATA_DIR.glob("*"))
    print(f"Ditemukan {len(files)} file di {DATA_DIR}:")
    for f in sorted(files):
        print(f"  - {f.name} ({f.stat().st_size} bytes)")
        
    extracted_summary = {}
    
    for f in files:
        if f.suffix.lower() == '.docx':
            print(f"\n📖 Mengekstrak DOCX: {f.name}...")
            text = extract_text_from_docx(f)
            md_path = f.with_suffix('.md')
            with open(md_path, 'w', encoding='utf-8') as out:
                out.write(f"# Ekstraksi: {f.name}\n\n{text}")
            extracted_summary[f.name] = {
                'md_path': str(md_path),
                'length': len(text),
                'preview': text[:300]
            }
        elif f.suffix.lower() == '.pdf':
            # Jika ada docx untuk file yang sama, prioritaskan docx karena tabelnya lebih presisi
            docx_equivalent = f.with_suffix('.docx')
            if not docx_equivalent.exists():
                print(f"\n📄 Mengekstrak PDF: {f.name}...")
                text = extract_text_from_pdf(f)
                md_path = f.with_suffix('.md')
                with open(md_path, 'w', encoding='utf-8') as out:
                    out.write(f"# Ekstraksi: {f.name}\n\n{text}")
                extracted_summary[f.name] = {
                    'md_path': str(md_path),
                    'length': len(text),
                    'preview': text[:300]
                }
    
    summary_file = DATA_DIR / "extracted_manifest.json"
    with open(summary_file, 'w', encoding='utf-8') as sf:
        json.dump(extracted_summary, sf, indent=2, ensure_ascii=False)
        
    print(f"\n✅ Ekstraksi selesai! Manifest disimpan di: {summary_file}")

if __name__ == "__main__":
    parse_and_process()
