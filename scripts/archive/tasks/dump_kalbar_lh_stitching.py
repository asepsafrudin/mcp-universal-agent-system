import os
import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Bagi_20250519112757SURAT_SEKDA_TTG_SARAN_DAN_MASUKAN_UU_23_TAHUN_2014.pdf"
doc = fitz.open(pdf_path)

def clean_cell(text):
    if not text:
        return ""
    lines = text.split("\n")
    cleaned = []
    for l in lines:
        if "Dokumen ini telah ditandatangani secara elektronik" in l or "Badan Siber dan Sandi Negara" in l:
            continue
        cleaned.append(l.strip())
    return " ".join([l for l in cleaned if l])

lh_rows = []

for p_no in range(13, 34):
    page = doc[p_no]
    tabs = page.find_tables()
    if not tabs.tables:
        continue
    t = tabs.tables[0]
    ext = t.extract()
    for r_idx in range(1, len(ext)):
        r = [clean_cell(c) for c in ext[r_idx]]
        # Cek apakah nomor urut baru (misal: "1.", "2.", "10.", dst)
        is_new_item = bool(r[0] and r[0].strip().replace(".", "").isdigit())
        
        # Jika bukan item baru dan sebelumnya ada row, lakukan stitching
        if not is_new_item and lh_rows:
            prev = lh_rows[-1]
            for c_i in range(len(r)):
                if r[c_i]:
                    prev[c_i] = (prev[c_i] + " " + r[c_i]).strip()
        else:
            lh_rows.append(r)

print(f"Total butir permasalahan LH & Kehutanan terkumpul: {len(lh_rows)}")
for i, r in enumerate(lh_rows):
    print(f"\nItem {i+1} [No='{r[0]}']: Masalah: '{r[1][:50]}'")
    print(f"   Kondisi: '{r[2][:70]}...'")
    print(f"   Upaya Pemprov: '{r[3][:70]}...'")
    print(f"   Saran/Masukan: '{r[4][:70]}...'")
