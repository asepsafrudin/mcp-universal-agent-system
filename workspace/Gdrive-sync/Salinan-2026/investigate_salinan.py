import os
import sys
import os
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'shared'))
from gdrive_ops import GoogleWorkspaceOps
from pdf2image import convert_from_path
from google.cloud import vision
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env'))
os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = os.path.join(os.getenv('GDRIVE_CREDENTIALS_PATH'), os.getenv('GDRIVE_SERVICE_ACCOUNT_FILE'))

def main():
    ops = GoogleWorkspaceOps()
    folder_id = '1yqz3OsguEvyMpYktPc-SrjbBaJF9P5O0'
    
    print("Listing files in 'salinan' folder...")
    files = ops.list_files(folder_id=folder_id)
    pdf_files = [f for f in files if f.get('mimeType') == 'application/pdf']
    
    if not pdf_files:
        print("No PDF files found in the folder.")
        return
        
    vision_client = vision.ImageAnnotatorClient()
    
    for f in pdf_files[:2]:
        name = f.get('name')
        fid = f.get('id')
        print(f"\nProcessing: {name}")
        
        dest_pdf = os.path.join("/tmp", name)
        ops.download_file(fid, dest_pdf)
        
        images = convert_from_path(dest_pdf, dpi=150, first_page=1, last_page=1)
        if not images:
            continue
            
        img_path = os.path.join("/tmp", f"{name}_page1.png")
        images[0].save(img_path, "PNG")
        
        with open(img_path, "rb") as image_file:
            content = image_file.read()
        image = vision.Image(content=content)
        response = vision_client.document_text_detection(image=image)
        
        if response.full_text_annotation:
            text = response.full_text_annotation.text
            print("--- EXTRACTED TEXT ---")
            print(text[:1000])
            print("----------------------")

if __name__ == "__main__":
    main()
