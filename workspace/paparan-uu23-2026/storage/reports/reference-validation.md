# Validasi Rujukan Hukum

Dibuat: 2026-10-24T14:45:57

Mesin: `legal_citations` (parser sitasi → atribusi → resolver).
ERROR = pasal tidak ada pada hukum yang pasti; WARNING = hukum belum terdaftar,
pasal belum dapat divalidasi, konteks ambigu, atau pasal dicabut; INFO = errata diterapkan.

## Ringkasan

- Sumber dipindai: **17**
- Sitasi ditemukan: **565**
- Temuan: **50** (0 ERROR, 43 WARNING, 7 INFO)

| Kode | Jumlah |
| :--- | ---: |
| PASAL_SEBAGIAN_DICABUT | 19 |
| PASAL_DICABUT | 15 |
| HUKUM_TIDAK_TERDAFTAR | 7 |
| ERRATA_TERKOREKSI | 5 |
| PASAL_SISIPAN | 2 |
| RUJUKAN_TANPA_KONTEKS | 2 |

## Per Sumber

| Sumber | Halaman/Kartu | Sitasi | ERROR | WARNING | INFO |
| :--- | ---: | ---: | ---: | ---: | ---: |
| bahan-sekretaris-29-april-2026 | 37 | 63 | 0 | 24 | 0 |
| pengantar-diskusi-uu-23 | 11 | 79 | 0 | 12 | 0 |
| evaluasi-uu-23-tahun-2014 | 18 | 62 | 0 | 3 | 1 |
| fgd-revisi-uu-23-2014-copy | 94 | 58 | 0 | 2 | 0 |
| revisi-peningkatan-kapasitas-pemda-dalam-revisi-uu-23-tahin-2014 | 76 | 9 | 0 | 1 | 0 |
| revisi-strategi-penguatan-urusan-keuangan-dan-binwas-pemda | 26 | 7 | 0 | 1 | 0 |
| 0583-surat-ke-uke-i-lingkup-kemendagri-dan-bnpp-terkait-rekomendasi-ar | 4 | 8 | 0 | 0 | 0 |
| 20260714sdp-iipg-sinkronisasi-kemendagri-2026 | 16 | 10 | 0 | 0 | 0 |
| bahan-dir-perencanaan-rakor-revisi-uu-no-23-tahun-2014-tentang-pemda-2 | 25 | 89 | 0 | 0 | 2 |
| bahan-polkam-paparan-rakor-masukan-uu-pemda-29-april-2026 | 41 | 43 | 0 | 0 | 2 |
| diskusi-kemendagri-9-maret-2026 | 15 | 0 | 0 | 0 | 0 |
| materi-fitra-fgd-dagri-uu-23-tahun-2014 | 21 | 18 | 0 | 0 | 0 |
| menyoal-otonomindaerah-setelah-13-tahun-uu-pemda | 16 | 9 | 0 | 0 | 0 |
| paparan-rakor-uu-pemda-2026 | 41 | 46 | 0 | 0 | 2 |
| rekomendasi-penataan-desentralisasi-dan-kewenangan | 40 | 21 | 0 | 0 | 0 |
| share-bahan-paparan-pkdtkd-rekomendasi-revisi-uu-23-tahun-2014 | 19 | 23 | 0 | 0 | 0 |
| share-bappenas-paparan-rekomendasi-urusan-dan-kebijakan-fiskal-revisi | 22 | 20 | 0 | 0 | 0 |

## Temuan

- **INFO** `PASAL_SISIPAN` — Pasal 292A pada UU-23-2014 adalah sisipan oleh UU-6-2023 [bahan-dir-perencanaan-rakor-revisi-uu-no-23-tahun-2014-tentang-pemda-2 hlm 8]
  - sitasi: `Pasal 292A` (atribusi: context)
  - konteks: …Menjadi Undang-Undang | Pasal 16, Pasal 250, Pasal 251, Pasal 252, Pasal 260, Penyisipan Pasal 292A, Pasal 300 dihapus, Pasal 349, Pasal 350, Penyisipan Pasal 402A, | | 4. | UU No 1 Tahun 2…
- **INFO** `PASAL_SISIPAN` — Pasal 402A pada UU-23-2014 adalah sisipan oleh UU-6-2023 [bahan-dir-perencanaan-rakor-revisi-uu-no-23-tahun-2014-tentang-pemda-2 hlm 8]
  - sitasi: `Pasal 402A` (atribusi: context)
  - konteks: …52, Pasal 260, Penyisipan Pasal 292A, Pasal 300 dihapus, Pasal 349, Pasal 350, Penyisipan Pasal 402A, | | 4. | UU No 1 Tahun 2026 Tentang Penyesuaian Pidana | Perubahan terhadap Pasal 238 da…
