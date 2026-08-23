import json

def convert_json_to_md(json_path, out_md_path):
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
        
    md_lines = []
    
    # 1. Header
    md_lines.append("# Surat Rekomendasi Penyaluran Alokasi Dana Desa (ADD)")
    md_lines.append("")
    md_lines.append(f"**Nomor Surat**: {data.get('nomor_surat', '-')}")
    md_lines.append(f"**Tanggal Surat**: {data.get('tanggal_surat', '-')}")
    md_lines.append(f"**Tujuan Surat**: {data.get('tujuan_surat', '-')}")
    md_lines.append(f"**Perihal**: {data.get('perihal_surat', '-')}")
    md_lines.append(f"**Periode Penyaluran**: {data.get('periode_penyaluran', '-')}")
    md_lines.append("")
    
    # 2. Authentication
    md_lines.append("### Autentifikasi (Tanda Tangan & Stempel)")
    md_lines.append(f"- **Tanda Tangan Asli**: {'✅' if data.get('is_signed') else '❌'}")
    md_lines.append(f"- **Stempel Resmi**: {'✅' if data.get('is_stamped') else '❌'}")
    md_lines.append(f"- **Nama Pejabat**: {data.get('penandatangan_nama', '-')}")
    md_lines.append(f"- **NIP**: {data.get('penandatangan_nip', '-')}")
    md_lines.append(f"- **Jabatan**: {data.get('penandatangan_jabatan', '-')}")
    md_lines.append("")
    
    # 3. Body
    md_lines.append("### Teks Body Surat")
    md_lines.append(data.get('teks_body_surat', '-'))
    md_lines.append("")
    
    # 4. Table Header
    md_lines.append("## Daftar Penyaluran Desa")
    md_lines.append("")
    md_lines.append("| No | Kode Desa | Nama Desa | Kecamatan | Jumlah Penyaluran (Rp) | No. Rekening |")
    md_lines.append("|---|---|---|---|---|---|")
    
    # 4. Table Rows
    daftar_desa = data.get('daftar_desa', [])
    for row in daftar_desa:
        jml = f"{row['jumlah_penyaluran']:,}".replace(',', '.')
        md_lines.append(f"| {row['no']} | {row['kode_desa']} | {row['nama_desa']} | {row['kecamatan']} | {jml} | {row['no_rekening']} |")
        
    # Write to file
    with open(out_md_path, 'w', encoding='utf-8') as out_f:
        out_f.write('\n'.join(md_lines))
        
    print(f"Successfully created clean markdown: {out_md_path}")

if __name__ == '__main__':
    in_json = "/home/aseps/MCP/workspace/SIP-DADES/storage/processed/regulasi/ADD_2026_1_1_parsed_bbox.json"
    out_md = "/home/aseps/MCP/workspace/SIP-DADES/storage/processed/regulasi/ADD_2026_1_1_clean_bbox.md"
    convert_json_to_md(in_json, out_md)
