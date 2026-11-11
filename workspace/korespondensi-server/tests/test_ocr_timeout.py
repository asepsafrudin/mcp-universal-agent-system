import sys
import os
import asyncio

PROJECT_ROOT = "/home/aseps/MCP"
sys.path.insert(0, PROJECT_ROOT)
sys.path.insert(0, os.path.join(PROJECT_ROOT, "core/mcp-unified"))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "korespondensi-server"))

# We also need to import the ingestor from scripts
import scripts.process_gdrive_to_vision as pg
from scripts.process_gdrive_to_vision import GDriveVisionIngestor

async def main():
    ingestor = GDriveVisionIngestor()
    print("Fetching files list...")
    files = ingestor.list_files_recursive(ingestor.folder_id)
    target_names = [
        "SRIKANDI ND SARAN MASUKAN REVISI PERMENDAGRI 9 TAHUN 2025-OTK.pdf", 
        "PUU20042026_0002.pdf"
    ]
    
    # Override duplicate checks
    import memory.vision_repository as vr
    async def mock_check_duplicate(*args, **kwargs):
        return {"exists": False}
    vr.check_duplicate = mock_check_duplicate
    vr.check_duplicate_by_gdrive_id = mock_check_duplicate
    
    # Also patch it in pg module just in case
    pg.check_duplicate = mock_check_duplicate
    pg.check_duplicate_by_gdrive_id = mock_check_duplicate
    
    found = 0
    for f in files:
        if f['name'] in target_names:
            print(f"\n=================================")
            print(f"Testing file: {f['name']}")
            print(f"=================================")
            await ingestor.process_file(f)
            found += 1
            if found >= len(target_names):
                break
    
    if found == 0:
        print("Target files not found.")
    print("\nTest finished.")

if __name__ == "__main__":
    asyncio.run(main())