- **INFO** `ERRATA_TERKOREKSI` — ERR-001: 'Pasal 68 Perpres No. 141 Tahun 2024' dikoreksi menjadi 'Pasal 68 Permenko Polkam No. 6 Tahun 2024' [bahan-polkam-paparan-rakor-masukan-uu-pemda-29-april-2026 hlm 3]
  - sitasi: `Pasal 68 Perpres No. 141 Tahun 2024` (atribusi: errata)
  - konteks: …## Fungsi Asdep Desentralisasi & Otonomi Daerah Berdasarkan Pasal 68 Permenko Polkam No. 6 Tahun 2024, Asisten Deputi Koordinasi Desentralisasi dan Otonomi Daerah menyelenggarakan fungs…
- **WARNING** `PASAL_SEBAGIAN_DICABUT` — Pasal 1 pada UU-23-2014 berstatus SEBAGIAN — dicabut oleh UU-1-2022 Pasal 189 ayat (1) (cakupan: angka 30; angka 38; angka 47 sampai dengan angka 49) [bahan-sekretaris-29-april-2026 hlm 13]
  - sitasi: `Pasal 1 angka 30` (atribusi: paragraph)
  - konteks: …elenggaraan pemerintahan daerah??? **Dengan ditetapkannya UU No. 1 Tahun 2022, ketentuan Pasal 1 angka 30, Pasal 1 angka 38, Pasal L angka 47 sampai dengan angka 49, Pasal 245 sepanjang terkait d…
- **WARNING** `PASAL_SEBAGIAN_DICABUT` — Pasal 1 pada UU-23-2014 berstatus SEBAGIAN — dicabut oleh UU-1-2022 Pasal 189 ayat (1) (cakupan: angka 30; angka 38; angka 47 sampai dengan angka 49) [bahan-sekretaris-29-april-2026 hlm 13]
  - sitasi: `Pasal 1 angka 38` (atribusi: paragraph)
  - konteks: …ntahan daerah??? **Dengan ditetapkannya UU No. 1 Tahun 2022, ketentuan Pasal 1 angka 30, Pasal 1 angka 38, Pasal L angka 47 sampai dengan angka 49, Pasal 245 sepanjang terkait dengan Pajak Daerah…
- **WARNING** `PASAL_SEBAGIAN_DICABUT` — Pasal 1 pada UU-23-2014 berstatus SEBAGIAN — dicabut oleh UU-1-2022 Pasal 189 ayat (1) (cakupan: angka 30; angka 38; angka 47 sampai dengan angka 49) [bahan-sekretaris-29-april-2026 hlm 13]
  - sitasi: `Pasal L angka 47` (atribusi: paragraph)
  - konteks: …**Dengan ditetapkannya UU No. 1 Tahun 2022, ketentuan Pasal 1 angka 30, Pasal 1 angka 38, Pasal L angka 47 sampai dengan angka 49, Pasal 245 sepanjang terkait dengan Pajak Daerah dan Retribusi Dae…
- **WARNING** `PASAL_SEBAGIAN_DICABUT` — Pasal 245 pada UU-23-2014 berstatus SEBAGIAN — dicabut oleh UU-1-2022 Pasal 189 ayat (1) (cakupan: sepanjang terkait dengan Pajak Daerah dan Retribusi Daerah) [bahan-sekretaris-29-april-2026 hlm 13]
  - sitasi: `Pasal 245` (atribusi: paragraph)
  - konteks: …2, ketentuan Pasal 1 angka 30, Pasal 1 angka 38, Pasal L angka 47 sampai dengan angka 49, Pasal 245 sepanjang terkait dengan Pajak Daerah dan Retribusi Daerah, Pasal 279, Pasal 285 ayat (2)…
- **WARNING** `PASAL_DICABUT` — Pasal 279 pada UU-23-2014 berstatus DICABUT — dicabut oleh UU-1-2022 Pasal 189 ayat (1) [bahan-sekretaris-29-april-2026 hlm 13]
  - sitasi: `Pasal 279` (atribusi: paragraph)
  - konteks: …ai dengan angka 49, Pasal 245 sepanjang terkait dengan Pajak Daerah dan Retribusi Daerah, Pasal 279, Pasal 285 ayat (2) huruf a angka 1 sampai dengan angka 4, Pasal 288 sampai dengan Pasal…
