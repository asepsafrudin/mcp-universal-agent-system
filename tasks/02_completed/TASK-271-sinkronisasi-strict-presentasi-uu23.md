# TASK-271: Sinkronisasi `strict-presentasi` Setelah Pemecahan KL-17-002

**Dibuat:** 2026-10-22
**Status:** COMPLETED 2026-10-23 — 769 baris, seluruh record aktif terwakili
**Priority:** HIGH
**Assignee:** TBD
**Inisiatif:** Kesiapan audit forensik (TASK-268)
**Terkait:** TASK-268, docs/kesiapan-audit-forensik.md (temuan A)

**Target Komponen:**
- `storage/reports/strict-presentasi.jsonl`
- `scripts/build_strict_final.py`

---

## 1. Latar Belakang

`strict-presentasi.jsonl` memuat 780 baris, sedangkan master memuat 814 record.
Selisih 34 record terdiri dari 9 `FRAGMEN`, 4 `DIGABUNG`, dan **21 record AKTIF**
hasil pemecahan `SARM-KL-17-002` (TASK-… pemecahan per urusan).

Artinya 21 usulan aktif belum terwakili di matriks presentasi — auditor akan
membacanya sebagai ketidaklengkapan.

## 2. Ruang Lingkup

- Regenerasi `strict-presentasi` dari master terkini.
- Pastikan record non-aktif tetap tidak masuk (atau masuk dengan penanda).
- Verifikasi hasil terhadap master dan terhadap angka dashboard.

## 3. Langkah

1. Periksa `scripts/build_strict_final.py`: apakah membaca master terkini.
2. Jalankan dengan `--dry-run` bila tersedia; bandingkan jumlah baris.
3. Regenerasi; simpan backup berkas lama ke `storage/backups/`.
4. Verifikasi: `master − strict` hanya berisi record non-aktif.
5. `build_doc_manifest.py` + `build_dashboard_status.py`.

## 4. Kriteria Selesai

- [x] Seluruh record AKTIF punya baris di `strict-presentasi`.
- [x] Record non-aktif konsisten perlakuannya.
- [x] Backup berkas lama tersimpan.
- [x] Angka dashboard tetap konsisten.

## 5. Risiko

- Regenerator mengubah seksi/lokus sehingga tampilan matriks bergeser.
- Record yang sengaja dikecualikan (mis. `TANPA_LOKUS`) bisa ikut masuk.

## 6. Hasil Eksekusi (2026-10-23)

**Backup:** `storage/backups/task-271-20261023_085449/` (17 artefak + `SHA256SUMS.txt`).

**Rantai yang dijalankan:** `build_strict_matrix_preview.py` →
`build_salvage_preview.py` → `build_strict_final.py` → `build_doc_manifest.py` →
`build_dashboard_status.py`.

Dua API generator v4 yang sudah hilang dipulihkan agar rantai bisa berjalan:
- `build_strict_matrix_preview.py`: `gen.partition()` diganti pembacaan posisi
  lama dari `strict-presentasi.jsonl`; nilainya telah diverifikasi identik untuk
  778 record lama.
- `build_modifikasi_preview.py`: `gen.usulan_cell()` dipulihkan sebagai fungsi
  lokal, identik dengan implementasi generator lama.

| Ukuran | Sebelum | Sesudah |
|---|---:|---:|
| Baris `strict-presentasi` | 780 | **769** |
| Record aktif terwakili | 748 | **769 / 769** |
| Record non-aktif ikut masuk | 32 | **0** |

- **Masuk (23):** 21 `SARM-KL-17-012..032` + `SARM-KL-13-008/009`, semuanya AKTIF.
- **Keluar (32):** 30 FRAGMEN + 2 DIGABUNG — konsisten dengan status master.
- **Pergeseran seksi record lama (23):** 21 K4→II, 1 I→K2, 1 K2→II. Seluruhnya
  data-driven dari pembaruan master 20→22 Okt (target/lokus dikoreksi; mis.
  `DAERAH-11-001` kini `LAMPIRAN_URUSAN`, `DAERAH-01-004` kini tanpa
  `usulan_norma_baru` → K2 `PERLU_KEPUTUSAN`).
- **Verifikasi:** 769 baris unik; 0 aktif hilang; 0 non-aktif masuk; 21/21 KL-17
  ada; `KL-13-008/009` tetap ada.
- **Generator dry-run:** `769 = 769 (rekon OK)`, sebaran sama dengan peta final.
- **Dashboard:** 814 record · 769 aktif · 39 FRAGMEN · 6 DIGABUNG; lint master
  **LULUS**; `master_sha256` tidak berubah (`942b5774…`). Hanya `generated_at`,
  `manifest_timestamp`, dan daftar `recent` yang berubah.
- **Uji rute:** `/review/strict-matrix-preview.html`, `/review/salvage-preview.html`,
  `/review/strict-final-preview.html` → 200.

> **Matriks terbit (dieksekusi 2026-10-23):** generator v4 → `render_matriks_html.py`
> (netralisasi bawaan) → `publish_public.py` → `build_arsip_uu23.py` (netralisasi
> setelah redaksi). 21/21 record KL-17 tampil di `/arsip/…redline.html`; render
> root, `public/assets`, matriks arsip, dan `index.html` arsip semuanya
> **0 tautan Drive / 0 `/review`**. `--verify` LOLOS, rute 200, tanpa overflow
> (1440px dan 390px). `public/manifest.json` v1.0.9 (769 butir, sha256 baru).

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
