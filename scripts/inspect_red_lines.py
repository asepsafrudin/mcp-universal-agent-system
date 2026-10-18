import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Matriks_Saran_dan_Masukan_UU_Pemda_Prov._Kalbar_revisi_041125_pukul_10.40_(1).pdf"
doc = fitz.open(pdf_path)

for p_num in [20, 21]:
    p = doc[p_num - 1]
    print(f"=== HALAMAN {p_num} SPANS MERAH ===")
    d = p.get_text("dict")
    for b in d["blocks"]:
        if "lines" in b:
            for l in b["lines"]:
                line_spans = []
                has_red = False
                for s in l["spans"]:
                    t = s["text"].strip()
                    c = s["color"]
                    r = (c >> 16) & 255
                    g = (c >> 8) & 255
                    b_val = c & 255
                    if r > 150 and g < 100 and b_val < 100:
                        has_red = True
                        line_spans.append(f"[RED: {t}]")
                    else:
                        line_spans.append(t)
                if has_red:
                    print(" ".join(line_spans))
