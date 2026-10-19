# TASK-227: Perbaikan Label Sub-Urusan ANRI 03 untuk Entity Guard (Zero Entity Loss)

**Dibuat:** 2026-10-19
**Status:** COMPLETED
**Priority:** MEDIUM
**Assignee:** Command Code Agent
**Inisiatif:** Evaluasi UU 23/2014 — Tindak Lanjut TASK-226
**Terkait:** [TASK-226](../02_completed/TASK-226-rekonsiliasi-matriks-catatan-pokok-masalah-uu23.md)

---

## 1. Latar Belakang

Linter kanonik `scripts/lint_sarmak_atomik.py` menjalankan **Entity Completeness Guard**
(`find_entity_loss`) untuk memastikan setiap entitas bernomor pada tabel matriks sumber
terwakili di record output. Pada dokumen ANRI `03_...`, guard melaporkan satu label hilang:

```text
[ZERO ENTITY LOSS] '03_ANRI_Surat_Sestama_ANRI_kepada_Dirjen_Otoda_terkai.md':
1 entitas sumber tidak terwakili di rekaman output
(rekaman: ['SARM-KL-03-001', 'SARM-KL-03-002', 'SARM-KL-03-003']).
Label hilang: ['Kebijakan,<br>Pembinaan, dan<br>Pengawasan<br>Kearsipan']
```

Temuan ini **pre-existing** dan bukan akibat pilot G TASK-226. Linter skema 787 record tetap
LOLOS; hanya entity guard penuh yang gagal.

## 2. Temuan

Sumber `03_ANRI_Surat_Sestama_ANRI_kepada_Dirjen_Otoda_terkai.md` memiliki 3 baris matriks:

| Baris | Label sumber | Record | `sub_bidang_urusan` saat ini | Isi record |
| :---: | :--- | :--- | :--- | :--- |
| 1 (baris 79) | Kebijakan, Pembinaan, dan Pengawasan Kearsipan | `SARM-KL-03-001` | **Pengelolaan Arsip** (salah label) | isi baris 1 |
| 2 (baris 96) | Pengelolaan Arsip | `SARM-KL-03-002` | Pengelolaan Arsip Dinamis dan Statis | isi baris 2 |
| 3 (baris 145) | Pengembangan Sumber Daya Kearsipan | `SARM-KL-03-003` | Pengembangan Sumber Daya Kearsipan | isi baris 3 |

**Tidak ada baris/entitas yang hilang**: 3 baris sumber → 3 record. Yang salah adalah label
record pertama. Isi baris 1 (kebijakan, pembinaan, pengawasan) sudah ada di `pokok_masalah`,
`bunyi_rekomendasi_saran`, `usulan_norma_baru`, dan `kewenangan_*` `SARM-KL-03-001`.

Guard mencocokkan label ternormalisasi `kebijakanpembinaandanpengawasankearsipan`; record
001 hanya memuat `pengelolaanarsip`, sehingga guard melaporkan label hilang.

## 3. Tujuan

1. Menyelaraskan `sub_bidang_urusan` `SARM-KL-03-001` dengan label sumber baris 1.
2. Mempertahankan pemetaan baseline `Pengelolaan Arsip` lewat `naskah_asli_ref` agar render
   tidak berubah menjadi warning baru.
3. Membuat entity guard penuh lulus **tanpa melonggarkan guard**.
4. Tidak mengubah teks norma/rekomendasi dan tidak mengubah record lain.

## 4. Ruang Lingkup

**Termasuk:**
- Perubahan field pada `SARM-KL-03-001`: `sub_bidang_urusan` + `naskah_asli_ref`.
- Dry-run default, backup, apply, manifest, dan verifikasi idempoten.
- Regenerasi Markdown/HTML/publikasi/arsip/manifest; refresh snapshot.
- Verifikasi entity guard 0 temuan dan gate repo.

**Di luar lingkup:**
- Mengubah label `SARM-KL-03-002`/`003` (label 2 sudah terwakili sebagai substring; label 3 persis).
- Melonggarkan `find_entity_loss` atau mengubah semantik guard.
- Menyentuh record pilot G TASK-226 atau dokumen lain.
- Mengubah teks `pokok_masalah`, `bunyi_rekomendasi_saran`, `usulan_norma_baru`, `kewenangan_*`.

## 5. Rencana Kerja

### Fase 0 — Verifikasi read-only
- [x] 0.1 Konfirmasi 3 label sumber dan 3 record ANRI.
- [x] 0.2 Konfirmasi isi baris 1 ada di `SARM-KL-03-001`; labelnya salah.
- [x] 0.3 Konfirmasi `naskah_asli_ref` dapat mempertahankan pemetaan baseline `Pengelolaan Arsip`.
- **Gate 0:** bukti baris 79/96/145 + record 03-001/002/003.

