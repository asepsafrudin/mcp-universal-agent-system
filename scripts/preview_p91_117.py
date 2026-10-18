import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf"
doc = fitz.open(pdf_path)

for p_idx in range(90, len(doc)):
    page = doc[p_idx]
    text = page.get_text("text").strip()
    lines = [l.strip() for l in text.split("\n") if l.strip() and not l.strip().isdigit() and not l.strip().startswith("-")]
    first_3 = " | ".join(lines[:3]) if lines else "KOSONG"
    print(f"Hal {p_idx+1:03d}: {first_3[:110]}")
