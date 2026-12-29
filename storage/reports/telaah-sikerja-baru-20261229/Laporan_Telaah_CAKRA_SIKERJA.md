# Laporan Telaah Substantif & Implementatif — "Sikerja Baru" (CAKRA, Permendagri 23/2026, SE Tunjangan Kinerja)

- **Tanggal telaah:** 29 Desember 2026
- **Fokus:** (1) Substantif — isi, norma, konsistensi, kualitas pengaturan; (2) Implementatif — kesiapan operasional Ditjen Bina Pembangunan Daerah
- **Metode:** Desk review atas 6 dokumen sumber; ekstraksi teks digital (pdftotext/PyMuPDF/python-pptx); OCR `oar-ocr` (Tier 2, `:8007`) untuk SE pindaian; verifikasi visual halaman kunci; verifikasi aritmetika/tanggal dengan kode Python
- **Sumber (folder `sikerja baru`, read-only, SHA-256 cocok)**:
  1. `Permendagri No. 23 Tahun 2026.pdf` (20 hlm)
  2. `SE Tunjangan Kinerja_261202_114843.pdf` (3 hlm, pindaian)
  3. `Manual_Book_Aplikasi_CAKRA.pdf` (10 hlm)
  4. `160726 Bahan Coaching Clinic Aplikasi CAKRA_Bangda.pptx` (20 slide)
  5. `R2_bahan sosialisasi cakra bangda.pdf` (13 hlm)
  6. `R2_bahan sosialisasi cakra bangda.pptx` (13 slide)
- **Label bukti:** **[F]** fakta terverifikasi langsung pada dokumen; **[I]** inferensi/analisis; **[V]** perlu verifikasi/pendapat pihak berwenang.
- **Redaksi:** nama/kontak person (PII) dihapus dari laporan ini.

---

## Ringkasan Eksekutif

1. **Inventaris utuh.** Keenam berkas terverifikasi SHA-256 identik dengan checklist awal (lihat `inventaris_verifikasi.json`). SE tanpa text layer → di-OCR dengan `oar-ocr` (`ocr_extract_text`, mode standard) dan halaman kritis diverifikasi visual.
2. **Anomali OCR terklarifikasi secara visual:**
   - Nomor SE adalah **100.4.4.1/9857/SJ** (hlm. 1). Bacaan OCR `100.4.4.4.1/9857/SJ` **salah baca**; slide 11 R2 benar. **[F]**
   - Rujukan SE butir 7 adalah **"Pasal 25 huruf f"** Permendagri 23/2026 (hlm. 2), bukan "Pasal S7 huruf f" sebagaimana hasil OCR. **[F]**
   - Tanggal SE **1 Desember 2026**, ditandatangani **a.n. Menteri Dalam Negeri, Sekretaris Jenderal** (hlm. 3). **[F]**
   - **Temuan drafting pada SE butir 7:** judul Permendagri dikutip sebagai "Tata Cara **Pembayaran** Tunjangan Kinerja…" padahal judul resmi adalah "Tata Cara **Pemberian** Tunjangan Kinerja…" (hlm. 2). **[F]**
3. **Temuan substantif paling berdampak (risiko sengketa/tunjangan):**
   - **Ambiguitas besar Pasal 24 ayat (4)–(5) vs Lampiran huruf A**: frasa "berlaku untuk triwulan selanjutnya setiap bulannya" berbenturan dengan formula "Akumulasi per tiga bulan persentase pengurangan". Apakah potongan 15% dikenakan tiap bulan selama 3 bulan (efektif 9%/bulan × 3) atau sekali per triwulan? **[F] bunyi norma; [I] dampak; [V] tafsir resmi.** (Permendagri hlm. 11–12, 16)
   - **Konflik tarif "tidak mengisi Daftar Hadir Elektronik"**: Pasal 25 huruf e + Pasal 27 ayat (1) = **5% per hari kerja**, sedangkan Lampiran huruf E (TL2) dan F (PSW2) = **1% per hari kerja** untuk tidak mengisi DHE saat masuk/pulang. Overlap norma dengan tarif berbeda. **[F] / [V]**
   - **Ketidakselarasan tenggat**: Pasal 12 ayat (2) pembayaran paling lambat **tanggal 15** bulan berikutnya, sedangkan Pasal 23 ayat (1) laporan penilaian kinerja paling lambat **tanggal 17** bulan berikutnya. **[F] / [I]** perlu penegasan apakah dua objek laporan berbeda.
   - **Celah delegasi**: Pasal 14 ayat (3) huruf b mengamanatkan "pola distribusi predikat kinerja triwulan", tetapi tidak ada angka distribusi di Permendagri/Lampiran. R2 slide 8 memuat angka (maks. 70%/min. 60%/min. 10%) **tanpa sumber** dan memakai istilah di luar Permendagri ("Kurang/misconduct", "Butuh Perbaikan/Cukup"). **[F] / [V]**
   - **Konsep "Evaluasi Kinerja Tahun 2026"** dipakai SE butir 6 huruf b sebagai dasar tunjangan Jan–Mar 2027, tetapi tidak didefinisikan di Permendagri 23/2026 (yang mengenal EKP triwulanan dan Pasal 24 ayat (5) berbasis predikat triwulan IV tahun sebelumnya). **[F] / [V]**
   - **Nama sistem tidak dinormakan**: Permendagri hanya menyebut "sistem informasi manajemen kinerja yang dikelola Kementerian" (Pasal 13 ayat (1), hlm. 7), tanpa menyebut CAKRA/Sikerja. Bahan sosialisasi memisahkan CAKRA (kinerja organisasi) dan Sikerja Baru (kinerja individu/pegawai) (R2 slide 3–4), sehingga perlu kejelasan sistem mana yang memenuhi Pasal 13–14 dan SE butir 5–6. **[F] / [V]**
