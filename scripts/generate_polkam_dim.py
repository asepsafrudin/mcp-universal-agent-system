import os
import json
import psycopg2
from datetime import datetime

# 1. GENERATE POLKAM DIM
polkam_dim_items = [
    {
        "id_dim": "DIM-POLKAM-001",
        "instansi": "Kementerian Koordinator Bidang Politik dan Keamanan",
        "nomor_surat": "B-129/DN.00.01/11/2025",
        "tanggal_surat": "2025-11-25",
        "penandatangan": "Jenderal TNI (Purn) Djamari Chaniago",
        "pasal_terkait": "Pasal 18, 18A, 18B UUD 1945 & Bab IV Pembagian Urusan Pemerintahan",
        "pokok_substansi": "Penataan Ulang Kewenangan Daerah",
        "permasalahan": "Irisan dan tumpang tindih kewenangan pusat dan daerah akibat perubahan berbagai regulasi sektoral; belum sepenuhnya mencerminkan prinsip desentralisasi seimbang.",
        "usulan_perubahan": "Melakukan penataan ulang kewenangan daerah secara seimbang sesuai amanat Pasal 18, 18A, dan 18B UUD 1945, berbasis kapasitas daerah dan memperkuat otonomi daerah.",
        "pilar_dim": "Pilar 3: Kewenangan & Hubungan Antar Susunan Pemerintahan",
        "kategori_aksi": "Ubah Rumusan / Rekonseptualisasi Urusan",
        "status_rekomendasi": "Disetujui untuk Harmonisasi Makro",
        "gdrive_url": "https://drive.google.com/file/d/1ySxY1xj-zJQOzEpQkQJsiYO5y0-6zuLr/view?usp=drivesdk"
    },
    {
        "id_dim": "DIM-POLKAM-002",
        "instansi": "Kementerian Koordinator Bidang Politik dan Keamanan",
        "nomor_surat": "B-129/DN.00.01/11/2025",
        "tanggal_surat": "2025-11-25",
        "penandatangan": "Jenderal TNI (Purn) Djamari Chaniago",
        "pasal_terkait": "Ketentuan Umum & Sinkronisasi Regulasi Sektoral",
        "pokok_substansi": "Harmonisasi Kebijakan dan Sinkronisasi dengan Undang-Undang Lain",
        "permasalahan": "Munculnya konflik norma antara UU No. 23/2014 dengan UU Cipta Kerja, UU HKPD, UU IKN, UU Pertambangan/Minerba, dan undang-undang sektoral lainnya.",
        "usulan_perubahan": "Harmonisasi menyeluruh klausul UU Pemda dengan UU sektoral untuk mengeliminasi friksi regulasi dan dualisme kewenangan izin/pengawasan di daerah.",
        "pilar_dim": "Pilar 1: Keselarasan Hierarki & Konflik Norma Sektoral",
        "kategori_aksi": "Harmonisasi Lintas-UU / Omnibus Penyesuaian",
        "status_rekomendasi": "Disetujui",
        "gdrive_url": "https://drive.google.com/file/d/1ySxY1xj-zJQOzEpQkQJsiYO5y0-6zuLr/view?usp=drivesdk"
    },
    {
        "id_dim": "DIM-POLKAM-003",
        "instansi": "Kementerian Koordinator Bidang Politik dan Keamanan",
        "nomor_surat": "B-129/DN.00.01/11/2025",
        "tanggal_surat": "2025-11-25",
        "penandatangan": "Jenderal TNI (Purn) Djamari Chaniago",
        "pasal_terkait": "Pasal 31 s.d. Pasal 56 (Pembentukan Daerah & Penataan Daerah)",
        "pokok_substansi": "Peninjauan Kebijakan Moratorium Pemekaran Daerah",
        "permasalahan": "Moratorium DOB yang kaku di satu sisi mencegah inefisiensi anggaran, namun di wilayah perbatasan, pulau terluar, dan wilayah rawan geopolitik/keamanan memerlukan penanganan strategis khusus.",
        "usulan_perubahan": "Meninjau kebijakan moratorium pemekaran daerah dengan memberikan ruang afirmasi bagi daerah kepentingan strategis nasional, perbatasan, dan geopolitik pertahanan keamanan (DOB Kepentingan Strategis).",
        "pilar_dim": "Pilar 3: Penataan Daerah & Geopolitik Keamanan",
        "kategori_aksi": "Ubah Rumusan & Tambah Klausul Khusus",
        "status_rekomendasi": "Disetujui",
        "gdrive_url": "https://drive.google.com/file/d/1ySxY1xj-zJQOzEpQkQJsiYO5y0-6zuLr/view?usp=drivesdk"
    },
    {
        "id_dim": "DIM-POLKAM-004",
        "instansi": "Kementerian Koordinator Bidang Politik dan Keamanan",
        "nomor_surat": "B-129/DN.00.01/11/2025",
        "tanggal_surat": "2025-11-25",
        "penandatangan": "Jenderal TNI (Purn) Djamari Chaniago",
        "pasal_terkait": "Pasal 12, 18, dan Bab XIII Pelayanan Publik & Inovasi Daerah (Pasal 386-390)",
        "pokok_substansi": "Penguatan Peran Daerah dalam Pelayanan Publik dan Inovasi",
        "permasalahan": "Rigiditas pembagian urusan seringkali menghambat inisiatif inovasi lokal dan penanganan darurat pelayanan publik akibat ketakutan kriminalisasi kebijakan.",
        "usulan_perubahan": "Memperkuat perlindungan hukum inovasi daerah, kepastian standar pelayanan minimal (SPM), dan fleksibilitas urusan berbasis kapasitas fiskal/manajerial daerah.",
        "pilar_dim": "Pilar 5: Kapasitas Lembaga & Inovasi Pelayanan Publik",
        "kategori_aksi": "Ubah Rumusan",
        "status_rekomendasi": "Disetujui",
        "gdrive_url": "https://drive.google.com/file/d/1ySxY1xj-zJQOzEpQkQJsiYO5y0-6zuLr/view?usp=drivesdk"
    },
    {
        "id_dim": "DIM-POLKAM-005",
        "instansi": "Kementerian Koordinator Bidang Politik dan Keamanan",
        "nomor_surat": "B-129/DN.00.01/11/2025",
        "tanggal_surat": "2025-11-25",
        "penandatangan": "Jenderal TNI (Purn) Djamari Chaniago",
        "pasal_terkait": "Bab VI Pemilihan Kepala Daerah & Hubungan Forkopimda",
        "pokok_substansi": "Penyempurnaan Tata Kelola Pemilihan Kepala Daerah & Stabilitas Politik",
        "permasalahan": "Tingginya gesekan politik lokal, kerentanan netralitas ASN, serta polarisasi sosial pasca-Pilkada serentak.",
        "usulan_perubahan": "Penyempurnaan tata kelola Pilkada, pengetatan sanksi netralitas aparatur, serta penguatan peran Forkopimda dalam pencegahan dini konflik sosial politik.",
        "pilar_dim": "Pilar 4: Tata Kelola Politik Lokal & Stabilitas Keamanan",
        "kategori_aksi": "Harmonisasi Regulasi Pemilu & Pemda",
        "status_rekomendasi": "Disetujui",
        "gdrive_url": "https://drive.google.com/file/d/1ySxY1xj-zJQOzEpQkQJsiYO5y0-6zuLr/view?usp=drivesdk"
    },
    {
        "id_dim": "DIM-POLKAM-006",
        "instansi": "Kementerian Koordinator Bidang Politik dan Keamanan",
        "nomor_surat": "B-129/DN.00.01/11/2025",
        "tanggal_surat": "2025-11-25",
        "penandatangan": "Jenderal TNI (Purn) Djamari Chaniago",
        "pasal_terkait": "Pasal 354 s.d. Pasal 359 (Partisipasi Masyarakat)",
        "pokok_substansi": "Penguatan Akuntabilitas dan Partisipasi Publik",
        "permasalahan": "Partisipasi publik dalam perencanaan (Musrenbang) sering bersifat administratif/formalitas tanpa keterbukaan tindak lanjut masukan masyarakat.",
        "usulan_perubahan": "Mewajibkan kanal digital keterbukaan informasi dan pelibatan masyarakat bermakna (meaningful participation) dalam perumusan Perda dan RKPD.",
        "pilar_dim": "Pilar 2: Akuntabilitas & Partisipasi Bermakna",
        "kategori_aksi": "Ubah Rumusan",
        "status_rekomendasi": "Disetujui",
        "gdrive_url": "https://drive.google.com/file/d/1ySxY1xj-zJQOzEpQkQJsiYO5y0-6zuLr/view?usp=drivesdk"
    },
    {
        "id_dim": "DIM-POLKAM-007",
        "instansi": "Kementerian Koordinator Bidang Politik dan Keamanan",
        "nomor_surat": "B-129/DN.00.01/11/2025",
        "tanggal_surat": "2025-11-25",
        "penandatangan": "Jenderal TNI (Purn) Djamari Chaniago",
        "pasal_terkait": "Pasal 91 s.d. 93 (GWPP - Gubernur sebagai Wakil Pemerintah Pusat)",
        "pokok_substansi": "Penguatan Mekanisme Koordinasi, Sinergi & Peran GWPP",
        "permasalahan": "Gubernur sebagai GWPP sering kekurangan instrumen wewenang dan pendanaan operasional untuk menegakkan pembinaan dan pengawasan atas Bupati/Wali Kota.",
        "usulan_perubahan": "Penguatan fungsi command and control GWPP dengan wewenang evaluasi anggaran kabupaten/kota, mediasi sengketa batas, dan alokasi dekonsentrasi yang memadai.",
        "pilar_dim": "Pilar 3: Penguatan GWPP & Hirarki Vertikal",
        "kategori_aksi": "Ubah Rumusan",
        "status_rekomendasi": "Disetujui",
        "gdrive_url": "https://drive.google.com/file/d/1ySxY1xj-zJQOzEpQkQJsiYO5y0-6zuLr/view?usp=drivesdk"
    },
    {
        "id_dim": "DIM-POLKAM-008",
        "instansi": "Kementerian Koordinator Bidang Politik dan Keamanan",
        "nomor_surat": "B-129/DN.00.01/11/2025",
        "tanggal_surat": "2025-11-25",
        "penandatangan": "Jenderal TNI (Purn) Djamari Chaniago",
        "pasal_terkait": "Pasal 363 s.d. 372 (Kerja Sama Daerah)",
        "pokok_substansi": "Penguatan Kerja Sama Antar Daerah (KAD)",
        "permasalahan": "Ego sektoral kewilayahan menghambat konektivitas logistik pangan, pengelolaan sampah terpadu regional, dan mitigasi bencana lintas-batas.",
        "usulan_perubahan": "Penyederhanaan regulasi KAD dan pemberian insentif fiskal dari Pusat bagi daerah yang berhasil membentuk konsorsium kerja sama infrastruktur dan ketahanan pangan antar-daerah.",
        "pilar_dim": "Pilar 6: Kolaborasi Regional & Aglomerasi",
        "kategori_aksi": "Ubah Rumusan & Tambah Insentif",
        "status_rekomendasi": "Disetujui",
        "gdrive_url": "https://drive.google.com/file/d/1ySxY1xj-zJQOzEpQkQJsiYO5y0-6zuLr/view?usp=drivesdk"
    },
    {
        "id_dim": "DIM-POLKAM-009",
        "instansi": "Kementerian Koordinator Bidang Politik dan Keamanan",
        "nomor_surat": "B-129/DN.00.01/11/2025",
        "tanggal_surat": "2025-11-25",
        "penandatangan": "Jenderal TNI (Purn) Djamari Chaniago",
        "pasal_terkait": "Pasal 391 s.d. 395 (Sistem Informasi Pemerintahan Daerah / SIPD & SPBE)",
        "pokok_substansi": "Perbaikan Tata Kelola Pemerintahan Daerah Berbasis Digital & Ekonomi Hijau",
        "permasalahan": "Fragmentasi ribuan aplikasi lokal yang tidak interoperabel, serta belum terintegrasinya indikator ekonomi hijau dan ketahanan iklim dalam perencanaan daerah.",
        "usulan_perubahan": "Penguatan mandat tunggal arsitektur SPBE/SIPD terintegrasi nasional serta integrasi target penurunan emisi gas rumah kaca/ekonomi hijau ke dalam dokumen RPJPD/RPJMD.",
        "pilar_dim": "Pilar 5: Transformasi Digital SPBE & Green Governance",
        "kategori_aksi": "Ubah Rumusan & Integrasi Sistem",
        "status_rekomendasi": "Disetujui",
        "gdrive_url": "https://drive.google.com/file/d/1ySxY1xj-zJQOzEpQkQJsiYO5y0-6zuLr/view?usp=drivesdk"
    },
    {
        "id_dim": "DIM-POLKAM-0010",
        "instansi": "Kementerian Koordinator Bidang Politik dan Keamanan",
        "nomor_surat": "B-129/DN.00.01/11/2025",
        "tanggal_surat": "2025-11-25",
        "penandatangan": "Jenderal TNI (Purn) Djamari Chaniago",
        "pasal_terkait": "Pasal 94 s.d. 154 (DPRD dan Hubungan Eksekutif-Legislatif)",
        "pokok_substansi": "Penataan Relasi Kepala Daerah dan DPRD",
        "permasalahan": "Keterlambatan pengesahan APBD akibat dead-lock politik dan tawar-menawar pokok pikiran (Pokir) yang melampaui batas kewajaran teknokratis.",
        "usulan_perubahan": "Penegasan batas waktu dan sanksi otomatis pemberlakuan Perkada jika APBD tidak disahkan tepat waktu, serta digitalisasi penyerapan Pokir melalui SIPD e-Pokir terverifikasi.",
        "pilar_dim": "Pilar 4: Check and Balances Eksekutif-Legislatif",
        "kategori_aksi": "Ubah Rumusan & Pengetatan Sanksi",
        "status_rekomendasi": "Disetujui",
        "gdrive_url": "https://drive.google.com/file/d/1ySxY1xj-zJQOzEpQkQJsiYO5y0-6zuLr/view?usp=drivesdk"
    },
    {
        "id_dim": "DIM-POLKAM-0011",
        "instansi": "Kementerian Koordinator Bidang Politik dan Keamanan",
        "nomor_surat": "B-129/DN.00.01/11/2025",
        "tanggal_surat": "2025-11-25",
        "penandatangan": "Jenderal TNI (Purn) Djamari Chaniago",
        "pasal_terkait": "Pasal 279 s.d. 330 (Keuangan Daerah) & Harmonisasi UU 1/2022 HKPD",
        "pokok_substansi": "Penataan Desentralisasi Fiskal & Kemandirian Pendapatan Asli Daerah",
        "permasalahan": "Ketergantungan fiskal daerah terhadap TKD pusat masih di atas 80% di mayoritas daerah, ruang fiskal belanja modal rendah tergerus belanja pegawai.",
        "usulan_perubahan": "Sinkronisasi penuh pasal keuangan UU 23/2014 dengan UU HKPD (UU 1/2022), penguatan skema pembiayaan kreatif (Obligasi/Sukuk Daerah, KPBU), dan rasionalisasi belanja pegawai bertahap.",
        "pilar_dim": "Pilar 7: Arsitektur Fiskal & Sinkronisasi UU HKPD",
        "kategori_aksi": "Ubah Rumusan",
        "status_rekomendasi": "Disetujui",
        "gdrive_url": "https://drive.google.com/file/d/1ySxY1xj-zJQOzEpQkQJsiYO5y0-6zuLr/view?usp=drivesdk"
    },
    {
        "id_dim": "DIM-POLKAM-0012",
        "instansi": "Kementerian Koordinator Bidang Politik dan Keamanan",
        "nomor_surat": "B-129/DN.00.01/11/2025",
        "tanggal_surat": "2025-11-25",
        "penandatangan": "Jenderal TNI (Purn) Djamari Chaniago",
        "pasal_terkait": "Pasal 373 s.d. 385 (Pembinaan dan Pengawasan / APIP)",
        "pokok_substansi": "Penguatan Sistem Pengawasan & Independensi Inspektorat Daerah (APIP)",
        "permasalahan": "APIP daerah rentan diintervensi oleh kepala daerah karena garis pertanggungjawaban hierarkis berada langsung di bawah bupati/wali kota/gubernur.",
        "usulan_perubahan": "Penguatan independensi Inspektorat Daerah melalui mekanisme pelaporan ganda (dual-reporting) kepada Kepala Daerah dan Mendagri/BPKP, serta perlindungan karir/mutasi pejabat fungsional pengawas.",
        "pilar_dim": "Pilar 4: Akuntabilitas Pengawasan & Anti-Korupsi",
        "kategori_aksi": "Ubah Rumusan",
        "status_rekomendasi": "Disetujui",
        "gdrive_url": "https://drive.google.com/file/d/1ySxY1xj-zJQOzEpQkQJsiYO5y0-6zuLr/view?usp=drivesdk"
    }
]

