# TASK-229: Reklasifikasi Fragmen Lanjutan Section M & BB Sulawesi Selatan (08-170/171/172/177)

**Dibuat:** 2026-10-19
**Status:** COMPLETED
**Priority:** MEDIUM
**Assignee:** Command Code Agent
**Inisiatif:** Evaluasi UU 23/2014 — Tindak Lanjut TASK-228
**Terkait:** [TASK-228](../02_completed/TASK-228-reklasifikasi-fragmen-notes-block-section-p-sulsel.md), [TASK-226](../02_completed/TASK-226-rekonsiliasi-matriks-catatan-pokok-masalah-uu23.md)

---

## 1. Latar Belakang

Sampling arsip HTML pasca-TASK-228 menemukan 4 fragmen/phantom lain yang masih aktif:
tiga di section M (Pemberdayaan Masyarakat dan Desa) dan satu di section BB (Kehutanan).
Mereka adalah potongan sel `kewenangan_provinsi` matriks, bukan catatan permasalahan mandiri.

| Fragmen | Label di arsip | Matrix asal | Bukti |
| :--- | :--- | :--- | :--- |
| `SARM-DAERAH-08-170` | Pembinaan dan pengawasan penyelenggaraan pemerintahan desa Kabupaten | `SARM-DAERAH-08-078` | substring persis sel provinsi |
| `SARM-DAERAH-08-171` | Peningkatan | `SARM-DAERAH-08-078` | substring sel provinsi (“Peningkatan kapasitas…”) |
| `SARM-DAERAH-08-172` | Pemberdayaan lembaga | `SARM-DAERAH-08-079` | substring sel provinsi (“Pemberdayaan lembaga kemasyarakatan…”) |
| `SARM-DAERAH-08-177` | Pemanfaatan | `SARM-DAERAH-08-095` | satu-satunya sel BB yang memuat “Pemanfaatan” — **keyakinan lebih rendah** |

`SARM-DAERAH-08-178` (section EE, “Pada Lampiran, Pembagian Urusan … pada”) **di luar scope**:
kalimat terpotong tanpa sel matriks asal; perlu `FIX_FIELDS`/review manual, bukan `FRAGMEN`.

## 2. Tujuan

1. Menandai 4 record sebagai `status_record=FRAGMEN` + `fragmen_dari` ke matrix asal.
2. Menjaga teks asli tetap tersimpan; tidak menghapus record.
3. Mengeluarkan 4 baris phantom dari render tanpa melonggarkan entity guard.
4. Menjaga matrix asal `08-078/079/095` tetap dirender.

## 3. Ruang Lingkup

**Termasuk:**
- Reklasifikasi `08-170`, `08-171`, `08-172`, `08-177`.
- Script dry-run/apply/backup/idempoten.
- Regenerasi Markdown/HTML/publikasi/arsip/manifest + refresh snapshot + rekonsiliasi angka.

**Di luar lingkup:**
- `08-178` (incomplete note; ditangani terpisah).
- Delapan catatan sah section D/F yang bukan phantom.
- Mengubah teks atau record lain.
- Melonggarkan `find_entity_loss`.

## 4. Rencana Kerja

### Fase 0 — Verifikasi read-only
- [x] 0.1 Sampling arsip 780 baris / 267 lampiran.
- [x] 0.2 Konfirmasi 4 fragmen aktif triple+tanpa-kewenangan.
- [x] 0.3 Konfirmasi substring ke `08-078/079/095`; 08-177 keyakinan rendah.
- **Gate 0:** bukti mapping + laporan sampling.

### Fase 1 — Script dry-run
- [x] 1.1 Buat `scripts/reclassify_fragmen_m_bb_sulsel.py`.
- [x] 1.2 Dry-run: 4 record/8 field; 0 teks hilang; guard tetap 0.
- **Gate 1:** diff terbatas; test lulus.