4. **Temuan implementatif paling kritis:**
   - Snapshot CAKRA per **21 Des 2026 08.30 WIB**: Ditjen Bina Bangda (UKE I), seluruh 6 UKE II, dan seluruh Tim Kerja **NKO 0% — SANGAT KURANG** (R2 slide 10; slide 11 PDF terverifikasi visual). **[F]**
   - Tenggat **31 Des 2026** untuk input & evidence CAKRA dan penyelesaian Evaluasi Kinerja Tahun 2026 → **2 hari kalender tersisa / 3 hari kerja termasuk hari ini (29–31 Des 2026)** pada tanggal telaah. **[F] + perhitungan kode.**
   - Jika predikat organisasi tetap "Sangat Kurang", aturan distribusi R2 slide 8 butir 5 mensyaratkan **minimal 60% pegawai berpredikat "Sangat Kurang"** dan tidak ada yang "Sangat Baik"; dikombinasikan Pasal 24 ayat (3) huruf c → pengurangan **15% komponen EKP = 9% dari total tunjangan** per bulan (jika dibaca tafsir Lampiran). **[I] — bergantung tafsir Pasal 24 ayat (4).**
   - Kesiapan administratif: **SK/Surat Tugas Tim Kerja 2026 Sekretariat PUU ditemukan di master data** (`storage/admin_data/master_tim_kerja_bangda_2026.json`, 381 baris, kompilasi 10 SK/Surat Tugas 28 Agu 2026; `workspace/korespondensi-server/configs/data/master_struktur_substansi_puu_2026.json`: Surat Tugas No. **800.1.3.1/2737/Bangda**, 1 Apr 2026, ditandatangani Dirjen Bangda, 1 PJ + 3 tim kerja (Penyusunan PUU, Advokasi Hukum, Dokumentasi & Informasi) = 11 personel PUU Sekretariat). **[F] data internal; [V]** dokumen asli bertanda tangan & status unggah ke CAKRA belum ada di 6 berkas; catatan: file master datar mencatat nomor berbeda untuk semua 381 baris (`800.1.3.1/2026/Bangda`) sehingga nomor resmi perlu dikonfirmasi dari dokumen asli. Masih belum ada bukti penetapan **Pejabat Penanggung Jawab/verifikator/operator** (Pasal 5 ayat (3)) maupun SOP evidence. **[V] keberadaan aktual.**
   - Status input manual indikator (Coaching, Juli 2026) masih banyak **"Belum Lengkap"**, 1 indikator "Tidak Ada", 60 dari 80 IKK Eselon II belum diinput, dan 6 indikator belum terakomodir dalam cascading (slide 12–19). **[F] per Juli 2026 — [V] status kini.**
5. **Akuntansi waktu & angka (hasil hitung kode):**
   - Masa 6 bulan Pasal 33 sejak berlaku 5 Nov 2026 → **5 Mei 2027** (181 hari). SE menetapkan EKP mulai April 2027 → lebih awal dari batas, patuh. **[F]+hitung.**
   - Jam kerja Pasal 19 ayat (1): Senin–Kamis 07.30–16.00 (istirahat 1 jam) = 7,5 jam/hari; Jumat 07.30–16.30 (istirahat 1,5 jam) = 7,5 jam → 4×7,5 + 7,5 = **37 jam 30 menit/minggu — konsisten**. **[F]+hitung.**
   - **6.600 menit kerja efektif/bulan** (SE butir 6 huruf a) = **110 jam/bulan** ≈ 14,67 hari kerja @7,5 jam, atau 330 menit/hari jika 20 hari kerja; terhadap standar Des 2026 (23 hari kerja × 450 menit = 10.350 menit) hanya **63,8%**. Dasar/definisi "menit kerja efektif" tidak diatur di Permendagri maupun SE. **[F] angka; [I] implikasi; [V] dasar perhitungan.**
   - Potongan efektif terhadap total tunjangan (Lampiran A: persentase dikalikan komponen): EKP 5/10/15% → **3%/6%/9%**; disiplin 2% → **0,8%**; 5%/hari → **2%**; TL1/PSW1 0,5% → **0,2%**; TL2/PSW2 1% → **0,4%**; batas Pasal 28 = 100%×40% = **40%** total. **[F] rumus + hitung.**
   - 28 Des 2026 = **Senin** (sesuai "Senin, 28 Desember 2026" R2 slide 1); 16 Jul 2026 & 30 Jul 2026 = Kamis. **[F] hitung.**

---

## Metode & Verifikasi

### 1. Inventaris & SHA-256
Terlampir di `inventaris_verifikasi.json` (semua `match_prompt: true`).

### 2. Ekstraksi & OCR
- Permendagri, Manual CAKRA, R2 PDF: text layer utuh (PyMuPDF/pdftotext `-layout`), tidak perlu OCR. **[F]**
- SE: `pdftotext` hanya menghasilkan 3 byte → pindaian; di-OCR via `oar-ocr` (mode `standard`), halaman 1–3 dirender 170 dpi dan diverifikasi visual. **[F]**

