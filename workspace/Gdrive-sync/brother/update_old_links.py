import os
import sys
import os
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'shared'))
from gdrive_ops import GoogleWorkspaceOps
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env'))

def main():
    ops = GoogleWorkspaceOps()
    folder_id = os.getenv('TARGET_FOLDER_ID')
    file_id = os.getenv('TARGET_FILE_ID')

    print("Mengambil daftar file dari Google Drive...")
    all_files = ops.list_files(folder_id=folder_id)
    
    # Buat list tuple (nama_file, url)
    file_list = []
    for f in all_files:
        if f.get('mimeType') == 'application/pdf':
            name = f.get('name').strip()
            fid = f.get('id')
            file_list.append((name, f"https://drive.google.com/file/d/{fid}/view"))

    print("Membaca tabel dari Google Docs...")
    doc = ops.docs_service.documents().get(documentId=file_id).execute()
    body = doc.get('body').get('content', [])
    
    table = None
    for el in body:
        if 'table' in el:
            table = el['table']
            break
            
    if not table:
        print("Tabel tidak ditemukan!")
        return

    update_requests = []
    
    rows = table.get('tableRows', [])
    for row_idx, row in enumerate(rows):
        if row_idx == 0:
            continue  # Header
            
        cells = row.get('tableCells', [])
        if len(cells) > 1:
            nama_file_cell = cells[1]
            
            cell_text = ""
            start_idx = -1
            end_idx = -1
            
            for elem in nama_file_cell.get('content', []):
                if 'paragraph' in elem:
                    for p_elem in elem.get('paragraph').get('elements', []):
                        if 'textRun' in p_elem:
                            if start_idx == -1:
                                start_idx = p_elem['startIndex']
                            end_idx = p_elem['endIndex']
                            cell_text += p_elem['textRun']['content']
                            
            clean_name = cell_text.strip()
            
            # Cari URL dengan pencocokan yang lebih longgar
            matched_url = None
            for fname, furl in file_list:
                # Memeriksa apakah nama file di sel tabel mirip dengan nama asli (mengabaikan ekstensi dan spasi)
                if clean_name.replace(".pdf", "") in fname.replace(".pdf", "") or fname.replace(".pdf", "") in clean_name.replace(".pdf", ""):
                    matched_url = furl
                    break
            
            if matched_url:
                # Periksa apakah cell_text sudah memiliki link
                # (Ini bisa dilakukan dengan memeriksa textStyle dari textRun)
                has_link = False
                for elem in nama_file_cell.get('content', []):
                    if 'paragraph' in elem:
                        for p_elem in elem.get('paragraph').get('elements', []):
                            if 'textRun' in p_elem:
                                style = p_elem['textRun'].get('textStyle', {})
                                if 'link' in style and 'url' in style['link']:
                                    has_link = True
                                    break
                
                if not has_link and start_idx != -1 and end_idx != -1:
                    update_requests.append({
                        'updateTextStyle': {
                            'range': {
                                'startIndex': start_idx,
                                'endIndex': end_idx - 1 # abaikan karakter baris baru \n di akhir sel
                            },
                            'textStyle': {
                                'link': {'url': matched_url}
                            },
                            'fields': 'link'
                        }
                    })
                    print(f"Menyiapkan tautan untuk: {clean_name}")

    if update_requests:
        print(f"Mengirim {len(update_requests)} pembaruan ke Google Docs...")
        ops.docs_service.documents().batchUpdate(
            documentId=file_id, body={'requests': update_requests}
        ).execute()
        print("✅ Seluruh tautan lama yang belum aktif berhasil diperbarui!")
    else:
        print("Tidak ada tautan yang perlu diperbarui (semua sudah aktif atau tidak ada kecocokan file).")

if __name__ == "__main__":
    main()