- **WARNING** `PASAL_SEBAGIAN_DICABUT` — Pasal 285 pada UU-23-2014 berstatus SEBAGIAN — dicabut oleh UU-1-2022 Pasal 189 ayat (1) (cakupan: ayat (2) huruf a angka 1 sampai dengan angka 4) [bahan-sekretaris-29-april-2026 hlm 13]
  - sitasi: `Pasal 285 ayat (2) huruf a angka 1` (atribusi: paragraph)
  - konteks: …ngka 49, Pasal 245 sepanjang terkait dengan Pajak Daerah dan Retribusi Daerah, Pasal 279, Pasal 285 ayat (2) huruf a angka 1 sampai dengan angka 4, Pasal 288 sampai dengan Pasal 291, Pasal 296, Pasal 302, Pasal 324…
- **WARNING** `PASAL_DICABUT` — Pasal 288 pada UU-23-2014 berstatus DICABUT — dicabut oleh UU-1-2022 Pasal 189 ayat (1) [bahan-sekretaris-29-april-2026 hlm 13]
  - sitasi: `Pasal 288` (atribusi: paragraph)
  - konteks: …an Retribusi Daerah, Pasal 279, Pasal 285 ayat (2) huruf a angka 1 sampai dengan angka 4, Pasal 288 sampai dengan Pasal 291, Pasal 296, Pasal 302, Pasal 324, dan Pasal 325 Undang-Undang Nom…
- **WARNING** `PASAL_DICABUT` — Pasal 291 pada UU-23-2014 berstatus DICABUT — dicabut oleh UU-1-2022 Pasal 189 ayat (1) [bahan-sekretaris-29-april-2026 hlm 13]
  - sitasi: `Pasal 291` (atribusi: paragraph)
  - konteks: …al 279, Pasal 285 ayat (2) huruf a angka 1 sampai dengan angka 4, Pasal 288 sampai dengan Pasal 291, Pasal 296, Pasal 302, Pasal 324, dan Pasal 325 Undang-Undang Nomor 23 Tahun 2014 tentang…
- **WARNING** `PASAL_DICABUT` — Pasal 296 pada UU-23-2014 berstatus DICABUT — dicabut oleh UU-1-2022 Pasal 189 ayat (1) [bahan-sekretaris-29-april-2026 hlm 13]
  - sitasi: `Pasal 296` (atribusi: paragraph)
  - konteks: …al 285 ayat (2) huruf a angka 1 sampai dengan angka 4, Pasal 288 sampai dengan Pasal 291, Pasal 296, Pasal 302, Pasal 324, dan Pasal 325 Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintah…
- **WARNING** `PASAL_DICABUT` — Pasal 302 pada UU-23-2014 berstatus DICABUT — dicabut oleh UU-1-2022 Pasal 189 ayat (1) [bahan-sekretaris-29-april-2026 hlm 13]
  - sitasi: `Pasal 302` (atribusi: paragraph)
  - konteks: …(2) huruf a angka 1 sampai dengan angka 4, Pasal 288 sampai dengan Pasal 291, Pasal 296, Pasal 302, Pasal 324, dan Pasal 325 Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah d…
- **WARNING** `PASAL_DICABUT` — Pasal 324 pada UU-23-2014 berstatus DICABUT — dicabut oleh UU-1-2022 Pasal 189 ayat (1) [bahan-sekretaris-29-april-2026 hlm 13]
  - sitasi: `Pasal 324` (atribusi: paragraph)
  - konteks: …a angka 1 sampai dengan angka 4, Pasal 288 sampai dengan Pasal 291, Pasal 296, Pasal 302, Pasal 324, dan Pasal 325 Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah dicabut dan…
- **WARNING** `PASAL_DICABUT` — Pasal 325 pada UU-23-2014 berstatus DICABUT — dicabut oleh UU-1-2022 Pasal 189 ayat (1) [bahan-sekretaris-29-april-2026 hlm 13]
  - sitasi: `Pasal 325` (atribusi: paragraph)
  - konteks: …i dengan angka 4, Pasal 288 sampai dengan Pasal 291, Pasal 296, Pasal 302, Pasal 324, dan Pasal 325 Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah dicabut dan dinyatakan tida…
