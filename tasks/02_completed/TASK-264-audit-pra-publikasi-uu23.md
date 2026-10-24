# TASK-264: Audit PII & Kesiapan Publik Pra-Eksposur

**Dibuat:** 2026-10-22
**Status:** COMPLETED 2026-10-22 — audit selesai; temuan tinggi dibuka sebagai TASK-272
**Priority:** HIGH
**Assignee:** TBD
**Inisiatif:** Publikasi online sementara untuk presentasi rapat
**Terkait:** docs/sesi-publikasi-online.md

**Target Komponen:**
- `storage/reports/saran_masukan_html_publik`
- `storage/reports/arsip_html_publik`
- `scripts/redact_html_dir.py`
- `serve/serve_reports.py`

---

## 1. Latar Belakang

Kanal akan dibuka ke jaringan untuk rapat. Sebelum itu, isi HTML yang akan tayang wajib dipastikan bebas PII. Audit sebelumnya hanya membuktikan PDF `sumber/` tertutup, bukan kebersihan HTML.

## 2. Ruang Lingkup

- Pindai NIP 18 digit, nomor telepon, email, nama penandatangan, alamat pada HTML yang akan tayang.
- Verifikasi guard: `sumber/*.pdf`, `/openapi.json`, berkas non-HTML harus 404.
- Periksa `/health` yang membocorkan path absolut; sembunyikan bila ikut diekspos.
- Audit tautan keluar dari halaman publik ke berkas non-publik.

## 3. Langkah

1. Tentukan direktori yang akan tayang sesuai keputusan D1.
2. Jalankan pindai regex + tinjau manual sampel temuan.
3. Catat temuan berstatus: bersih / perlu redaksi / tidak tayang.
4. Simpan laporan ke `storage/reports/audit-pra-publikasi.md`.

## 4. Kriteria Selesai

- [x] Laporan audit tersedia dan setiap temuan punya status.
- [x] Tidak ada rute non-publik yang dapat diakses dari luar.
- [x] Keputusan eksposur dicatat bersama hasil audit.

## 5. Risiko

- PII lolos karena pola tidak tercakup regex (nama orang tanpa gelar).
- Redaksi mengubah makna kutipan; perlu verifikasi manusia.

## 6. Hasil Audit

Laporan: `storage/reports/audit-pra-publikasi.md`.

| Temuan | Tingkat |
|---|---|
| 804 tautan `drive.google.com` ke dokumen sumber mentah; 3/3 sampel terbuka tanpa izin | **TINGGI** |
| 185 tautan `/review`, 19 `.md`, 2 `file://` | sedang |
| 1 fragmen NIP 12 digit (`SARM_DAERAH_02_Jatim_Matriks.html`) | rendah |
| `/health` membocorkan path absolut | rendah (internal) |

Guard terverifikasi: `sumber/*.pdf`, `/openapi.json`, traversal → 404.

**Keputusan disarankan:** tayangkan `/` saja untuk rapat; tahan `/dokumen/` dan
`/arsip/` sampai TASK-272 selesai.
