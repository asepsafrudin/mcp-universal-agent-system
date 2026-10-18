import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf"
doc = fitz.open(pdf_path)
print(f"Total Halaman Dokumen 08: {len(doc)}")

for p in range(len(doc)):
    text = doc[p].get_text("text").strip()
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    header_preview = " | ".join(lines[:3]) if lines else "KOSONG"
    tabs = doc[p].find_tables()
    tab_info = f"{len(tabs.tables)} tabel"
    if tabs.tables:
        t0 = tabs[0].extract()
        tab_info += f" (T0: {len(t0)} rows, {len(t0[0]) if t0 else 0} cols)"
    
    # Cek kata kunci penanda bagian
    markers = []
    text_upper = text.upper()
    if "LAMPIRAN" in text_upper:
        for l in lines:
            if "LAMPIRAN" in l.upper():
                markers.append(l[:40])
    if "BATANG TUBUH" in text_upper:
        markers.append("BATANG TUBUH")
    if "PEMBAGIAN URUSAN" in text_upper:
        markers.append("PEMBAGIAN URUSAN")
    if "SURAT" in text_upper and p < 5:
        markers.append("SURAT PENGANTAR?")
        
    m_str = f" [{', '.join(markers[:2])}]" if markers else ""
    print(f"Hal {p+1:03d}: {tab_info}{m_str} -> {header_preview[:90]}")