### 3. Verifikasi visual (halaman kunci)
| Objek | Hasil visual | Kesimpulan |
|---|---|---|
| SE hlm. 1 | "SURAT EDARAN NOMOR **100.4.4.1/9857/SJ**"; judul "TATA CARA PEMBERIAN TUNJANGAN KINERJA KEMENTERIAN DALAM NEGERI"; butir 1 60%/40% | OCR salah baca nomor; slide 11 R2 benar |
| SE hlm. 2 | Butir 7: "**Pasal 25 huruf f** … tentang Tata Cara **Pembayaran** Tunjangan Kinerja…"; butir 6 huruf b "Evaluasi Kinerja Tahun 2026 … 31 Desember 2026" | OCR "S7" = salah baca; ada typo judul "Pembayaran" |
| SE hlm. 3 | "Ditetapkan di Jakarta pada tanggal **1 Desember 2026**", a.n. Menteri Dalam Negeri, Sekretaris Jenderal, bermeterai/stempel | tanggal & penandatangan terkonfirmasi |
| R2 PDF hlm. 10 | Tabel: Ditjen Bina Bangda (UKE I) = **0, SANGAT KURANG**; 6 UKE II & Tim Kerja = 0, SANGAT KURANG; "Sumber: Aplikasi CAKRA Kemendagri (per 21 Desember 2026 Pkl.08.30 WIB)" | terkonfirmasi; nomor baris "4" → tabel cuplikan |

### 4. Perhitungan logika (Python)
Tersimpan di `verifikasi_logika.json`: tanggal (5 Nov 2026 + 6 bulan = 5 Mei 2027), hari kerja (37 jam 30 menit), setara 6.600 menit, konversi persentase potongan ke total tunjangan, pengujian batas ambang PKO (tidak tumpang tindih: 0→SANGAT KURANG, 20,01→KURANG, 60,01→BUTUH PERBAIKAN, 80,01→BAIK, 100,01→ISTIMEWA), dan peta halaman pasal Permendagri.

---

## BAB A — TELAAH SUBSTANTIF

### A.1 Hierarki & dasar hukum

| ID | Temuan | Dasar/sitasi | Analisis | Dampak | Rekomendasi | Status |
|---|---|---|---|---|---|---|
| A-01 | Permendagri 23/2026 melaksanakan Pasal 10 Perpres 123/2018; mencabut Permendagri 132/2018; berlaku tanggal diundangkan | Menimbang huruf c (hlm. 1); Pasal 34 & 35 (hlm. 14); ditetapkan 21 Okt 2026, diundangkan 5 Nov 2026, BN 2026 No. 773 (hlm. 15) | Hierarki & peralihan bersih; tidak ada norma yang tertinggal menggantung | Payung hukum EKP jelas | Tidak diperlukan perubahan; arsipkan bukti pengundangan | **[F]** |
| A-02 | SE 9857/SJ bertanggal 1 Des 2026 berfungsi sebagai penegasan transisi | SE hlm. 1–3 | SE bukan peraturan perundang-undangan; butir 4–7 menambah ketentuan operasional (kewajiban Sikerja bagi tugas belajar/CPNS, ambang 6.600 menit, apel Senin, evaluasi tahunan 2026) | Perlu ditegaskan bahwa tambahan bersifat instruksi internal dan tidak boleh bertentangan dengan Permendagri | Klarifikasi dalam ND/SE lanjutan bahwa SE tunduk pada Permendagri; rujuk dasar Pasal 33 untuk transisi | **[F]/[I]** |
| A-03 | SE butir 3 tidak memuat ketentuan Pasal 10 ayat (7) (50% bagi PNS tugas belajar melebihi jangka waktu) | SE hlm. 2; Permendagri Pasal 10 ayat (7), hlm. 7 | SE mengutip hanya 100/100/80 | Potensi salah bayar bagi PNS tugas belajar melebihi jangka waktu | Tambahkan rujukan Pasal 10 ayat (7) pada klarifikasi | **[F]** |
| A-04 | SE butir 7 mengutip Pasal 25 huruf f, sedangkan besaran 2% ada di Pasal 27 ayat (3) | SE hlm. 2; Permendagri Pasal 25 huruf f (hlm. 12), Pasal 27 ayat (3) (hlm. 12–13) | Kutipan tidak lengkap (peristiwa vs besaran) | Risiko argumen keberatan "dasar pemotongan tidak dirujuk" | Kutip kedua pasal (Pasal 25 huruf f jo. Pasal 27 ayat (3)) | **[F]** |
| A-05 | Typo judul Permendagri di SE butir 7: "Tata Cara **Pembayaran** Tunjangan Kinerja" | SE hlm. 2 vs judul resmi Permendagri hlm. 1 & Pasal 23 (hlm. 11) | Kesalahan pengutipan judul | Kualitas legal drafting; bisa memantik koreksi administratif | Terbitkan koreksi/erratum atau penegasan judul yang benar | **[F]** |
| A-06 | SE memakai "CPNS"; Permendagri memakai "calon PNS" | SE hlm. 1–2; Permendagri Pasal 1 angka 9, Pasal 10 ayat (6) huruf c (hlm. 3, 7) | Perbedaan nomenklatur | Multitafsir minor dalam sistem/DB | Samakan nomenklatur dalam pedoman teknis | **[F]** |

### A.2 Konsistensi norma internal Permendagri