- **WARNING** `PASAL_SEBAGIAN_DICABUT` — Pasal 245 pada UU-23-2014 berstatus SEBAGIAN — dicabut oleh UU-1-2022 Pasal 189 ayat (1) (cakupan: sepanjang terkait dengan Pajak Daerah dan Retribusi Daerah) [evaluasi-uu-23-tahun-2014 hlm 3]
  - sitasi: `Pasal 245` (atribusi: context)
  - konteks: …41) 5. Penetapan (Pasal 242-243) 6. Pengundangan (Pasal 244) 7. Evaluasi Rancangan Perda (Pasal 245)** 3…
- **WARNING** `PASAL_SEBAGIAN_DICABUT` — Pasal 245 pada UU-23-2014 berstatus SEBAGIAN — dicabut oleh UU-1-2022 Pasal 189 ayat (1) (cakupan: sepanjang terkait dengan Pajak Daerah dan Retribusi Daerah) [evaluasi-uu-23-tahun-2014 hlm 7]
  - sitasi: `Pasal 245` (atribusi: default)
  - konteks: …## c.. Evaluasi Rancangan Perda Pasal 245 Undang-Undang 23 Tahun 2014 tentang Pemerintahan Daerah mengatur bahwa Rancangan Perda Pr…
- **WARNING** `PASAL_SEBAGIAN_DICABUT` — Pasal 1 pada UU-23-2014 berstatus SEBAGIAN — dicabut oleh UU-1-2022 Pasal 189 ayat (1) (cakupan: angka 30; angka 38; angka 47 sampai dengan angka 49) [fgd-revisi-uu-23-2014-copy hlm 48]
  - sitasi: `pasal l` (atribusi: default)
  - konteks: …yentuh ke desain kelembagaan atau didorong menjadi UU perkotaan sendiri selaras Terdapat pasal lanjutan sampai di 359.…
- **WARNING** `PASAL_DICABUT` — Pasal 279 pada UU-23-2014 berstatus DICABUT — dicabut oleh UU-1-2022 Pasal 189 ayat (1) [fgd-revisi-uu-23-2014-copy hlm 50]
  - sitasi: `Pasal 279` (atribusi: inherited)
  - konteks: …H, jika perubahan maksimal maka diubah menjadi PERIMBANGAN KEMBALI dan konsisten. Daerah Pasal 279 sd pasal 330 ### BAHKAN DIKUATKAN DENGAN UU TERSENDIRI ### UNDANG-UNDANG REPUBLIK INDON…
- **INFO** `ERRATA_TERKOREKSI` — ERR-001: 'Pasal 68 Perpres No. 141 Tahun 2024' dikoreksi menjadi 'Pasal 68 Permenko Polkam No. 6 Tahun 2024' [paparan-rakor-uu-pemda-2026 hlm 3]
  - sitasi: `Pasal 68 Perpres No. 141 Tahun 2024` (atribusi: errata)
  - konteks: …## Asdep Desentralisasi & Otonomi Daerah Berdasarkan Pasal 68 Permenko Polkam No. 6 Tahun 2024, Asisten Deputi Koordinasi Desentralisasi dan Otonomi Daerah menyelenggarakan fungs…
- **WARNING** `HUKUM_TIDAK_TERDAFTAR` — UU 1/1945 tidak terdaftar di katalog/registry (belum terverifikasi) [pengantar-diskusi-uu-23 hlm 2]
  - sitasi: `UU 1/1945` (atribusi: explicit)
  - konteks: …an-satuan pemerintahan daerah yang bersifat khusus atau bersifat istimewa yang diatur ## UU 1/1945 ttg Kedudukan Komite dengan Undang-undang.**) 2) Negara mengakui dan menghormati kesatua…
