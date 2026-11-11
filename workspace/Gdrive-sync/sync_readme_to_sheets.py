import re
import os
import sys
import io
sys.path.append(os.path.join(os.path.dirname(__file__), 'shared'))
from google.oauth2.service_account import Credentials as ServiceAccountCredentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
from dotenv import load_dotenv

import fitz  # PyMuPDF
from google import genai
from google.genai import types

load_dotenv()

# --- SCRIPT SETUP ---
SPREADSHEET_ID = os.getenv('APLIKASI_REKAP', '1fBQU836qWrzac_ln42hZfK1dvwd9hIqrpSl6_rFpBe4')
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')

def get_google_services():
    SCOPES = ['https://www.googleapis.com/auth/spreadsheets', 'https://www.googleapis.com/auth/drive']
    cred_dir = os.getenv('GDRIVE_CREDENTIALS_PATH', '')
    cred_file = os.getenv('GDRIVE_SERVICE_ACCOUNT_FILE', '')
    service_account_path = os.path.join(cred_dir, cred_file)
    creds = ServiceAccountCredentials.from_service_account_file(service_account_path, scopes=SCOPES)
    sheets_service = build('sheets', 'v4', credentials=creds)
    drive_service = build('drive', 'v3', credentials=creds)
    return sheets_service, drive_service

# --- TREE PARSING ---
def parse_tree(readme_path):
    with open(readme_path, 'r', encoding='utf-8') as f:
        content = f.read()

    match = re.search(r'```text\n(.*?)\n```', content, re.DOTALL)
    if not match:
        return []

    tree_text = match.group(1).splitlines()
    current_path = []
    files = []

    for line in tree_text:
        if "Dokumentasi Produk Hukum dan Kebijakan" in line:
            continue
            
        m = re.search(r'([a-zA-Z0-9].*)', line)
        if not m:
            continue
            
        text = m.group(1).strip()
        prefix = line[:m.start()]
        depth = len(prefix) // 4
        current_path = current_path[:depth-1]
        
        is_file = bool(re.search(r'\.(pdf|doc|docx|rtf|zip|rar)$', text, re.IGNORECASE))
        
        if is_file:
            files.append(current_path + [text])
        else:
            current_path.append(text)
            
    return files

# --- DIFFING ---
def get_existing_files_from_sheet(service, spreadsheet_id):
    result = service.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id, 
        range="'DATA BARU'!A:G"
    ).execute()
    values = result.get('values', [])
    if not values:
        return []
    
    # We use naive title comparison to prevent duplicate processing
    existing_titles = set()
    for row in values[1:]:
        if len(row) > 3:
            existing_titles.add(row[3].lower().strip())
    return existing_titles

def diff_files(parsed_files, existing_titles):
    missing_files = []
    for f in parsed_files:
        filename = f[-1]
        naive_title = re.sub(r'\.[a-zA-Z0-9]+$', '', filename).lower().strip()
        if naive_title not in existing_titles:
            missing_files.append(f)
    return missing_files

# --- PDF PROCESSING & AI ---
def download_pdf(drive_service, file_name):
    query = f"name='{file_name}' and trashed=false"
    results = drive_service.files().list(q=query, fields="files(id, name)").execute()
    items = results.get('files', [])
    if not items:
        return None
        
    file_id = items[0]['id']
    request = drive_service.files().get_media(fileId=file_id)
    fh = io.BytesIO()
    downloader = MediaIoBaseDownload(fh, request)
    done = False
    while done is False:
        status, done = downloader.next_chunk()
        
    fh.seek(0)
    return fh

def extract_text_from_pdf(pdf_stream):
    try:
        doc = fitz.open(stream=pdf_stream, filetype="pdf")
        text = ""
        # Read First Page
        if len(doc) > 0:
            text += "--- HALAMAN 1 ---\n"
            text += doc[0].get_text()
        
        # Read Last Page for date extraction if different
        if len(doc) > 1:
            text += "\n--- HALAMAN TERAKHIR ---\n"
            text += doc[-1].get_text()
            
        return text
    except Exception as e:
        print(f"Error reading PDF: {e}")
        return ""

