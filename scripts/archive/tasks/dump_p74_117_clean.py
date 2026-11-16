import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf"
doc = fitz.open(pdf_path)

with open("/tmp/sulsel_p74_117_full_text.txt", "w") as f:
    for p_idx in range(73, len(doc)):
        page = doc[p_idx]
        p_num = p_idx + 1
        f.write(f"\n{'='*70}\n=== HALAMAN {p_num} (Top Center: {p_num-1}) ===\n")
        
        # Ekstrak teks tanpa footer
        # Footer biasanya di y > 540
        blocks = page.get_text("blocks")
        # Urutkan blocks berdasarkan y0
        blocks.sort(key=lambda b: (b[1], b[0]))
        for b in blocks:
            b_text = b[4].strip()
            # Abaikan nomor halaman top center "- 74 -" dan footer barcode
            if b[1] < 55 and b_text.startswith("-") and b_text.endswith("-"):
                continue
            if b[1] > 545 and (b_text.isdigit() or "ditandatangani" in b_text or "BSrE" in b_text):
                continue
            if "Balai Sertifikasi" in b_text or "Dokumen ini telah" in b_text:
                continue
            f.write(f"[y={b[1]:.1f}-{b[3]:.1f}, x={b[0]:.1f}] {b_text}\n---\n")

print("Dumped full text Hal 74-117 to /tmp/sulsel_p74_117_full_text.txt")
