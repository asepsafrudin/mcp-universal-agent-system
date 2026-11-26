# TASK-216: Pemetaan Sub-Urusan Baseline & Makna Kolom Naskah Asli pada Matriks Redline UU 23/2014

**Dibuat:** 2026-10-17  
**Status:** COMPLETED (Fase 5 selesai; publikasi terbit 2026-10-17)  
**Priority:** HIGH  
**Assignee:** TBD  
**Inisiatif:** Evaluasi UU 23/2014 — Verifikasi Manual & Kanal Baca Terpadu

**Target Komponen:**
- Master atomik: `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json` (+`.jsonl`)
- Skema: `config/schemas/sarmak_atomik.schema.json`
- Baseline: `storage/reports/matriks_komparasi_lampiran_uu23.json`
- Renderer: `workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py`
- Artefak: `workspace/korespondensi-server/docs/matriks-komparasi-perubahan-uu23-redline.md`, arsip HTML, `public/assets/`
- Checklist: `workspace/evaluasi-uu23-2014/storage/reports/verifikasi_jatim_matriks.csv`
- Laporan temuan: `workspace/evaluasi-uu23-2014/storage/reports/temuan-makna-kolom-naskah-asli-kesehatan.md`

---

## 1. Latar Belakang

Verifikasi manual section **Huruf B. Kesehatan** menemukan dua kesalahan berlawanan pada kolom *Naskah Asli Eksisting UU 23/2014*:

1. `SARM-DAERAH-02-088` menampilkan `— (Sub-urusan belum ada pada naskah asli)`, padahal klausul yang diubah ada di baseline `Upaya Kesehatan`:
   - Provinsi: `Penerbitan izin rumah sakit kelas B dan fasilitas pelayanan kesehatan tingkat Daerah provinsi.`
   - Kab/Kota: `Penerbitan izin rumah sakit kelas C dan D dan fasilitas pelayanan kesehatan tingkat Daerah kabupaten/kota.`
2. `SARM-DAERAH-10-015` (Pontianak) menampilkan label `Sediaan Farmasi, Alat Kesehatan, dan Makanan Minuman`, padahal master hanya ber-`sub_bidang_urusan: "Kesehatan"`. Label itu berasal dari aturan `_best_sub` yang memilih kandidat **terpanjang**; naskah aslinya tidak terkait dengan usulan SPM/RS/Puskesmas.

Akar mekanis ada di `lookup_sub()`/`_best_sub()` (L337–412) dan `usulan_cell()` (L415–432): renderer mencampur “label tidak cocok dengan baseline” dengan “tidak ada naskah asli”, serta mengandalkan fuzzy match tanpa field eksplisit.

Bukti lengkap: `storage/reports/temuan-makna-kolom-naskah-asli-kesehatan.md`.

## 2. Tujuan

- Memisahkan tiga konsep: **label usulan**, **padanan sub-urusan baseline**, dan **teks naskah asli 3 tingkat**.
- Memetakan `02-088` (dan record Kesehatan terkait) ke klausul baseline yang benar.
- Mencegah salah label akibat fuzzy match pada label generik.
- Menjaga agar perubahan hanya menyentuh baris yang disetujui.

## 3. Ruang Lingkup

**Termasuk:** field opsional pemetaan baseline + skema; patch data terarah `02-088`–`091` dan `10-015`; guard `_best_sub`; placeholder netral; regenerasi & publikasi bergerbang.

**Di luar lingkup:** re-ekstraksi massal seluruh 297 record lampiran; perubahan model komparasi 3 tingkat; audit menyeluruh seluruh label generik (dijadikan task turunan bila diperlukan).

## 4. Acceptance Criteria

- [ ] Master memuat field opsional `sub_urusan_baseline` dan `naskah_asli_ref`; skema & linter hijau untuk 825 record.
- [ ] `SARM-DAERAH-02-088` terpetakan ke `Upaya Kesehatan`; kolom naskah asli menampilkan teks 3 tingkat yang relevan.
- [ ] `SARM-DAERAH-02-089`–`091` dan `10-015` dievaluasi per-ID; keputusan beserta bukti tercatat.
- [ ] Placeholder kolom naskah asli netral; tidak lagi menyebut “Sub-urusan”.
- [ ] `_best_sub` menolak label generik (mis. `"Kesehatan"`) dan tidak memilih kandidat terpanjang secara default.
- [ ] Regenerasi hanya mengubah baris yang disetujui; 99/99 ID Jatim tetap; PII 0; `<main>` arsip = publik.
- [ ] Laporan status + bukti gate (lint/test/diff) terbit.

## Subtasks

