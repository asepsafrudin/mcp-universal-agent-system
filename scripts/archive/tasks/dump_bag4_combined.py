import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz
import re

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf"
doc = fitz.open(pdf_path)

def clean_txt(t):
    # filter footer bsre
    lines = []
    for l in t.split("\n"):
        ls = l.strip()
        if not ls: continue
        if any(w in ls for w in ["ditandatangani secara elektronik", "BSrE", "Balai Sertifikasi", "Dokumen ini telah"]):
            continue
        if ls.isdigit() and len(ls) <= 3:
            continue
        if ls.startswith("-") and ls.endswith("-") and len(ls) <= 7:
            continue
        lines.append(ls)
    return "\n".join(lines)

# Ekstrak seluruh teks mentah dari Hal 74 s/d 117 dengan penanda halaman
full_bag4_text = []
for p_idx in range(73, len(doc)):
    p_num = p_idx + 1
    page = doc[p_idx]
    t = page.get_text("text")
    c_t = clean_txt(t)
    full_bag4_text.append(f"\n<!-- [Halaman Fisik {p_num}] -->\n" + c_t)

full_bag4_combined = "\n".join(full_bag4_text)
with open("/tmp/bag4_combined.txt", "w") as f:
    f.write(full_bag4_combined)

print("Saved /tmp/bag4_combined.txt, length:", len(full_bag4_combined))
