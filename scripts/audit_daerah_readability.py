#!/usr/bin/env python3
"""
scripts/audit_daerah_readability.py
-----------------------------------
Mendiagnosis kualitas tampilan manusia (human-readability) pada 18 berkas hasil ekstraksi daerah:
1. Deteksi artefak pipa OCR liar (|).
2. Deteksi teks matriks/tabel yang terpecah menjadi baris sempit vertikal.
3. Deteksi kebersihan metadata frontmatter (nomor surat, tanggal, perihal).
4. Status keberadaan tabel Markdown yang terstruktur.
"""

import os
import re
import glob
import json

TARGET_DIR = "/home/aseps/MCP/storage/reports/saran_masukan_daerah_extracted"

def parse_simple_frontmatter(fm_text):
    meta = {}
    for line in fm_text.splitlines():
        if ":" in line:
            parts = line.split(":", 1)
            k = parts[0].strip()
            v = parts[1].strip().strip('"').strip("'")
            meta[k] = v
    return meta

def audit_file(filepath):
    fname = os.path.basename(filepath)
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
        
    fm_match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", content, re.DOTALL)
    meta = {}
    body = content
    if fm_match:
        meta = parse_simple_frontmatter(fm_match.group(1))
        body = fm_match.group(2)
        
    lines = body.splitlines()
    
    # 1. Pipa OCR Liar (pipa di luar tabel markdown)
    wild_pipes = 0
    in_table = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("|") and stripped.endswith("|"):
            in_table = True
            continue
        else:
            in_table = False
            if "|" in line:
                wild_pipes += line.count("|")
                
    # 2. Cek tabel markdown
    table_count = sum(1 for line in lines if line.strip().startswith("|") and "---" in line)
    
    # 3. Cek baris sempit berturut-turut (gejala tabel terpecah vertikal)
    short_line_runs = 0
    consecutive_short = 0
    for line in lines:
        s = line.strip()
        if 1 <= len(s) <= 25 and not s.startswith(("#", "-", "*", "|", ">", "1", "2", "3", "4", "5", "6", "7", "8", "9")):
            consecutive_short += 1
            if consecutive_short > 5:
                short_line_runs += 1
        else:
            consecutive_short = 0
            
    # 4. Evaluasi Frontmatter
    no_surat = str(meta.get("nomor_surat", ""))
    fm_noisy = False
    if "Kepada" in no_surat or len(no_surat) > 50 or "/" in no_surat and len(no_surat.split()) > 6:
        fm_noisy = True
        
    return {
        "file": fname,
        "daerah": meta.get("asal_daerah", fname),
        "tingkat": meta.get("tingkat_daerah", "-"),
        "total_lines": len(lines),
        "wild_pipes": wild_pipes,
        "tables_found": table_count,
        "vertical_splits": short_line_runs,
        "frontmatter_noisy": fm_noisy,
        "nomor_surat": no_surat,
        "tanggal_surat": meta.get("tanggal_surat", "-")
    }

def main():
    files = sorted(glob.glob(os.path.join(TARGET_DIR, "*.md")))
    files = [f for f in files if not os.path.basename(f).startswith(("INDEX", "AUDIT", "manifest"))]
    
    print(f"Menganalisis keterbacaan manusia untuk {len(files)} berkas...\n")
    results = []
    for f in files:
        res = audit_file(f)
        results.append(res)
        
    print(f"{'No':<3} | {'Berkas':<45} | {'Pipa Liar':<10} | {'Tabel':<6} | {'Pecah Vertikal':<14} | {'Status Keterbacaan'}")
    print("-" * 105)
    for idx, r in enumerate(results, 1):
        status = "🟢 Bagus"
        if r["wild_pipes"] > 20 or r["vertical_splits"] > 10 or r["frontmatter_noisy"]:
            status = "🔴 Perlu Remediasi"
        elif r["wild_pipes"] > 0 or r["vertical_splits"] > 0:
            status = "🟡 Cukup (Bisa Ditingkatkan)"
            
        print(f"{idx:<3} | {r['file'][:45]:<45} | {r['wild_pipes']:<10} | {r['tables_found']:<6} | {r['vertical_splits']:<14} | {status}")
        
    out_json = os.path.join(TARGET_DIR, "audit_readability_pre.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"\nHasil audit disimpan ke: {out_json}")

if __name__ == "__main__":
    main()
