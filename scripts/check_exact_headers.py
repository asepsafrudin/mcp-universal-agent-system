import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf"
doc = fitz.open(pdf_path)

for p_num in [91, 93, 97, 105, 106, 107, 116, 117]:
    p = doc[p_num - 1]
    t = p.get_text("text")
    for l in t.split("\n"):
        l_s = l.strip()
        if any(w in l_s.upper() for w in ["PEMBAGIAN URUSAN", "BIDANG PERINDUSTRIAN", "BIDANG PERDAGANGAN", "CATATAN UMUM"]):
            print(f"Hal {p_num}: {l_s}")