- **WARNING** `HUKUM_TIDAK_TERDAFTAR` — UU 2/1948 tidak terdaftar di katalog/registry (belum terverifikasi) [pengantar-diskusi-uu-23 hlm 2]
  - sitasi: `UU 2/1948` (atribusi: explicit)
  - konteks: …at dan prinsip Negara Kesatuan Republik Indonesia, yang diatur dalam undangundang. **) **UU 2/1948 Ttg Pemerintahan Daerah UU 23/2014 ttg Pemerintahan Daerah (Mengatur pembagian urusan <sp…
- **WARNING** `HUKUM_TIDAK_TERDAFTAR` — UU 5/1974 tidak terdaftar di katalog/registry (belum terverifikasi) [pengantar-diskusi-uu-23 hlm 2]
  - sitasi: `UU 5/1974` (atribusi: explicit)
  - konteks: …ala daerah menjadi Pilkada langsung, Diubah dua kali: UU 22/1999 ttg Pemerintahan Daerah. UU 5/1974 ttg UU 18/1965 ttg Pokok-Pokok Pemerintahan di Daerah (Sentralistik, Pokok-Pokok Pemerint…
- **WARNING** `HUKUM_TIDAK_TERDAFTAR` — UU 18/1965 tidak terdaftar di katalog/registry (belum terverifikasi) [pengantar-diskusi-uu-23 hlm 2]
  - sitasi: `UU 18/1965` (atribusi: explicit)
  - konteks: …jadi Pilkada langsung, Diubah dua kali: UU 22/1999 ttg Pemerintahan Daerah. UU 5/1974 ttg UU 18/1965 ttg Pokok-Pokok Pemerintahan di Daerah (Sentralistik, Pokok-Pokok Pemerintahan (pasca-Ref…
- **WARNING** `HUKUM_TIDAK_TERDAFTAR` — UU 1/1957 tidak terdaftar di katalog/registry (belum terverifikasi) [pengantar-diskusi-uu-23 hlm 2]
  - sitasi: `UU 1/1957` (atribusi: explicit)
  - konteks: …di Daerah (Sentralistik, Pokok-Pokok Pemerintahan (pasca-Reformasi, diiringi dg lahirnya UU 1/1957 ttg pemerintahan (absolut, konkuren ,pilihan), SPM, RPJPD/RPJMD, struktur DPRD Pokok-Poko…
- **WARNING** `HUKUM_TIDAK_TERDAFTAR` — UU No. 8/2005 tidak terdaftar di katalog/registry (belum terverifikasi) [pengantar-diskusi-uu-23 hlm 2]
  - sitasi: `UU No. 8/2005` (atribusi: explicit)
  - konteks: …PKI) UU 25/1999 ttg Perimbangan Keu Era Orde Baru, berlaku 25 tahun) Perpu No. 3/2005 jo. UU No. 8/2005 dan UU No. 12/2008 )**…
- **WARNING** `HUKUM_TIDAK_TERDAFTAR` — UU No. 12/2008 tidak terdaftar di katalog/registry (belum terverifikasi) [pengantar-diskusi-uu-23 hlm 2]
  - sitasi: `UU No. 12/2008` (atribusi: explicit)
  - konteks: …g Perimbangan Keu Era Orde Baru, berlaku 25 tahun) Perpu No. 3/2005 jo. UU No. 8/2005 dan UU No. 12/2008 )**…
- **WARNING** `PASAL_SEBAGIAN_DICABUT` — Pasal 1 pada UU-23-2014 berstatus SEBAGIAN — dicabut oleh UU-1-2022 Pasal 189 ayat (1) (cakupan: angka 30; angka 38; angka 47 sampai dengan angka 49) [pengantar-diskusi-uu-23 hlm 4]
  - sitasi: `pasal l` (atribusi: default)
  - konteks: …Prolegnas Prioritas 2025/2026) | Bab XII BUMD (Psl. 331–343), serta tersebar di beberapa pasal lain seperti Psl. 1 angka 40, Psl. 134 ayat (1) huruf c, dan Psl. 298 ayat (5) huruf c; Bab…
- **WARNING** `PASAL_SEBAGIAN_DICABUT` — Pasal 285 pada UU-23-2014 berstatus SEBAGIAN — dicabut oleh UU-1-2022 Pasal 189 ayat (1) (cakupan: ayat (2) huruf a angka 1 sampai dengan angka 4) [pengantar-diskusi-uu-23 hlm 4]
  - sitasi: `Pasal 285` (atribusi: default)
  - konteks: …a 40, Psl. 134 ayat (1) huruf c, dan Psl. 298 ayat (5) huruf c; Bab VIII Keuangan Daerah (Pasal 285–309); Bab X Perencanaan Pembangunan Daerah | | 2. | RUU 1/2015 ttg Pilkada dan RUU 7/2017…
- **WARNING** `RUJUKAN_TANPA_KONTEKS` — Rujukan 'Pasal 22' tidak dapat dipastikan hukumnya [revisi-peningkatan-kapasitas-pemda-dalam-revisi-uu-23-tahin-2014 hlm 25]
  - sitasi: `Pasal 22` (atribusi: none)
  - konteks: …andian; 17. Kebudayaan; 18. Perpustakaan; dan 19. Kearsiapan. dan 8. transmigrasi.** 25 Pasal 22…
