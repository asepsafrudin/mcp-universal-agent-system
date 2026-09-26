import json

with open('/home/aseps/MCP/storage/reports/dim_resmi_uu23_kemnaker.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

lines = []
lines.append('# DAFTAR INVENTARISASI MASALAH (DIM) RESMI — KEMENTERIAN KETENAGAKERJAAN RI')
lines.append('### Berdasarkan Taksonomi 7 Pilar DIM v2.0 (Legal AI Agent Ditjen Bina Pembangunan Daerah Kemendagri)')
lines.append(f"**Surat Pengantar:** No. `{data['surat_pengantar']['nomor_surat']}` tgl {data['surat_pengantar']['tanggal']} | **Penandatangan:** {data['surat_pengantar']['penandatangan']}")
lines.append(f"**Tautan Unduhan Dokumen:** [{data['surat_pengantar']['hyperlink_unduhan']}](https://{data['surat_pengantar']['hyperlink_unduhan']}) | **GDrive Backup:** [{data['surat_pengantar']['gdrive_url']}]({data['surat_pengantar']['gdrive_url']})")
lines.append(f"**Total Butir Usulan DIM:** {len(data['lampiran_2_matriks_usulan'])} Butir\n")

lines.append('---')
lines.append('## I. TIM PENYUSUN USULAN KEMNAKER RI (LAMPIRAN I)')
lines.append('| No | Nama Pejabat | Jabatan Struktural |')
lines.append('|---|---|---|')
for tim in data['lampiran_1_tim_penyusun']:
    lines.append(f"| {tim['no']} | **{tim['nama']}** | {tim['jabatan']} |")

lines.append('\n---')
lines.append('## II. MATRIKS DAFTAR INVENTARISASI MASALAH (DIM) BIDANG KETENAGAKERJAAN (LAMPIRAN II)\n')
lines.append('| No | ID DIM | Sub-Bidang Ketenagakerjaan | Gambaran Masalah Lapangan | Rumusan Penguatan / Usulan Kebijakan | Urgensi Kemendesakan | Status Disposisi 7 Pilar |')
lines.append('|---|---|---|---|---|---|---|')

for item in data['lampiran_2_matriks_usulan']:
    no = item['no']
    dim_id = item['id_dim']
    sub = f"**{item['sub_bidang']}**"
    masalah = item['masalah'].replace('\n', '<br>')
    usulan = item['usulan'].replace('\n', '<br>')
    urgensi = item['urgensi'].replace('\n', '<br>')
    disp = f"`{item['disposisi']}`"
    lines.append(f"| {no} | `{dim_id}` | {sub} | {masalah} | {usulan} | {urgensi} | {disp} |")

lines.append('\n---\n')
lines.append('## III. Ringkasan Eksekutif Analisis 7 Pilar Legal-Agent atas Usulan Kemnaker RI:')
lines.append('1. **Pilar 1 (Struktur Norma AST):** Penambahan Sub-Bidang baru secara eksplisit yakni "Perencanaan Tenaga Kerja" dan rekonstruksi klausul "Pengelolaan Pengawas Ketenagakerjaan".')
lines.append('2. **Pilar 2 (Editorial & PUEBI):** Mengakomodasi koreksi kesalahan pengetikan (typo) vital pada kolom Provinsi Sub Bidang Hubungan Industrial: kata `~~Penempatan~~` dikoreksi menjadi **`Penetapan`** Upah Minimum.')
lines.append('3. **Pilar 3 (Hierarki Perundang-undangan):** Harmonisasi norma ketenagakerjaan dengan UU No. 6 Tahun 2023 (UU Cipta Kerja) dan UU No. 20 Tahun 2023 (UU ASN).')
lines.append('4. **Pilar 4 (Yurisdiksi & Skala Kewenangan):** Menegaskan demarkasi kewenangan pengesahan PP dan pendaftaran PKB (Provinsi: lintas kab/kota; Kab/Kota: 1 kab/kota) serta penegasan wewenang Pusat atas perselisihan/mogok kerja berdampak nasional/internasional.')
lines.append('5. **Pilar 5 (SPBE & Fiskal APBD):** Integrasi sistem informasi pasar kerja (SIAPkerja) nasional-daerah untuk mengatasi fragmentasi aplikasi pencari kerja, serta pengikatan anggaran APBD untuk pelatihan vokasi dan peningkatan produktivitas (Asta Cita ke-4).')
lines.append('6. **Pilar 6 (Disposisi Parlemen):** Seluruh 10 butir usulan direkomendasikan **DITERIMA**, dengan catatan harmonisasi manajemen kepegawaian Pengawas Ketenagakerjaan bersama KemenPAN-RB dan BKN.')
lines.append('7. **Pilar 7 (Governance & Penegakan Hukum):** Memperkuat independensi pengawasan K3 dan penegakan hukum ketenagakerjaan secara nasional.')

with open('/home/aseps/MCP/storage/reports/dim_resmi_uu23_kemnaker.md', 'w', encoding='utf-8') as mf:
    mf.write('\n'.join(lines))

print('Kemnaker DIM Markdown report generated successfully!')