| ID | Temuan | Dasar/sitasi | Analisis | Dampak | Rekomendasi | Status |
|---|---|---|---|---|---|---|
| A-07 | Definisi EKP: "selama **bulanan atau triwulanan**", tetapi Pasal 10 ayat (3) & Pasal 14 ayat (2) menetapkan **setiap triwulan** | Pasal 1 angka 8 (hlm. 2–3); Pasal 10 ayat (3) (hlm. 6); Pasal 14 ayat (2) (hlm. 8) | Inkonsistensi definisional | Petugas dapat menafsirkan EKP bulanan | Tegaskan EKP=triwulanan; koreksi definisi | **[F]** |
| A-08 | Komponen 60% EKP + 40% disiplin, kumulatif maks 100% | Pasal 10 ayat (5) (hlm. 6); Lampiran huruf A (hlm. 16) | Konsisten antara batang tubuh dan Lampiran | Dasar perhitungan jelas | — | **[F]** |
| A-09 | Ambiguitas penerapan potongan EKP: norma "berlaku **triwulan selanjutnya setiap bulannya**" vs formula "**Akumulasi per tiga bulan** persentase pengurangan" | Pasal 24 ayat (4)–(5) (hlm. 12); Lampiran A (hlm. 16) | Dua bacaan: (i) 15% × 3 bulan (total 45% komponen EKP ≈ 27% total), atau (ii) 15% sekali per triwulan (≈9% total) | **Dampak besar** pada besaran tunjangan & keberatan pegawai | Jelaskan tafsir resmi dalam SE/ND atau pedoman teknis | **[F] bunyi / [I] dampak / [V] tafsir** |
| A-10 | Potongan disiplin "tidak mengisi DHE": **5%/hari** vs Lampiran **0,5%/1%/hari** | Pasal 25 huruf e + Pasal 27 ayat (1) (hlm. 12); Lampiran E (TL1 0,5; TL2 1) & F (PSW1 0,5; PSW2 1) (hlm. 20) | Overlap norma untuk perbutan tidak mengisi DHE saat masuk/pulang | Ketidakpastian tarif; sengketa | Tegaskan hierarki: TL/PSW khusus vs Pasal 27 ayat (1) umum | **[F]** |
| A-11 | Tarif TL/PSW di Lampiran (0,5%/1%) tidak muncul di batang tubuh Pasal 27 ayat (2), hanya "tercantum dalam Lampiran" | Pasal 27 ayat (2) (hlm. 12); Lampiran E–F (hlm. 20) | Norma delegasi ke Lampiran — sah secara teknis, tetapi beban sosialisasi | Pegawai hanya membaca batang tubuh bisa keliru | Sosialisasi wajib menyertakan Lampiran E–F | **[F]** |
| A-12 | Potongan apel/upacara 2% tanpa kualifikasi frekuensi/periode | Pasal 27 ayat (3) (hlm. 12–13); SE butir 7 huruf c (hlm. 2) | Tidak jelas per kejadian atau per hari; juga apakah 2% dari komponen 40% | Hitung gaji/keberatan berpotensi beda | Tegaskan "per kejadian" dan basis komponen disiplin | **[F]/[V]** |
| A-13 | Ketidakselarasan tenggat pembayaran (tgl 15) vs laporan penilaian (tgl 17) | Pasal 12 ayat (2) (hlm. 7); Pasal 23 ayat (1) (hlm. 11) | Laporan setelah pembayaran — apakah objek berbeda? | Risiko keterlambatan pembayaran / administrasi | Klarifikasi alur: rekap bulanan (Pasal 12) vs laporan berkala (Pasal 23) | **[F]/[I]** |
| A-14 | Mekanisme keberatan tidak operasional: hanya "sesuai ketentuan peraturan perundang-undangan" | Pasal 11 (hlm. 7) | Tidak ada tenggat, forum, atau tata cara | Kepastian hukum lemah bagi pegawai | Tetapkan SOP keberatan (tenggat, pejabat, format) melalui ND | **[F]** |
| A-15 | Pembayaran 5 hari kerja setelah rekap lengkap + maks tanggal 15 | Pasal 12 ayat (1)–(2) (hlm. 7) | Konsisten internal | — | — | **[F]** |
| A-16 | Besaran: Pegawai/PPPK 100%; tugas belajar 100%; calon PNS 80%; tugas belajar melebihi jangka waktu 50% | Pasal 10 ayat (6)–(7) (hlm. 7) | Konsisten batang tubuh vs SE kecuali penghilangan ayat (7) (lihat A-03) | — | — | **[F]** |
| A-17 | Mutasi/promosi: hari kerja pertama bulan berkenaan = bulan berkenaan; hari kerja kedua dst = bulan berikutnya | Pasal 10 ayat (8)–(9) (hlm. 7) | Ambiguitas bila tanggal 1 jatuh pada hari libur/akhir pekan | Salah periode bayar | Klarifikasi definisi "hari kerja pertama bulan berkenaan" | **[F]/[V]** |
| A-18 | Predikat kinerja: sangat baik, baik, butuh perbaikan, kurang, sangat kurang | Pasal 14 ayat (6) (hlm. 8) | Taat asas; bahan R2 menambah istilah lain (lihat A-28) | — | — | **[F]** |
| A-19 | "Pola distribusi predikat kinerja" diamanatkan, tetapi tidak ada parameter distribusi di Permendagri/Lampiran | Pasal 14 ayat (3) huruf b (hlm. 8) | Delegasi tanpa pedoman | Berpotensi multitafsir & perbedaan antar unit | Terbitkan pedoman pola distribusi yang sah | **[F]/[V]** |
| A-20 | Batas kumulatif 100% hanya untuk aspek Disiplin Kerja | Pasal 28 (hlm. 13) | Tidak ada batas eksplisit aspek EKP (implisit 15%) | Wajar, tetapi bisa dipertanyakan | Catatan tafsir dalam pedoman | **[F]** |
| A-21 | Jam kerja 37 jam 30 menit/minggu terverifikasi aritmetika | Pasal 19 ayat (1) (hlm. 10) | 4×7,5 + 7,5 = 37,5 jam — cocok | Dasar DHE kuat | Tambahkan catatan Sabtu–Minggu/libur nasional di pedoman | **[F]+hitung** |
| A-22 | Penilaian manual (sistem rusak/belum terdaftar/keadaan kahar), disampaikan ≤3 hari kerja bulan berikutnya, input ≤3 hari kerja | Pasal 17 (hlm. 9) | Konsisten, tetapi istilah "manual" bertabrakan dengan "Input Manual Indikator" CAKRA | Salah paham proses darurat | Bedakan istilah "penilaian manual (Pasal 17)" vs "manual indikator (CAKRA)" | **[F]/[I]** |
| A-23 | Peran & tata kelola: Pejabat Penanggung Jawab, verifikator, operator, pengelola keuangan | Pasal 5–9 (hlm. 4–6) | Rinci per satuan kerja; kewajiban penunjukan oleh Pimpinan Unit Kerja | Bila belum ditetapkan → akuntabilitas kabur | Terbitkan SK penetapan di Ditjen Bangda | **[F]** |
| A-24 | Monitoring sistem oleh Kepala Biro SDM; dukungan mesin (Biro Umum) & infrastruktur (Pusdatin) | Pasal 30 (hlm. 13–14) | Pembagian peran jelas di pusat | — | — | **[F]** |
| A-25 | Masa peralihan: penilaian Pasal 13 ayat (1) paling lambat 6 bulan sejak berlaku | Pasal 33 (hlm. 14); hitung: 5 Nov 2026 + 6 bulan = **5 Mei 2027** | Batas hukum jelas | EKP harus efektif ≤5 Mei 2027 | Catat tanggal ini sebagai hard deadline | **[F]+hitung** |
| A-26 | Tidak ada norma tentang keamanan data/pemisahan akses (bagren vs ketua tim), koreksi data pasca-input, atau audit trail CAKRA | Permendagri tidak memuat; Manual CAKRA tidak memuat peran | Risiko governansi data | Risiko integritas data & pertanggungjawaban | Lengkapi SOP akses, jejak audit, dan koreksi data | **[F]/[I]** |

