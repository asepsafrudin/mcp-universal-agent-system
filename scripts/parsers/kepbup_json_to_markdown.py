import json

def convert_kepbup_json_to_md(json_path, out_md_path):
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
        
    md_lines = []
    
    # 1. Header
    md_lines.append(f"# {data.get('judul_keputusan', 'KEPUTUSAN BUPATI')}")
    md_lines.append("")
    md_lines.append(f"**Nomor**: {data.get('nomor_keputusan', '-')}")
    md_lines.append(f"**Tentang**: {data.get('tentang', '-')}")
    md_lines.append(f"**Ditetapkan di**: {data.get('tempat_ditetapkan', '-')} pada tanggal {data.get('tanggal_ditetapkan', '-')}")
    md_lines.append("")
    
    # 2. Authentication
    md_lines.append("### Autentifikasi (Tanda Tangan & Stempel)")
    md_lines.append(f"- **Tanda Tangan Asli**: {'✅' if data.get('is_signed') else '❌'}")
    md_lines.append(f"- **Stempel Resmi**: {'✅' if data.get('is_stamped') else '❌'}")
    md_lines.append(f"- **Penandatangan**: {data.get('penandatangan_nama', '-')}")
    md_lines.append("")
    
    # 3. Konsideran
    md_lines.append("### Konsideran")
    md_lines.append("**Menimbang:**")
    md_lines.append(data.get('konsideran_menimbang', '-'))
    md_lines.append("\n**Mengingat:**")
    md_lines.append(data.get('konsideran_mengingat', '-'))
    md_lines.append("")
    
    # 4. Diktum
    md_lines.append("### Diktum Keputusan")
    md_lines.append(data.get('diktum_memutuskan', '-'))
    md_lines.append("")
    
    # 5. Table Header
    md_lines.append("## Lampiran: Daftar Alokasi Bantuan Keuangan Khusus")
    md_lines.append("")
    md_lines.append("| No | Nama Kegiatan | Desa | Kecamatan | Jumlah (Rp) |")
    md_lines.append("|---|---|---|---|---|")
    
    # 6. Table Rows
    daftar_kegiatan = data.get('daftar_kegiatan', [])
    total_budget = 0
    for row in daftar_kegiatan:
        jml = row.get('jumlah', 0)
        total_budget += jml
        jml_str = f"{jml:,}".replace(',', '.')
        md_lines.append(f"| {row.get('no', '-')} | {row.get('nama_kegiatan', '-')} | {row.get('desa', '-')} | {row.get('kecamatan', '-')} | {jml_str} |")
    
    md_lines.append(f"| **TOTAL** | | | | **{total_budget:,}**.replace(',', '.') |")
    
    # Write to file
    with open(out_md_path, 'w', encoding='utf-8') as out_f:
        out_f.write('\n'.join(md_lines))
        
    print(f"Successfully created clean markdown: {out_md_path}")
    print(f"Total entries: {len(daftar_kegiatan)}")
    print(f"Total budget extracted: {total_budget}")

if __name__ == '__main__':
    in_json = "/home/aseps/MCP/workspace/SIP-DADES/storage/processed/regulasi/Perbup_ADD_No_1_Tahun_2026_parsed_bbox.json"
    out_md = "/home/aseps/MCP/workspace/SIP-DADES/storage/processed/regulasi/Perbup_ADD_No_1_Tahun_2026_clean_bbox.md"
    convert_kepbup_json_to_md(in_json, out_md)