- [x] TASK-216-A: Fase 0 — baseline hash, regenerasi ke temp, inventaris baris ⚠/fuzzy (read-only)
- [x] TASK-216-B: Fase 1 — keputusan model kolom (A minimal vs B struktural)
- [x] TASK-216-C: Fase 2 — patch data terarah + field skema opsional
- [x] TASK-216-D: Fase 3 — perbaikan renderer, placeholder netral, guard `_best_sub`, unit test
- [x] TASK-216-E: Fase 4 — regenerasi & diff gate (hanya baris disetujui)
- [x] TASK-216-F: Fase 5 — publikasi, backup/rollback, verifikasi ulang Jatim

## 6. Rencana Kerja Bertahap (tiap fase bergate)

### Fase 0 — Baseline & inventaris (read-only)
- [x] 0.1 Catat hash/mtime master, MD, arsip HTML, publik HTML, baseline JSON, CSV.
- [x] 0.2 Regenerasi MD/HTML ke direktori temp dari master saat ini; diff terhadap artefak 16:08 untuk memisahkan drift.
- [x] 0.3 Inventaris semua baris yang masuk cabang ⚠ dan semua match `word-contain`/fuzzy, beserta kandidatnya.
- **Gate 0:** laporan drift + inventaris disetujui; belum ada mutasi.
- **Hasil 0 (2026-10-17):** drift **0** (MD/HTML temp identik setelah normalisasi timestamp; HTML 1.340.045 byte). Inventaris: **87** baris ⚠, **60** match non-exact, **27** Jatim non-exact. Ditemukan 5 global-override + 2 label generik yang jelas salah.
  - Laporan: [`task-216-fase0-baseline-inventaris.md`](../../workspace/evaluasi-uu23-2014/storage/reports/task-216-fase0-baseline-inventaris.md)
  - CSV: `task-216-fase0-warn-rows.csv`, `task-216-fase0-non-exact.csv`; JSON: `task-216-fase0-inventory.json`

### Fase 1 — Keputusan model kolom
- [x] 1.1 Pilih opsi A (7 kolom, konten diperbaiki) atau B (8 kolom, pisahkan padanan baseline).
- [x] 1.2 Tetapkan format placeholder netral dan lokasi diagnostik (tooltip/footnote).
- **Gate 1:** keputusan pemilik tercatat.
- **Keputusan 1 (2026-10-17):** **D1 = B+** (Kesehatan + 5 global-override + 2 label generik), **D2 = A** (7 kolom, konten diperbaiki), **D3 = triase Kesehatan saja** (`02-088`–`091`); 83 baris ⚠ lain dibiarkan sampai audit terpisah.

### Fase 2 — Patch data terarah (mutasi dataset + skema)
- [x] 2.1 Tambah field opsional `sub_urusan_baseline` dan `naskah_asli_ref` di skema + linter.
- [x] 2.2 Buat tabel kurasi `ID → sub_urusan_baseline` dengan bukti; `02-088 → Upaya Kesehatan`; evaluasi `02-089`–`091` dan `10-015`.
- [x] 2.3 Terapkan via skrip deterministik (`--apply` opt-in, `.bak`, dry-run default).
- **Gate 2:** diff hanya ID/field yang disetujui; lint hijau; 0 perubahan tak terkait.
- **Hasil 2 (2026-10-17):** **12** record diubah; hanya dua field baru; **0** record lain berubah; **12/825** baris JSONL; skema **0 error**; master **825 LOLOS**; batch **8/8 OK**.
  - Laporan: [`task-216-fase2-patch-data.md`](../../workspace/evaluasi-uu23-2014/storage/reports/task-216-fase2-patch-data.md)
  - Kurasi: `task-216-mapping-kurasi.json`
  - Rollback: `storage/backups/task-216-fase2-20261017/` (`pre-fase2.json` sha `1992b9ca…`; `pre-fase2.jsonl` sha `3ba12ae9…`)

### Fase 3 — Perbaikan renderer
- [x] 3.1 `resolve_baseline()`: field eksplisit (`naskah_asli_ref`/`sub_urusan_baseline`) → exact/alias → fuzzy ber-guard.
- [x] 3.2 Guard label generik + fuzzy token overlap ≥0,6; word-contain dipertahankan untuk kompatibilitas record lama.
- [x] 3.3 Placeholder netral `— (tidak ada klausul eksisting yang identik)`; label sumber hanya untuk record ber-ref.
- [x] 3.4 Unit test: `Kesehatan` generik, `02-088` via mapping, sub-urusan exact, LLAJ fuzzy, false-positive global.
- **Gate 3:** unit test + snapshot HTML baris terdampak lulus.
- **Hasil 3 (2026-10-17):** **15 test passed**; patch `task-216-fase3-renderer.patch`; backup pre-Fase 3 `95bbc3ba…`.

