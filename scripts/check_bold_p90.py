import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf"
doc = fitz.open(pdf_path)

p89 = doc[89] # Hal 90
d = p89.get_text("dict")
print("=== HALAMAN 90 SPANS BOLD ===")
for b in d["blocks"]:
    if "lines" in b:
        for l in b["lines"]:
            for s in l["spans"]:
                font = s["font"].lower()
                flags = s["flags"]
                text = s["text"].strip()
                if not text: continue
                is_bold = ("bold" in font) or (flags & 2 != 0)
                if is_bold:
                    print(f"BOLD [{font}, flags={flags}]: {text}")
