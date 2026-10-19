# TASK-230: Rekonstruksi Lintas-Halaman Baris Pengelolaan Hutan (08-094) & Baseline BB

**Dibuat:** 2026-10-19
**Status:** COMPLETED
**Priority:** HIGH
**Assignee:** Command Code Agent
**Inisiatif:** Evaluasi UU 23/2014 — Perbaikan Kualitas Ekstraksi
**Terkait:** [TASK-229](../02_completed/TASK-229-reklasifikasi-fragmen-lanjutan-m-bb-sulsel.md), [TASK-226](../02_completed/TASK-226-rekonsiliasi-matriks-catatan-pokok-masalah-uu23.md)

---

## 1. Latar Belakang

Sampling matriks publik menemukan baris `SARM-DAERAH-08-094` (Pengelolaan Hutan) terpotong:
`kewenangan_provinsi` berhenti di “kesatuan pengelolaan”, padahal PDF Sulawesi Selatan halaman
93–96 memuat lanjutan b–k (termasuk `KHDTK` dan `inventarisasi potensi areal`). Ini bukan kasus
phantom/fragmen, melainkan **kegagalan stitching lintas halaman** di ekstraksi hulu.

Baseline Lampiran UU 23/2014 untuk sub-urusan yang sama juga terpotong: `kewenangan_eksisting`
hanya memuat pusat a–f dan provinsi a–c (c parsial), padahal naskah asli UU 23/2014 halaman
430–432 memuat pusat a–g dan provinsi a–h.

## 2. Tujuan

1. Rekonstruksi teks proposal Sulawesi Selatan a–k dari PDF halaman 93–96.
2. Rekonstruksi baseline naskah asli UU 23/2014: pusat a–g, provinsi a–h.
3. Update `SARM-DAERAH-08-094` dan baseline `matriks_komparasi_lampiran_uu23.json`.
4. Perbaiki baris tabel section BB di markdown sumber agar tidak terpotong.
5. Regenerasi render/publikasi/arsip/manifest dan verifikasi.

## 3. Ruang Lingkup

**Termasuk:**
- Record `SARM-DAERAH-08-094`: `kewenangan_provinsi`, `bunyi_rekomendasi_saran`, `usulan_norma_baru`.
- Baseline BB/Pengelolaan Hutan: `kewenangan_eksisting` pusat/provinsi/kab_kota.
- Baris 578 markdown sumber Sulawesi Selatan (row Pengelolaan Hutan).
- Backup master/baseline/markdown, dry-run, apply, manifest.
- Render Markdown/HTML/publikasi/arsip/manifest + refresh snapshot.
- Test regresi khusus (teks a–k, KHDTK, baseline a–h).

**Di luar lingkup:**
- Baris stray 576 dan baris 4–5 Kehutanan yang muncul di section CC — dicatat sebagai residual stitching, tidak diubah pada task ini.
- `08-178` dan fragmen lain yang sudah selesai.
- Record lain dan teks di luar sub-urusan Pengelolaan Hutan.

## 4. Rencana Kerja

### Fase 0 — Verifikasi read-only
- [x] 0.1 Konfirmasi record 08-094 terpotong di “kesatuan pengelolaan”.
- [x] 0.2 Konfirmasi PDF Sulsel halaman 93–96 memuat a–k (KHDTK).
- [x] 0.3 Konfirmasi naskah asli UU halaman 430–432 memuat pusat a–g, provinsi a–h.
- [x] 0.4 Konfirmasi baseline `kewenangan_eksisting` terpotong.
- **Gate 0:** bukti PDF + baseline + record.

### Fase 1 — Script rekonstruksi (dry-run)
- [x] 1.1 Buat `scripts/repair_pengelolaan_hutan_stitching.py`.
- [x] 1.2 Dry-run: diff terbatas pada 08-094, baseline, dan baris sumber.
- [x] 1.3 Verifikasi token kunci a–k/KHDTK dan baseline a–h.
- **Gate 1:** diff terbatas; 0 teks lain hilang; test lulus.

