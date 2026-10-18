import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf"
doc = fitz.open(pdf_path)

print("=== HALAMAN 1 (SURAT PENGANTAR) ===")
print(doc[0].get_text("text"))

print("\n" + "="*50)
print("=== HALAMAN 2 (BAGIAN A: SARAN UMUM) ===")
print(doc[1].get_text("text"))
