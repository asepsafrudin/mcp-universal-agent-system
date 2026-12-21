# TASK-297: Kurasi Taksonomi Formal Pemerintahan pada Landing Page Evaluasi UU 23/2014

**Dibuat:** 2026-10-28  
**Status:** BACKLOG (diparkir 2026-12-21)
**Priority:** HIGH  
**Assignee:** Antigravity / AI Agent  

---

## 1. Latar Belakang & Tujuan

Halaman muka (`landing-enduser.html`) proyek Evaluasi UU 23/2014 saat ini memuat data substansi usulan revisi regulasi pemerintahan daerah yang sangat kaya (778 usulan aktif dari 40 instansi pemda dan K/L). Namun, elemen antarmuka utama (Judul, Header H1/H2, Sub-title/Lead, dan Keterangan Panduan) sebelumnya masih memakai gaya bahasa web teknis/kasual informal (contoh: *"Di bagian mana UU 23/2014 ingin diubah?"*, *"Pasal yang paling sering diusulkan / ramai"*, *"Tiga lapis naskah"*, *"Sebagian besar bersifat perbaikan"*, *"Kanal baca"*).

Untuk memenuhi standar penerimaan pimpinan kementerian (Kemendagri / BPHN / Kemenkumham / Ditjen Bangda) serta pemerintah daerah, tampilan dan redaksional harus diangkat menjadi **dokumen kerja / instrumen kebijakan formal** yang berwibawa, akuntabel, presisi, serta selaras dengan kaidah perancangan peraturan perundang-undangan (UU No. 12 Tahun 2011 jo UU No. 13 Tahun 2022) dan tata naskah dinas pemerintahan (Permendagri No. 1 Tahun 2023).

---

## 2. Ruang Lingkup Perubahan (Scope of Work)

Perubahan dilakukan secara terukur dan menyeluruh (*end-to-end*):
1. **Artefak Antarmuka Utama (`design/landing-enduser.html`):**
   - `<title>` dan `<meta name="description">`
   - Header Brand Navigasi & Eyebrow Tag
   - Header Utama `<h1>` dan Paragraf Pengantar / Lead
   - Label Metrik Kunci (Statistik Makro 4 Kolom)
   - Header `<h2>` dan Paragraf Deskripsi pada seluruh seksi:
     - `#struktur`: Anatomi Objek Regulasi (Batang Tubuh, Lampiran Urusan, Kajian Akademik)
     - Sistematika Bab UU (Tabel 1)
     - `#peta-pasal`: Matriks Densitas Perubahan Pasal Batang Tubuh
     - `#pasal-ramai`: Klaster Prioritas Materi Muatan Pasal Krusial
     - `#pola`: Tipologi dan Karakteristik Usulan Perubahan Norma
     - `#lampiran`: Harmonisasi Pembagian Urusan Pemerintahan Konkuren
     - `#pengusul`: Rekapitulasi Aspirasi Pemangku Kepentingan (K/L dan Pemda)
   - Callout edukasi ("Cara membaca data ini" → "Pedoman Penafsiran Data dan Inventarisasi Masalah")
   - Footer dan Status Atribusi Data Kedinasan.
2. **Kanal Pengantar / Internal (`serve/serve_reports.py`):**
   - Penyelarasan judul portal dan teks pembuka dari *"Kanal Baca"* menjadi *"Portal Telaah dan Evaluasi Kebijakan UU 23/2014"*.
3. **Penyelarasan Dokumentasi Proyek (`docs/` & `README.md`):**
   - Menambahkan berkas dokumentasi kanonik `docs/kurasi-taksonomi-formal-landingpage.md` yang merinci standar istilah, padanan birokrasi, dan justifikasi yuridis.
   - Memperbarui `docs/keputusan.md` dengan entri keputusan baru terkait standardisasi taksonomi formal landing page.

---

## 3. Rencana Eksekusi Bertahap (Chunking)

### Fase 1: Pembuatan Dokumen Kebijakan Taksonomi di `docs/`
- Menuliskan `docs/kurasi-taksonomi-formal-landingpage.md` berisi kamus istilah dan pemetaan komparatif (informal vs birokrasi formal).
- Mencatat keputusan kurasi taksonomi di `docs/keputusan.md`.

### Fase 2: Refactoring Redaksional Antarmuka `design/landing-enduser.html`
- Memperbarui title, meta, hero, header h1/h2, sub-title, stat labels, dan footer pada `design/landing-enduser.html`.
- Memastikan struktur tag HTML, selector CSS, ID elemen DOM (`id="hUsulan"`, `id="sUsulan"`, `id="babTable"`, dll.) dan skrip JS tetap **100% utuh dan tidak rusak**.

### Fase 3: Penyesuaian Teks Pendukung di `serve/serve_reports.py`
- Menyesuaikan header pengantar di `_internal_page` agar senada dengan taksonomi formal.

### Fase 4: Pengujian & Verifikasi Kualitas
- Menjalankan uji regresi unit test (`test_insight.py` dan runner terkait via shell tool).
- Memverifikasi integritas file HTML dan ketiadaan error sintaks.
- Mencatat bukti eksekusi dan memperbarui status task manifest.

---

## 4. Acceptance Criteria

- [ ] Seluruh judul, sub-judul, dan header di `design/landing-enduser.html` telah mengadopsi taksonomi formal birokrasi pemerintahan tanpa nada bahasa blog/kasual.
- [ ] ID DOM JavaScript, binding data interaktif, dan fungsi drawer panel berjalan normal tanpa regresi.
- [ ] Tersedia dokumen pedoman kurasi di `docs/kurasi-taksonomi-formal-landingpage.md`.
- [ ] Catatan keputusan resmi ditambahkan di `docs/keputusan.md`.
- [ ] Test suite `tests/test_insight.py` lulus (exit code 0).
- [ ] Tidak ada modifikasi destruktif pada data master JSONL maupun skrip compiler hulu.

---

## 5. Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-10-28 | ACTIVE | agent | Rencana task dibuat dan disetujui untuk eksekusi terstruktur |
