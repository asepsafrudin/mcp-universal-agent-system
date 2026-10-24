# TASK-265: Pemisahan Rute Publik dan Internal

**Dibuat:** 2026-10-22
**Status:** COMPLETED 2026-10-23 — opsi A (dua proses), 21/21 rute lolos
**Priority:** HIGH
**Assignee:** TBD
**Inisiatif:** Publikasi online sementara untuk presentasi rapat
**Terkait:** docs/sesi-publikasi-online.md

**Target Komponen:**
- `serve/serve_reports.py`
- `config/port-registry.json`

---

## 1. Latar Belakang

Saat ini satu proses menyajikan rute publik dan internal sekaligus. Untuk eksposur sementara, batas keamanan harus eksplisit: `/internal`, `/review/`, `/review/riwayat/` tidak boleh terjangkau dari luar.

## 2. Ruang Lingkup

- Pilih salah satu: (A) dua proses — 8085 internal + port baru publik; (B) satu proses + allowlist rute.
- Daftarkan port baru di `config/port-registry.json` bila memilih A.
- Pastikan rute non-publik mengembalikan 404/403 dari sisi publik.

## 3. Langkah

1. Catat pilihan dan alasannya di docs/sesi-publikasi-online.md.
2. Implementasikan pemisahan; jangan mengubah perilaku internal.
3. Uji daftar rute: publik 200, internal/review 404.
4. Perbarui `/internal` agar menautkan ke publik dengan benar.

## 4. Kriteria Selesai

- [x] Daftar rute publik tervalidasi otomatis (skrip/curl).
- [x] Rute internal tetap berfungsi lokal.
- [x] Port registry mutakhir.

## 5. Risiko

- Allowlist terlalu longgar sehingga subpath ikut terbuka.
- Tautan internal→publik rusak setelah pemisahan.

## 6. Hasil Eksekusi (2026-10-23)

**Pilihan:** opsi **A — dua proses, satu kode**. Dicatat di
`docs/sesi-publikasi-online.md` §3.

- Mode: `UU23_SERVE_MODE=public|internal` (default `internal`).
- Port: internal **8085**, publik **8086** — terdaftar di
  `config/port-registry.json` v1.3 dan `docs/04-operations/08-port-registry.md`.
- `UU23_PUBLIC_BASE` dipakai `/internal` untuk tautan “Buka kanal publik”.
- Mode publik tidak mendaftarkan `/internal`, `/review/`, `/review/riwayat/`;
  `/health` minimal tanpa path; tautan “dashboard internal” di landing dihapus.
- Mode internal tetap seperti sebelumnya (perilaku tidak berubah).

**Gerbang otomatis:** `scripts/verify_public_routes.py`.
Diuji pada 8086 (publik) + 8087 (internal, kode baru): **21 lolos, 0 gagal**.

| Kelompok | Hasil |
|---|---|
| Publik 200 | `/`, `/api/usulan`, `/api/usulan/{id}`, `/dokumen/`, halaman dokumen, `/arsip/` |
| Publik 307 | `/peta`, `/peta/` |
| Publik 404 | `/internal`, `/review/`, `/review/riwayat/`, `/openapi.json`, `sumber/*.pdf`, traversal |
| Internal 200 | `/internal`, `/review/`, `/review/riwayat/`, `/health` lengkap, `/dokumen/`, `/arsip/` |

**Catatan deploy:** proses 8085 yang berjalan masih memakai kode lama (belum
di-restart). Setelah restart, 8085 menjadi mode internal dan 8086 dijalankan
sebagai proses publik — bagian TASK-266.
