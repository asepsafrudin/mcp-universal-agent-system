import os
import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

proc_dir = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/"
files = sorted([f for f in os.listdir(proc_dir) if "Kalimantan_Barat" in f or "Kalbar" in f])

print("=== BERKAS KALBAR DI DIRECTORY PROCESSED ===")
for f in files:
    full_path = os.path.join(proc_dir, f)
    size = os.path.getsize(full_path)
    print(f"\nFile: {f} ({size} bytes)")
    if f.endswith(".pdf"):
        doc = fitz.open(full_path)
        print(f"  Total halaman: {len(doc)}")
        for p_no in range(min(5, len(doc))):
            text = doc[p_no].get_text()[:200].replace("\n", " ")
            print(f"  Hal {p_no+1}: {text}")
