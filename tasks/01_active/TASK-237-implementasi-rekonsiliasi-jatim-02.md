# TASK-237: Implementasi Rekonsiliasi Ekstraksi Jatim 02 (Batch Vision + Kanonik)

**Dibuat:** 2026-10-20  
**Status:** WAITING_VERIFICATION 2026-11-26 — implementasi 237-A…237-G dan seluruh caveat selesai; menunggu verifikasi owner.
**Priority:** HIGH  
**Assignee:** TBD  
**Inisiatif:** Evaluasi UU 23/2014 — Rekonsiliasi Ekstraksi Jatim 02  
**Terkait:** TASK-236 (label kerja) · [`docs/prompt-sesi-237-jatim-reconciliation.md`](../docs/prompt-sesi-237-jatim-reconciliation.md) · [`docs/prompt-sesi-238-implementasi-jatim.md`](../docs/prompt-sesi-238-implementasi-jatim.md)

**Target Komponen:**
- Dokumen: `SARM-DAERAH-02` — Matriks Saran dan Masukan UU 23/2014, Provinsi Jawa Timur (70 halaman)
- Kanonik: `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json` (98 record Jatim)
- Batch model: `workspace/evaluasi-uu23-2014/storage/reports/jatim_vision_batches/`
- Skema: `config/schemas/sarmak_atomik.schema.json`, `config/schemas/sarmak_dokumen_metadata.schema.json`
- Kanal: `storage/reports/saran_masukan_html_publik/`, `storage/reports/arsip_html_publik/`, `review/`

---

## 1. Latar Belakang

Model vision menghasilkan 5 batch atomik untuk Jatim 02:

| Batch | Halaman PDF | Atom | Isi |
| :--- | :--- | ---: | :--- |
| B01 | 1–15 | 22 | metadata + skeleton + 20 proposisi |
| B02 | 15–26 | 30 | 24 pasal + 6 skeleton |
| B03 | 27–42 | 23 | 23 sub-urusan Lampiran |
| B04 | 43–56 | 16 | Kelautan/ESDM/Komdigi/Statistik/Siber/Kesehatan |
| B05 | 56–70 | 10 | Pendidikan/Perhubungan/KUMKM + 2 narasi |
| **Total** | **1–70** | **101** | 91 proposisi + 10 non-proposisi |

Kanonik Jatim: **98 record** (47 BATANG, 49 LAMPIRAN, 2 KAJIAN). Selisih dijelaskan oleh
merged/split/fragmen, 027 = fragmen 026, 072/073 salah target, 2 narasi belum berrecord,
dan label 092 mismatch. **Mutasi kanonik sudah diterapkan 2026-10-20** (lihat Log Perubahan).

---

## 2. Tujuan

1. Menyusun claim matrix final 101 atom → 98 record dengan relasi eksplisit.
2. Menyimpan hasil model sebagai **sidecar enrichment/audit**, bukan pengganti kanonik.
3. Mengoreksi record yang terbukti salah tanpa kehilangan teks verbatim.
4. Menutup gap narasi dan metadata Zona I Jatim.
5. Menjaga gate lint/manifest/PII/test tetap hijau.

---

## 3. Ruang Lingkup

**Termasuk:**
- Claim matrix + mapping final (`one-to-one`/`merged`/`one-to-many`/`narrative-only`).
- Sidecar metadata Zona I Jatim (nomor, NIP, dua penandatangan, surat rujukan, peta 16 segmen).
- Sidecar enrichment atom (`skema_zona`, `page_pdf`, `anomali_sumber`, `kewenangan_resmi_eksisting`,
  `masalah_atomik_terpisah`, `regulasi_pembanding`).
- Koreksi target 072/073 → `LAMPIRAN_URUSAN`.
- Split/sidecar untuk 073 (4 proposisi Kelautan).
- Pembersihan inline commentary 047, 048, 049, 067.
- Koreksi label/bidang 092 (Seni dan Budaya/Pendidikan).
- Flag 027 (`FRAGMEN`/`DIGABUNG` ke 026).
- Flag numbering/orphan: 052, 054, 064/065, 066; label 055/092.
- Dua narasi (Seni Budaya, Penerbangan) → `KAJIAN_NARATIF` atau sidecar.
- Regenerasi manifest/HTML/arsip/review setelah patch.

**Di luar lingkup:**
- Menjadikan output vision sebagai pengganti master.
- Patch tanpa dry-run/backup/persetujuan.
- Bulk 43 dokumen sebelum TASK-237 selesai.
- Perubahan baseline relasional UU 23 (TASK-233/235).

---

## 4. Gate 0 — Keputusan Owner

| Kode | Keputusan | Rekomendasi |
| :--- | :--- | :--- |
| D1 | 101 vs 102 atom | Klarifikasi file/atom ke-102; jika tidak ada, pakai 101 |
| D2 | 073 gabungan 4 proposisi | Split menjadi 4 record atau sidecar per atom |
| D3 | Narasi Seni Budaya & Penerbangan | `KAJIAN_NARATIF` atau sidecar 092/094 |
| D4 | 092 label/bidang | Koreksi ke Pendidikan/Seni dan Budaya |
| D5 | 027 | `FRAGMEN`/`DIGABUNG` ke 026, bukan record baru |
| D6 | Mutasi kanonik | Dry-run → backup → `--apply` setelah persetujuan |

---

## 5. Subtasks

- [x] **237-A — Claim matrix final.** 101 atom vs 98 record; relasi + bukti halaman.
  → `storage/reports/task-237-claim-matrix.{md,json}` (101/101 atom, 0 menggantung).
- [x] **237-B — Sidecar metadata Zona I Jatim.** Nomor/NIP/penandatangan/segmen; validator.
  → baris `SARM-DAERAH-02` pada sidecar metadata; validator **LULUS**.
