import os
import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Bagi_20250519112757SURAT_SEKDA_TTG_SARAN_DAN_MASUKAN_UU_23_TAHUN_2014.pdf"
doc = fitz.open(pdf_path)

def clean_cell(text):
    if not text:
        return ""
    # Hapus footer BSrE jika terselip
    lines = text.split("\n")
    cleaned = []
    for l in lines:
        if "Dokumen ini telah ditandatangani secara elektronik" in l or "Badan Siber dan Sandi Negara" in l:
            continue
        cleaned.append(l.strip())
    # gabung
    return " ".join([l for l in cleaned if l])

# Uji ekstraksi dan stitching untuk Bagian II (Hal 3 - 10)
print("=== EXTRACTING BAGIAN II: BATANG TUBUH (HAL 3 - 10) ===")
rows_batang_tubuh = []

for p_no in range(2, 10):
    page = doc[p_no]
    tabs = page.find_tables()
    if not tabs.tables:
        continue
    t = tabs.tables[0]
    ext = t.extract()
    # baris 0 adalah header tabel jika p_no > 2
    start_r = 1 if p_no > 2 else 1 # lewati R0 header
    for r_idx in range(start_r, len(ext)):
        r = [clean_cell(c) for c in ext[r_idx]]
        # cek apakah baris ini kelanjutan dari baris sebelumnya
        # baris kelanjutan biasanya kolom 0 kosong dan kolom 1/2/3 berisi teks lanjutan
        is_num = bool(r[0] and r[0].strip().isdigit())
        is_new_topic = bool(r[1] and ("BAB" in r[1] or "Pasal" in r[1]))
        
        # Jika kolom 0 kosong dan kolom 1 tidak ada topik baru (atau kosong), dan sebelumnya ada baris
        if not is_num and not is_new_topic and rows_batang_tubuh and (r[2] or r[3] or r[1]):
            # Cek apakah baris sebelumnya belum selesai
            prev = rows_batang_tubuh[-1]
            # gabungkan sel demi sel
            for c_i in range(len(r)):
                if r[c_i]:
                    prev[c_i] = (prev[c_i] + " " + r[c_i]).strip()
        else:
            rows_batang_tubuh.append(r)

print(f"Total baris terkumpul Batang Tubuh: {len(rows_batang_tubuh)}")
for i, r in enumerate(rows_batang_tubuh):
    print(f"R{i:02d}: No='{r[0]}' | Subs='{r[1][:30]}' | Prob='{r[2][:30]}' | Rec='{r[3][:30]}'")
