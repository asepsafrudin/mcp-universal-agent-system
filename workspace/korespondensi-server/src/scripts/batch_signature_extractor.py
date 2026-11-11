import os
import sys
import psycopg2
import fitz # PyMuPDF
from pathlib import Path
from signature_dataset_generator import SignatureDatasetGenerator

# Database connection
DB_URL = "postgresql://mcp_user:mcp_password_2024@localhost:5433/mcp_knowledge"

class BatchSignatureExtractor:
    def __init__(self, output_dir="/home/aseps/MCP/mcp-data/datasets/signatures/"):
        self.generator = SignatureDatasetGenerator(output_dir)
        self.conn = psycopg2.connect(DB_URL)

    def get_signer_from_db(self, filename):
        """
        Try to find signer_name in DB by filename or part of path.
        """
        cur = self.conn.cursor()
        query = "SELECT signer_name FROM mcp_korespondensi_unified WHERE source_path LIKE %s OR nomor_surat LIKE %s LIMIT 1"
        search_pattern = f"%{filename}%"
        cur.execute(query, (search_pattern, search_pattern))
        row = cur.fetchone()
        cur.close()
        return row[0] if row and row[0] else "unknown"

    def process_folder(self, folder_path):
        """
        Scan folder for PDFs and Images, then process them.
        """
        print(f"📂 Scanning folder: {folder_path}")
        # Find both PDFs and common image formats
        files = list(Path(folder_path).rglob("*.pdf")) + \
                list(Path(folder_path).rglob("*.png")) + \
                list(Path(folder_path).rglob("*.jpg"))
        
        print(f"📊 Found {len(files)} files.")

        for file_path in files:
            print(f"🔄 Processing: {file_path.name}")
            signer = self.get_signer_from_db(file_path.name)
            
            try:
                if file_path.suffix.lower() == ".pdf":
                    doc = fitz.open(file_path)
                    if len(doc) > 0:
                        page = doc.load_page(0)
                        pix = page.get_pixmap()
                        img_data = pix.tobytes("png")
                        temp_img = f"/tmp/batch_temp_{file_path.stem}.png"
                        with open(temp_img, "wb") as f:
                            f.write(img_data)
                        self.generator.process_document(temp_img, signer, file_path.stem)
                        os.remove(temp_img)
                    doc.close()
                else:
                    # Direct image processing
                    self.generator.process_document(str(file_path), signer, file_path.stem)
            except Exception as e:
                print(f"❌ Error processing {file_path.name}: {e}")

    def close(self):
        self.conn.close()

if __name__ == "__main__":
    extractor = BatchSignatureExtractor()
    
    # New single source target
    targets = [
        "/home/aseps/MCP/korespondensi-server/dataset/{raw,",
        "/home/aseps/MCP/korespondensi-server/dataset/onedrive_bahan/"
    ]
    
    for target in targets:
        if os.path.exists(target):
            extractor.process_folder(target)
    
    extractor.close()