### Fase 2 — Apply + verifikasi
- [x] 2.1 Backup master JSON/JSONL + snapshot.
- [x] 2.2 Apply `FRAGMEN` + `fragmen_dari`.
- [x] 2.3 Rekonsiliasi: 787 total; aktif 776; DIGABUNG 3; FRAGMEN 8.
- [x] 2.4 Linter penuh 0 temuan; 0 teks hilang; record lain 0 berubah.
- **Gate 2:** 787/776/3/8; guard lulus; backup tersedia.

### Fase 3 — Regenerasi & publikasi
- [x] 3.1 Regenerasi Markdown/HTML/publikasi/arsip/manifest.
- [x] 3.2 Verifikasi 3 baris hilang dari M dan 1 dari BB; matrix asal tetap.
- [x] 3.3 G tetap 21/9; total 776; publik = arsip; PII 0.
- **Gate 3:** publik = arsip; manifest cocok; tidak ada regresi G/matrix asal.

### Fase 4 — Laporan & gate repo
- [x] 4.1 Laporan + manifest apply.
- [x] 4.2 Status task & papan task.
- [x] 4.3 `make tasks-check`, `make lint`, linter skema, test.
- **Gate 4:** semua hijau.

## 5. Acceptance Criteria

- [x] `08-170/171/172/177` berstatus `FRAGMEN` + `fragmen_dari` (`08-078/078/079/095`).
- [x] Total 787; aktif 776; DIGABUNG 3; FRAGMEN 8; ID unik 787; 0 teks hilang.
- [x] Hanya 4 record/8 field berubah; record lain 0 berubah.
- [x] Linter penuh (entity guard aktif) 0 temuan; skema 787 LOLOS.
- [x] Empat baris fragmen tidak dirender; `08-078/079/095` tetap dirender.
- [x] G 21/9; total 776; publik = arsip; PII 0.
- [x] `make tasks-check` dan `make lint` hijau.

## 6. Subtasks

- [x] TASK-229-A: Script dry-run + apply.
- [x] TASK-229-B: Verifikasi integritas & guard.
- [x] TASK-229-C: Regenerasi artefak publik + laporan + gate.

## 7. Dependensi

- Depends on: TASK-228 (selesai — status FRAGMEN + filter render).
- Blocks: re-baseline usulan aktif (776) dan kebersihan section M/BB.

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| 08-177 salah mapping | Tandai keyakinan rendah; bukti satu-satunya sel BB dengan “Pemanfaatan”; siap dikoreksi |
| Matrix asal ikut berubah | Script hanya mengubah 4 fragmen; verifikasi record lain 0 |
| Angka turunan kontradiktif | Rekonsiliasi INDEX/manifest/README/public manifest ke 776/3/8 |
| Kehilangan teks | Konservasi hash teks; record tidak dihapus |

## 9. Catatan

- Tanpa `sudo`; Python lewat `/home/aseps/MCP/.venv/bin/python`.
- Mutasi wajib backup + dry-run default + `--apply` + persetujuan owner.
- `workspace/` dan `storage/` di-ignore git; hasil render tidak diklaim sebagai commit.
- Approval owner: “oke siapkan task-229, dan jalankan di sesi ini”.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-19 | ACTIVE | Command Code Agent | Dibuat dari sampling arsip pasca-TASK-228; 4 fragmen M/BB. |
| 2026-10-19 | COMPLETED | Command Code Agent | **Selesai.** `08-170/171/172/177` → `FRAGMEN` + `fragmen_dari` (`08-078/078/079/095`); 4 record/8 field; 0 teks hilang; record lain 0; total **787**, aktif **776**, DIGABUNG **3**, FRAGMEN **8**; entity guard **0**; 4 baris phantom hilang; G tetap 21/9; HTML publik = arsip `a7960ac8…`; PII 0; snapshot disegarkan; gate repo hijau. Approval: “oke siapkan task-229, dan jalankan di sesi ini” (SHA256 `b71c1081…`). |
