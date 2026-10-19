# TASK-228: Reklasifikasi Fragmen Notes-Block Section P Sulawesi Selatan (08-173..176)

**Dibuat:** 2026-10-19
**Status:** COMPLETED
**Priority:** MEDIUM
**Assignee:** Command Code Agent
**Inisiatif:** Evaluasi UU 23/2014 — Tindak Lanjut TASK-226
**Terkait:** [TASK-226](../02_completed/TASK-226-rekonsiliasi-matriks-catatan-pokok-masalah-uu23.md), [TASK-227](../02_completed/TASK-227-perbaikan-label-sub-urusan-anri-03.md)

---

## 1. Latar Belakang

Sampling matriks publik menemukan baris `SARM-DAERAH-08-176` dengan warning
“Pembinaan dan pengawasan ketahanan pangan masyarakat desa bukan nomenklatur sub-urusan resmi
UU 23/2014”. Ini masih keluarga kondisi Sulawesi Selatan yang dibahas pada TASK-226, tetapi
**bukan** trio G dan **bukan** kasus label ANRI.

Section P (Kominfo) dokumen 08 memiliki matriks 2 baris, lalu blok “Catatan Permasalahan” yang
isinya justru mengulang sel kolom Provinsi dari kedua baris matriks. Atomizer mengubah setiap
bullet menjadi record baru dengan triple duplication:

| Record fragmen | Label record | Matrix asal | Bukti frasa di `kewenangan_provinsi` |
| :--- | :--- | :--- | :--- |
| `SARM-DAERAH-08-173` | Penyediaan Anggaran Sarana dan Prasarana Desa | `SARM-DAERAH-08-080` | “Penyediaan anggaran sarana dan prasarana desa” |
| `SARM-DAERAH-08-174` | Peningkatan Kapasitas dan Penyuluhan Pemerintahan Desa | `SARM-DAERAH-08-080` | “Peningkatan Kapasitas, Penyuluhan dan Pelatihan” |
| `SARM-DAERAH-08-175` | Pengembangan Kelembagaan Usaha Ekonomi Desa | `SARM-DAERAH-08-081` | “Pengembangan dan Penguatan kelembagaan usaha ekonomi desa” |
| `SARM-DAERAH-08-176` | Pembinaan dan pengawasan ketahanan pangan masyarakat desa | `SARM-DAERAH-08-081` | “Pembinaan dan pengawasan ketahanan pangan masyarakat desa” |

Keempat record tidak memiliki `kewenangan_*`, tidak memiliki pasangan sub-urusan yang sah, dan
merupakan **fragmen/phantom** dari sel matriks — bukan catatan permasalahan mandiri.

## 2. Tujuan

1. Menandai keempat record sebagai `status_record=FRAGMEN` dengan provenance `fragmen_dari`.
2. Menjaga teks asli tetap tersimpan (tidak ada penghapusan record/teks).
3. Mengeluarkan fragmen dari render usulan tanpa melonggarkan entity guard.
4. Menjaga matrix asal `08-080/081` tetap utuh dan tetap dirender.

## 3. Ruang Lingkup

**Termasuk:**
- Enum `status_record` + field `fragmen_dari` pada skema + mirror.
- Guard linter untuk `FRAGMEN` (wajib `fragmen_dari` valid; target bukan FRAGMEN/DIGABUNG).
- Filter generator/compiler/manifest untuk status `FRAGMEN`.
- Script `scripts/reclassify_fragmen_p_sulsel.py` (dry-run default, apply, backup, idempoten).
- Regenerasi Markdown/HTML/publikasi/arsip/manifest + refresh snapshot + rekonsiliasi angka.

**Di luar lingkup:**
- Menyentuh `08-171`, `08-172`, `08-177` (fragmen section lain, tetap diparkir).
- Mengubah teks `08-173..176`, `08-080`, `08-081`, atau record lain.
- Menghapus record; status `FRAGMEN` adalah provenance non-usulan.
- Melonggarkan `find_entity_loss`.

## 4. Rencana Kerja

### Fase 0 — Verifikasi read-only
- [x] 0.1 Konfirmasi 4 record fragmen dan 2 matrix asal.
- [x] 0.2 Konfirmasi frasa fragmen ada di `kewenangan_provinsi` matrix asal.
- [x] 0.3 Konfirmasi fragment tidak punya `kewenangan_*` dan bukan pasangan G.
- **Gate 0:** bukti mapping 4→2 + kutipan frasa.

