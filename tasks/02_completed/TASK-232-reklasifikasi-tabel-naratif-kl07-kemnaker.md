# TASK-232: Reklasifikasi Tabel Rekomendasi Naratif KL-07 (Kemnaker) dari Lampiran ke Kajian

**Dibuat:** 2026-10-19
**Status:** COMPLETED — 2026-10-19
**Priority:** HIGH
**Assignee:** Command Code Agent
**Inisiatif:** Evaluasi UU 23/2014 — Perbaikan Klasifikasi Sumber
**Terkait:** [TASK-231](../02_completed/TASK-231-rekonstruksi-matriks-ee-perindustrian-dan-catatan-dd.md), [TASK-226](../02_completed/TASK-226-rekonsiliasi-matriks-catatan-pokok-masalah-uu23.md)

---

## 1. Latar Belakang

Sampling Huruf G menemukan inkonsistensi pada 10 record Kemnaker (`SARM-KL-07-001..010`):
baris naratif “Rumusan Penguatan” tampil seolah-olah sebagai usulan matriks, dan sebagian
di-fuzzy-match ke sub-urusan baseline (mis. `07-003` → “Penempatan Tenaga Kerja”).

PDF KL-07 halaman 3 adalah **Lampiran II — Rekomendasi Awal Arah Kebijakan**, dengan kolom
`NO | GAMBARAN MASALAH | RUMUSAN PENGUATAN | URGENSI KEMENDESAKAN` — **bukan matriks**
pembagian urusan. Folder Kemnaker hanya memiliki satu PDF 9 halaman; Lampiran I (matriks)
tidak tersedia.

Akar masalah ada di `scripts/atomize_saran_kl_squad2.py`:
- `is_atomizable()` menerima tabel karena ada kolom `MASALAH` + `RUMUSAN`.
- `is_lamp` false (tidak ada SUB/PUSAT/PROVINSI), `batang` false → `else` branch.
- `target` default `LAMPIRAN_URUSAN` (baris 462); `sub` diambil dari `<td colspan>` sub-field.

Generator lalu mem-fuzzy-match label “Sub bidang …” ke baseline (mis. `07-003`), sehingga
baris naratif tampil sebagai matriks.

## 2. Tujuan

1. Reklasifikasi 10 record KL-07 dari `LAMPIRAN_URUSAN` → `KAJIAN_NARATIF`.
2. Perbaiki atomizer agar tabel rekomendasi naratif tidak default ke LAMPIRAN.
3. Tambah guard generator agar label “Sub bidang …” tidak di-fuzzy-match ke baseline.
4. Regenerasi render dan rekonsiliasi angka turunan.

## 3. Ruang Lingkup

**Termasuk:**
- 10 record `SARM-KL-07-001..010`: target, kelas, halaman sumber.
- Atomizer narrative-table detection + test.
- Generator `lookup_sub` guard + test.
- Re-baseline Markdown/HTML/publikasi/arsip/manifest + refresh snapshot.

**Di luar lingkup:**
- Dokumen lain (`16_Bappenas` 0 record, `17_Bappenas` BATANG) — tidak terdampak.
- Mengarang Lampiran I yang tidak tersedia.
- Mengubah teks `pokok_masalah`/`bunyi`/`usulan`.
- Regenerasi batch lama.

## 4. Fase Kerja

### Fase 0 — Audit read-only (SELESAI)
- [x] 0.1 Konfirmasi PDF Lampiran II naratif (9 halaman, tanpa matriks).
- [x] 0.2 Konfirmasi 10 record KL-07 target LAMPIRAN, tanpa kewenangan.
- [x] 0.3 Konfirmasi akar masalah atomizer + fuzzy match generator.
- [x] 0.4 Audit dokumen lain dengan tabel naratif; hanya KL-07 terdampak.
- [x] 0.5 Hitung dampak G/target/manifest.
- **Gate 0:** owner menyetujui D1–D6 + token `SETUJU TASK-232 <token>`.

### Fase 1 — Reklasifikasi + guard + dry-run
- [x] 1.1 Reklasifikasi 10 record ke KAJIAN_NARATIF.
- [x] 1.2 Perbaiki atomizer + test.
- [x] 1.3 Tambah guard generator + test.
- **Gate 1:** 30 field dry-run; 4 guard test lulus; 0 teks berubah.

### Fase 2 — Apply
- [x] 2.1 Backup master/batch/snapshot.
- [x] 2.2 Apply reklasifikasi; total 788/aktif 776 tetap.
- **Gate 2:** 10 record KAJIAN; G 11 baris; 0 teks berubah.

### Fase 3 — Regenerasi & publikasi
- [x] 3.1 Regenerasi Markdown/HTML/publikasi/arsip/manifest.
- [x] 3.2 Verifikasi G 11/7; KAJIAN +10; publik = arsip; PII 0.
- **Gate 3:** angka turunan selaras.

