# TASK-272: Netralisasi Tautan & Fragmen NIP pada HTML Publik

**Dibuat:** 2026-10-22
**Status:** COMPLETED 2026-10-23 — 1.011 tautan dinetralkan, 1 fragmen NIP teredaksi
**Priority:** HIGH — memblokir publikasi `/dokumen/` dan `/arsip/`
**Assignee:** TBD
**Inisiatif:** Publikasi online sementara (presentasi rapat)
**Terkait:** TASK-264, `storage/reports/audit-pra-publikasi.md`

**Target Komponen:**
- `storage/reports/saran_masukan_html_publik/*.html`
- `storage/reports/arsip_html_publik/*.html`
- `design/landing-enduser.html` (tombol "Buka dokumen teredaksi")

---

## 1. Latar Belakang

Audit TASK-264 menemukan 804 tautan `drive.google.com` pada HTML yang akan
tayang. Tiga sampel terbukti **terbuka tanpa permintaan akses** dan menampilkan
dokumen sumber mentah. Pemblokiran `sumber/*.pdf` di server dapat dilewati lewat
tautan ini, sehingga redaksi HTML menjadi tidak bermakna.

Temuan penyerta: 185 tautan ke `/review` (internal), 19 tautan `.md`, 2 tautan
`file://` yang membocorkan path lokal, dan 1 fragmen NIP 12 digit.

## 2. Ruang Lingkup

- Jadikan tautan eksternal sebagai **teks biasa** (bukan `href`) pada HTML publik.
- Nonaktifkan tautan ke `/review` dan berkas non-HTML.
- Hapus tautan `file://`.
- Lengkapi redaksi fragmen NIP pada `SARM_DAERAH_02_Jatim_Matriks.html`.
- Sesuaikan tombol "Buka dokumen teredaksi" di panel detail bila `/dokumen/`
  tidak ikut tayang.

## 3. Langkah

1. Tulis `scripts/apply_netralisasi_tautan_publik.py` (dry-run bawaan):
   - backup berkas ke `storage/backups/`;
   - ganti `<a href="https://…">teks</a>` menjadi `<span>teks</span>`;
   - ganti tautan `/review…`, `.md`, dan `file://` menjadi teks;
   - ganti fragmen `NIP. <digit>…` menjadi `[NIP teredaksi]`.
2. Jalankan `--dry-run`; periksa hitungan per berkas.
3. Terapkan; verifikasi ulang dengan skrip pindai yang sama seperti TASK-264.
4. Pastikan halaman tetap terbuka normal (200) dan isi tidak berubah selain tautan.

## 4. Kriteria Selesai

- [x] 0 tautan `drive.google.com` aktif pada HTML publik.
- [x] 0 tautan `/review`, `.md`, dan `file://`.
- [x] 0 fragmen NIP terdeteksi pemindai.
- [x] Halaman publik tetap 200 dan tata letak utuh.
- [x] Backup tersedia dan skrip idempoten.

## 5. Risiko

- Regex mengganti tautan di dalam blok kode/contoh teks.
- Menghilangkan tautan menghilangkan jejak sumber; mitigasi: pertahankan nama
  berkas sebagai teks agar asal dokumen tetap terbaca.

## 6. Catatan Teknis (hasil investigasi 2026-10-22)

Belum ada berkas yang diubah. Berikut temuan bentuk markup untuk memandu
implementasi besok.

**Fragmen NIP** — `saran_masukan_html_publik/SARM_DAERAH_02_Jatim_Matriks.html`
baris **583**, di dalam blok `<pre><code>`:

```
NIP. 197... 199703 1 004
```

Konvensi redaksi yang **sudah dipakai** di berkas yang sama (baris 594):

```
NIP. «NIP/NIK teredaksi»
```

→ Ikuti konvensi itu; jangan menciptakan format baru.

**Bentuk anchor yang harus dinetralkan:**

| Jenis | Bentuk nyata | Jumlah |
|---|---|---:|
| Drive | `<a href="https://drive.google.com/file/d/…">Google Drive</a>` | 804 |
| Review | `<a class="sb-link" href="/review/">Harness Review HITL</a>` | 185 |
| Berkas `.md` | `<a … href="./19_Kementerian_…_matriks.md">…</a>` | 19 |
| Path lokal | `href="file:///home/aseps/MCP/…"` | 2 |

Catatan: sidebar memakai kelas `sb-link` / `sb-doc`; setelah dinetralkan, butir
menu menjadi teks biasa — dapat diterima karena mengarah ke harness internal.

**Saran urutan:** jalankan skrip dua tahap — (1) netralisasi tautan, (2) redaksi
NIP — lalu pindai ulang dengan pola audit TASK-264 sebagai gerbang.

## 7. Hasil Eksekusi (2026-10-23)

**Skrip:** `workspace/evaluasi-uu23-2014/scripts/apply_netralisasi_tautan_publik.py`
(dry-run bawaan; `--apply`; `--verify`).

**Backup + manifest:** `storage/backups/netralisasi-20261023_084136/`
(46 berkas, sha256 sebelum/sesudah per berkas).

| Jenis | Dinetralkan |
|---|---:|
| `drive.google.com` | 804 |
| eksternal lain (MK) | 1 |
| `/review` | 185 |
| `.md` | 19 |
| `file://` | 2 |
| fragmen NIP | 1 |

- **Gerbang `--verify`:** LOLOS — 0 Drive, 0 eksternal, 0 `/review`, 0 `.md`,
  0 `file://`, 0 NIP. Diperkuat `grep` independen: 0 pada semua pola.
- **Idempotensi:** eksekusi kedua → 0 berkas berubah.
- **Rute:** `/`, `/dokumen/`, `/arsip/`, dua halaman dokumen (kecil & besar) →
  200, `drive_href=0`.
- **Tata letak:** geometri DOM sebelum/sesudah identik (`docW`, `docH`, lebar
  `main`, lebar tabel, lebar sidebar). Hanya jumlah tautan dan tinggi scroll
  sidebar yang turun, sesuai §6.
- **Landing** `design/landing-enduser.html` tidak diubah: tombol menuju
  `/dokumen/`, dan rekomendasi D1 mempertahankan `/dokumen/` tayang. Bila D1
  berubah, tombol perlu disesuaikan terpisah.
- **Integrasi pipeline (2026-10-23):** logika netralisasi dijadikan modul
  bersama `scripts/netralisasi_tautan.py`, dipakai oleh:
  - `scripts/render_matriks_html.py` — aktif secara bawaan; `--no-neutralize`
    hanya untuk peninjauan internal;
  - `workspace/evaluasi-uu23-2014/scripts/build_arsip_uu23.py` — dijalankan
    setelah redaksi PII/sidebar, sehingga `index.html` arsip ikut bersih;
  - CLI `apply_netralisasi_tautan_publik.py` — tetap menjadi gerbang `--verify`.

  Hasil: render root, `public/assets`, matriks `/arsip/`, dan `index.html` arsip
  semuanya **0 Drive / 0 `/review`**; `--verify` LOLOS; pipeline idempoten.
  Backup: `storage/backups/task-272-pipeline-20261023_091607/`.
- **Rangkaian ulang (2026-10-23, pasca-TASK-271):** matriks `/arsip/`
  diregenerasi dari peta strict 769 baris; 21/21 record KL-17 tampil; rute 200;
  tanpa overflow (1440px dan 390px). `public/manifest.json` v1.0.9, sha/bytes
  cocok.


<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
