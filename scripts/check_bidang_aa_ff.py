import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf"
doc = fitz.open(pdf_path)

for p_idx in range(90, len(doc)):
    page = doc[p_idx]
    text = page.get_text("text")
    for l in text.split("\n"):
        l_s = l.strip()
        if any(l_s.startswith(f"{prefix}. PEMBAGIAN URUSAN") for prefix in ["AA", "BB", "CC", "DD", "EE", "FF", "Z"]):
            print(f"Hal {p_idx+1:03d}: {l_s}")
        elif "Catatan Umum" in l_s or "CATATAN UMUM" in l_s:
            print(f"Hal {p_idx+1:03d}: -> {l_s}")
