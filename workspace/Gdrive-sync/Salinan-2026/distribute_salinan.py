import os
import sys

# Add shared to path
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'shared'))
from gdrive_ops import GoogleWorkspaceOps
from dotenv import load_dotenv

import argparse

# Load env
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env'))

parser = argparse.ArgumentParser()
parser.add_argument("--year", default="2026", help="Tahun folder yang akan dibuat")
parser.add_argument("--env_var", default="SALINAN_FOLDER_ID", help="Nama variabel environment untuk folder sumber")
args = parser.parse_args()

# Categories mapping specific to "Dokumentasi Produk Hukum dan Kebijakan"
CATEGORIES = {
    "PERMENDAGRI": "1aDgqXNJU9E_J8CCQfx-kdmEIgVzNo3XI",
    "KEPMENDAGRI": "1QPhtfmYRviT5wn8zNaLCmL_hmb8dcymH",
    "SEB": "18Mr5QjtGIO3XafuUg3I8LJsN5hg-HItP",
    "SE": "1zQ5xDvh8t2Vmkf-xS8Vbo08mdEL5N5C7",
    "INMENDAGRI": "1048VuNHOKkjHsawNfH8CFjZDDodnIcNR",
    "MOU": "1nNykWPVSiDsZNYI5s71N6q3SkF4K_Lfv",
    "NOTA KESEPAHAMAN": "1ypUB6AY4zmBCm6-pmbfiCFLHWG4v2LXr",
    "PERJANJIAN KERJASAMA": "1NyuC8PuDwEpvKIPMhBT5cSAagh8ApRvl",
    "PP": "19EjGg3oBpNr_kCj7gvtqDfWgJi_auIcO",
    "UU": "1urPo4MMaqSFgoXs5Sq-XnH7Guzx6Rrl9",
    "Surat Menteri": "1f6L6jxw3MZGhhlCLc5VouX6Rj-AWraDH"
}

ops = GoogleWorkspaceOps()
salinan_folder_id = os.getenv(args.env_var)
if not salinan_folder_id:
    raise ValueError(f"{args.env_var} is missing in .env")

# Helper function to find or create folder
def get_or_create_subfolder(ops, parent_id, folder_name):
    files = ops.list_files(folder_id=parent_id)
    for f in files:
        if f.get('name').strip().lower() == folder_name.lower() and f.get('mimeType') == 'application/vnd.google-apps.folder':
            return f.get('id')
    
    # Not found, create it
    print(f"    -> Creating folder '{folder_name}' inside parent {parent_id}")
    return ops.create_folder(folder_name, parent_id)

def classify_file(filename):
    lower_name = filename.lower()
    
    # Priority matching
    if "permendagri" in lower_name:
        category = "PERMENDAGRI"
    elif "kepmen" in lower_name or "sk " in lower_name:
        category = "KEPMENDAGRI"
    elif "seb " in lower_name:
        category = "SEB"
    elif "se " in lower_name:
        category = "SE"
    elif "inmendagri" in lower_name:
        category = "INMENDAGRI"
    elif "mou" in lower_name:
        category = "MOU"
    elif "nota kesepahaman" in lower_name:
        category = "NOTA KESEPAHAMAN"
    elif "perjanjian kerjasama" in lower_name:
        category = "PERJANJIAN KERJASAMA"
    elif "pp " in lower_name:
        category = "PP"
    elif "uu " in lower_name:
        category = "UU"
    else:
        category = None
        
    # Check if RPJMD or RTRW is inside the name
    sub_category = None
    if "rpjmd" in lower_name:
        sub_category = "RPJMD"
        if category is None:
            category = "KEPMENDAGRI"
    elif "rtrw" in lower_name:
        sub_category = "RTRW"
        if category is None:
            category = "KEPMENDAGRI"
            
    return category, sub_category

def main():
    print(f"Scanning files in {args.env_var} (Folder ID: {salinan_folder_id})")
    files = ops.list_files(folder_id=salinan_folder_id)
    
    pdfs = [f for f in files if f.get('mimeType') == 'application/pdf']
    print(f"Found {len(pdfs)} PDF files.")
    
    for pdf in pdfs:
        fid = pdf.get('id')
        name = pdf.get('name')
        
        print(f"\nProcessing: {name}")
        
        category, sub_category = classify_file(name)
        if not category:
            print(f"  [SKIPPED] Cannot determine category for: {name}")
            continue
            
        print(f"  Category: {category}")
        cat_folder_id = CATEGORIES.get(category)
        
        if not cat_folder_id:
            print(f"  [ERROR] Category {category} not found in CATEGORIES map!")
            continue
            
        # 1. Find or create the specific year folder inside the Category folder
        year_folder_id = get_or_create_subfolder(ops, cat_folder_id, args.year)
        
        target_folder_id = year_folder_id
        
        # 2. If it's RPJMD or RTRW, find/create inside that year
        if sub_category:
            print(f"  Sub-Category: {sub_category}")
            target_folder_id = get_or_create_subfolder(ops, year_folder_id, sub_category)
            
        # 3. Prevent Duplicates
        existing = ops.list_files(folder_id=target_folder_id)
        if any(f.get('name') == name for f in existing):
            print(f"  [SKIPPED] File/Shortcut already exists in target folder: {name}")
            continue
            
        # 4. Copy the file (creates a shortcut)
        print(f"  Copying file '{name}' to folder ID {target_folder_id}")
        copied_id = ops.copy_file(fid, target_folder_id, new_name=name)
        print(f"  [SUCCESS] Copied to new file ID: {copied_id}")
        
if __name__ == "__main__":
    main()