### Fase 4 — Regenerasi & diff gate
- [x] 4.1 Generate MD/HTML ke temp; diff isi (bukan ukuran).
- [x] 4.2 Pastikan hanya baris disetujui berubah; baris lain identik; 99/99 Jatim; PII 0.
- **Gate 4:** menunggu persetujuan publikasi.
- **Hasil 4 (2026-10-17):** 684 identik; **12** mapped; **109** placeholder-only; **5** move; **20** perubahan nomor baris; **0** perubahan isi di luar 12+5; ⚠ **87 → 83**; PII **0**.
  - Laporan: [`task-216-fase3-4-renderer-diff.md`](../../workspace/evaluasi-uu23-2014/storage/reports/task-216-fase3-4-renderer-diff.md)
  - Preview: `storage/reports/task-216-fase4-preview/`; diff: `task-216-fase4-diff.json`

### Fase 5 — Publikasi & verifikasi ulang (SELESAI 2026-10-17)
- [x] 5.1 Backup artefak lama bertimestamp + hash → `storage/backups/task-217-fase4-20261017/`.
- [x] 5.2 Publish ke arsip & `public/assets`; manifest/hash diperbarui (`1.0.1`, 802 butir).
- [x] 5.3 Checklist Jatim baru: 99 baris, **69** `html_line` bergeser; CSV lama dibackup.
- [x] 5.4 Verifikasi: **99/99**, 0 missing, **PII 0**, **HTTP 200**, rekon **802 = 802**.
- **Gate 5:** ✅ base = public (`af0d3b44…`); `<main>` arsip = base; rollback tersedia.
- Laporan: `workspace/evaluasi-uu23-2014/storage/reports/task-216-fase5-publikasi-20261017.md`.

## Dependensi

- Depends on: TASK-206 (Fase 2–4: normalisasi placeholder & higiene data)
- Blocks: None (verifikasi ulang Jatim dilakukan setelah Fase 5)
- Terkait: TASK-207 (metrik M2), TASK-208/209 (kanal publikasi)

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Drift master 16:10 vs HTML 16:08 | Wajib diselesaikan di Fase 0; diff dipisah sebelum perubahan logika |
| Line number bergeser | Checklist versi baru; CSV lama disimpan sebagai histori |
| Fuzzy guard memutus match sah | Inventaris Fase 0 + unit test; jangan longgarkan ambang tanpa bukti |
| Schema ripple ke 825 record | Field opsional; linter; diff terbatas |
| Arsip vs publik berbeda | Generate keduanya dari MD yang sama; bandingkan `<main>` |
| Mutasi tak sengaja | Dry-run default, `.bak`, backup bertimestamp, rollback |

## 9. Catatan

- Sesi verifikasi 2026-10-17 tetap **read-only**; task ini adalah wadah eksekusi perbaikan.
- Tidak menggunakan `sudo`; semua operasi sebagai `aseps`.
- Laporan/artefak data ke `storage/`, bukan `scripts/`/`core/`.
- Patuhi chunking <300 baris diff; bila melebihi, pecah fase.
- Temuan awal sudah tercatat di `verifikasi_jatim_matriks.csv` (02-088) dan `storage/attestations/verifikasi_manual_jatim_matriks.jsonl`.
- **Hold publikasi (2026-10-17):** audit `KL-28` menemukan **29 record fragmen OCR** dari dokumen 28 (Perumahan). Fase 5 ditahan sampai audit/re-ekstraksi KL-28 (usulan TASK-217) selesai. Bukti: `storage/reports/temuan-ekstraksi-kl-28-perumahan.md`.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-17 | BACKLOG | agent | Task dibuat dari temuan verifikasi 02-088/10-015 |
| 2026-10-17 | BACKLOG | agent | Fase 0 read-only selesai: drift 0; 87 ⚠; 60 non-exact; 27 Jatim |
| 2026-10-17 | BACKLOG | agent | Fase 1: D1=B+, D2=A, D3=triase Kesehatan |
| 2026-10-17 | BACKLOG | agent | Fase 2 selesai: 12 record, dua field baru, diff terbatas, lint hijau |
| 2026-10-17 | BACKLOG | agent | Fase 3 selesai: renderer + guard + 15 unit test |
| 2026-10-17 | BACKLOG | agent | Fase 4 selesai: diff 12 mapped, 109 placeholder, 5 move, 0 isi tak disetujui |
| 2026-10-17 | BACKLOG | agent | Publikasi ditahan: audit KL-28 menemukan 29 record fragmen OCR |
| 2026-10-17 | COMPLETED | agent | Fase 5: publikasi terbit; 802 record, 7 KL-28, 99/99 Jatim, PII 0, HTTP 200, arsip=public |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