### A.3 Konsistensi materi SE, CAKRA, dan bahan sosialisasi terhadap norma

| ID | Temuan | Dasar/sitasi | Analisis | Dampak | Rekomendasi | Status |
|---|---|---|---|---|---|---|
| A-27 | CAKRA = "Capaian Akuntabilitas Kinerja Real-time Akurat Terukur" (Manual), tetapi Coaching slide 1 menulis "…Real-time Akurat" tanpa "Terukur" | Manual hlm. 2; Coaching slide 1 | Ekspansi akronim tidak seragam | Kualitas dokumentasi | Samakan di semua materi | **[F]** |
| A-28 | R2 slide 8 memakai istilah "Kurang/misconduct" dan "Butuh Perbaikan/Cukup", di luar lima predikat Pasal 14 ayat (6); angka distribusi (70%/60%/min 10%) tanpa sumber | R2 slide 8; Permendagri Pasal 14 ayat (6) (hlm. 8) | Istilah dan ambang berasal dari acuan lain yang tidak dicantumkan; "misconduct" tak berdefinisi | Multitafsir; risiko sengketa predikat | Cantumkan dasar hukum distribusi; selaraskan istilah | **[F]/[V]** |
| A-29 | R2 slide 7 menetapkan ambang PKO organisasi (Istimewa >100%, dst.) dan normalisasi capaian >110% → 110% di luar Permendagri 23/2026 (yang mengatur EKP pegawai) | R2 slide 6–7; Permendagri tidak mengatur NKO/PKO organisasi | Perlu verifikasi sumber aturan penilaian kinerja organisasi | Keraguan dasar hukum PKO | Verifikasi sumber (peraturan/pedoman penilaian kinerja organisasi) dan cantumkan di bahan | **[V]** |
| A-30 | Pemisahan sistem: CAKRA = kinerja organisasi; Sikerja Baru = kinerja individu; Permendagri menyebut "sistem informasi manajemen kinerja" tanpa nama; SE menyebut "Sistem Informasi Manajemen Kinerja" tanpa menyebut aplikasi | R2 slide 3–4, 11; Permendagri Pasal 13 ayat (1) (hlm. 7); SE hlm. 2 butir 5–6; Manual hlm. 2 | Perlu penegasan: apakah Sikerja Baru = SIM Kinerja Pasal 13? Bagaimana CAKRA (organisasi) dipakai untuk pola distribusi? Integrasi/rekonsiliasi tidak diatur | Risiko dua sistem tidak sinkron; salah sistem dinilai | Keputusan tertulis/ND: penamaan resmi SIM Kinerja, alur data CAKRA→EKP, dan integrasi DHE | **[F]/[V]** |
| A-31 | SE butir 6 huruf b: tunjangan Jan–Mar 2027 berdasarkan "Evaluasi Kinerja Tahun 2026"; Permendagri Pasal 24 ayat (5) menyebut potongan Q1 berdasarkan predikat triwulan IV tahun sebelumnya | SE hlm. 2; Permendagri Pasal 24 ayat (5) (hlm. 12) | "Evaluasi Kinerja Tahun 2026" tidak didefinisikan di Permendagri 23/2026; berpotensi tidak sinkron dengan predikat triwulan IV | Ketidakpastian dasar potongan Q1 2027 | Tegaskan definisi, format, dan kaitan dengan Pasal 24 ayat (5) | **[F]/[V]** |
| A-32 | Manual CAKRA: daftar menu (hlm. 5) menempatkan "Matriks Kinerja" di bawah "Cascading Kinerja", tetapi panduan (hlm. 9) menyuruh "Pilih menu Pengukuran Kinerja → submenu Matriks Kinerja" | Manual hlm. 5 vs hlm. 9 | Kontradiksi panduan menu | Pengguna bingung; kesalahan navigasi | Koreksi manual (satu rujukan menu yang benar) | **[F]** |
| A-33 | Manual tidak memuat: URL aplikasi ("alamat yang telah diberikan", hlm. 2), matriks hak akses, prosedur unggah evidence, troubleshooting | Manual hlm. 2–10 | Kesiapan dokumentasi rendah | Onboarding lambat; beban helpdesk | Lengkapi manual + FAQ + matriks peran | **[F]** |
| A-34 | Coaching slide 2: akun Ketua Tim baru diberikan setelah unggah SK Tim Kerja; sementara diakomodir akun bagren; 8 akun untuk UKE I, bagren, 6 UKE II | Coaching slide 2 | Akun bersama (shared) → risiko akuntabilitas/jejak audit; belum ada SK upload | Ketertelusuran input lemah; risiko keamanan | Terbitkan SK Tim Kerja, buat akun personal Ketua Tim, hentikan pemakaian akun bersama | **[F]** |
| A-35 | Coaching slide 18 menyebut "Ditjen Bina Adwil" pada deck Ditjen Bina Bangda; angka 60 dari 80 (20 perlu dilengkapi) konsisten (60+20=80) | Coaching slide 18 | Kesalahan salin-tempel nama unit; angka konsisten | Kredibilitas data | Perbaiki nama unit & verifikasi ulang angka | **[F]+hitung** |
| A-36 | Status input manual indikator Juli 2026: IKU 2/2 "Belum Lengkap"; IKP 6 item (1 "Tidak Ada", 5 "Belum Lengkap"); IKK 20/20 "Belum Lengkap"; 6 indikator belum terakomodir di cascading | Coaching slide 12–19 | Gap kesiapan data besar | Evidence tidak siap → NKO 0% | Tuntaskan input & evidence; petakan 6 indikator | **[F] per Juli 2026** |
| A-37 | R2 slide 10 kemungkinan kutipan sebagian: nomor baris UKE I "4" | R2 slide 10 | Konteks tabel tidak lengkap (baris 1–3 tidak ditampilkan) | Sulit memverifikasi cakupan seluruh UKE I | Minta tangkapan layar utuh/ekspor daftar CAKRA | **[F]/[V]** |

