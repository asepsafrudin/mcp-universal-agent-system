# TASK-300: Migrasi Sumber Berkas Google Drive ke Sovereign Local Storage & Pemulihan Tautan Naskah Terproteksi

**Dibuat:** 2026-10-28  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** Antigravity / AI Agent  

---

## 1. Latar Belakang & Tujuan

Pada implementasi kebijakan netralisasi tautan sebelumnya (**TASK-272**), seluruh tautan eksternal ke naskah asli Google Drive dinonaktifkan menjadi teks biasa (`<span>🔗 Naskah</span>`). Tindakan darurat ini diambil untuk mencegah risiko kebocoran data pribadi aparatur (NIP, nomor ponsel, tanda tangan basah) serta potensi pelanggaran akses folder cloud publik (UU No. 27/2022 tentang Pelindungan Data Pribadi / PII).

Namun, penonaktifan total tersebut menghilangkan kenyamanan pemangku kepentingan dan analis hukum dalam menelusuri naskah dinas pendukung secara langsung saat menelaah persandingan norma.

**Tujuan TASK-300:**
1. Mengubah paradigma mitigasi dari penonaktifan total menjadi **Kedaulatan Penyimpanan Lokal Server (*Self-Hosted Sovereign Storage*)**.
2. Mengalihkan tautan `🔗 Naskah` di seluruh tabel matriks komparasi (Bagian I, II, dan K1–K4) secara presisi ke kanal baca internal teredaksi: **`/dokumen/{slug}.html`**.
3. Menyiapkan infrastruktur berkas PDF asli pada direktori terproteksi di server (`storage/sumber_pdf/`) yang dilayani secara aman dengan disclaimer tata kelola data.
4. Menambahkan **Disclaimer Akses & Perlindungan Data Pribadi (UU PDP No. 27/2022)** secara eksplisit pada antarmuka naskah komparasi dan footer pelacakan dokumen.
5. Memperbarui generator v4, modul `scripts/netralisasi_tautan.py`, dan melakukan regenerasi serta sinkronisasi HTML publik.

---

## 2. Rencana Eksekusi Bertahap

### Fase 1: Pemetaan Dokumen Sumber & Metadata Slug
- Perbarui fungsi `load_metadata()` pada `generate_matriks_komparasi_redline_v4.py` untuk mengaitkan `dokumen_sumber` dengan `slug` kanal baca internal (`/dokumen/{slug}.html`) berdasarkan manifes kanonik `manifests/dokumen_sumber.json`.
- Ubah pembuat sel verifikasi (`verif_cell` dan `k1_sumber_cell`) agar menghasilkan tautan internal:
  `[🔗 Naskah Dinas](/dokumen/{slug}.html)`.

### Fase 2: Pembaruan Modul Kebijakan Tautan (`scripts/netralisasi_tautan.py`)
- Pastikan modul `netralisasi_tautan.py` mengizinkan tautan internal sah (`/dokumen/`, `/arsip/`, `#anchor`) dan hanya menetralkan tautan cloud mentah tak aman (`drive.google.com`, `file://`).

### Fase 3: Pencantuman Disclaimer Eksplisit Tata Kelola Data
- Tambahkan banner / callout resmi di awal Naskah Komparasi dan catatan metodologi:
  > **Pemberitahuan Tata Kelola & Perlindungan Data Pribadi (UU No. 27/2022):**  
  > Seluruh tautan naskah dialihkan ke instrumen penyimpanan server internal terproteksi (`/dokumen/`) yang telah disanitasi dari informasi pribadi aparatur (NIP, kontak seluler, dan tanda tangan digital). Berkas asli tersimpan pada repositori arsip berizin khusus.

### Fase 4: Regenerasi & Sinkronisasi Artefak
- Eksekusi `generate_matriks_komparasi_redline_v4.py`.
- Eksekusi `render_matriks_html.py` dan `redact_html_dir.py`.
- Sinkronkan ke `storage/reports/arsip_html_publik/` dan `public/assets/`.
- Verifikasi unit test `pytest workspace/evaluasi-uu23-2014/tests/test_insight.py`.

---

## 3. Acceptance Criteria

- [x] Tautan `🔗 Naskah` di seluruh tabel matriks aktif dan mengarah ke kanal baca internal `/dokumen/{slug}.html`.
- [x] 0 tautan `drive.google.com` yang bocor ke publik.
- [x] Disclaimer eksplisit UU PDP No. 27/2022 tercantum secara formal pada dokumen matriks komparasi.
- [x] Pengujian integrasi `pytest` lulus 100% (9/9 passed).
- [x] Keputusan #33 dicatat di `docs/keputusan.md`.

---

## 4. Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-10-28 | ACTIVE | agent | TASK-300 didaftarkan atas instruksi pemilik untuk mengalihkan tautan naskah ke penyimpanan server terproteksi |
| 2026-10-28 | COMPLETED | agent | Sukses dialihkan ke `/dokumen/{slug}.html`, disclaimer UU PDP aktif, HTML 3.377 KB disinkronisasi, dan unit test 100% passed |
