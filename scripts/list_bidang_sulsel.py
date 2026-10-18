import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf"
doc = fitz.open(pdf_path)

print("=== DAFTAR BIDANG URUSAN PADA HALAMAN 74 - 117 SULSEL ===")
bidang_list = []
for p_idx in range(73, len(doc)):
    page = doc[p_idx]
    text = page.get_text("text")
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    for l in lines:
        if any(l.startswith(f"{letter}. PEMBAGIAN URUSAN") for letter in ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z", "AA", "BB", "CC", "DD", "EE", "FF"]):
            bidang_list.append((p_idx + 1, l))
        elif "Catatan Umum Permasalahan" in l:
            bidang_list.append((p_idx + 1, f"-> {l}"))

for p, b in bidang_list:
    print(f"Hal {p:03d}: {b}")