### Fase 1 — Script dry-run
- [x] 1.1 Buat `scripts/fix_anri03_label.py` (dry-run default, `--apply`, backup, idempoten).
- [x] 1.2 Dry-run: hanya 2 field berubah; 0 teks berubah; entity guard simulasi 0 temuan.
- **Gate 1:** diff terbatas; konservasi teks; test lulus.

### Fase 2 — Apply + verifikasi
- [x] 2.1 Backup master JSON/JSONL + snapshot.
- [x] 2.2 Apply field `sub_bidang_urusan` + `naskah_asli_ref` pada `SARM-KL-03-001`.
- [x] 2.3 Verifikasi 787 total / 784 aktif / 3 DIGABUNG tetap; 787 ID unik; 0 teks hilang.
- [x] 2.4 Jalankan linter penuh: entity guard **0 temuan**.
- **Gate 2:** guard lulus; skema 787 LOLOS; tidak ada perubahan record lain.

### Fase 3 — Regenerasi & publikasi
- [x] 3.1 Regenerasi Markdown, HTML, publikasi, arsip, manifest.
- [x] 3.2 Verifikasi baris ANRI menampilkan baseline `Pengelolaan Arsip` + label sumber.
- [x] 3.3 Verifikasi G tetap 21/9; total 784; publik = arsip; PII 0.
- **Gate 3:** publik = arsip; manifest cocok; tidak ada regresi G.

### Fase 4 — Laporan & gate repo
- [x] 4.1 Laporan + manifest apply.
- [x] 4.2 Perbarui status task dan papan task.
- [x] 4.3 `make tasks-check`, `make lint`, linter skema, test.
- **Gate 4:** semua hijau.

## 6. Acceptance Criteria

- [x] `SARM-KL-03-001.sub_bidang_urusan` = `Kebijakan, Pembinaan, dan Pengawasan Kearsipan`.
- [x] `SARM-KL-03-001.naskah_asli_ref` = `{bidang_kode: X, sub_urusan: Pengelolaan Arsip}`.
- [x] Linter penuh (entity guard aktif) **0 temuan**; skema 787 LOLOS.
- [x] Total 787; aktif 784; DIGABUNG 3; ID unik 787; 0 teks hilang.
- [x] Tidak ada perubahan pada `SARM-KL-03-002/003` atau record lain.
- [x] Markdown/HTML/publikasi/arsip/manifest diregenerasi; publik = arsip; G 21/9; PII 0.
- [x] `make tasks-check` dan `make lint` hijau.

## 7. Subtasks

- [x] TASK-227-A: Script dry-run + backup + apply.
- [x] TASK-227-B: Verifikasi entity guard + integritas data.
- [x] TASK-227-C: Regenerasi artefak publik + laporan + gate.

## 8. Dependensi

- Depends on: TASK-226 (selesai — master 787/784/3).
- Blocks: gate linter penuh (entity guard) yang sebelumnya diparkir.

## 9. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Label baru tidak dipetakan ke baseline | Pin `naskah_asli_ref` ke `X/Pengelolaan Arsip` |
| Render ANRI berubah menjadi warning baru | Verifikasi baris ANRI dan jumlah warning X |
| Guard dilonggarkan | Tidak mengubah `find_entity_loss`; hanya data label |
| Record lain ikut berubah | Script hanya menargetkan `SARM-KL-03-001`, dry-run diff 2 field |
| Teks norma berubah | Konservasi hash teks; field teks tidak disentuh |

## 10. Catatan

- Tanpa `sudo`; Python lewat `/home/aseps/MCP/.venv/bin/python`.
- Mutasi wajib backup + dry-run default + `--apply` + persetujuan owner.
- `workspace/` dan `storage/` di-ignore git; hasil render tidak diklaim sebagai commit.
- Approval owner untuk sesi ini: “ya buat task baru sekalian kita bukan sesi baru”.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-19 | ACTIVE | Command Code Agent | Dibuat dari temuan entity guard ANRI 03 pasca-TASK-226; fokus perbaikan label + pin baseline. |
| 2026-10-19 | COMPLETED | Command Code Agent | **Selesai.** `SARM-KL-03-001.sub_bidang_urusan` → label sumber baris 1 + `naskah_asli_ref` X/Pengelolaan Arsip; 1 record/2 field; 0 teks hilang; record lain 0 berubah; entity guard penuh **1 → 0**; master 787/784/3; Markdown/HTML/publikasi/arsip/manifest diregenerasi (`e42d61f3…`); G tetap 21/9; PII 0; snapshot disegarkan; gate repo hijau. Approval: “ya buat task baru sekalian kita bukan sesi baru” (SHA256 `1a2845d2…`). |
