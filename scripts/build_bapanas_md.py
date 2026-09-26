import json

with open('/home/aseps/MCP/storage/reports/dim_resmi_uu23_bapanas.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

lines = []
lines.append('# DAFTAR INVENTARISASI MASALAH (DIM) RESMI — BADAN PANGAN NASIONAL (BAPANAS RI)')
lines.append('### Berdasarkan Taksonomi 7 Pilar DIM v2.0 (Legal AI Agent Ditjen Bina Pembangunan Daerah)')
lines.append(f"**Surat Pengantar:** No. `{data['nomor_surat_pengantar']}` tgl {data['tanggal_surat']} | **Total Usulan DIM:** {data['total_dim_items']} Butir\n")
lines.append('---\n')
lines.append('| No | ID DIM | Lokus Pengaturan | Naskah Eksisting UU 23/2014 | Rumusan Usulan Bapanas (dengan Markup) | Kategori & Ratio Legis | Rekomendasi 7 Pilar & Disposisi |')
lines.append('|---|---|---|---|---|---|---|')

for itm in data['daftar_inventarisasi_masalah']:
    no = itm['no']
    dim_id = itm['id_dim']
    lokus_txt = itm['lokus']['jenis'] + '<br>**' + (itm['lokus'].get('pasal_eksisting') or itm['lokus'].get('sub_urusan', '')) + '**'
    eks = itm['naskah_eksisting'].replace('\n', '<br>')
    usul = itm['rumusan_usulan'].replace('\n', '<br>')
    kat = '**Kategori:** ' + itm['kategori_perubahan'] + '<br><br>**Ratio Legis:** ' + itm['ratio_legis']
    disp_stat = itm['analisis_7_pilar']['pilar_6_disposisi']['rekomendasi_tindak_lanjut']
    just = itm['analisis_7_pilar']['pilar_6_disposisi']['justifikasi']
    disp = '**Disposisi:** `' + disp_stat + '`<br><br>**Justifikasi:** ' + just
    lines.append(f'| {no} | `{dim_id}` | {lokus_txt} | {eks} | {usul} | {kat} | {disp} |')

lines.append('\n---\n')
lines.append('## Ringkasan Eksekutif Analisis 7 Pilar Legal-Agent atas Usulan Bapanas:')
lines.append('1. **Pilar 1 (Struktur Norma AST):** Penataan kembali struktur Urusan Pangan dari Non-Pelayanan Dasar (Pasal 12 ayat 2 huruf c) ke Pelayanan Dasar (Pasal 12 ayat 1 huruf g), serta rekonstruksi 4 Sub-Urusan lama menjadi 8 Butir Sub-Urusan terpadu.')
lines.append('2. **Pilar 2 (Editorial & PUEBI):** Penulisan rumusan telah baku, tanda markup warna merah dan coret highlight telah dikonversi ke format standar parlementer.')
lines.append('3. **Pilar 3 (Hierarki Perundang-undangan):** Harmonis dengan UU No. 18 Tahun 2012 tentang Pangan dan Perpres No. 66 Tahun 2021 tentang Badan Pangan Nasional.')
lines.append('4. **Pilar 4 (Yurisdiksi & Pembagian Kewenangan):** Pembagian skala tegas: Provinsi menangani kebijakan makro, stabilitas harga/pasokan lintas kab/kota, cadangan pangan provinsi, pengawasan PSAT lintas daerah, dan agregasi data; Kab/Kota menangani operasional lokal, cadangan pangan kab/kota, pengawasan PSAT kab/kota, dan intervensi kerawanan lokal.')
lines.append('5. **Pilar 5 (SPBE & Fiskal APBD):** Mengintegrasikan Sistem Informasi Pangan Nasional-Daerah dan mengikat alokasi DAU/DAK serta mandatory spending APBD untuk Standar Pelayanan Minimal (SPM) Pangan.')
lines.append('6. **Pilar 6 (Disposisi Parlemen):** Seluruh 9 usulan direkomendasikan **DITERIMA**, dengan catatan penyesuaian regulasi turunan SPM (PP No. 2/2018).')
lines.append('7. **Pilar 7 (Governance & Monitoring):** Menjamin kedaulatan pangan, ketahanan pangan, dan penurunan angka stunting nasional sesuai amanat RPJPN 2025-2045.')

with open('/home/aseps/MCP/storage/reports/dim_resmi_uu23_bapanas.md', 'w', encoding='utf-8') as mf:
    mf.write('\n'.join(lines))

print('Clean markdown written successfully!')