- **WARNING** `RUJUKAN_TANPA_KONTEKS` — Rujukan 'Pasal 22' tidak dapat dipastikan hukumnya [revisi-strategi-penguatan-urusan-keuangan-dan-binwas-pemda hlm 8]
  - sitasi: `Pasal 22` (atribusi: none)
  - konteks: …sandian; 17. Kebudayaan; 18. Perpustakaan; dan 19. Kearsiapan. dan 8. transmigrasi.** 8 Pasal 22…
- **INFO** `ERRATA_TERKOREKSI` — ERR-001: 'Pasal 68 Perpres No. 141 Tahun 2024' dikoreksi menjadi 'Pasal 68 Permenko Polkam No. 6 Tahun 2024' [bahan-polkam-paparan-rakor-masukan-uu-pemda-29-april-2026 kartu hlm 3]
  - sitasi: `Pasal 68 Perpres No. 141 Tahun 2024` (atribusi: errata)
  - konteks: …bijakan Pemantauan, Evaluasi & Pelaporan 141 Nomor Perpres 2024 Tahun Perpres Berdasarkan Pasal 68 Permenko Polkam No. 6 Tahun 2024, Asisten Deputi Koordinasi Desentralisasi dan Otonomi Daerah menyelenggarakan fungs…
- **WARNING** `PASAL_SEBAGIAN_DICABUT` — Pasal 1 pada UU-23-2014 berstatus SEBAGIAN — dicabut oleh UU-1-2022 Pasal 189 ayat (1) (cakupan: angka 30; angka 38; angka 47 sampai dengan angka 49) [bahan-sekretaris-29-april-2026 kartu hlm 13]
  - sitasi: `Pasal 1 angka 30` (atribusi: default)
  - konteks: …enyelenggaraan pemerintahan daerah??? Dengan ditetapkannya UU No. 1 Tahun 2022, ketentuan Pasal 1 angka 30, Pasal 1 angka 38, Pasal 1 angka 47 sampai dengan angka 49, Pasal 245 sepanjang terkait d…
- **WARNING** `PASAL_SEBAGIAN_DICABUT` — Pasal 1 pada UU-23-2014 berstatus SEBAGIAN — dicabut oleh UU-1-2022 Pasal 189 ayat (1) (cakupan: angka 30; angka 38; angka 47 sampai dengan angka 49) [bahan-sekretaris-29-april-2026 kartu hlm 13]
  - sitasi: `Pasal 1 angka 38` (atribusi: default)
  - konteks: …erintahan daerah??? Dengan ditetapkannya UU No. 1 Tahun 2022, ketentuan Pasal 1 angka 30, Pasal 1 angka 38, Pasal 1 angka 47 sampai dengan angka 49, Pasal 245 sepanjang terkait dengan Pajak Daerah…
- **WARNING** `PASAL_SEBAGIAN_DICABUT` — Pasal 1 pada UU-23-2014 berstatus SEBAGIAN — dicabut oleh UU-1-2022 Pasal 189 ayat (1) (cakupan: angka 30; angka 38; angka 47 sampai dengan angka 49) [bahan-sekretaris-29-april-2026 kartu hlm 13]
  - sitasi: `Pasal 1 angka 47` (atribusi: default)
  - konteks: …? Dengan ditetapkannya UU No. 1 Tahun 2022, ketentuan Pasal 1 angka 30, Pasal 1 angka 38, Pasal 1 angka 47 sampai dengan angka 49, Pasal 245 sepanjang terkait dengan Pajak Daerah dan Retribusi Dae…
- **WARNING** `PASAL_SEBAGIAN_DICABUT` — Pasal 245 pada UU-23-2014 berstatus SEBAGIAN — dicabut oleh UU-1-2022 Pasal 189 ayat (1) (cakupan: sepanjang terkait dengan Pajak Daerah dan Retribusi Daerah) [bahan-sekretaris-29-april-2026 kartu hlm 13]
  - sitasi: `Pasal 245` (atribusi: default)
  - konteks: …2, ketentuan Pasal 1 angka 30, Pasal 1 angka 38, Pasal 1 angka 47 sampai dengan angka 49, Pasal 245 sepanjang terkait dengan Pajak Daerah dan Retribusi Daerah, Pasal 279, Pasal 285 ayat (2)…