### Fase 4 — Laporan & gate repo
- [x] 4.1 Laporan + manifest apply.
- [x] 4.2 Status task & papan task.
- [x] 4.3 `make tasks-check`, `make lint`, linter skema, test.
- **Gate 4:** semua hijau.

## 5. Acceptance Criteria

- [x] 10 record KL-07 `target_uu23=KAJIAN_NARATIF`; teks tidak berubah.
- [x] G menjadi **11 baris/7 warning** (10 baris KL-07 keluar).
- [x] Target aktif: **444 BATANG / 259 LAMPIRAN / 73 KAJIAN**; total 788/aktif 776/4 DIGABUNG/8 FRAGMEN.
- [x] Lampiran total/aktif: **271/259**.
- [x] Atomizer tidak lagi memberi target LAMPIRAN pada tabel `GAMBARAN MASALAH/RUMUSAN PENGUATAN/URGENSI`.
- [x] Generator tidak fuzzy-match label “Sub bidang …” tanpa `naskah_asli_ref`.
- [x] Publik = arsip; PII 0; `make tasks-check` + `make lint` hijau.

## 5.1 Hasil

| Metrik | Sebelum | Sesudah |
| :--- | ---: | ---: |
| Total / aktif | 788 / 776 | **788 / 776** |
| DIGABUNG / FRAGMEN | 4 / 8 | **4 / 8** |
| Target BATANG/LAMPIRAN/KAJIAN | 444/269/63 | **444/259/73** |
| Lampiran total/aktif | 281/269 | **271/259** |
| G baris/warning | 21/9 | **11/7** |
| KAJIAN KL-07 | 0 | **10** |

- Reklasifikasi: `target_uu23`, `kelas_lampiran`, `halaman_sumber` untuk 10 record; teks 0 berubah.
- Batch `batch_kl_squad2.jsonl` dan snapshot master ikut disinkronkan.
- Guard: `table_target()` (atomizer) + tolak fuzzy `Sub bidang …` tanpa `naskah_asli_ref` (generator).
- Render: Bagian I **316**, Lampiran **259** (belum terpetakan 0), Kajian **73**, total **776**.
- HTML storage = public `a466ab19…` (1.405.016 B); arsip paritas 776 ID dengan sidebar; PII 0.
- Publik `manifest.json` **v1.0.8**; snapshot master identik.
- Test: **33 passed** (TASK-226..232 + atomizer guard); linter **788 LOLOS**.

## 6. Gate 0 — keputusan owner

| Kode | Pertanyaan | Rekomendasi |
| :--- | :--- | :--- |
| D1 | Cakupan | Reklasifikasi 10 record KL-07; dokumen lain diparkir |
| D2 | Semantik | `target=KAJIAN_NARATIF`; `kelas=KAJIAN_NARATIF`; halaman “Lampiran II … (Hal. 3–9)”; teks tetap |
| D3 | Atomizer | Deteksi tabel naratif → `KAJIAN_NARATIF`; test regresi |
| D4 | Guard generator | Tolak fuzzy “Sub bidang …” tanpa `naskah_asli_ref`; test |
| D5 | Re-baseline | Regenerasi render + rekonsiliasi angka |
| D6 | Token | `SETUJU TASK-232 <token>` |

## 7. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Salah reklasifikasi | Bukti PDF Lampiran II + 10 record audit |
| Teks berubah | Hanya target/kelas/halaman; hash teks dipertahankan |
| Guard false positive | Uji label “Sub bidang” + `naskah_asli_ref` |
| Angka turunan kontradiktif | Rekonsiliasi INDEX/manifest/README/HTML |
| Lampiran I hilang | Dokumentasikan; jangan mengarang matriks |

## 8. Catatan

- Fase 0 read-only; tidak ada mutasi master/baseline/source/render.
- Tanpa `sudo`; Python lewat `/home/aseps/MCP/.venv/bin/python`.
- Approval owner Fase 0: “ya saya mau”; apply: `SETUJU TASK-232 <token>`.
- Backup: `storage/backups/task-232-narrative-kl07-20261019-142114/`.
- Lampiran I (matriks) tidak tersedia; 10 record tetap sebagai rekomendasi naratif, bukan matriks.
- Dokumen lain dengan tabel naratif (`16_Bappenas`, `17_Bappenas`) diparkir karena tidak menunjukkan misklasifikasi target LAMPIRAN.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-19 | ACTIVE | Command Code Agent | Fase 0 read-only selesai; 10 record KL-07 narrative table; menunggu Gate 0. |
| 2026-10-19 | COMPLETED | Command Code Agent | Token `SETUJU TASK-232 <token>`; 10 record KL-07 → KAJIAN_NARATIF; target 444/259/73; lampiran 271/259; G 11/7; KAJIAN +10; atomizer/generator guard; render/publikasi/arsip v1.0.8; PII 0; gates hijau. |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