### Fase 2 — Apply + verifikasi
- [x] 2.1 Backup master JSON/JSONL, baseline JSON, markdown sumber.
- [x] 2.2 Apply update record + baseline + markdown.
- [x] 2.3 Verifikasi 787/776/3/8 tetap; record lain 0 berubah.
- **Gate 2:** 08-094 lengkap; baseline lengkap; guard linter 0.

### Fase 3 — Regenerasi & publikasi
- [x] 3.1 Regenerasi Markdown/HTML/publikasi/arsip/manifest.
- [x] 3.2 Verifikasi baris publik: Naskah Asli a–h; Rumusan Usulan a–k.
- [x] 3.3 G 21/9; total 776; publik = arsip; PII 0.
- **Gate 3:** publik = arsip; manifest cocok; tidak ada regresi G.

### Fase 4 — Laporan & gate repo
- [x] 4.1 Laporan + manifest apply.
- [x] 4.2 Status task & papan task.
- [x] 4.3 `make tasks-check`, `make lint`, linter skema, test.
- **Gate 4:** semua hijau.

## 5. Acceptance Criteria

- [x] `SARM-DAERAH-08-094.kewenangan_provinsi` memuat a–k, termasuk `inventarisasi potensi areal` dan `KHDTK`.
- [x] `bunyi_rekomendasi_saran`/`usulan_norma_baru` memuat teks lengkap yang sama.
- [x] Baseline `kewenangan_eksisting` BB/Pengelolaan Hutan memuat pusat a–g dan provinsi a–h (termasuk KHDTK).
- [x] Baris sumber 578 tidak lagi terpotong di “kesatuan pengelolaan”.
- [x] Total 787; aktif 776; DIGABUNG 3; FRAGMEN 8; ID unik 787; record lain 0 berubah.
- [x] Linter penuh 0 temuan; skema 787 LOLOS.
- [x] Publik menampilkan Naskah Asli a–h dan Rumusan Usulan a–k; G 21/9; PII 0.
- [x] `make tasks-check` dan `make lint` hijau.

## 6. Subtasks

- [x] TASK-230-A: Script rekonstruksi + backup + dry-run.
- [x] TASK-230-B: Apply + verifikasi record/baseline/source.
- [x] TASK-230-C: Regenerasi artefak publik + laporan + gate.

## 7. Dependensi

- Depends on: TASK-229 (selesai — baseline fragment cleanup).
- Blocks: kualitas teks Lampiran BB dan kepercayaan render publik.

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Teks rekonstruksi tidak verbatim | Verifikasi token ke PDF halaman 93–96/430–432 |
| Baseline berubah terlalu luas | Hanya sub-urusan BB/Pengelolaan Hutan |
| Record lain ikut berubah | Script hanya 08-094; diff record lain 0 |
| Render publik berubah tak terduga | Uji baris 08-094, G 21/9, PII 0 |
| Kehilangan teks lama | Backup + diff + laporan |

## 9. Catatan

- Tanpa `sudo`; Python lewat `/home/aseps/MCP/.venv/bin/python`.
- Mutasi wajib backup + dry-run default + `--apply` + persetujuan owner.
- `workspace/` dan `storage/` di-ignore git; hasil render tidak diklaim sebagai commit.
- Approval owner: “siap, buatlah task-230. nampaknya sesi ini memiliki konteks memory cukup banyak, mampu menampung beberapa persoalan ?”.
- Residual: baris stray 576 dan baris 4–5 Kehutanan di section CC dicatat untuk task stitching terpisah.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-19 | ACTIVE | Command Code Agent | Dibuat dari temuan truncation 08-094; fokus record + baseline + source row. |
| 2026-10-19 | COMPLETED | Command Code Agent | **Selesai.** Proposal a–k (PDF Sulsel 93–96) → `08-094`; baseline pusat a–g/provinsi a–h (UU 430–432); source row 578 penuh; `naskah_asli_ref` ditambahkan agar render memakai limit 2.000. Counts tetap **787/776/3/8**; 0 record lain berubah; 0 teks lama hilang; entity guard **0**; Naskah Asli a–h (1.301 char) & Rumusan a–k (1.353 char) tampil penuh; G 21/9; HTML publik = arsip `0e12cb12…`; PII 0; snapshot disegarkan; gate repo hijau. Approval: “siap, buatlah task-230...” (SHA256 `c274cfef…`). |
