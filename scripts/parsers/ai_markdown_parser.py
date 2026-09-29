import os
import json
from openai import OpenAI
from pydantic import BaseModel, Field
from schema_add import PenyaluranADD

def parse_markdown_with_openai(md_path: str, out_json_path: str):
    # 1. Init OpenAI client
    # Needs OPENAI_API_KEY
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

    # 2. Read Markdown content
    if not os.path.exists(md_path):
        print(f"Error: File not found {md_path}")
        return
        
    with open(md_path, 'r', encoding='utf-8') as f:
        md_text = f.read()
        
    print(f"Loaded Markdown file: {md_path} ({len(md_text)} chars)")
    
    # 2. Run YOLO Extractor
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

    # 3. Vision API Fallback for low-confidence data
    print("Running Vision Fallback verification...")
    import sys
    sys.path.insert(0, '/home/aseps/MCP/scripts/parsers')
    from vision_fallback import verify_and_repair_context
    
    groq_api_key = os.getenv('GROQ_API_KEY')
    yolo_result = verify_and_repair_context(pdf_path, yolo_result, groq_api_key, threshold=0.8, is_yolo=True)
    md_text = verify_and_repair_context(pdf_path, md_text, groq_api_key, threshold=0.8, is_yolo=False)

    # 4. Chunking and Prompt Construction
    # Split text by pages
    pages = md_text.split("--- Page Break ---")
    chunk_size = 3
    chunks = ["\n--- Page Break ---\n".join(pages[i:i + chunk_size]) for i in range(0, len(pages), chunk_size)]
    
    print(f"Total pages: {len(pages)}. Split into {len(chunks)} chunks.")
    
    all_desa = []
    final_json = None

    for idx, chunk_text in enumerate(chunks):
        print(f"Processing chunk {idx + 1}/{len(chunks)} ({len(chunk_text)} chars)...")
        prompt = f"""
        Anda adalah asisten AI yang ahli dalam mengekstrak data dari dokumen teks hasil OCR yang tidak beraturan.
        Berikut adalah teks Markdown dari BAGIAN {idx + 1} Surat Rekomendasi Penyaluran Alokasi Dana Desa (ADD).
        Ekstrak data tersebut ke dalam format JSON yang terstruktur sesuai dengan skema yang diminta.
        
        PERHATIAN KHUSUS (AUTENTIFIKASI Yolo11 & Vision AI):
        Di bawah ini terdapat laporan deteksi dari model YOLO (Object Detection) dan hasil verifikasi Vision AI untuk area stempel dan tanda tangan.
        Gunakan data tersebut untuk menentukan status autentikasi surat (jika area tanda tangan/stempel ada di bagian ini):
        1. Jika YOLO mendeteksi `wet_signature` ATAU terdapat indikasi tanda tangan pada teks verifikasi, atur `is_signed` menjadi true.
        2. Jika YOLO mendeteksi `stamp_official` ATAU terdapat teks instansi melingkar/stempel, atur `is_stamped` menjadi true.

        {yolo_result}
        
        PERHATIAN KHUSUS (HALAMAN 1 & 2):
        Pastikan Anda mengekstrak informasi pengantar surat (jika ada di bagian ini) seperti Tujuan Surat, Perihal, Daftar Lampiran, dan teks utama dari Body Surat.
        
        PERHATIAN KHUSUS (BOUNDING BOX):
        Setiap baris teks sekarang diawali dengan koordinat bounding box [x_min, y_min, x_max, y_max].
        Gunakan kordinat dari elemen utama (misal nama desa atau jumlah penyaluran) sebagai bbox untuk record desa tersebut.
        
        Teks OCR (Bagian {idx + 1}):
        {chunk_text}
        """
        
        try:
            completion = client.beta.chat.completions.parse(
                model="gpt-4o-mini",
                messages=[
                    {"role": "user", "content": prompt}
                ],
                response_format=PenyaluranADD,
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
                    # Merge metadata if first chunk missed it
                    if not final_json.get('tujuan_surat') and parsed_chunk.get('tujuan_surat'):
                        final_json['tujuan_surat'] = parsed_chunk.get('tujuan_surat')
                    if not final_json.get('perihal') and parsed_chunk.get('perihal'):
                        final_json['perihal'] = parsed_chunk.get('perihal')
                
                # Accumulate desa
                if 'daftar_desa' in parsed_chunk and parsed_chunk['daftar_desa']:
                    all_desa.extend(parsed_chunk['daftar_desa'])
                    
                print(f"Chunk {idx + 1} success: Extracted {len(parsed_chunk.get('daftar_desa', []))} desa.")
            except json.JSONDecodeError:
                print(f"Warning: Chunk {idx + 1} response was not valid JSON.")
                
        except Exception as e:
            print(f"Error processing chunk {idx + 1}: {e}")
            import traceback
from scripts.load_env import load_env
            traceback.print_exc()

    # 5. Finalize and Save JSON
    if final_json is not None:
        final_json['daftar_desa'] = all_desa
        with open(out_json_path, 'w', encoding='utf-8') as out_f:
            json.dump(final_json, out_f, indent=2, ensure_ascii=False)
        print(f"Successfully saved combined JSON to: {out_json_path}")
        print(f"Total desa diekstrak dari semua bagian: {len(all_desa)}")
    else:
        print("Failed to extract any structured JSON across chunks.")

if __name__ == "__main__":
    MD_FILE = "/home/aseps/MCP/workspace/SIP-DADES/storage/processed/regulasi/ADD 2026 1-1_doctr_bbox.md"
    OUT_JSON = "/home/aseps/MCP/workspace/SIP-DADES/storage/processed/regulasi/ADD_2026_1_1_parsed_bbox.json"
    parse_markdown_with_openai(MD_FILE, OUT_JSON)
