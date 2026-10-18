#!/usr/bin/env python3
"""
scripts/render_legal_document.py
--------------------------------
Kompiler & Renderer Dokumen Hukum / Naskah Dinas dari Markdown ke Multi-Target:
1. DOCX (Word asli dengan penomoran berjenjang & hanging indent otomatis via template.docx + fix_docx_numbering.py)
2. HTML (Dokumen web responsif dengan legal.css)
3. PDF (Dokumen cetak resmi)

Penggunaan:
    python3 scripts/render_legal_document.py input.md [--format docx|html|pdf|all] [--output-dir storage/reports/rendered_kl]
"""

import os
import sys
import shutil
import argparse
import subprocess
import tempfile

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE_DIR = os.path.join(BASE_DIR, "config", "templates", "pandoc")
REFERENCE_DOCX = os.path.join(TEMPLATE_DIR, "template.docx")
BR_LUA = os.path.join(TEMPLATE_DIR, "br.lua")
TAB_LUA = os.path.join(TEMPLATE_DIR, "tab.lua")
LEGAL_CSS = os.path.join(TEMPLATE_DIR, "legal.css")
FIX_NUMBERING_PY = os.path.join(BASE_DIR, "scripts", "fix_docx_numbering.py")
DEFAULT_OUTPUT_DIR = os.path.join(BASE_DIR, "storage", "reports", "rendered_kl")

PANDOC_BIN = shutil.which("pandoc") or os.path.expanduser("~/.local/bin/pandoc")

def check_environment():
    if not os.path.isfile(PANDOC_BIN) and not shutil.which("pandoc"):
        raise RuntimeError(f"Pandoc binary tidak ditemukan. Pastikan pandoc terpasang di {PANDOC_BIN} atau PATH.")
    if not os.path.isfile(REFERENCE_DOCX):
        raise RuntimeError(f"Template DOCX tidak ditemukan di: {REFERENCE_DOCX}")

def render_docx(input_md: str, output_docx: str):
    check_environment()
    os.makedirs(os.path.dirname(output_docx), exist_ok=True)
    
    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tmp:
        temp_docx = tmp.name
        
    try:
        cmd = [
            PANDOC_BIN,
            input_md,
            "-f", "markdown+fancy_lists+startnum+bracketed_spans+fenced_divs+pipe_tables",
            f"--lua-filter={BR_LUA}",
            f"--lua-filter={TAB_LUA}",
            f"--reference-doc={REFERENCE_DOCX}",
            "-o", temp_docx
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"Pandoc error: {res.stderr}")
            
        # Pasca-proses fix_numbering.py untuk XML numbering
        cmd_fix = [sys.executable, FIX_NUMBERING_PY, temp_docx, output_docx]
        res_fix = subprocess.run(cmd_fix, capture_output=True, text=True)
        if res_fix.returncode != 0:
            raise RuntimeError(f"fix_docx_numbering error: {res_fix.stderr}")
            
        print(f"[SUCCESS: DOCX] -> {output_docx}")
    finally:
        if os.path.exists(temp_docx):
            os.remove(temp_docx)

def render_html(input_md: str, output_html: str):
    check_environment()
    os.makedirs(os.path.dirname(output_html), exist_ok=True)
    
    cmd = [
        PANDOC_BIN,
        input_md,
        "-f", "markdown+fancy_lists+startnum+bracketed_spans+fenced_divs+pipe_tables",
        "-s",
        f"--css={LEGAL_CSS}",
        "-o", output_html
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Pandoc HTML error: {res.stderr}")
    print(f"[SUCCESS: HTML] -> {output_html}")

def render_pdf(input_md: str, output_pdf: str):
    check_environment()
    os.makedirs(os.path.dirname(output_pdf), exist_ok=True)
    
    # Render via HTML intermediate lalu weasyprint jika ada
    weasyprint_bin = shutil.which("weasyprint")
    if weasyprint_bin:
        with tempfile.NamedTemporaryFile(suffix=".html", delete=False) as tmp:
            temp_html = tmp.name
        try:
            render_html(input_md, temp_html)
            res = subprocess.run([weasyprint_bin, temp_html, output_pdf], capture_output=True, text=True)
            if res.returncode != 0:
                raise RuntimeError(f"WeasyPrint error: {res.stderr}")
            print(f"[SUCCESS: PDF]  -> {output_pdf}")
        finally:
            if os.path.exists(temp_html):
                os.remove(temp_html)
    else:
        print("[SKIP: PDF] WeasyPrint belum terpasang di sistem. Menggunakan HTML sebagai representasi pratinjau web.")

def main():
    parser = argparse.ArgumentParser(description="Render dokumen legal Markdown ke DOCX, HTML, atau PDF.")
    parser.add_argument("input", help="Path berkas Markdown sumber (.md)")
    parser.add_argument("--format", choices=["docx", "html", "pdf", "all"], default="docx", help="Format target output (default: docx)")
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT_DIR, help=f"Direktori tujuan (default: {DEFAULT_OUTPUT_DIR})")
    
    args = parser.parse_args()
    
    if not os.path.isfile(args.input):
        print(f"[ERROR] Berkas tidak ditemukan: {args.input}")
        sys.exit(1)
        
    os.makedirs(args.output_dir, exist_ok=True)
    base_name = os.path.splitext(os.path.basename(args.input))[0]
    
    fmt = args.format.lower()
    
    if fmt in ["docx", "all"]:
        out_docx = os.path.join(args.output_dir, f"{base_name}.docx")
        render_docx(args.input, out_docx)
        
    if fmt in ["html", "all"]:
        out_html = os.path.join(args.output_dir, f"{base_name}.html")
        render_html(args.input, out_html)
        
    if fmt in ["pdf", "all"]:
        out_pdf = os.path.join(args.output_dir, f"{base_name}.pdf")
        render_pdf(args.input, out_pdf)

if __name__ == "__main__":
    main()
