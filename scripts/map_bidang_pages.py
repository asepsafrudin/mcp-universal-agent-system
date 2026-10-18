import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz
import re

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf"
doc = fitz.open(pdf_path)

# Pola header bidang
# A. PEMBAGIAN URUSAN PEMERINTAHAN ...
# B. PEMBAGIAN URUSAN ...
# s/d FF. PEMBAGIAN URUSAN ...

bidang_headers = [
    ("A", "A. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PENDIDIKAN"),
    ("B", "B. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG KESEHATAN"),
    ("C", "C. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PEKERJAAN UMUM DAN PENATAAN RUANG"),
    ("D", "D. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PERUMAHAN DAN KAWASAN PERMUKIMAN"),
    ("E", "E. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG KETENTERAMAN DAN KETERTIBAN UMUM SERTA PERLINDUNGAN MASYARAKAT"),
    ("F", "F. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG SOSIAL"),
    ("G", "G. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG TENAGA KERJA"),
    ("H", "H. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PEMBERDAYAAN PEREMPUAN DAN PELINDUNGAN ANAK"),
    ("I", "I. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PANGAN"),
    ("J", "J. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PERTANAHAN"),
    ("K", "K. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG LINGKUNGAN HIDUP"),
    ("L", "L. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG ADMINISTRASI KEPENDUDUKAN DAN PENCATATAN SIPIL"),
    ("M", "M. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PEMBERDAYAAN MASYARAKAT DAN DESA"),
    ("N", "N. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PENGENDALIAN PENDUDUK DAN KELUARGA BERENCANA"),
    ("O", "O. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PERHUBUNGAN"),
    ("P", "P. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG KOMUNIKASI DAN INFORMATIKA"),
    ("Q", "Q. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG KOPERASI, USAHA KECIL, DAN MENENGAH"),
    ("R", "R. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PENANAMAN MODAL"),
    ("S", "S. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG KEPEMUDAAN DAN OLAHRAGA"),
    ("T", "T. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG STATISTIK"),
    ("U", "U. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PERSANDIAN"),
    ("V", "V. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG KEBUDAYAAN"),
    ("W", "W. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PERPUSTAKAAN"),
    ("X", "X. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG KEARSIPAN"),
    ("Y", "Y. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG KELAUTAN DAN PERIKANAN"),
    ("Z", "Z. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PARIWISATA"),
    ("AA", "AA. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PERTANIAN"),
    ("BB", "BB. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG KEHUTANAN"),
    ("CC", "CC. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG ENERGI DAN SUMBER DAYA MINERAL"),
    ("DD", "DD. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PERDAGANGAN"),
    ("EE", "EE. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PERINDUSTRIAN"),
    ("FF", "FF. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG TRANSMIGRASI")
]

# Cari lokasi halaman setiap bidang
print("=== PEMETAAN LOKASI HALAMAN PER BIDANG ===")
# Kumpulkan teks bersih tiap halaman 74 s/d 117
page_data = {}
for p_idx in range(73, len(doc)):
    p_num = p_idx + 1
    page = doc[p_idx]
    
    # Text
    blocks = page.get_text("blocks")
    blocks.sort(key=lambda b: (b[1], b[0]))
    b_lines = []
    for b in blocks:
        t = b[4].strip()
        if b[1] < 55 and t.startswith("-") and t.endswith("-"): continue
        if b[1] > 545 and (t.isdigit() or "ditandatangani" in t or "BSrE" in t): continue
        if "Balai Sertifikasi" in t or "Dokumen ini telah" in t: continue
        b_lines.append(t)
    
    # Tabs
    tabs = page.find_tables()
    tab_rows = []
    for t in tabs.tables:
        ext = t.extract()
        for r in ext:
            if any('SUB URUSAN' in str(c).upper() for c in r if c): continue
            clean_r = [c.strip() if c else '' for c in r]
            if any(clean_r) and not all(c in ['-', ''] for c in clean_r):
                tab_rows.append(clean_r)
                
    page_data[p_num] = {
        "text": "\n\n".join(b_lines),
        "table_rows": tab_rows
    }

for code, title in bidang_headers:
    # Cari di halaman berapa judul bidang muncul
    found_pages = []
    # Keyword pencarian
    kw = f"{code}. PEMBAGIAN URUSAN"
    for p_num, d in page_data.items():
        if kw in d["text"].upper():
            found_pages.append(p_num)
    print(f"Bidang {code:2s} ({title[:50]}...): Hal {found_pages}")