### A.4 Kualitas drafting & ketertelusuran (ringkas)
- Rujukan pasal pada slide R2 **benar** (Pasal 24 ayat (3) di slide 9; Pasal 33 di slide 11; SE 9857/SJ di slide 11). **[F]**
- SE butir 7 mengutip judul Permendagri salah ("Pembayaran") dan rujukan pasal tidak lengkap (A-04, A-05). **[F]**
- R2 slide 8 & 7 tidak mencantumkan sumber angka/ambang (A-28, A-29). **[F]/[V]**
- Manual CAKRA inkonsisten menu (A-32) dan minim informasi operasional (A-33). **[F]**

### A.5 Risiko substantif (ringkas)
| Risiko | Pemicu | Dampak | Mitigasi yang disarankan |
|---|---|---|---|
| Sengketa besaran potongan EKP | Ambiguitas Pasal 24 ayat (4) vs Lampiran A | Keberatan pegawai, salah hitung tunjangan | Tafsir resmi tertulis + simulasi bersama Biro SDM |
| Sengketa tarif DHE | 5%/hari vs 1%/hari (Lampiran E–F) | Keberatan, inkonsistensi antar unit | Klarifikasi hierarki norma; aplikasi aturan tunggal di sistem |
| NKO 0% → predikat pegawai "Sangat Kurang" | Snapshot 21 Des 2026 & distribusi R2 slide 8 | Potongan 15% komponen EKP untuk ≥60% pegawai | Kejar input/evidence sebelum 31 Des 2026; eskalasi kendala teknis |
| Ketidakpastian tunjangan Jan–Mar 2027 | "Evaluasi Kinerja Tahun 2026" tak berdefinisi & tenggat 31 Des | Gaji/tunjangan tertunda atau salah | Pedoman evaluasi tahunan 2026 tertulis; verifikasi ke Biro SDM |
| Salah sistem (CAKRA vs Sikerja vs SIM Kinerja) | Nama sistem tidak dinormakan | Data penilaian tidak diakui | ND penegasan peran tiap sistem & alur data |
| Dokumen legal tidak lengkap | SE tanpa Pasal 10 ayat (7), typo judul | Kualitas legal, argumen keberatan | Erratum/klarifikasi SE |
| Kesenjangan dokumentasi CAKRA | Manual tanpa URL/peran/troubleshooting | Onboarding buruk | Manual rev. 2 + FAQ + matriks peran |

