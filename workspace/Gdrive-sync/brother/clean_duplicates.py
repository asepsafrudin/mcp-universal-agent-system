import os
import sys
import os
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'shared'))
from gdrive_ops import GoogleWorkspaceOps
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env'))

def clean_doc(ops, doc_id, name):
    print(f"\n=====================================")
    print(f"Membersihkan Dokumen: {name}")
    print(f"=====================================")
    
    try:
        doc = ops.docs_service.documents().get(documentId=doc_id).execute()
        body = doc.get('body').get('content', [])
        
        table = None
        for el in body:
            if 'table' in el:
                table = el['table']
                table_start_index = el['startIndex']
                break
                
        if not table:
            print("Tabel tidak ditemukan!")
            return
            
        rows = table.get('tableRows', [])
        seen_names = set()
        rows_to_delete = []
        
        for row_idx, row in enumerate(rows):
            if row_idx == 0: 
                continue # Skip header
                
            cells = row.get('tableCells', [])
            if len(cells) > 1:
                name_cell = cells[1]
                cell_text = ''
                for elem in name_cell.get('content', []):
                    for p_elem in elem.get('paragraph', {}).get('elements', []):
                        if 'textRun' in p_elem:
                            cell_text += p_elem['textRun'].get('content', '')
                
                clean_name = cell_text.strip()
                if clean_name in seen_names:
                    rows_to_delete.append(row_idx)
                else:
                    seen_names.add(clean_name)
                    
        if not rows_to_delete:
            print("✅ Dokumen sudah bersih. Tidak ada duplikat yang dihapus.")
            return
            
        # Urutkan index dari yang terbesar (paling bawah) ke yang terkecil
        # agar penghapusan baris tidak menggeser index baris lainnya
        rows_to_delete.sort(reverse=True)
        
        requests = []
        for row_idx in rows_to_delete:
            requests.append({
                'deleteTableRow': {
                    'tableCellLocation': {
                        'tableStartLocation': {'index': table_start_index},
                        'rowIndex': row_idx
                    }
                }
            })
            
        print(f"Ditemukan {len(requests)} baris duplikat. Sedang menghapus...")
        
        ops.docs_service.documents().batchUpdate(
            documentId=doc_id, body={'requests': requests}
        ).execute()
        
        print("✅ Penghapusan baris duplikat berhasil!")
        
    except Exception as e:
        print(f"Gagal membersihkan dokumen: {e}")

def main():
    ops = GoogleWorkspaceOps()
    clean_doc(ops, os.getenv('TARGET_FILE_ID'), "Brother Scanner (Harian)")
    clean_doc(ops, os.getenv('SALINAN_DOC_ID'), "Salinan Regulasi")

if __name__ == "__main__":
    main()
