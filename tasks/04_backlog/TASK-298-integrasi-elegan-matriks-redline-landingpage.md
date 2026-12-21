# TASK-298: Integrasi Elegan Matriks Komparasi Redline UU 23/2014 pada Landing Page

**Dibuat:** 2026-10-28  
**Status:** BACKLOG (diparkir 2026-12-21)
**Priority:** HIGH  
**Assignee:** Antigravity / AI Agent  

---

## 1. Latar Belakang & Tujuan

Dokumen **`arsip/matriks-komparasi-perubahan-uu23-redline.html`** merupakan artefak analitis sentral proyek Evaluasi UU 23/2014 berukuran ~3,4 MB yang menyajikan perbandingan komprehensif norma hukum (naskah eksisting vs redline usulan, alasan hukum, dan rekomendasi tindak lanjut dalam struktur 5 kolom strict).

Saat ini, dokumen tersebut belum disajikan secara terintegrasi dan menonjol di halaman utama (`design/landing-enduser.html`). Pengguna akhir dan pimpinan birokrasi belum memiliki jembatan visual yang elegan untuk menjelajahi naskah komparasi redline secara terarah. Menanam seluruh dokumen ke dalam iframe akan merusak performa muat halaman (scroll trapping & lambat), sedangkan tautan teks biasa mereduksi nilai strategis riset.

**Tujuan TASK-298:**
Membangun arsitektur penyajian **Executive Instrument Card & Contextual Deep-Linking** pada landing page, sehingga pimpinan dan analis kebijakan dapat mengakses naskah komparasi redline secara elegan, cepat, dan terkontekstualisasi langsung dari visualisasi data makro.

---

## 2. Ruang Lingkup Perubahan (Scope of Work)

1. **Seksi Khusus "Executive Instrument Showcase" di `design/landing-enduser.html`:**
   - Menambahkan seksi baru `#matriks-redline` dengan visual berkelas (*Executive Card*) yang menampilkan:
     - Badge Resmi: `INSTRUMEN KOMPARASI LEGISLATIF · STRUKTUR STRICT (I/II + K1–K4)`.
     - Judul: `Naskah Komparasi Redline dan Harmonisasi Norma UU No. 23/2014`.
     - Deskripsi: Penjelasan fungsi matriks 5 kolom bagi perumusan Naskah Akademik dan RUU.
     - Miniatur Cuplikan Interaktif (*Sample Redline Snippet*) 2–3 pasal krusial (Pasal 12, Pasal 27, dll.) tanpa memuat file berat 3,4 MB.
     - Aksi Panggilan (*Call to Action*): Tombol primer `Buka Matriks Komparasi Penuh ↗` menuju `/arsip/matriks-komparasi-perubahan-uu23-redline.html` (membuka tab kerja baru) dan tombol panduan pembacaan.
2. **Navigasi Kontekstual (Contextual Deep-Linking):**
   - Pada kartu 5 pasal teratas (`#pasalCards`), menambahkan tombol/link presisi: `Telaah Redline Pasal Ini ↗` yang langsung mengarah ke anchor target spesifik di dokumen matriks komparasi.
   - Pada baris Bab krusial (`#babTable`), menyediakan tautan langsung ke segmen Bab terkait di dokumen komparasi.
3. **Penyelarasan Menu Navigasi Utama (`.topnav`):**
   - Menambahkan tautan sorot `Matriks Redline ↗` di bilah navigasi atas dengan penanda visual instrumen eksternal/kanal penuh.
4. **Dokumentasi & Keputusan Teknis (`docs/`):**
   - Mencatat standar arsitektur showcase dan tata kelola integrasi redline pada `docs/keputusan.md`.
   - Membuat panduan penautan anchor naskah pada `docs/integrasi-matriks-redline-landingpage.md`.

---

## 3. Rencana Eksekusi Bertahap (Chunking)

### Fase 1: Perancangan Komponen Visual Showcase & Anchor Contract
- Memetakan ID anchor yang valid di dalam `public/assets/matriks-komparasi-perubahan-uu23-redline.html` (misal: `#i-bab-iv-pasal-12`, `#ii-kelautan-dan-perikanan`, dll.).
- Menyiapkan markup HTML dan styling CSS elegan (anti-AI slop: dark navy/subtle border, high contrast, clean monospace redline) di `design/landing-enduser.html`.

### Fase 2: Implementasi Showcase Card & Cuplikan Miniatur
- Menyisipkan komponen `#matriks-redline` di antara seksi sistematika bab dan seksi peta pasal.
- Menyajikan cuplikan visual 5 kolom percontohan (Pasal 12 Pemajuan Kebudayaan vs Cagar Budaya & Pasal 27 Pengelolaan Ruang Laut 0–12 mil).

### Fase 3: Integrasi Deep-Linking pada Kartu Pasal & Navigasi Topbar
- Menghubungkan fungsi render JavaScript `renderPasalCards` agar otomatis memuat atribut tautan ke `#pasal-{nomor}` pada dokumen redline.
- Memperbarui menu `.topnav` dengan tautan langsung berkelas.

### Fase 4: Pengujian, Verifikasi Responsivitas & Dokumentasi
- Menguji kelancaran klik deep-link di berbagai resolusi layar (desktop & mobile).
- Memastikan tidak ada lonjakan beban muat (landing page tetap ringan & cepat).
- Menjalankan unit test (`pytest workspace/evaluasi-uu23-2014/tests/test_insight.py`).
- Melakukan pembaruan dokumen `docs/keputusan.md` dan `tasks/tasks_manifest.json`.

---

## 4. Acceptance Criteria

- [x] Tersedia seksi khusus *Executive Instrument Showcase* untuk Matriks Komparasi Redline di `design/landing-enduser.html` dengan desain elegan berstandar institusional.
- [x] Tersedia cuplikan statis (preview 5 kolom) yang langsung memberikan gambaran nyata bentuk redline tanpa membebani performa browser pengguna.
- [x] Tautan navigasi kontekstual (*deep-linking*) dari kartu pasal prioritas berfungsi mengarahkan pengguna langsung ke naskah pasal terkait di `matriks-komparasi-perubahan-uu23-redline.html`.
- [x] Menu navigasi atas (`.topnav`) memiliki tautan akses cepat `Matriks Redline ↗`.
- [x] Pengujian `test_insight.py` tetap berstatus hijau (exit code 0).
- [x] Dokumentasi integrasi tercatat di `docs/` dan `docs/keputusan.md`.

---

## 5. Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-10-28 | ACTIVE | agent | Rencana TASK-298 disusun dan didaftarkan ke manifest |
| 2026-10-28 | COMPLETED | agent | Implementasi Executive Showcase Card, cuplikan miniatur redline 5 kolom, topnav & card deep-linking, verifikasi pengujian unit lolos 100% |
