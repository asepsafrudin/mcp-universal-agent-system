# TASK-255: Sembunyikan Jejak Pipeline dari Kanal Publik

**Dibuat:** 2026-10-21
**Status:** WAITING_VERIFICATION 2026-11-26 — terbit 2026-10-21; menunggu verifikasi owner.
**Priority:** MEDIUM
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Higiene Publikasi
**Terkait:** TASK-209 (server statis), TASK-238 (publish/arsip)

---

## 1. Temuan

Footer **"Jejak Dokumentasi & Pipeline (untuk agen lain)"** ikut tampil di kanal publik
(`/arsip/`), memuat path internal, skrip, dan angka yang sudah tidak akurat
("382 butir" — seharusnya 778).

## 2. Perbaikan

| Komponen | Perubahan |
| :--- | :--- |
| `scripts/render_matriks_html.py` | FOOTER dibungkus penanda `<!-- INTERNAL-ONLY-START --> … <!-- INTERNAL-ONLY-END -->`; hitungan ID diperbaiki (`ID: SARM-…` → 778) |
| `scripts/publish_public.py` | `copy_for_public()` membuang blok internal saat menyalin HTML ke `public/` |
| Arsip | `build_arsip_uu23.py` mengambil dari `public/assets`, sehingga otomatis bebas footer |

- Salinan **internal** (`storage/reports/matriks-...html`) **tetap** memuat footer untuk agen.
- Kanal publik (`public/assets`, `storage/reports/arsip_html_publik`, HTTP `/arsip/`) **tanpa** footer.

## 3. Verifikasi

| Aspek | Hasil |
| :--- | :--- |
| Footer di HTML internal | ada (1) + penanda internal |
| Footer di `public/assets` | 0 |
| Footer di arsip / HTTP | 0 |
| Path `storage/processed/...` di publik | 0 |
| Isi tetap utuh | 778 ID · K1 75 · K2 122 · K3 99 · K4 100 |
| PII | 0 |
| pytest / ruff | 33 passed / bersih |

**Ukuran HTTP:** 2.238.572 karakter (turun karena footer dihapus).

## 4. Referensi

- Snapshot sebelum perubahan: `storage/backups/task-254-publish-20261021_160555`
- Dokumen pipeline internal: `workspace/korespondensi-server/docs/PIPELINE_MATRIKS_KOMPARASI_REDLINE.md`

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-21 | ACTIVE | agent | Footer internal-only; publish/arsip bersih; hitungan ID footer 382→778 |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
