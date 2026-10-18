import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Matriks_Saran_dan_Masukan_UU_Pemda_Prov._Kalbar_revisi_041125_pukul_10.40_(1).pdf"
doc = fitz.open(pdf_path)

print(f"Memeriksa {len(doc)} halaman PDF Dokumen 06...")

colored_spans = []
for p_idx, page in enumerate(doc):
    # 1. Cek warna teks via dict
    page_dict = page.get_text("dict")
    for b in page_dict.get("blocks", []):
        if "lines" in b:
            for line in b["lines"]:
                for span in line.get("spans", []):
                    text = span.get("text", "").strip()
                    if not text:
                        continue
                    color = span.get("color", 0)
                    flags = span.get("flags", 0)
                    
                    # Unpack RGB
                    r = (color >> 16) & 255
                    g = (color >> 8) & 255
                    b_val = color & 255
                    
                    # Cek apakah warna merah (r dominan tinggi, g dan b rendah)
                    is_red = (r > 140 and g < 100 and b_val < 100) or (r > 150 and r > g + 40 and r > b_val + 40)
                    # Cek non-black color lainnya (misal biru, hijau, dll)
                    is_non_black = (color != 0 and (r > 40 or g > 40 or b_val > 40))
                    
                    if is_red or (is_non_black and color not in [0, 3355443]): # abaikan abu-abu sangat gelap
                        colored_spans.append({
                            "page": p_idx + 1,
                            "text": text,
                            "color_int": color,
                            "rgb": (r, g, b_val),
                            "hex": f"#{r:02x}{g:02x}{b_val:02x}",
                            "flags": flags,
                            "bbox": span.get("bbox")
                        })

print(f"Total colored text spans ditemukan: {len(colored_spans)}")
for cs in colored_spans[:50]:
    print(f"Hal {cs['page']:02d} [{cs['hex']} / RGB{cs['rgb']}]: {cs['text']}")

# 2. Cek garis strikethrough (garis horizontal di tengah teks)
print("\nMemeriksa garis gambar (vektor strikethrough) di seluruh halaman...")
strikethrough_candidates = []
for p_idx, page in enumerate(doc):
    drawings = page.get_drawings()
    # cari garis lurus horizontal tipis
    for d in drawings:
        rect = d.get("rect")
        # Garis horizontal: tinggi sangat kecil (< 3), lebar > 10
        if rect and (rect.y1 - rect.y0) <= 2.5 and (rect.x1 - rect.x0) >= 15:
            # cek warna garis
            color = d.get("color")
            # print sample
            # Cari apakah ada teks di sekitar garis ini
            words = page.get_text("words")
            intersecting_words = []
            for w in words:
                # w: (x0, y0, x1, y1, word, block_no, line_no, word_no)
                # garis berada di antara y0 dan y1 kata (di tengah teks)
                if w[0] >= rect.x0 - 5 and w[2] <= rect.x1 + 5 and w[1] < rect.y0 < w[3]:
                    intersecting_words.append(w[4])
            if intersecting_words:
                strikethrough_candidates.append({
                    "page": p_idx + 1,
                    "rect": (rect.x0, rect.y0, rect.x1, rect.y1),
                    "color": color,
                    "words": " ".join(intersecting_words)
                })

print(f"Total strikethrough candidates ditemukan: {len(strikethrough_candidates)}")
for sc in strikethrough_candidates[:30]:
    print(f"Hal {sc['page']:02d} [Line color: {sc['color']}]: {sc['words']}")
