#!/usr/bin/env python3
"""
Normalizer & Hierarchical Legal Parser untuk UU No. 23 Tahun 2014
- De-pagination: hapus catchwords (. . .), halaman gap, dan artefak PDF
- Word fix: perbaiki kata terpotong (hyphenation & broken spacing)
- Un-wrap: satukan baris kalimat yang terpotong kaku
- Hierarchical Structure: breakdown menjadi ayat, huruf, angka untuk rendering hanging indent
"""

import os
import json
import re

WORKSPACE_DIR = "/home/aseps/MCP"
JSON_INPUT_PATH = os.path.join(WORKSPACE_DIR, "storage/reports/uu23_2014_naskah_asli.json")
JSON_OUTPUT_PATH = os.path.join(WORKSPACE_DIR, "storage/reports/uu23_2014_naskah_asli.json")

COMMON_WORD_FIXES = {
    r'\bIndo\s+nesia\b': 'Indonesia',
    r'\bdae\s+rah\b': 'daerah',
    r'\bDae\s+rah\b': 'Daerah',
    r'\bPemerinta\s+h\b': 'Pemerintah',
    r'\bpemerinta\s+h\b': 'pemerintah',
    r'\bsebag\s+aimana\b': 'sebagaimana',
    r'\bpera\s+ngkat\b': 'perangkat',
    r'\bPera\s+ngkat\b': 'Perangkat',
    r'\bU\s+rusan\b': 'Urusan',
    r'\bu\s+rusan\b': 'urusan',
    r'\bke\s+wenangannya\b': 'kewenangannya',
    r'\bsi\s+stem\b': 'sistem',
    r'\bt\s+ugas\b': 'tugas',
    r'\bantar\s+-\s*Daerah\b': 'antar-Daerah',
    r'\bsat\s+u\b': 'satu',
    r'\bpri\s+nsip\b': 'prinsip',
    r'\bke\s+pentingan\b': 'kepentingan',
    r'\bpersone\s+l\b': 'personel',
    r'\bb\s+aik\b': 'baik',
    r'\byan\s+g\b': 'yang',
    r'\bdida\s+pat\b': 'didapat',
    r'\bP\s+usat\b': 'Pusat',
    r'\bp\s+usat\b': 'pusat',
    r'\bti\s+ngkat\b': 'tingkat',
    r'\bkabupa\s+ten\b': 'kabupaten',
    r'\bsinerg\s+i\b': 'sinergi',
    r'\bkemente\s+rian\b': 'kementerian',
    r'\bte\s+knis\b': 'teknis',
    r'\bhi\s+erarki\b': 'hierarki',
    r'\bhi\s+erarkis\b': 'hierarkis',
    r'\bPasa\s+l\b': 'Pasal',
    r'\bk\s+ementerian\b': 'kementerian',
    r'\bp\s+emerintahan\b': 'pemerintahan',
    r'\bP\s+emerintahan\b': 'Pemerintahan',
    r'\bpo\s+tensi\b': 'potensi',
    r'\bpeja\s+bat\b': 'pejabat',
    r'\bseper\s+ti\b': 'seperti',
    r'\baparat\s+ur\b': 'aparatur',
    r'\bmen\s+jadi\b': 'menjadi',
    r'\bmemperce\s+pat\b': 'mempercepat',
    r'\bBhi\s+nneka\b': 'Bhinneka',
    r'\bp\s+rovinsi\b': 'provinsi',
    r'\bPr\s+ovinsi\b': 'Provinsi',
    r'\bseluas\s+-\s*luasnya\b': 'seluas-luasnya',
    r'\br\s+encana\b': 'rencana',
    r'\bb\s+ertanggung\b': 'bertanggung',
    r'\bk\s+esatuan\b': 'kesatuan',
    r'\bwi\s+layah\b': 'wilayah',
    r'\bWi\s+layah\b': 'Wilayah',
    r'\bP\s+elayanan\b': 'Pelayanan',
    r'\bp\s+elayanan\b': 'pelayanan',
    r'\bketentu\s+an\b': 'ketentuan',
    r'\bpertimbang\s+an\b': 'pertimbangan',
    r'\bke\s+butuhan\b': 'kebutuhan',
}

def clean_pdf_artifacts(text: str) -> str:
    """Hapus catchwords (. . .), hyphenation di akhir baris, dan rapikan spasi."""
    if not text:
        return ""
    
    # 1. Hapus baris catchwords seperti: "(2) Daerah . . .", "4. Dewan . . .", "Pada . . .", "Mengingat . . ."
    text = re.sub(r'(?m)^\s*(?:\(\d+\)|\d+\.|\b[A-Za-z0-9/-]+)\s+.*?\.\s*\.\s*\.\s*$', '', text)
    text = re.sub(r'(?m)^\s*[A-Za-z0-9/-]+\s*\.\s*\.\s*\.\s*$', '', text)
    text = re.sub(r'(?m)^\s*\.\s*\.\s*\.\s*$', '', text)
    
    # 2. Perbaiki hyphenation di akhir baris: misal "pemerinta-\n han" -> "pemerintahan"
    text = re.sub(r'(\b[a-zA-Z]+)-\s*\n\s*([a-zA-Z]+\b)', r'\1\2', text)
    
    # 3. Terapkan pembersihan kata pecah (COMMON_WORD_FIXES)
    for pattern, replacement in COMMON_WORD_FIXES.items():
        text = re.sub(pattern, replacement, text)
        
    return text

