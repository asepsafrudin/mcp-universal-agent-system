import os
import sys
import json
from openai import OpenAI
from pydantic import ValidationError

# Import schema
from schema_lampiran_perbup import LampiranPerbup

def parse_lampiran_chunk(chunk_text: str, last_kecamatan: str = ""):
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    
    prompt = f"""
    Anda adalah asisten ekstraktor data untuk dokumen Lampiran Peraturan Bupati (Pagu Tahunan ADD).
    Tugas Anda adalah mengekstrak data dari teks OCR berikut ke dalam struktur JSON yang ditentukan.
    
    PERATURAN PENTING:
    1. HIERARKI KECAMATAN-DESA: Perhatikan baik-baik. Baris yang isinya HANYA nama (misal "KEMANGKON") tanpa data uang adalah nama KECAMATAN. Baris di bawahnya yang memiliki nomor urut dan data nominal adalah nama DESA (misal "1 KEDUNGBENDA").
    2. Isi field `kecamatan` pada setiap desa dengan nama Kecamatan induknya.
    3. Halaman sebelumnya melaporkan bahwa Kecamatan terakhir yang sedang diproses adalah: '{last_kecamatan}'. 
       Gunakan '{last_kecamatan}' ini sebagai nama `kecamatan` untuk desa-desa di halaman ini, KECUALI jika Anda menemukan judul KECAMATAN baru di teks ini.
    4. Hilangkan semua titik pada angka nominal (misal 307.350.000 menjadi 307350000).
    5. ANTI-HALUSINASI: Jika teks ini sama sekali bukan tabel alokasi dana desa (misalnya cuma narasi kosong, form kosong, atau pasal-pasal hukum), KEMBALIKAN daftar_desa: [] !!! Jangan pernah mengarang desa bernama "Desa A".
    
    Teks OCR Halaman Ini:
    {chunk_text}
    """
    
    try:
        response = client.beta.chat.completions.parse(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Anda adalah asisten auditor keuangan desa yang presisi. Anda patuh pada struktur tabel."},
                {"role": "user", "content": prompt}
            ],
            response_format=LampiranPerbup,
            temperature=0.0
        )
        
        parsed_data = response.choices[0].message.parsed
        return parsed_data
        
    except Exception as e:
        print(f"Error calling OpenAI API: {e}")
        return None

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 ai_lampiran_perbup_parser.py <path_to_doctr_markdown>")
        sys.exit(1)
        
    in_file = sys.argv[1]
    out_file = in_file.replace(".md", "_chunked_parsed.json")
    
    with open(in_file, 'r', encoding='utf-8') as f:
        content = f.read()
        
    pages = content.split("--- Page Break ---")
    print(f"File contains {len(pages)} pages. Starting chunked processing...")
    
    final_result = {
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
    
    last_kecamatan_state = ""
    
    for idx, page_text in enumerate(pages):
        page_text = page_text.strip()
        if not page_text:
            continue
            
        print(f"Processing Page {idx + 1}/{len(pages)} (Length: {len(page_text)} chars, Last Kecamatan: '{last_kecamatan_state}')")
        
        parsed_page = parse_lampiran_chunk(page_text, last_kecamatan_state)
        if parsed_page:
            # Update global metadata if found (usually found on the first or last pages)
            if parsed_page.nomor_peraturan:
                final_result["nomor_peraturan"] = parsed_page.nomor_peraturan
            if parsed_page.tahun_peraturan:
                final_result["tahun_peraturan"] = parsed_page.tahun_peraturan
            if parsed_page.tentang:
                final_result["tentang"] = parsed_page.tentang
            if parsed_page.tanggal_diundangkan:
                final_result["tanggal_diundangkan"] = parsed_page.tanggal_diundangkan
            if parsed_page.sekretaris_daerah_nama:
                final_result["sekretaris_daerah_nama"] = parsed_page.sekretaris_daerah_nama
            if parsed_page.penandatangan_jabatan:
                final_result["penandatangan_jabatan"] = parsed_page.penandatangan_jabatan
            if parsed_page.penandatangan_nama:
                final_result["penandatangan_nama"] = parsed_page.penandatangan_nama
            if parsed_page.berita_daerah_tahun:
                final_result["berita_daerah_tahun"] = parsed_page.berita_daerah_tahun
            if parsed_page.berita_daerah_nomor:
                final_result["berita_daerah_nomor"] = parsed_page.berita_daerah_nomor
            if parsed_page.total_pagu_keseluruhan and parsed_page.total_pagu_keseluruhan > 0:
                final_result["total_pagu_keseluruhan"] = parsed_page.total_pagu_keseluruhan
                
            # Aggregate villages
            if len(parsed_page.daftar_desa) > 0:
                final_result["daftar_desa"].extend([v.model_dump() for v in parsed_page.daftar_desa])
                # Update the state of last_kecamatan
                last_kecamatan_state = parsed_page.daftar_desa[-1].kecamatan
                print(f"  -> Extracted {len(parsed_page.daftar_desa)} villages. New state: '{last_kecamatan_state}'")
            else:
                print("  -> Anti-Halusinasi: No table found on this page.")
        else:
            print("  -> Parsing failed for this page.")
            
    # Save Final JSON
    with open(out_file, 'w', encoding='utf-8') as f:
        json.dump(final_result, f, indent=2)
        
    print(f"\\nSUCCESS! Extracted a total of {len(final_result['daftar_desa'])} villages.")
    print(f"Final data saved to: {out_file}")
