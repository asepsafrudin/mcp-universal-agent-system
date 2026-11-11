# Hasil Sesi TASK-226 — Rekonsiliasi Matriks–Catatan (Anti-Double-Counting)

**Tanggal:** 2026-10-19  
**Status:** SELESAI  
**Task:** [`TASK-226`](../../../tasks/02_completed/TASK-226-rekonsiliasi-matriks-catatan-pokok-masalah-uu23.md)  
**Laporan audit:** `storage/reports/task-226_audit_report.md`  
**Manifest merge:** `storage/reports/task-226_merge_manifest.json`  
**Inventaris Fase 0:** `storage/reports/task-226_pair_inventory.{json,md}`

> **Tindak lanjut (2026-10-19):** TASK-228/229 mereklasifikasi 8 fragmen section P/M/BB
> menjadi `FRAGMEN`; aktif kini **776** (3 DIGABUNG, 8 FRAGMEN).
> Angka **784** di bawah adalah titik-waktu TASK-226.

## Ringkasan

Pilot G diterapkan: teks catatan `SARM-DAERAH-08-160/161/162` dipindahkan ke
`pokok_masalah` matriks `SARM-DAERAH-08-067/068/069`. Record catatan tetap ada dengan
`status_record=DIGABUNG` dan `digabung_ke`; total record tetap **787**, aktif **784**,
**3 DIGABUNG**. Tidak ada teks yang hilang.

## Keputusan owner

- **D1–D5 DISETUJUI**; **D6** token `SETUJU TASK-226 <token>` diterima literal,
  SHA256 `c00b6a8c…b2ff65c`.
- Huruf G: **21 baris / 9 warning** (3 catatan DIGABUNG tidak dirender), menggantikan
  gate 24/9 yang tidak konsisten dengan D2.
- Entity guard ANRI 03: **diparkir** ke task terpisah.

## Perubahan

| Aspek | Hasil |
| :--- | :--- |
| Record berubah | 6 record / 18 field |
| Total / aktif / DIGABUNG | **787 / 784 / 3** |
| `pokok_masalah` matriks G | 3/3 terisi |
| Teks hilang | **0** |
| Hash teks terlindungi | tidak berubah |
| Markdown | 784 butir aktif |
| Huruf G | 21 baris / 9 warning |
| HTML publik = arsip | `d3cf8706…e608e` (1.406.854 B) |
| PII | 0 email / 0 telepon / 0 NIK |
| Linter skema 787 | LOLOS |

## Perubahan kode

- Skema + mirror: `status_record`, `digabung_ke`, `pokok_masalah_sumber`, `catatan_butir`.
- Linter: guard provenance per-record + lintas-record.
- `scripts/merge_matriks_catatan.py`: dry-run default, token gate, backup, idempoten.
- Atomizer: catatan hanya mengisi `pokok_masalah` (tidak lagi triple duplication).
- Compiler: flag `--merge-catatan` untuk merge stage deterministik.
- Generator: record `DIGABUNG` tidak dirender sebagai usulan.
- `build_doc_manifest.py`: hitungan total/aktif/DIGABUNG.

## Rekonsiliasi angka

- `INDEX.md`: 787 total / 784 aktif / 3 DIGABUNG; target 444 batang, 271 lampiran, 69 kajian.
- `manifests/dokumen_sumber.json`: 787 total / 784 aktif / 3 DIGABUNG; lampiran 274 total / 271 aktif.
- `README.md`: status dan tabel per-artefak diselaraskan ke 787/274.
- `public/manifest.json`: 784 butir aktif; sha/bytes diperbarui.
- Snapshot `inputs/master` disegarkan (hash sama dengan master kanonik).

## Temuan diparkir

- 9 grup duplikat teks (8 pasangan `05↔06` Kalbar + `KL-24-007/008`).
- 3 kandidat pasangan sub mirip (`08-093↔177`, `08-080↔176`, `08-076↔171`).
- 3 fragmen catatan (`08-171/172/177`) dan 5 record `FIX_FIELDS`.
- Entity guard ANRI 03.

## Gate

`8 passed` (test TASK-226), `make tasks-check` 3 passed, `make lint` hijau, linter skema 787 LOLOS.