### Fase 1 — Skema/linter + script dry-run
- [x] 1.1 Tambah enum `FRAGMEN` + field `fragmen_dari`; guard linter.
- [x] 1.2 Filter `FRAGMEN` di generator/compiler/manifest.
- [x] 1.3 Buat script reklasifikasi (dry-run default, apply, backup, idempoten).
- [x] 1.4 Dry-run: 4 record/8 field; 0 teks hilang; record lain 0 berubah.
- **Gate 1:** diff terbatas; guard linter lulus; test lulus.

### Fase 2 — Apply + verifikasi
- [x] 2.1 Backup master JSON/JSONL + snapshot.
- [x] 2.2 Apply `status_record=FRAGMEN` + `fragmen_dari`.
- [x] 2.3 Rekonsiliasi: 787 total; 3 DIGABUNG; 4 FRAGMEN; aktif 780; ID unik 787.
- [x] 2.4 Linter penuh 0 temuan; 0 teks hilang; record lain 0 berubah.
- **Gate 2:** 787/780/3/4; guard lulus; backup tersedia.

### Fase 3 — Regenerasi & publikasi
- [x] 3.1 Regenerasi Markdown/HTML/publikasi/arsip/manifest.
- [x] 3.2 Verifikasi 4 baris fragmen hilang dari section P; matrix 08-080/081 tetap ada.
- [x] 3.3 G tetap 21/9; total 780; publik = arsip; PII 0.
- **Gate 3:** publik = arsip; manifest cocok; tidak ada regresi G/matrix asal.

### Fase 4 — Laporan & gate repo
- [x] 4.1 Laporan + manifest apply.
- [x] 4.2 Perbarui status task dan papan task.
- [x] 4.3 `make tasks-check`, `make lint`, linter skema, test.
- **Gate 4:** semua hijau.

## 5. Acceptance Criteria

- [x] `08-173..176` berstatus `FRAGMEN` dengan `fragmen_dari` ke `08-080/081`.
- [x] Total 787; aktif 780; DIGABUNG 3; FRAGMEN 4; ID unik 787; 0 teks hilang.
- [x] Hanya 4 record/8 field berubah; record lain 0 berubah.
- [x] Linter penuh (entity guard aktif) 0 temuan; skema 787 LOLOS.
- [x] Empat baris fragmen tidak dirender; `08-080/081` tetap dirender.
- [x] G 21/9; total 780; publik = arsip; PII 0.
- [x] `make tasks-check` dan `make lint` hijau.

## 6. Subtasks

- [x] TASK-228-A: Skema/linter/filter + script dry-run.
- [x] TASK-228-B: Apply + verifikasi integritas & guard.
- [x] TASK-228-C: Regenerasi artefak publik + laporan + gate.

## 7. Dependensi

- Depends on: TASK-226 (selesai — status/provenance) dan TASK-227 (selesai — entity guard 0).
- Blocks: re-baseline jumlah usulan aktif (780) dan kebersihan section P.

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Fragmen dianggap usulan sah | Reklasifikasi `FRAGMEN` + filter render; teks tetap tersimpan |
| Matrix asal ikut berubah | Script hanya mengubah 4 record fragmen; verifikasi record lain 0 |
| Linter menolak status baru | Tambah enum/field + guard + test |
| Angka turunan kontradiktif | Rekonsiliasi INDEX/manifest/README/public manifest ke 780/3/4 |
| Kehilangan teks | Konservasi hash teks; record tidak dihapus |

## 9. Catatan

- Tanpa `sudo`; Python lewat `/home/aseps/MCP/.venv/bin/python`.
- Mutasi wajib backup + dry-run default + `--apply` + persetujuan owner.
- `workspace/` dan `storage/` di-ignore git; hasil render tidak diklaim sebagai commit.
- Approval owner: “jika sesi ini masih mampu menampung konteks memory, silahakan buat task-228 dan sekaligus kerjakan disni”.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-19 | ACTIVE | Command Code Agent | Dibuat dari sampling publik 08-176; 4 fragmen section P dipetakan ke 08-080/081. |
| 2026-10-19 | COMPLETED | Command Code Agent | **Selesai.** `08-173..176` → `status_record=FRAGMEN` + `fragmen_dari` (`08-080/081`); 4 record/8 field; 0 teks hilang; record lain 0 berubah; total **787**, aktif **780**, DIGABUNG **3**, FRAGMEN **4**; entity guard **0**; 4 baris phantom hilang dari render; G tetap 21/9; HTML publik = arsip `c106bcbf…`; PII 0; snapshot disegarkan; gate repo hijau. Approval: “jika sesi ini masih mampu menampung konteks memory, silahakan buat task-228 dan sekaligus kerjakan disni” (SHA256 `1165a7f7…`). |
