import os
import sys
import os
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'shared'))
from gdrive_ops import GoogleWorkspaceOps
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env'))

def audit_doc(ops, doc_id, name):
    print(f"\n=====================================")
    print(f"Mengaudit Dokumen: {name}")
    print(f"=====================================")
    
    try:
        filenames = ops.get_indexed_filenames(doc_id)
        print(f"Total baris tercatat (berdasarkan kolom Nama File): {len(filenames)}")
        
        # We can also fetch the full table to find duplicates if any exist
        doc = ops.docs_service.documents().get(documentId=doc_id).execute()
        body = doc.get('body').get('content', [])
        table = None
        for el in body:
            if 'table' in el:
                table = el['table']
                break
                
        if not table:
            print("Tabel tidak ditemukan!")
            return
            
        rows = table.get('tableRows', [])
        print(f"Total baris pada tabel fisik (termasuk header): {len(rows)}")
        
        all_names = []
        for row_idx, row in enumerate(rows):
            if row_idx == 0: continue
            cells = row.get('tableCells', [])
            if len(cells) > 1:
                name_cell = cells[1]
                cell_text = ''
                for elem in name_cell.get('content', []):
                    for p_elem in elem.get('paragraph', {}).get('elements', []):
                        if 'textRun' in p_elem:
                            cell_text += p_elem['textRun'].get('content', '')
                all_names.append(cell_text.strip())
                
        duplicates = set([x for x in all_names if all_names.count(x) > 1])
        if duplicates:
            print(f"⚠️ PERINGATAN: Ditemukan {len(duplicates)} duplikat nama file!")
            for d in duplicates:
                print(f"   - {d}")
        else:
            print("✅ Bersih: Tidak ada nama file duplikat dalam tabel.")
            
    except Exception as e:
        print(f"Gagal mengaudit dokumen: {e}")

def main():
    ops = GoogleWorkspaceOps()
    audit_doc(ops, os.getenv('TARGET_FILE_ID'), "Brother Scanner (Harian)")
    audit_doc(ops, os.getenv('SALINAN_DOC_ID'), "Salinan Regulasi")

if __name__ == "__main__":
    main()
