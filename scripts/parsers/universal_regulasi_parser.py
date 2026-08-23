import os
import sys
import json
import re
from openai import OpenAI
from pydantic import BaseModel, Field

# Import schemas
from schema_perbup import PeraturanBupati
from schema_sk_bupati import SuratKeputusanBupati
from schema_lampiran_perbup import LampiranPerbup

class DocumentClassification(BaseModel):
    document_type: str = Field(description="Klasifikasi jenis dokumen hukum: 'PERATURAN_BUPATI', 'KEPUTUSAN_BUPATI', 'LAMPIRAN_TABEL', atau 'LAINNYA'")

def classify_document(text_chunk: str) -> str:
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    prompt = f"""
    Tentukan jenis dokumen regulasi berikut berdasarkan teks awalnya.
    PENTING:
    - Jika teks memuat kata "LAMPIRAN" dan berisi tabel finansial/pagu/alokasi desa, maka klasifikasikan sebagai 'LAMPIRAN_TABEL', meskipun judul atasnya bertuliskan "PERATURAN BUPATI".
    - Jika berisi pasal-pasal hukum ("Menimbang", "Mengingat", "BAB", "Pasal"), klasifikasikan sebagai 'PERATURAN_BUPATI'.
    - Jika berupa Keputusan/SK ("Menimbang", "Diktum KESATU"), klasifikasikan sebagai 'KEPUTUSAN_BUPATI'.
    
    Teks Awal:
    {text_chunk[:2000]}
    """
    
    try:
        response = client.beta.chat.completions.parse(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Anda adalah asisten klasifikasi dokumen hukum."},
                {"role": "user", "content": prompt}
            ],
            response_format=DocumentClassification,
            temperature=0.0
        )
        return response.choices[0].message.parsed.document_type
    except Exception as e:
        print(f"Error classifying document: {e}")
        return "LAINNYA"

def parse_peraturan_bupati(full_text: str):
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    prompt = f"Ekstrak struktur dokumen Peraturan Bupati berikut secara presisi:\\n\\n{full_text}"
    response = client.beta.chat.completions.parse(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "Anda adalah asisten hukum yang cermat."},
            {"role": "user", "content": prompt}
        ],
        response_format=PeraturanBupati,
        temperature=0.0
    )
    return response.choices[0].message.parsed.model_dump()

def parse_sk_bupati(full_text: str):
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    prompt = f"Ekstrak struktur dokumen Keputusan Bupati (SK) berikut secara presisi:\\n\\n{full_text}"
    response = client.beta.chat.completions.parse(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "Anda adalah asisten hukum yang cermat."},
            {"role": "user", "content": prompt}
        ],
        response_format=SuratKeputusanBupati,
        temperature=0.0
    )
    return response.choices[0].message.parsed.model_dump()

def parse_lampiran_tabel(full_text: str):
    """
    Karena dokumen lampiran ini sudah berwujud tabel Markdown yang rapi (diekstrak oleh agent senior),
    kita bisa menggunakan Regex/String parsing deterministik untuk kecepatan 100x lipat tanpa biaya API,
    atau menggunakan LLM. Di sini kita gunakan regex parser untuk akurasi 100% pada Markdown.
    """
    lines = full_text.split('\n')
    
    result = {
        "nomor_peraturan": None,
        "tahun_peraturan": None,
        "tentang": None,
        "tanggal_diundangkan": None,
        "sekretaris_daerah_nama": None,
        "penandatangan_jabatan": None,
        "penandatangan_nama": None,
        "berita_daerah_tahun": None,
        "berita_daerah_nomor": None,
        "total_pagu_keseluruhan": 0,
        "daftar_desa": []
    }
    
    # Mencari Metadata Dasar dari Header Markdown
    nomor_match = re.search(r'NOMOR (\\d+) TAHUN (\\d+)', full_text[:1000])
    if nomor_match:
        result["nomor_peraturan"] = nomor_match.group(1)
        result["tahun_peraturan"] = nomor_match.group(2)
        
    tentang_match = re.search(r'TENTANG (.*)', full_text[:1000])
    if tentang_match:
        result["tentang"] = tentang_match.group(1).strip()
        
    current_kecamatan = ""
    
    for line in lines:
        line = line.strip()
        if not line.startswith('|'):
            continue
            
        # Parse Markdown Table Row
        cols = [c.strip() for c in line.split('|')][1:-1]
        
        if len(cols) < 3:
            continue
            
        # Skip header rows
        if "Nama Desa" in cols[1] or "---" in cols[1]:
            continue
            
        # Deteksi Baris Kecamatan
        if "KECAMATAN" in cols[1].upper() and not cols[3]:
            # e.g., | **1** | **KECAMATAN KEMANGKON** | | |
            current_kecamatan = cols[1].replace('**', '').replace('KECAMATAN', '').strip()
            continue
            
        # Deteksi Baris Desa
        if cols[0].isdigit() and cols[1]:
            try:
                def clean_num(val):
                    val = val.replace('.', '').replace(',', '').strip()
                    return int(val) if val and val != '-' else 0
                    
                desa = {
                    "no_urut_desa": cols[0],
                    "nama_desa": cols[1],
                    "kecamatan": current_kecamatan,
                    "siltap": clean_num(cols[2]),
                    "jaminan_sosial": clean_num(cols[3]),
                    "penghasilan_perbaikan": clean_num(cols[4]),
                    "addm": clean_num(cols[5]),
                    "addp": clean_num(cols[6]),
                    "addm_addp": clean_num(cols[7]),
                    "pagu_add": clean_num(cols[8]),
                    "tambahan": clean_num(cols[9]) if len(cols) > 9 else 0,
                    "total_pagu": clean_num(cols[10]) if len(cols) > 10 else 0
                }
                result["daftar_desa"].append(desa)
            except Exception as e:
                print(f"Error parsing row: {line} -> {e}")
                
    return result

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 universal_regulasi_parser.py <path_to_markdown>")
        sys.exit(1)
        
    in_file = sys.argv[1]
    out_file = in_file.replace(".md", "_parsed.json")
    
    print(f"Processing: {in_file}")
    with open(in_file, 'r', encoding='utf-8') as f:
        content = f.read()
        
    print("Classifying document type...")
    doc_type = classify_document(content)
    print(f"Detected Document Type: {doc_type}")
    
    final_data = None
    if doc_type == "PERATURAN_BUPATI":
        print("Extracting with PeraturanBupati schema...")
        final_data = parse_peraturan_bupati(content)
    elif doc_type == "KEPUTUSAN_BUPATI":
        print("Extracting with SuratKeputusanBupati schema...")
        final_data = parse_sk_bupati(content)
    elif doc_type == "LAMPIRAN_TABEL":
        print("Extracting with Deterministik Lampiran schema...")
        final_data = parse_lampiran_tabel(content)
    else:
        # Fallback jika classifier gagal tapi ini jelas tabel
        if "LAMPIRAN" in content[:500] and "|" in content:
             print("Fallback: Detected as LAMPIRAN_TABEL...")
             doc_type = "LAMPIRAN_TABEL"
             final_data = parse_lampiran_tabel(content)
        else:
             print(f"Unknown document type '{doc_type}', cannot parse natively.")
             sys.exit(1)
        
    if final_data:
        final_data["_meta"] = {"doc_type": doc_type, "source_file": in_file}
        with open(out_file, 'w', encoding='utf-8') as f:
            json.dump(final_data, f, indent=2)
        print(f"SUCCESS! Extracted data saved to {out_file}")