---

## BAB B — TELAAH IMPLEMENTATIF

### B.1 Tata kelola & peran
- Kepmendagri 000.9-3358 Tahun 2026 membentuk Tim Penerapan Manajemen Kinerja (8 tim: Pembina, Pengarah, Perencanaan, Pengukuran, Penilaian, Pengembangan SI Kinerja, Evaluasi & Perbaikan, Pelaksana). R2 slide 2–3. **[F]**
- Tim Pelaksana meliputi Sekretaris Ditjen Bangda sebagai anggota (R2 slide 3). **[F]**
- Permendagri menetapkan peran Pejabat Penanggung Jawab (Pasal 6), verifikator (Pasal 7), operator (Pasal 8), pengelola keuangan (Pasal 9); untuk Unit Kerja, Pejabat Penanggung Jawab = Sekretaris Unit Kerja (Pasal 6 ayat (1) huruf b, hlm. 5). **[F]**
- **Temuan master data (29 Des 2026):**
  - `storage/admin_data/master_tim_kerja_bangda_2026.json` — 381 baris penugasan hasil kompilasi 10 berkas SK/Surat Tugas (kompilasi 28 Agu 2026); grup **PUU Sekretariat = 11 baris**; unit lain: Dit. SUPD I–IV, Dit. PEIPD, Bagian Perencanaan, Bagian Keuangan, Arsiparis, Evaluasi Urusan Pemerintahan & Penyiapan Materi Pimpinan. **[F] data internal.**
  - `workspace/korespondensi-server/configs/data/master_struktur_substansi_puu_2026.json` — **Surat Tugas No. 800.1.3.1/2737/Bangda tanggal 1 April 2026** oleh Dirjen Bina Pembangunan Daerah; Penanggung Jawab Substansi PUU + **3 tim kerja**: Tim Penyusunan PUU (ketua + 2 anggota), Tim Advokasi Hukum (ketua + 3 anggota), Tim Dokumentasi dan Informasi (ketua + 2 anggota) — total **11 personel**. **[F] data internal.**
  - `config/legal_bot_whitelist.json` menyebut tugas tambahan Ketua Tim Penyusunan PUU: "SK Tim Kerja 2026" — konsisten adanya penugasan 2026. **[F]**
  - **Catatan kualitas data:** JSON master datar melabeli seluruh 381 baris dengan `sk_nomor: 800.1.3.1/2026/Bangda` dan `sk_tanggal: 2026-04-01`, berbeda dari nomor terstruktur `800.1.3.1/2737/Bangda`; berkas sumber `SK Tim Kerja PUU Sekretariat.md` tidak ditemukan lagi di `storage/`. **[F]/[V]**
  - **Belum terdokumentasi di berkas:** dokumen asli Surat Tugas/SK (PDF bertanda tangan), nomor resmi final, notula/daftar hadir sosialisasi 28 Des 2026, SK penetapan PPJ/verifikator/operator (Pasal 5 ayat (3)), dan bukti unggah SK Tim Kerja ke CAKRA (prasyarat akun Ketua Tim, Coaching slide 2). **[V]**

### B.2 Kesiapan aplikasi & akun CAKRA
- 8 akun awal tersedia (UKE I, bagren, 6 UKE II) — Coaching slide 2. Akun Ketua Tim menyusul setelah upload SK Tim Kerja; sementara melalui akun bagren. **[F]**
- Manual: menu Dashboard, Cascading Kinerja (IKU/IKP/IKK/Tim Kerja/Indikator Kinerja KA Tim/Matriks Kinerja), Pengukuran Kinerja Organisasi, Keluar; pengisian Pengukuran Kinerja hanya aktif setelah Manual Indikator diisi (Manual hlm. 5, 7–8). **[F]**
- Belum ada bukti: daftar akun final per tim kerja, matriks hak akses, prosedur reset password (Manual hlm. 4 ada), log kendala teknis (diminta R2 slide 12). **[V]**
- **Risiko:** akun bersama bagren menggerus jejak audit dan akuntabilitas individu; kredensial dalam deck bersama perlu dicek higiene.

### B.3 Status data & temuan lapangan
- Snapshot CAKRA 21 Des 2026 08.30 WIB: Ditjen Bina Bangda (UKE I), 6 UKE II, semua Tim Kerja = NKO **0% / SANGAT KURANG** (R2 slide 10, terverifikasi visual). **[F]**
- Implikasi distribusi (R2 slide 8): bila predikat organisasi "Sangat Kurang" → **min. 60% pegawai "Sangat Kurang"**, min. 10% "Kurang/misconduct"/"Butuh Perbaikan", tidak ada "Sangat Baik" (R2 slide 8 butir 5). Dikaitkan Pasal 24 ayat (3) huruf c: potongan 15% komponen EKP. **[I]**
- Status input indikator: lihat A-36 (kondisi Juli 2026, perlu data terkini). **[V]**