- **WARNING** `PASAL_DICABUT` — Pasal 279 pada UU-23-2014 berstatus DICABUT — dicabut oleh UU-1-2022 Pasal 189 ayat (1) [bahan-sekretaris-29-april-2026 kartu hlm 13]
  - sitasi: `Pasal 279` (atribusi: default)
  - konteks: …ai dengan angka 49, Pasal 245 sepanjang terkait dengan Pajak Daerah dan Retribusi Daerah, Pasal 279, Pasal 285 ayat (2) huruf a angka 1 sampai dengan angka 4, Pasal 288 sampai dengan Pasal…
- **WARNING** `PASAL_SEBAGIAN_DICABUT` — Pasal 285 pada UU-23-2014 berstatus SEBAGIAN — dicabut oleh UU-1-2022 Pasal 189 ayat (1) (cakupan: ayat (2) huruf a angka 1 sampai dengan angka 4) [bahan-sekretaris-29-april-2026 kartu hlm 13]
  - sitasi: `Pasal 285 ayat (2) huruf a angka 1` (atribusi: default)
  - konteks: …ngka 49, Pasal 245 sepanjang terkait dengan Pajak Daerah dan Retribusi Daerah, Pasal 279, Pasal 285 ayat (2) huruf a angka 1 sampai dengan angka 4, Pasal 288 sampai dengan Pasal 291, Pasal 296, Pasal 302, Pasal 324…
- **WARNING** `PASAL_DICABUT` — Pasal 288 pada UU-23-2014 berstatus DICABUT — dicabut oleh UU-1-2022 Pasal 189 ayat (1) [bahan-sekretaris-29-april-2026 kartu hlm 13]
  - sitasi: `Pasal 288` (atribusi: default)
  - konteks: …an Retribusi Daerah, Pasal 279, Pasal 285 ayat (2) huruf a angka 1 sampai dengan angka 4, Pasal 288 sampai dengan Pasal 291, Pasal 296, Pasal 302, Pasal 324, dan Pasal 325 Undang-Undang Nom…
- **WARNING** `PASAL_DICABUT` — Pasal 291 pada UU-23-2014 berstatus DICABUT — dicabut oleh UU-1-2022 Pasal 189 ayat (1) [bahan-sekretaris-29-april-2026 kartu hlm 13]
  - sitasi: `Pasal 291` (atribusi: default)
  - konteks: …al 279, Pasal 285 ayat (2) huruf a angka 1 sampai dengan angka 4, Pasal 288 sampai dengan Pasal 291, Pasal 296, Pasal 302, Pasal 324, dan Pasal 325 Undang-Undang Nomor 23 Tahun 2014 tentang…
- **WARNING** `PASAL_DICABUT` — Pasal 296 pada UU-23-2014 berstatus DICABUT — dicabut oleh UU-1-2022 Pasal 189 ayat (1) [bahan-sekretaris-29-april-2026 kartu hlm 13]
  - sitasi: `Pasal 296` (atribusi: default)
  - konteks: …al 285 ayat (2) huruf a angka 1 sampai dengan angka 4, Pasal 288 sampai dengan Pasal 291, Pasal 296, Pasal 302, Pasal 324, dan Pasal 325 Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintah…
- **WARNING** `PASAL_DICABUT` — Pasal 302 pada UU-23-2014 berstatus DICABUT — dicabut oleh UU-1-2022 Pasal 189 ayat (1) [bahan-sekretaris-29-april-2026 kartu hlm 13]
  - sitasi: `Pasal 302` (atribusi: default)
  - konteks: …(2) huruf a angka 1 sampai dengan angka 4, Pasal 288 sampai dengan Pasal 291, Pasal 296, Pasal 302, Pasal 324, dan Pasal 325 Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah d…
- **WARNING** `PASAL_DICABUT` — Pasal 324 pada UU-23-2014 berstatus DICABUT — dicabut oleh UU-1-2022 Pasal 189 ayat (1) [bahan-sekretaris-29-april-2026 kartu hlm 13]
  - sitasi: `Pasal 324` (atribusi: default)
  - konteks: …a angka 1 sampai dengan angka 4, Pasal 288 sampai dengan Pasal 291, Pasal 296, Pasal 302, Pasal 324, dan Pasal 325 Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah dicabut dan…
- **WARNING** `PASAL_DICABUT` — Pasal 325 pada UU-23-2014 berstatus DICABUT — dicabut oleh UU-1-2022 Pasal 189 ayat (1) [bahan-sekretaris-29-april-2026 kartu hlm 13]
  - sitasi: `Pasal 325` (atribusi: default)
  - konteks: …i dengan angka 4, Pasal 288 sampai dengan Pasal 291, Pasal 296, Pasal 302, Pasal 324, dan Pasal 325 Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah dicabut dan dinyatakan tida…
