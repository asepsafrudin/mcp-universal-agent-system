import os
import json
from pathlib import Path
from pdf2image import convert_from_path
from google.cloud import vision
from openai import OpenAI
import sys
import os
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'shared'))
from gdrive_ops import GoogleWorkspaceOps
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env'))

# Initialize API Clients
ops = GoogleWorkspaceOps()
openai_client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))

# Google Cloud Vision requires GOOGLE_APPLICATION_CREDENTIALS in env
# We'll set it to the service account file from our .env config
gdrive_cred_path = os.getenv('GDRIVE_CREDENTIALS_PATH')
gdrive_sa_file = os.getenv('GDRIVE_SERVICE_ACCOUNT_FILE')
os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = os.path.join(gdrive_cred_path, gdrive_sa_file)

vision_client = vision.ImageAnnotatorClient()

def extract_text_from_image(image_path):
    """Use Google Cloud Vision to extract text from an image."""
    with open(image_path, "rb") as image_file:
        content = image_file.read()
    image = vision.Image(content=content)
    response = vision_client.document_text_detection(image=image)
    if response.error.message:
        raise Exception(f"{response.error.message}")
    
    if response.full_text_annotation:
        return response.full_text_annotation.text
    return ""

def summarize_text(raw_text, prompt_template):
    """Use OpenAI LLM to summarize the extracted text based on the provided prompt template."""
    if not raw_text.strip():
        return None
        
    prompt = prompt_template.format(raw_text=raw_text[:2000])
    
    response = openai_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
        response_format={"type": "json_object"}
    )
    try:
        content = response.choices[0].message.content.strip()
        return json.loads(content)
    except Exception as e:
        print(f"Error parsing JSON: {e}")
        return None

def process_folder(config):
    folder_id = config['folder_id']
    file_id = config['doc_id']
    
    if not folder_id or not file_id:
        print(f"Skipping {config['type']} - Missing folder or doc ID.")
        return
        
    print(f"\n==========================================")
    print(f"Memproses konfigurasi: {config['type'].upper()}")
    print(f"==========================================")
    
    print("Membaca tabel indeks dari Google Docs untuk mencegah duplikat...")
    indexed_filenames = ops.get_indexed_filenames(file_id)
    
    print("Mengambil daftar file dari Google Drive...")
    all_files = ops.list_files(folder_id=folder_id)
    
    new_files = []
    for f in all_files:
        if f.get('mimeType') == 'application/pdf':
            name = f.get('name')
            if name.strip() not in indexed_filenames:
                new_files.append(f)
                
    if not new_files:
        print("✅ Semua dokumen PDF sudah terindeks.")
        return
        
    print(f"Ditemukan {len(new_files)} dokumen PDF baru yang belum terindeks.")
    
    for f in new_files:
        name = f.get('name')
        fid = f.get('id')
        print(f"\n--- Memproses: {name} ---")
        
        dest_pdf = os.path.join("/tmp", name)
        ops.download_file(fid, dest_pdf)
        print(f"Berhasil diunduh ke {dest_pdf}")
        
        print("Mengubah halaman pertama menjadi gambar...")
        images = convert_from_path(dest_pdf, dpi=150, first_page=1, last_page=1)
        if not images:
            print("Gagal mengonversi PDF ke gambar.")
            continue
            
        img_path = os.path.join("/tmp", f"{name}_page1.png")
        images[0].save(img_path, "PNG")
        
        print("Mengekstrak teks dengan Google Vision API...")
        try:
            text = extract_text_from_image(img_path)
        except Exception as e:
            print(f"Gagal mengekstrak teks: {e}")
            continue
            
        print("Menganalisis isi dokumen dengan LLM...")
        summary_data = summarize_text(text, config['prompt_template'])
        
        if not summary_data:
            summary_data = config['fallback_data']
            
        print(f"Rangkuman JSON: {summary_data}")
        
        file_url = f"https://drive.google.com/file/d/{fid}/view"
        columns_data = config['columns_mapper'](summary_data)
        
        print("Menambahkan data ke Google Docs Table...")
        ops.append_table_row(file_id, name, file_url, *columns_data)
        print("✅ Selesai memperbarui indeks untuk file ini.")

def main():
    config = {
        'type': 'scanner_harian',
        'folder_id': os.getenv('TARGET_FOLDER_ID'),
        'doc_id': os.getenv('TARGET_FILE_ID'),
        'prompt_template': (
            "Anda adalah asisten klasifikasi dokumen. "
            "Berdasarkan teks hasil scan berikut, berikan klasifikasi dokumen dan ringkasan singkat (maksimal 2 kalimat) "
            "tentang apa isi dokumen ini, termasuk jenis dokumen (misal: surat dinas, kwitansi, undangan), "
            "nomor surat/tanggal jika ada, dan intisari utamanya.\n\n"
            "Balas HANYA dengan format JSON valid seperti ini:\n"
            '{{"klasifikasi": "Jenis Dokumen", "rangkuman": "Intisari dokumen..."}}\n\n'
            "Teks Dokumen:\n{raw_text}"
        ),
        'fallback_data': {"klasifikasi": "Tidak Terbaca", "rangkuman": "Teks kosong atau gagal dianalisis."},
        'columns_mapper': lambda data: [data.get('klasifikasi', '-'), data.get('rangkuman', '-')]
    }
    
    process_folder(config)

if __name__ == "__main__":
    main()
