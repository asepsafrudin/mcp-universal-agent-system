import os
import json
import sys
import os
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'shared'))
from gdrive_ops import GoogleWorkspaceOps
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env'))

ops = GoogleWorkspaceOps()

TARGET_FOLDER_ID = os.getenv('TARGET_FOLDER_ID')
TARGET_FILE_ID = os.getenv('TARGET_FILE_ID')

try:
    # 1. Get info about the file first to know its type
    file_info = ops.drive_service.files().get(fileId=TARGET_FILE_ID, fields='name, mimeType').execute()
    print("=== TARGET FILE INFO ===")
    print(f"Name: {file_info.get('name')}")
    print(f"MimeType: {file_info.get('mimeType')}")
    print("\n=== TARGET FILE CONTENT ===")
    
    if 'document' in file_info.get('mimeType'):
        content = ops.read_document(TARGET_FILE_ID)
        print(content)
    elif 'spreadsheet' in file_info.get('mimeType'):
        print("It's a spreadsheet! Not reading full content via Docs API.")
    else:
        print("Unknown or unsupported format for direct read.")
        
except Exception as e:
    print(f"Error reading file: {e}")

try:
    print("\n=== FOLDER CONTENTS ===")
    files = ops.list_files(folder_id=TARGET_FOLDER_ID)
    for f in files:
        print(f"ID: {f.get('id')} | Name: {f.get('name')} | Type: {f.get('mimeType')}")
except Exception as e:
    print(f"Error listing folder: {e}")
