# Prompt Sesi — TASK-272: Netralisasi Tautan & Fragmen NIP

**Untuk sesi baru (lanjutan 2026-10-23).** Tempelkan sebagai brief pembuka.

## 1. Tujuan

Menyelesaikan **TASK-272**: menetralkan tautan keluar pada HTML publik dan
melengkapi redaksi fragmen NIP, agar `/dokumen/` dan `/arsip/` aman ditayangkan
untuk rapat.

Latar: audit **TASK-264** menemukan **804 tautan `drive.google.com`** yang
terbuka tanpa izin dan menampilkan dokumen sumber mentah — memblokir publikasi
kedua seksi tersebut.

## 2. Baca dulu

1. `tasks/01_active/TASK-272-netralisasi-tautan-html-publik.md` — termasuk §6
   Catatan Teknis (lokasi NIP, konvensi redaksi, bentuk anchor).
2. `storage/reports/audit-pra-publikasi.md` — temuan L-1, PII-1, angka tautan.
3. `docs/sesi-publikasi-online.md` §4–§5 — alur fase & runbook take-down.

## 3. Langkah kerja

1. Tulis `scripts/apply_netralisasi_tautan_publik.py`, **dry-run bawaan**:
   - backup per berkas ke `storage/backups/netralisasi-<ts>/`;
   - `<a … href="https://…">isi</a>` → `isi` (termasuk MK);
   - `href="/review…"`, `href="….md"`, `href="file://…"` → `isi`;
   - `NIP. 197... 199703 1 004` → `NIP. «NIP/NIK teredaksi»` (ikuti konvensi
     yang sudah ada di berkas itu).
2. `--dry-run`: laporkan hitungan per berkas dan total.
3. Terapkan (`--apply`).
4. **Gerbang verifikasi**: jalankan ulang pola audit TASK-264; target 0 tautan
   Drive, 0 `/review`, 0 `.md`, 0 `file://`, 0 fragmen NIP.
5. Uji rute: `/dokumen/…` dan `/arsip/…` tetap 200, tata letak utuh (lihat satu
   halaman besar dan satu kecil).
6. Tutup TASK-272, perbarui manifest.

## 4. Kriteria selesai

- 0 tautan eksternal aktif, 0 tautan internal/non-HTML, 0 fragmen NIP.
- Skrip idempoten (jalan kedua → tidak mengubah apa pun).
- Backup tersedia; halaman tetap terbaca.

## 5. Batasan

- Jangan menyentuh `storage/reports/review_html_*` (internal) dan jangan mengubah
  dataset (`inputs/`, master) — ini pekerjaan penyajian.
- Jangan membuka kembali `sumber/*.pdf` atau `/openapi.json`.
- Tidak ada `sudo`; layanan berjalan sebagai `aseps`.

## 6. Setelah TASK-272

Lanjut **TASK-265** (pemisahan rute publik vs internal) → **TASK-266** (systemd +
tunnel) → **TASK-267** (hardening) → **TASK-270** (runbook take-down).
Keputusan pemilik yang masih menunggu ada di `docs/sesi-publikasi-online.md` §3.
