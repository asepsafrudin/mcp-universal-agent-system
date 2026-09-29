import os
import json
from openai import OpenAI
from pydantic import BaseModel, Field
from schema_kepbup import KeputusanBupati

def parse_kepbup_with_openai(md_path: str, out_json_path: str):
    try:
        from dotenv import load_dotenv
        load_env()
        
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            print("OPENAI_API_KEY not found in .env")
            return
            
        client = OpenAI(api_key=api_key)
    except Exception as e:
        print(f"Failed to initialize OpenAI Client: {e}")
        return

    if not os.path.exists(md_path):
        print(f"Error: File not found {md_path}")
        return
        
    with open(md_path, 'r', encoding='utf-8') as f:
        md_text = f.read()
        
    print(f"Loaded Markdown file: {md_path} ({len(md_text)} chars)")
    
    print("Running YOLO extraction...")
    import subprocess
    yolo_result = ""
    try:
        pdf_path = md_path.replace('_doctr_bbox_conf.md', '.pdf').replace('_doctr_bbox.md', '.pdf').replace('/processed/', '/raw/')
        yolo_proc = subprocess.run(
            ['/home/aseps/MCP/.venv/bin/python3', '/home/aseps/MCP/scripts/parsers/yolo_extractor.py', pdf_path],
            capture_output=True, text=True, check=True
        )
        yolo_result = yolo_proc.stdout
    except Exception as e:
        print(f"Warning: YOLO extraction failed: {e}")
        yolo_result = "- YOLO Extraction failed or skipped."

    print("Running Vision Fallback verification...")
    import sys
    sys.path.insert(0, '/home/aseps/MCP/scripts/parsers')
    from vision_fallback import verify_and_repair_context
    
    groq_api_key = os.getenv('GROQ_API_KEY')
    yolo_result = verify_and_repair_context(pdf_path, yolo_result, groq_api_key, threshold=0.8, is_yolo=True)
    md_text = verify_and_repair_context(pdf_path, md_text, groq_api_key, threshold=0.8, is_yolo=False)

    # Chunking
    pages = md_text.split("--- Page Break ---")
    chunk_size = 3
    chunks = ["\n--- Page Break ---\n".join(pages[i:i + chunk_size]) for i in range(0, len(pages), chunk_size)]
    
    print(f"Total pages: {len(pages)}. Split into {len(chunks)} chunks.")
    
    all_kegiatan = []
    final_json = None

    for idx, chunk_text in enumerate(chunks):
        print(f"Processing chunk {idx + 1}/{len(chunks)} ({len(chunk_text)} chars)...")
        prompt = f"""
        Anda adalah asisten AI ahli dalam mengekstrak data dari dokumen teks hasil OCR yang tidak beraturan.
        Berikut adalah teks Markdown dari BAGIAN {idx + 1} Keputusan Bupati (Kepbup) tentang Alokasi Bantuan Keuangan Khusus.
        Ekstrak data tersebut ke dalam format JSON yang terstruktur sesuai dengan skema yang diminta.
        
        PERHATIAN KHUSUS (AUTENTIFIKASI Yolo11 & Vision AI):
        Di bawah ini terdapat laporan deteksi dari model YOLO (Object Detection) dan hasil verifikasi Vision AI untuk area stempel dan tanda tangan.
        Gunakan data tersebut untuk menentukan status autentikasi surat (jika area tanda tangan/stempel ada di bagian ini):
        1. Jika YOLO mendeteksi `wet_signature` ATAU terdapat indikasi tanda tangan pada teks verifikasi, atur `is_signed` menjadi true.
        2. Jika YOLO mendeteksi `stamp_official` ATAU terdapat teks instansi melingkar/stempel, atur `is_stamped` menjadi true.

        {yolo_result}
        
        PERHATIAN KHUSUS:
        Pastikan Anda mengekstrak informasi pengantar hukum seperti Judul Keputusan, Nomor, Tentang, konsideran (Menimbang, Mengingat), dan Diktum (jika ada di bagian ini).
        
        PERHATIAN KHUSUS (BOUNDING BOX):
        Setiap baris teks diawali dengan koordinat bounding box [x_min, y_min, x_max, y_max].
        Gunakan koordinat dari elemen utama (misal nama kegiatan atau jumlah) sebagai bbox untuk record kegiatan tersebut.
        
        Teks OCR (Bagian {idx + 1}):
        {chunk_text}
        """
        
        try:
            completion = client.beta.chat.completions.parse(
                model="gpt-4o-mini",
                messages=[
                    {"role": "user", "content": prompt}
                ],
                response_format=KeputusanBupati,
                temperature=0.1
            )
            
            parsed_data = completion.choices[0].message.content
            try:
                parsed_chunk = json.loads(parsed_data)
                if final_json is None:
                    final_json = parsed_chunk
                else:
                    # Merge data
                    final_json['is_signed'] = final_json.get('is_signed', False) or parsed_chunk.get('is_signed', False)
                    final_json['is_stamped'] = final_json.get('is_stamped', False) or parsed_chunk.get('is_stamped', False)
                    
                    fields_to_merge = ['judul_keputusan', 'nomor_keputusan', 'tentang', 'konsideran_menimbang', 'konsideran_mengingat', 'diktum_memutuskan', 'tanggal_ditetapkan', 'tempat_ditetapkan', 'penandatangan_nama']
                    for field in fields_to_merge:
                        if not final_json.get(field) and parsed_chunk.get(field):
                            final_json[field] = parsed_chunk.get(field)
                
                if 'daftar_kegiatan' in parsed_chunk and parsed_chunk['daftar_kegiatan']:
                    all_kegiatan.extend(parsed_chunk['daftar_kegiatan'])
                    
                print(f"Chunk {idx + 1} success: Extracted {len(parsed_chunk.get('daftar_kegiatan', []))} kegiatan.")
            except json.JSONDecodeError:
                print(f"Warning: Chunk {idx + 1} response was not valid JSON.")
                
        except Exception as e:
            print(f"Error processing chunk {idx + 1}: {e}")
            import traceback
from scripts.load_env import load_env
            traceback.print_exc()

    if final_json is not None:
        final_json['daftar_kegiatan'] = all_kegiatan
        with open(out_json_path, 'w', encoding='utf-8') as out_f:
            json.dump(final_json, out_f, indent=2, ensure_ascii=False)
        print(f"Successfully saved combined JSON to: {out_json_path}")
        print(f"Total kegiatan diekstrak dari semua bagian: {len(all_kegiatan)}")
    else:
        print("Failed to extract any structured JSON across chunks.")

if __name__ == "__main__":
    MD_FILE = "/home/aseps/MCP/workspace/SIP-DADES/storage/processed/regulasi/Perbup ADD No 1 Tahun 2026_doctr_bbox.md"
    OUT_JSON = "/home/aseps/MCP/workspace/SIP-DADES/storage/processed/regulasi/Perbup_ADD_No_1_Tahun_2026_parsed_bbox.json"
    parse_kepbup_with_openai(MD_FILE, OUT_JSON)