### B.4 Kesiapan waktu & tenggat
| Tenggat | Dasar | Sisa waktu (per 29 Des 2026) | Status |
|---|---|---|---|
| Input & evidence CAKRA | R2 slide 12; SE butir 6 huruf d | **2 hari kalender / 3 hari kerja (29–31 Des)** | **Kritis** |
| Evaluasi Kinerja Tahun 2026 selesai 31 Des 2026 | SE hlm. 2 butir 6 huruf b | sama | **Kritis** (tunjangan Jan–Mar 2027) |
| Input capaian TW I–II CAKRA 30 Jul 2026 | Coaching slide 2 | **sudah lewat** | **[V]** apakah tuntas |
| EKP via SIM Kinerja April 2027 | SE butir 6 huruf c | ±3 bulan | Rencana |
| Batas 6 bulan Pasal 33 | Permendagri Pasal 33, hlm. 14 | **5 Mei 2027** (181 hari sejak 5 Nov 2026) | Terpenuhi bila April 2027 berjalan |

### B.5 Kesiapan SDM, proses & dukungan
- Coaching Clinic CAKRA (nama berkas `160726` → 16 Jul 2026, Kamis — [I]) untuk launching, pemutakhiran manual indikator, input TW I–II. **[F]/[I]**
- Sosialisasi CAKRA Ditjen Bangda 28 Des 2026 (Senin — cocok, hitung) oleh Sekretaris Ditjen. **[F]**
- Kontak person tersedia di Coaching slide 2 — **PII diredaksi**. Tidak ada SLA/helpdesk formal. **[F]**
- Tidak ada bukti pelatihan lanjutan untuk operator/verifikator (bandingkan kewajiban pembinaan Pasal 32 ayat (2): sosialisasi & peningkatan kapasitas). **[F] tidak ada di berkas.**
- Integrasi/rekonsiliasi: Sikerja (menit kerja efektif 6.600/bulan) ↔ CAKRA (organisasi) ↔ SIM Kinerja (EKP) ↔ DHE (disiplin) belum diatur dalam dokumen yang ditelaah. **[F]/[V]**

### B.6 Risiko implementasi & prioritas (rinci di `Rencana_Tindak_Lanjut.md`)
1. **Hari ini–31 Des 2026:** selesaikan input/evidence CAKRA & Evaluasi Kinerja 2026; aktifkan eskalasi kendala harian; verifikasi status NKO terbaru.
2. **Januari 2027:** SK Tim Kerja & akun Ketua Tim; tetapkan Pejabat Penanggung Jawab/verifikator/operator; SOP evidence; perbaiki manual CAKRA.
3. **Februari–Maret 2027:** uji EKP triwulanan, rekonsiliasi Sikerja↔DHE↔CAKRA, pelatihan operator.
4. **April 2027:** go-live EKP via SIM Kinerja; pastikan ≤5 Mei 2027 (Pasal 33).
5. **Berkelanjutan:** klarifikasi tafsir Pasal 24 ayat (4), tarif DHE, tenggat 15 vs 17, distribusi predikat.

---

## Daftar Pertanyaan Terbuka
1. Apakah tersedia data/versi CAKRA yang **lebih baru dari 21 Des 2026 08.30 WIB** (ekspor/tangkapan layar) untuk mengganti snapshot slide 10? **[V]**
2. Apakah **Surat Tugas/SK Tim Kerja 2026** (master data: No. 800.1.3.1/2737/Bangda, 1 April 2026; master datar: 800.1.3.1/2026/Bangda) sudah **diunggah ke CAKRA** untuk membuka akun Ketua Tim, dan berapa nomor resmi yang benar? Apakah SK penetapan Pejabat Penanggung Jawab/verifikator/operator sudah terbit? **[V]**
3. Apakah sudah ada **Evaluasi Kinerja Tahun 2026** yang selesai per 31 Des 2026, dan dalam format apa? **[V]**
4. Bagaimana tafsir resmi **Pasal 24 ayat (4) vs Lampiran A** (potongan EKP per bulan atau per triwulan)? **[V]**
5. Mana aturan yang berlaku untuk **tidak mengisi DHE**: Pasal 27 ayat (1) 5%/hari atau Lampiran E/F 1%/hari? **[V]**
6. Apa dasar/definisi **6.600 menit kerja efektif/bulan** dan bagaimana kaitannya dengan jam kerja 37 jam 30 menit (Pasal 19)? **[V]**
7. Sistem mana yang resmi memenuhi **"sistem informasi manajemen kinerja"** Pasal 13 — Sikerja Baru, CAKRA, atau keduanya? **[V]**
8. Apa sumber angka **pola distribusi predikat** di R2 slide 8 dan ambang PKO slide 7? **[V]**
9. Apakah masih ada dokumen pendukung lain (notula sosialisasi, log kendala, daftar akun, pedoman distribusi)? **[V]**
10. Apakah typo judul SE butir 7 ("Pembayaran") akan dikoreksi melalui erratum/klarifikasi? **[V]**

---

## Lampiran — Keluaran & Bukti
- `Matriks_Substantif_Permendagri23_SE_CAKRA.md`
- `Matriks_Implementatif_Kesiapan_CAKRA.md`
- `Rencana_Tindak_Lanjut.md`
- `inventaris_verifikasi.json` (SHA-256, halaman/slide dirujuk, hasil OCR, anomali, hasil hitung)
- `verifikasi_logika.json` (perhitungan Python)
- Berkas kerja ekstraksi: `storage/tmp/telaah-sikerja-20261229/` (teks, OCR, PNG verifikasi visual)

**Catatan keterbatasan:** telaah ini murni desk review atas 6 berkas; tidak ada akses live CAKRA/SIKERJA/DB. Semua status di luar berkas ditandai **[V]** dan perlu konfirmasi pengguna/pemilik proses.
