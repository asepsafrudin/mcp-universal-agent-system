import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Matriks_Saran_dan_Masukan_UU_Pemda_Prov._Kalbar_revisi_041125_pukul_10.40_(1).pdf"
doc = fitz.open(pdf_path)

p9 = doc[9] # Hal 10
print("=== HALAMAN 10 ===")
for b in p9.get_text("dict")["blocks"]:
    if "lines" in b:
        for l in b["lines"]:
            for s in l["spans"]:
                if s["color"] != 0:
                    print(f"Non-black span: {s['text']}, color={s['color']}, flags={s['flags']}")

# Cek link di Hal 10
links = p9.get_links()
print(f"Links di Hal 10: {links}")

# Cek seluruh gambar/garis di Hal 20 dan 21
for p in [19, 20]:
    page = doc[p]
    print(f"\n=== CEK GAMBAR/GARIS DI HAL {p+1} ===")
    drawings = page.get_drawings()
    print(f"Total drawings: {len(drawings)}")
    # cari garis berulang atau tanda coret
    for d in drawings:
        color = d.get("color")
        if color and color != (0, 0, 0):
            print("Drawing color:", color, d.get("rect"))
