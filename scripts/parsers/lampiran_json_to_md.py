import json
import locale

def format_rp(value):
    if value is None:
        return "-"
    # Format number as Indonesian Rupiah style (e.g., 397.358.000)
    return f"{value:,}".replace(',', '.')

def convert_to_md(json_path, md_path):
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
        
    md_lines = []
    
    # 1. Metadata Hukum
    md_lines.append("# Rekapitulasi Alokasi Dana Desa (ADD) 2026")
    md_lines.append("")
    md_lines.append("## Metadata Dokumen Pengesahan")
    md_lines.append(f"- **Nomor Peraturan**: {data.get('nomor_peraturan', '-')}")
    md_lines.append(f"- **Tahun Peraturan**: {data.get('tahun_peraturan', '-')}")
    md_lines.append(f"- **Tentang**: {data.get('tentang', '-')}")
    md_lines.append(f"- **Tanggal Diundangkan**: {data.get('tanggal_diundangkan', '-')}")
    md_lines.append(f"- **Sekretaris Daerah**: {data.get('sekretaris_daerah_nama', '-')}")
    md_lines.append(f"- **Penandatangan (Bupati)**: {data.get('penandatangan_nama', '-')} ({data.get('penandatangan_jabatan', '-')})")
    md_lines.append(f"- **Berita Daerah**: Tahun {data.get('berita_daerah_tahun', '-')} Nomor {data.get('berita_daerah_nomor', '-')}")
    md_lines.append(f"- **Total Pagu Keseluruhan (Tercetak di Footer)**: Rp {format_rp(data.get('total_pagu_keseluruhan', 0))}")
    md_lines.append("")
    
    # 2. Tabel Desa (Dikelompokkan per Kecamatan)
    md_lines.append("## Daftar Desa dan Alokasi")
    md_lines.append("")
    
    daftar_desa = data.get('daftar_desa', [])
    
    # Kelompokkan berdasarkan kecamatan
    kecamatan_dict = {}
    for d in daftar_desa:
        kec = d.get('kecamatan', 'TIDAK_DIKETAHUI')
        if kec not in kecamatan_dict:
            kecamatan_dict[kec] = []
        kecamatan_dict[kec].append(d)
        
    for kec, desas in kecamatan_dict.items():
        md_lines.append(f"### Kecamatan {kec}")
        md_lines.append("")
        
        headers = [
            "No", "Nama Desa", 
            "SILTAP", "Jaminan Sosial", "Perbaikan",
            "ADDM", "ADDP", "ADDM+ADDP",
            "Pagu ADD", "Tambahan", "TOTAL PAGU"
        ]
        # Format alignment: Right align for numbers
        md_lines.append("| " + " | ".join(headers) + " |")
        md_lines.append("|:---|:---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        
        for d in desas:
            row = [
                str(d.get('no_urut_desa', '')),
                str(d.get('nama_desa', '')),
                format_rp(d.get('siltap', 0)),
                format_rp(d.get('jaminan_sosial', 0)),
                format_rp(d.get('penghasilan_perbaikan', 0)),
                format_rp(d.get('addm', 0)),
                format_rp(d.get('addp', 0)),
                format_rp(d.get('addm_addp', 0)),
                format_rp(d.get('pagu_add', 0)),
                format_rp(d.get('tambahan', 0)),
                format_rp(d.get('total_pagu', 0)),
            ]
            md_lines.append("| " + " | ".join(row) + " |")
            
        md_lines.append("")
        
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write('\\n'.join(md_lines))
        
    print(f"Berhasil mengekspor {len(daftar_desa)} desa ke {md_path}")

if __name__ == '__main__':
    in_file = "/home/aseps/MCP/workspace/SIP-DADES/storage/processed/regulasi/Perbup ADD No 1 Tahun 2026_doctr_bbox_chunked_parsed.json"
    out_file = "/home/aseps/MCP/workspace/SIP-DADES/storage/processed/regulasi/Perbup ADD No 1 Tahun 2026_Verifikasi.md"
    convert_to_md(in_file, out_file)