def unwrap_legal_text(raw_text: str) -> str:
    """
    Gabungkan baris-baris terpotong dalam satu alinea tanpa merusak nomor ayat / butir.
    """
    cleaned = clean_pdf_artifacts(raw_text)
    lines = [l.strip() for l in cleaned.split('\n') if l.strip()]
    if not lines:
        return ""
    
    result_paragraphs = []
    current_para = []
    
    item_start_pattern = re.compile(
        r'^(?:\(\d+\)|\d+\.|\d+\)|[a-z]\.|[a-z]\)|BAB\s+[IVXLCDM]+|Bagian\s+|Paragraf\s+|Pasal\s+\d+|[A-Z\s]{4,}:)\s*'
    )
    
    for line in lines:
        if item_start_pattern.match(line):
            if current_para:
                result_paragraphs.append(" ".join(current_para))
                current_para = []
            current_para.append(line)
        else:
            if current_para:
                current_para.append(line)
            else:
                current_para.append(line)
                
    if current_para:
        result_paragraphs.append(" ".join(current_para))
        
    return "\n\n".join(result_paragraphs)

def parse_structured_blocks(cleaned_text: str) -> list:
    """
    Parse teks menjadi array terstruktur:
    - type: 'ayat' | 'butir_angka' | 'butir_huruf' | 'paragraf'
    - prefix: '(1)', '1.', 'a.', etc.
    - teks: konten
    - indent_level: 0, 1, 2
    """
    blocks = []
    paragraphs = [p.strip() for p in cleaned_text.split('\n\n') if p.strip()]
    
    for para in paragraphs:
        # 1. Cek Ayat: (1) Teks ayat...
        m_ayat = re.match(r'^(\(\d+\))\s+(.*)$', para, re.DOTALL)
        if m_ayat:
            blocks.append({
                "type": "ayat",
                "prefix": m_ayat.group(1),
                "teks": m_ayat.group(2).strip(),
                "indent_level": 0
            })
            continue
            
        # 2. Cek Butir Angka: 1. Pemerintah Pusat adalah...
        m_angka = re.match(r'^(\d+\.)\s+(.*)$', para, re.DOTALL)
        if m_angka:
            blocks.append({
                "type": "butir_angka",
                "prefix": m_angka.group(1),
                "teks": m_angka.group(2).strip(),
                "indent_level": 1
            })
            continue
            
        # 3. Cek Butir Huruf: a. norma standar...
        m_huruf = re.match(r'^([a-z]\.)\s+(.*)$', para, re.DOTALL)
        if m_huruf:
            blocks.append({
                "type": "butir_huruf",
                "prefix": m_huruf.group(1),
                "teks": m_huruf.group(2).strip(),
                "indent_level": 1
            })
            continue
            
        # 4. Paragraf umum
        blocks.append({
            "type": "paragraf",
            "prefix": "",
            "teks": para,
            "indent_level": 0
        })
        
    return blocks

def clean_penjelasan_text(penjelasan_raw: str) -> str:
    """Bersihkan penjelasan pasal demi pasal."""
    if not penjelasan_raw:
        return "Cukup jelas."
    cleaned = clean_pdf_artifacts(penjelasan_raw)
    lines = [l.strip() for l in cleaned.split('\n') if l.strip()]
    if not lines:
        return "Cukup jelas."
        
    paras = []
    curr = []
    for l in lines:
        if re.match(r'^(?:Ayat\s+\(\d+\)|Huruf\s+[a-z]|Angka\s+\d+|Cukup jelas\.)', l, re.I):
            if curr:
                paras.append(" ".join(curr))
                curr = []
            curr.append(l)
        else:
            if curr:
                curr.append(l)
            else:
                curr.append(l)
    if curr:
        paras.append(" ".join(curr))
    return "\n\n".join(paras)

def process_law_json():
    print(f"Membaca {JSON_INPUT_PATH}...")
    with open(JSON_INPUT_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    # Bersihkan Menimbang & Mengingat
    cleaned_menimbang = []
    for m in data.get("menimbang", []):
        cleaned_menimbang.append(unwrap_legal_text(m))
    data["menimbang"] = cleaned_menimbang
    
    cleaned_mengingat = []
    for m in data.get("mengingat", []):
        cleaned_mengingat.append(unwrap_legal_text(m))
    data["mengingat"] = cleaned_mengingat
    
    # Bersihkan Penjelasan Umum
    if data.get("penjelasan_umum"):
        data["penjelasan_umum"] = unwrap_legal_text(data["penjelasan_umum"])
        
    # Bersihkan seluruh Bab & Pasal
    total_pasal_processed = 0
    for bab in data.get("bab_list", []):
        pasal_list = bab.get("pasal_list", [])
        for p in pasal_list:
            raw_teks = p.get("teks_lengkap") or p.get("isi", "")
            clean_teks = unwrap_legal_text(raw_teks)
            clean_penjelasan = clean_penjelasan_text(p.get("penjelasan", "Cukup jelas."))
            structured_blocks = parse_structured_blocks(clean_teks)
            
            p["teks_lengkap"] = clean_teks
            p["isi"] = clean_teks
            p["penjelasan"] = clean_penjelasan
            p["structured_blocks"] = structured_blocks
            p["label"] = p.get("label") or f"Pasal {p.get('nomor')}"
            total_pasal_processed += 1
            
    print(f"Total pasal dibersihkan & distrukturisasi: {total_pasal_processed}")
    
    with open(JSON_OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        
    print(f"Selesai! Hasil disimpan ke: {JSON_OUTPUT_PATH}")

if __name__ == "__main__":
    process_law_json()
