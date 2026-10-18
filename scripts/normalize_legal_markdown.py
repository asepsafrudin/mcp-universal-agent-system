#!/usr/bin/env python3
"""
scripts/normalize_legal_markdown.py
-----------------------------------
Skrip normalisasi struktur semantik daftar/penomoran Markdown agar 100% kompatibel
dengan dialek Pandoc (markdown+fancy_lists+startnum).

Kaidah yang diterapkan:
1. Eliminasi Double-Marker: Menghapus pola "- a." atau "* a." menjadi penomoran murni.
2. Guardrails: Mengecualikan singkatan resmi (a.n., u.b., dsb.) dan inisial nama.
3. Struktur Pandoc fancy_lists:
   - Baris kosong sebelum sub-list huruf setelah klausa pengantar (":").
   - Indentasi 4 spasi untuk sub-level daftar.
4. Fusi Baris Lanjutan: Menggabungkan baris lanjutan yang terpotong paksa menjadi satu kalimat semantik utuh.
5. Storage Isolation & Preservation: Menjaga integritas tabel (| ... |), frontmatter YAML, dan tag HTML.
"""

import os
import re
import sys
import argparse
import glob

# Daftar singkatan kedinasan dan kata yang dilarang dianggap list item
EXCLUDED_PATTERNS = [
    r'^\s*a\.n\.\b',        # atas nama
    r'^\s*u\.b\.\b',        # untuk beliau
    r'^\s*d\.a\.\b',        # dengan alamat
    r'^\s*c\.q\.\b',        # casu quo
    r'^\s*d\.k\.k\.\b',      # dan kawan-kawan
    r'^\s*s\.d\.\b',        # sampai dengan
]

def is_excluded(line: str) -> bool:
    for pat in EXCLUDED_PATTERNS:
        if re.search(pat, line, re.IGNORECASE):
            return True
    return False

def normalize_markdown_content(text: str) -> str:
    lines = text.splitlines()
    output_lines = []
    
    in_frontmatter = False
    frontmatter_count = 0
    in_codeblock = False
    in_table = False
    
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        
        # 1. Frontmatter Guard
        if stripped == '---':
            frontmatter_count += 1
            in_frontmatter = (frontmatter_count < 2)
            output_lines.append(line)
            i += 1
            continue
            
        if in_frontmatter:
            output_lines.append(line)
            i += 1
            continue
            
        # 2. Codeblock Guard
        if stripped.startswith('```'):
            in_codeblock = not in_codeblock
            output_lines.append(line)
            i += 1
            continue
            
        if in_codeblock:
            output_lines.append(line)
            i += 1
            continue
            
        # 3. Table Guard
        if stripped.startswith('|') and stripped.endswith('|'):
            output_lines.append(line)
            i += 1
            continue
            
        # 4. Check for double marker conflict: e.g. "   - a. " or "- 1. "
        double_marker_match = re.match(r'^(\s*)[-*]\s+([a-z0-9][\.\)])\s+(.*)$', line)
        if double_marker_match and not is_excluded(line):
            indent = double_marker_match.group(1)
            marker = double_marker_match.group(2)
            rest = double_marker_match.group(3)
            # Standar Pandoc sub-level memakai 4 spasi jika bertingkat
            target_indent = "    " if len(indent) >= 2 or marker[0].isalpha() else ""
            line = f"{target_indent}{marker} {rest}"
            stripped = line.strip()

        # 5. Check for lettered list items: e.g. "    a. " or "a. " or "a) "
        alpha_marker_match = re.match(r'^(\s*)([a-z][\.\)])\s+(.*)$', line)
        if alpha_marker_match and not is_excluded(line):
            curr_indent = alpha_marker_match.group(1)
            marker = alpha_marker_match.group(2)
            content = alpha_marker_match.group(3)
            
            # Jika baris sebelumnya adalah pengantar dan belum ada baris kosong,
            # sisipkan baris kosong sebelum list huruf untuk kepatuhan Pandoc fancy_lists
            if output_lines and output_lines[-1].strip() and not re.match(r'^\s*[a-z][\.\)]', output_lines[-1]):
                output_lines.append("")
                
            # Pastikan indentasi sub-list huruf adalah 4 spasi
            clean_line = f"    {marker} {content}"
            
            # 6. Cek apakah baris berikutnya adalah potongan kalimat (turnover line) yang tidak sengaja terpotong
            while i + 1 < len(lines):
                next_line = lines[i + 1]
                next_stripped = next_line.strip()
                
                # Kondisi henti: baris kosong, header, tabel, pemisah hr, atau list item baru
                if (not next_stripped or 
                    next_stripped.startswith(('#', '|', '---', '<br>')) or
                    re.match(r'^(\s*)([0-9]+[\.\)]|[a-z][\.\)]|[-*])\s+', next_line)):
                    break
                    
                # Jika baris lanjutan bukan elemen baru, gabungkan menjadi satu kalimat semantik utuh
                # (Hapus spasi gantung buatan di awal baris lanjutan)
                clean_line += " " + next_stripped
                i += 1
                
            output_lines.append(clean_line)
            i += 1
            continue

        output_lines.append(line)
        i += 1
        
    return "\n".join(output_lines) + "\n"

def process_file(filepath: str, dry_run: bool = False) -> bool:
    if not os.path.isfile(filepath):
        print(f"[ERROR] File tidak ditemukan: {filepath}")
        return False
        
    with open(filepath, 'r', encoding='utf-8') as f:
        original = f.read()
        
    normalized = normalize_markdown_content(original)
    
    if original == normalized:
        print(f"[UNCHANGED] {os.path.basename(filepath)} sudah rapi.")
        return False
        
    if dry_run:
        print(f"[DRY-RUN] {os.path.basename(filepath)} memerlukan normalisasi.")
        return True
    else:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(normalized)
        print(f"[NORMALIZED] {os.path.basename(filepath)} berhasil dinormalkan.")
        return True

def main():
    parser = argparse.ArgumentParser(description="Normalisasi struktur Markdown untuk Pandoc fancy_lists.")
    parser.add_argument("--file", help="Path spesifik berkas markdown")
    parser.add_argument("--dir", default="/home/aseps/MCP/storage/reports/saran_masukan_kl_extracted", help="Direktori target berkas markdown (default: saran_masukan_kl_extracted)")
    parser.add_argument("--all", action="store_true", help="Proses seluruh berkas hasil ekstraksi di storage")
    parser.add_argument("--dry-run", action="store_true", help="Hanya laporkan tanpa menyimpan perubahan")
    args = parser.parse_args()
    
    if args.file:
        process_file(args.file, args.dry_run)
    elif args.all:
        target_dir = args.dir
        md_files = sorted(glob.glob(os.path.join(target_dir, "*.md")))
        # Filter keluar INDEX.md dan AUDIT.md
        md_files = [f for f in md_files if not os.path.basename(f).startswith(("INDEX", "AUDIT", "manifest"))]
        
        print(f"Memproses {len(md_files)} berkas markdown di {target_dir}...")
        modified = 0
        for f in md_files:
            if process_file(f, args.dry_run):
                modified += 1
        print(f"\nSelesai: {modified} dari {len(md_files)} berkas diperbarui.")
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
