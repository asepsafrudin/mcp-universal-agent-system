import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz
import re

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf"
doc = fitz.open(pdf_path)

print(f"Total halaman PDF: {len(doc)}")

# Inspeksi seluruh halaman 74 s/d 117
# Periksa apakah ada judul bidang dan teks apa saja
for p_idx in range(73, len(doc)):
    page = doc[p_idx]
    text = page.get_text("text")
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    
    # cari bidang
    bidangs = [l for l in lines if re.match(r"^[A-Z]{1,2}\.\s+(PEMBAGIAN|URUSAN|BIDANG)", l)]
    has_catatan = any("Catatan Umum Permasalahan" in l for l in lines)
    has_tabel = len(page.find_tables().tables) > 0
    
    print(f"Hal {p_idx+1} (Cetak {p_idx}): Bidang={bidangs} | Catatan={has_catatan} | Tabel={has_tabel} | Total Lines={len(lines)}")
