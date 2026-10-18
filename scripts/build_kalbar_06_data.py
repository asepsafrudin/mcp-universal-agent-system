import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz
import re

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Matriks_Saran_dan_Masukan_UU_Pemda_Prov._Kalbar_revisi_041125_pukul_10.40_(1).pdf"
doc = fitz.open(pdf_path)

def clean_cell(text):
    if not text:
        return ""
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    return "\n".join(lines)

def md_escape(text):
    if not text:
        return ""
    # Ganti newline ganda atau newline dengan <br> agar rapi di tabel markdown
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    return "<br>".join(lines)

# ==========================================
# 1. EKSTRAKSI BATANG TUBUH (HAL 1 - 19)
# ==========================================
# Batas x kolom:
# No: < 82
# Substansi: 82 - 358
# Permasalahan: 358 - 557
# Rekomendasi: 557 - 755
# Keterangan: >= 755

bt_raw_rows = []
for p_idx in range(19):
    page = doc[p_idx]
    tabs = page.find_tables()
    if not tabs.tables:
        continue
    tab = tabs[0]
    ext = tab.extract()
    for r_idx, row in enumerate(ext):
        if r_idx == 0 and any('SUBSTANSI' in str(c).upper() for c in row if c):
            continue
        if r_idx == 1 and any('PERUBAHAN' in str(c).upper() for c in row if c):
            continue
        
        cells_bbox = tab.rows[r_idx].cells
        c_no = ""
        c_sub = ""
        c_prob = ""
        c_rek = ""
        c_ket = ""
        
        for c_idx, text in enumerate(row):
            if not text or not text.strip():
                continue
            text = text.strip()
            bbox = cells_bbox[c_idx]
            if bbox is None:
                if c_idx == 0: c_no = text
                elif c_idx == 1: c_sub = text
                elif c_idx in (2, 3): c_prob = (c_prob + "\n" + text).strip()
                elif c_idx in (4, 5): c_rek = (c_rek + "\n" + text).strip()
                elif c_idx == 6: c_ket = text
            else:
                x_mid = (bbox[0] + bbox[2]) / 2.0
                if x_mid < 82: c_no = (c_no + "\n" + text).strip()
                elif x_mid < 358: c_sub = (c_sub + "\n" + text).strip()
                elif x_mid < 557: c_prob = (c_prob + "\n" + text).strip()
                elif x_mid < 755: c_rek = (c_rek + "\n" + text).strip()
                else: c_ket = (c_ket + "\n" + text).strip()
                
        if any([c_no, c_sub, c_prob, c_rek, c_ket]):
            bt_raw_rows.append({
                "page": p_idx + 1,
                "no": c_no,
                "sub": c_sub,
                "prob": c_prob,
                "rek": c_rek,
                "ket": c_ket
            })

print(f"Total raw rows BT: {len(bt_raw_rows)}")
