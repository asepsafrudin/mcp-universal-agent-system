import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Matriks_Saran_dan_Masukan_UU_Pemda_Prov._Kalbar_revisi_041125_pukul_10.40_(1).pdf"
doc = fitz.open(pdf_path)

# Mari kita periksa seluruh span di semua halaman apakah ada flag strikethrough (flag 262144 atau sejenisnya)
# dan apakah ada kata-kata dengan font strike
found_strike = []
for p_idx, page in enumerate(doc):
    text_page = page.get_text("rawjson")
    import json
    data = json.loads(text_page)
    for b in data.get("blocks", []):
        for l in b.get("lines", []):
            for s in l.get("spans", []):
                flags = s.get("flags", 0)
                font = s.get("font", "").lower()
                text = s.get("text", "").strip()
                if not text: continue
                # flag bit 18 (262144) di PyMuPDF adalah strikeout
                if flags & (1 << 18):
                    found_strike.append((p_idx+1, text, "flag_strikeout"))
                if "strike" in font:
                    found_strike.append((p_idx+1, text, "font_strike"))

print("Daftar font/flag strike:", found_strike)
