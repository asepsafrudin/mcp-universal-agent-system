import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf"
doc = fitz.open(pdf_path)

print(f"Memeriksa teks berwarna dan strikethrough di 117 halaman Dokumen 08...")

colored_spans = []
for p_idx, page in enumerate(doc):
    page_dict = page.get_text("dict")
    for b in page_dict.get("blocks", []):
        if "lines" in b:
            for line in b["lines"]:
                for span in line.get("spans", []):
                    text = span.get("text", "").strip()
                    if not text:
                        continue
                    color = span.get("color", 0)
                    r = (color >> 16) & 255
                    g = (color >> 8) & 255
                    b_val = color & 255
                    
                    is_red = (r > 140 and g < 100 and b_val < 100) or (r > 150 and r > g + 40 and r > b_val + 40)
                    is_non_black = (color != 0 and (r > 40 or g > 40 or b_val > 40))
                    
                    if is_red or is_non_black:
                        colored_spans.append({
                            "page": p_idx + 1,
                            "text": text,
                            "color_int": color,
                            "rgb": (r, g, b_val),
                            "hex": f"#{r:02x}{g:02x}{b_val:02x}"
                        })

print(f"Total colored text spans ditemukan: {len(colored_spans)}")
for cs in colored_spans[:50]:
    print(f"Hal {cs['page']:03d} [{cs['hex']} / RGB{cs['rgb']}]: {cs['text']}")
