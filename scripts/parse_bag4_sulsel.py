import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz
import re

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf"
doc = fitz.open(pdf_path)

# Ekstrak seluruh teks dan tabel dari Hal 74 (p_idx=73) sampai Hal 117 (p_idx=116)
# Kita bangun representasi per bidang urusan

# Daftar huruf bidang yang valid
bidang_letters = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z", "AA", "BB", "CC", "DD", "EE", "FF"]
bidang_pattern = re.compile(r"^([A-Z]{1,2})\.\s+PEMBAGIAN URUSAN PEMERINTAHAN\s+(.+)$", re.IGNORECASE)

print("Menganalisis teks Hal 74 - 117 per bidang...")
