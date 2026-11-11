import os
import sys
import os
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'shared'))
from gdrive_ops import GoogleWorkspaceOps
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env'))

def main():
    ops = GoogleWorkspaceOps()
    doc_id = "1kILOPTcDmx6aCQ8oEsg89Kb33w2WnWh19yb8UHU2mTU"
    
    # 2. Insert Table
    print(f"Inserting table into doc {doc_id}...")
    requests = [{
        'insertTable': {
            'rows': 1,
            'columns': 6,
            'location': {'index': 1}
        }
    }]
    ops.docs_service.documents().batchUpdate(
        documentId=doc_id, body={'requests': requests}
    ).execute()
    
    # 3. Fetch doc again to get cell indices
    doc = ops.docs_service.documents().get(documentId=doc_id).execute()
    body = doc.get('body').get('content', [])
    
    table = None
    for el in body:
        if 'table' in el:
            table = el['table']
            break
            
    if not table:
        print("Failed to find inserted table.")
        return
        
    cells = table.get('tableRows', [])[0].get('tableCells', [])
    
    # 4. Insert Headers
    headers = ["No.", "Nama File", "Jenis Salinan", "Nomor Dokumen", "Judul Dokumen", "Intisari Kebijakan"]
    insert_requests = []
    
    # Iterate backwards so indices don't shift
    for i in range(5, -1, -1):
        cell_start = cells[i]['startIndex'] + 1
        insert_requests.append({
            'insertText': {
                'location': {'index': cell_start},
                'text': headers[i]
            }
        })
        
    print("Writing headers...")
    ops.docs_service.documents().batchUpdate(
        documentId=doc_id, body={'requests': insert_requests}
    ).execute()
    
    print("✅ Headers written successfully.")

if __name__ == "__main__":
    main()