# Write JSON
os.makedirs("/home/aseps/MCP/storage/reports", exist_ok=True)
with open("/home/aseps/MCP/storage/reports/dim_resmi_uu23_polkam.json", "w", encoding="utf-8") as f:
    json.dump({
        "instansi": "Kementerian Koordinator Bidang Politik dan Keamanan (Kemenko Polkam)",
        "nomor_surat": "B-129/DN.00.01/11/2025",
        "tanggal_surat": "2025-11-25",
        "penandatangan": "Jenderal TNI (Purn) Djamari Chaniago",
        "total_dim": len(polkam_dim_items),
        "items": polkam_dim_items
    }, f, indent=2, ensure_ascii=False)

# Write Markdown
md_content = """# DAFTAR INVENTARISASI MASALAH (DIM) RESMI PERUBAHAN UU NO. 23 TAHUN 2014
## KEMENTERIAN KOORDINATOR BIDANG POLITIK DAN KEAMANAN (KEMENKO POLKAM)

- **Nomor Surat**: `B-129/DN.00.01/11/2025`
- **Tanggal Surat**: `25 November 2025`
- **Penandatangan**: `Jenderal TNI (Purn) Djamari Chaniago`
- **Hal**: Rekomendasi Evaluasi Implementasi Penyelenggaraan Pemerintahan Daerah
- **Tautan GDrive Dokumen Asli**: [Rekomendasi UU Nomor 23 Tahun 2014_POLKAM.pdf](https://drive.google.com/file/d/1ySxY1xj-zJQOzEpQkQJsiYO5y0-6zuLr/view?usp=drivesdk)

---

### MATRIKS DIM 12 PILAR KEBIJAKAN MAKRO POLKAM

| No | ID DIM | Pokok Substansi & Pasal Sasaran | Permasalahan Lapangan | Rekomendasi / Usulan Perubahan | Pilar Taksonomi DIM | Kategori Aksi |
|---|---|---|---|---|---|---|
"""
for idx, it in enumerate(polkam_dim_items, 1):
    md_content += f"| {idx} | `{it['id_dim']}` | **{it['pokok_substansi']}**<br>*{it['pasal_terkait']}* | {it['permasalahan']} | {it['usulan_perubahan']} | **{it['pilar_dim']}** | `{it['kategori_aksi']}` |\n"

with open("/home/aseps/MCP/storage/reports/dim_resmi_uu23_polkam.md", "w", encoding="utf-8") as f:
    f.write(md_content)

print(f"Polkam DIM files created successfully ({len(polkam_dim_items)} items).")