- **WARNING** `PASAL_SEBAGIAN_DICABUT` — Pasal 245 pada UU-23-2014 berstatus SEBAGIAN — dicabut oleh UU-1-2022 Pasal 189 ayat (1) (cakupan: sepanjang terkait dengan Pajak Daerah dan Retribusi Daerah) [evaluasi-uu-23-tahun-2014 kartu hlm 7]
  - sitasi: `Pasal 245` (atribusi: default)
  - konteks: …uang daerah evaluasi Menteri gubernur 2014 Tahun Undang-Undang 23 23 Undang-Undang 23 245 Pasal 245 Pasal 245 Undang-Undang 23 Tahun 2014 tentang Pemerintahan Daerah mengatur bahwa Rancanga…
- **INFO** `ERRATA_TERKOREKSI` — ERR-002: 'Tahun Undang-Undang Nomor 2 Tahun 2022' dikoreksi menjadi 'Tahun Perppu Nomor 2 Tahun 2022' [evaluasi-uu-23-tahun-2014 kartu hlm 8]
  - sitasi: `Tahun Undang-Undang Nomor 2 Tahun 2022` (atribusi: errata)
  - konteks: …an/atau instansi vertikal 251 Pasal yang diubah 23 Undang-Undang Nomor 23 Tahun 2014 2022 Tahun Perppu Nomor 2 Tahun 2022 agar tidak bertentangan dengan ketentuan peraturan perundang- undangan yang lebih tinggi, asas p…
- **INFO** `ERRATA_TERKOREKSI` — ERR-001: 'Pasal 68 Perpres No. 141 Tahun 2024' dikoreksi menjadi 'Pasal 68 Permenko Polkam No. 6 Tahun 2024' [paparan-rakor-uu-pemda-2026 kartu hlm 3]
  - sitasi: `Pasal 68 Perpres No. 141 Tahun 2024` (atribusi: errata)
  - konteks: …Evaluasi & Pelaporan 141 Perpres No. 141 Tahun 2024 2014 UU No. 23 Tahun 2014 Berdasarkan Pasal 68 Permenko Polkam No. 6 Tahun 2024, Asisten Deputi Koordinasi Desentralisasi dan Otonomi Daerah menyelenggarakan fungs…
- **WARNING** `PASAL_SEBAGIAN_DICABUT` — Pasal 1 pada UU-23-2014 berstatus SEBAGIAN — dicabut oleh UU-1-2022 Pasal 189 ayat (1) (cakupan: angka 30; angka 38; angka 47 sampai dengan angka 49) [pengantar-diskusi-uu-23 kartu hlm 4]
  - sitasi: `pasal l` (atribusi: default)
  - konteks: …– Prolegnas Prioritas 2025/2026) Bab XII BUMD (Psl. 331–343), serta tersebar di beberapa pasal lain seperti Psl. 1 angka 40, Psl. 134 ayat (1) huruf c, dan Psl. 298 ayat (5) huruf c; Bab…
- **WARNING** `PASAL_SEBAGIAN_DICABUT` — Pasal 285 pada UU-23-2014 berstatus SEBAGIAN — dicabut oleh UU-1-2022 Pasal 189 ayat (1) (cakupan: ayat (2) huruf a angka 1 sampai dengan angka 4) [pengantar-diskusi-uu-23 kartu hlm 4]
  - sitasi: `Pasal 285` (atribusi: default)
  - konteks: …a 40, Psl. 134 ayat (1) huruf c, dan Psl. 298 ayat (5) huruf c; Bab VIII Keuangan Daerah (Pasal 285–309); Bab X Perencanaan Pembangunan Daerah RUU 1/2015 ttg Pilkada dan RUU 7/2017 ttg Pemi…
- **WARNING** `PASAL_SEBAGIAN_DICABUT` — Pasal 1 pada UU-23-2014 berstatus SEBAGIAN — dicabut oleh UU-1-2022 Pasal 189 ayat (1) (cakupan: angka 30; angka 38; angka 47 sampai dengan angka 49) [pengantar-diskusi-uu-23 kartu hlm 5]
  - sitasi: `Pasal 1` (atribusi: default)
  - konteks: …Pembagian wilayah negara Kekuasaan pemerintahan Urusan pemerintahan di daerah provinsi 1 Pasal 1 3 Pasal 3 4 Pasal 4 5 Pasal 5 18 Pasal 18 21 Pasal 21 22 Pasal 22 26 Pasal 26 27 Pasal 27…
