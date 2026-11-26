# TASK-261: Renderer — Kutipan Ekspand & Tautan Rujukan Internal

**Dibuat:** 2026-10-22
**Status:** DONE — diterapkan & terbit.
**Priority:** MEDIUM
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Keterbacaan Matriks
**Terkait:** TASK-260 (catatan UI dari review owner), TASK-238 (renderer strict)

---

## 1. Latar belakang

Dua kesulitan reviewer saat menilai baris Bagian I:

1. Kolom **Naskah Asli** memotong teks panjang dengan penanda "(kutipan dipadatkan)"
   sehingga teks verbatim tidak bisa dibandingkan (`08-024`, `13-005`, `02-025`).
2. Rujukan seperti **(Sesuai usulan pada BAB I diatas)** hanya teks mati, tidak bisa
   diklik menuju baris rujukan (`08-026`).

## 2. Perubahan

| Berkas | Perubahan |
| :--- | :--- |
| `generate_matriks_komparasi_redline_v4.py` | `truncate()` menghasilkan `<details class="kutipan">` (ringkasan + teks utuh); jangkar baris `i-<ID>` / `ii-<ID>`; `build_ref_targets()` + `link_refs()` untuk rujukan internal |
| `scripts/render_matriks_html.py` | CSS `details.kutipan` (penanda ▸/▾, panel teks penuh) dan `a.ref-internal` (garis putus-putus) |

Perilaku:

- Kutipan panjang tampil terpadat seperti sebelumnya, tetapi **bisa diklik** dan membuka
  teks verbatim utuh tanpa memuat ulang halaman.
- Frasa `Sesuai usulan pada BAB …` / `… Pasal N …` menjadi tautan `#i-<ID>` / `#ii-<ID>`.
- Baris tujuan **disorot** 2,6 detik setelah lompatan (`tr.baris-target`), dan jangkar
  memakai `scroll-margin-top:72px` agar tidak tertutup header lengket.

## 3. Bukti

| Pemeriksaan | Hasil |
| :--- | :--- |
| `<details class="kutipan">` di HTML | **102** (61 di antaranya Bagian I) |
| Teks utuh tersedia (`kutipan-full`) | ada di setiap details |
| Jangkar baris I | `id='i-SARM-DAERAH-08-026'` ada |
| Tautan rujukan `08-026` | `href="#i-SARM-DAERAH-08-003"` (lihat catatan) |
| Struktur tabel | 89 `<tr>` Bagian I (1 header + 86 baris), 778 ID utuh |
| Uji klik (Playwright) | klik tautan → `scrollY` 3528, `hash=#i-SARM-DAERAH-08-003`, baris tersorot = true |
| Tes | **50 passed** (48 + 2 baru) · ruff bersih · PII 0 |

## 4. Catatan resolusi rujukan

- Rujukan **`Pasal N`** dipetakan ke baris pertama dokumen yang sama dengan pasal tersebut.
- Rujukan **`BAB X diatas`** dipetakan ke baris pertama dokumen yang sama di Bagian I
  (perkiraan posisi "diatas"). Untuk `08-026` hasilnya `SARM-DAERAH-08-003`.
- Bila tidak ada target yang cocok, teks dibiarkan sebagai teks biasa (tanpa tautan palsu).

## 5. Acceptance Criteria

- [x] Kutipan dipadatkan dapat diekspand tanpa JavaScript tambahan.
- [x] Rujukan internal tertaut ke jangkar baris yang valid.
- [x] Jangkar baris tersedia untuk I dan II.
- [x] Struktur tabel dan rekonsiliasi 778 tidak berubah.
- [x] Tes regresi untuk kedua fitur; ruff bersih; PII 0.

## 6. Referensi

- HTML: `public/assets/matriks-komparasi-perubahan-uu23-redline.html`
- Arsip: `storage/reports/arsip_html_publik/matriks-komparasi-perubahan-uu23-redline.html`
- Backup sebelum perubahan: `storage/backups/task-260-review-b2-20261022_103102`

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-22 | DONE | agent | Details ekspand (102) + jangkar baris + tautan rujukan; 50 tes; terbit |
| 2026-10-22 | DONE | agent | Tambah sorot baris tujuan (`baris-target`) + `scroll-margin-top`; uji Playwright: scroll 3528 + highlight |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