- [x] **237-C — Sidecar mapping/anomali/enrichment.** Atom ↔ record + flags.
  → `storage/reports/task-237-sidecar-anomali.{md,json}`.
- [x] **237-D — Patch koreksi (dry-run).** 072/073 target, 073 split, inline 047–049/067, 092, 027.
  → `storage/reports/task-237-patch-diff.{md,json}`; 7 record diubah.
- [x] **237-E — Patch narasi.** Tambah 2 `KAJIAN_NARATIF` (100, 101).
- [x] **237-F — Apply + gate.** Backup, apply, lint, manifest, PII, pytest.
  → backup `storage/backups/task-237-20261020-151444/`; lint master **791 LOLOS**; pytest **16 passed**.
- [x] **237-G — Publikasi kanal.** HTML dokumen, arsip, review/history, status triase.
  → 43 halaman + index; `/dokumen`, `/arsip`, `/review` **HTTP 200**; PII **0**.

---

## 6. Acceptance Criteria

- [x] Claim matrix menutup 101/101 atom; 0 atom menggantung.
- [x] Setiap atom punya `relation` + `candidate_ids` + bukti halaman.
- [x] 072/073 ber-target `LAMPIRAN_URUSAN`.
- [x] 073 terpecah atau memiliki sidecar 4 proposisi.
- [x] 047/048/049/067 bersih dari inline commentary di field kewenangan.
- [x] 092 berlabel/bidang Pendidikan/Seni dan Budaya.
- [x] 027 tercatat sebagai fragmen 026; tidak ada record hantu.
- [x] Numbering/orphan flags tercatat untuk 052/054/064/065/066.
- [x] Dua narasi tersimpan sebagai `KAJIAN_NARATIF` (100, 101).
- [x] Tidak ada mutasi tanpa dry-run + backup + persetujuan.
- [x] Lint master **791 LOLOS** dan lint batch **341 LOLOS** (2 flag lama diselesaikan:
  `Akreditasi` = false positive baris kosong; `Infrastruktur Industri` = record 179 hilang
  dari batch, sudah disinkronkan). Manifest konsisten; PII 0; pytest 16 passed.
- [x] Kanal HTML/arsip/review disegarkan; status triase diperbarui.
- [x] Regenerasi matriks publik: **778 butir** (316/261/75/126), `n_lamp_unmapped=0`,
  `/arsip` HTTP 200, PII 0. Diff: `storage/reports/task-237-matriks-diff.patch`.

---

## 7. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Atom model bukan verbatim | Simpan `verbatim` dan `normalized` terpisah; jangan timpa teks kanonik dengan parafrase |
| 073 dipecah salah | Dry-run + diff per field + backup |
| Hash atestasi global invalid | Batch patch setelah semua koreksi selesai; pertimbangkan `sha256_record` |
| Narasi hilang | Sidecar/KAJIAN_NARATIF sebelum patch |
| 101 vs 102 | Ledger atom + klarifikasi owner |
| PII bocor | Redaksi kanal publik; PII scan gate |

---

## 8. Perintah Penting

```bash
P=/home/aseps/MCP/.venv/bin/python
$P scripts/lint_sarmak_atomik.py storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl
$P workspace/evaluasi-uu23-2014/scripts/build_doc_manifest.py
$P workspace/evaluasi-uu23-2014/scripts/build_review_uu23.py
$P workspace/evaluasi-uu23-2014/scripts/build_arsip_uu23.py
$P scripts/build_doc_html.py --all --source-tables --redact --out storage/reports/saran_masukan_html_publik
$P -m pytest workspace/evaluasi-uu23-2014/tests -q
```

---

## 9. Referensi

- `docs/prompt-sesi-237-jatim-reconciliation.md` — rencana lengkap.
- `docs/prompt-sesi-238-implementasi-jatim.md` — prompt sesi baru (ringkas).
- `storage/reports/jatim_vision_batches/jatim02_batch0{1..5}_report.md` — laporan per batch.
- `storage/reports/jatim_vision_batches/jatim02_batch0{1..5}_mapping.json` — mapping.
- `manifests/dokumen_sumber.json` — status/atestasi.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-20 | ACTIVE | agent | Task dibuat setelah 5 batch vision selesai diintake; belum ada mutasi kanonik |
| 2026-10-20 | ACTIVE | agent | 237-A…237-G dieksekusi: master 788→791 (Jatim 98→101: 100 aktif + 1 FRAGMEN); 072/073→LAMPIRAN (sub `Perikanan Tangkap`); inline 047–049/067 dipisah; 092 dikoreksi; narasi 100/101. Backup `task-237-20261020-151444` + `task-237-20261020-152733`. Gate: lint master 791 LOLOS, manifest LULUS (791/273), sidecar LULUS, pytest 16 passed, PII 0, HTTP 200. Laporan: `workspace/evaluasi-uu23-2014/storage/reports/task-237-laporan-eksekusi.md` |
| 2026-10-20 | ACTIVE | agent | Penutupan caveat: matriks publik diregenerasi (**778** butir; 316/261/75/126; diff 19/21 baris, non-Jatim hanya renumbering); atestasi `DAERAH-07` direbase (5 baris, 0 field berubah, `TERVERIFIKASI` pulih 1); batch sync `DAERAH-08-179` + `Akreditasi` allow-list → **lint batch 341 LOLOS**. Backup `task-237-matriks-20261020-153657`, `task-237-attest-*`, `task-237-sync-batch-20261020-153418`. Gate akhir: master 791 LOLOS · batch 341 LOLOS · manifest LULUS · pytest 16 · tasks-check 3 · PII 0 · HTTP 200 |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