def extract_metadata_with_ai(text_content):
    if not GEMINI_API_KEY:
        print("GEMINI_API_KEY not found. Skipping AI extraction.")
        return {"judul": "", "nomor": "", "tahun": "", "tgl": ""}
        
    client = genai.Client(api_key=GEMINI_API_KEY)
    
    prompt = f"""
    Anda adalah asisten legal yang mengekstrak metadata dari dokumen peraturan.
    Berikut adalah teks dari halaman pertama dan terakhir dokumen:
    
    {text_content[:3000]} # Limit to save tokens
    
    Ekstrak data berikut dalam format JSON ketat (tanpa markdown).
    Field:
    - judul: Judul peraturan asli (Title Case).
    - nomor: Nomor peraturan (misal: 10). Jika tidak ada, isi "".
    - tahun: Tahun peraturan (misal: 2020). Jika tidak ada, isi "".
    - tgl: Tanggal pengesahan (jika ada frasa seperti 'Ditetapkan di Jakarta pada tanggal 5 Mei 2020', ekstrak '05 May 2020' atau format DD/MM/YYYY). Jika tidak ada, isi "".
    
    JSON:
    """
    
    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
        )
        # Parse JSON
        resp_text = response.text.replace('```json', '').replace('```', '').strip()
        import json
        data = json.loads(resp_text)
        return data
    except Exception as e:
        print(f"AI Extraction Error: {e}")
        return {"judul": "", "nomor": "", "tahun": "", "tgl": ""}

def append_to_sheets(service, spreadsheet_id, data_row):
    body = {'values': [data_row]}
    service.spreadsheets().values().append(
        spreadsheetId=spreadsheet_id,
        range="'DATA BARU'!A:G",
        valueInputOption="USER_ENTERED",
        insertDataOption="INSERT_ROWS",
        body=body
    ).execute()

# --- MAIN EXECUTION ---
if __name__ == '__main__':
    print("Starting Sync Job...")
    readme_path = os.path.join(os.path.dirname(__file__), 'dokumentasi-produk-hukum-kebijakan', 'README.md')
    parsed_files = parse_tree(readme_path)
    
    sheets_service, drive_service = get_google_services()
    existing_titles = get_existing_files_from_sheet(sheets_service, SPREADSHEET_ID)
    missing_files = diff_files(parsed_files, existing_titles)
    
    print(f"Total files in README: {len(parsed_files)}")
    print(f"Total missing files to process: {len(missing_files)}")
    
    # BATCHING: Only process up to 5 files per run to avoid timeout/rate limits
    batch_limit = 5
    processed = 0
    
    for mf in missing_files:
        if processed >= batch_limit:
            print("Batch limit reached. Run again later.")
            break
            
        filename = mf[-1]
        print(f"Processing: {filename}")
        
        # Only process PDF
        if not filename.lower().endswith('.pdf'):
            print("Not a PDF, skipping AI extraction.")
            continue
            
        pdf_stream = download_pdf(drive_service, filename)
        if not pdf_stream:
            print("File not found in Drive.")
            continue
            
        text = extract_text_from_pdf(pdf_stream)
        metadata = extract_metadata_with_ai(text)
        
        # Format the 7 columns
        jenis = mf[0] if len(mf) > 1 else ""
        tahun_dir = mf[1] if len(mf) > 2 and mf[1].isdigit() else metadata.get('tahun', '')
        
        # Fallback to naive title if AI fails
        judul = metadata.get('judul', '')
        if not judul:
            judul = re.sub(r'\.[a-zA-Z0-9]+$', '', filename).title()
            
        nomor = metadata.get('nomor', '')
        tahun = metadata.get('tahun', tahun_dir)
        tgl = metadata.get('tgl', '')
        
        keterangan = " | ".join(mf[1:-1])
        
        row_data = [jenis, nomor, tahun, judul, tgl, "", keterangan]
        append_to_sheets(sheets_service, SPREADSHEET_ID, row_data)
        
        print(f"-> Success: {judul}")
        processed += 1
