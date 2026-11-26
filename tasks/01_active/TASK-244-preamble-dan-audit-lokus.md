# TASK-244: Preamble K4 + Audit Lokus Madiun/BPOM

**Dibuat:** 2026-10-21
**Status:** WAITING_VERIFICATION 2026-11-26 — Langkah 1 terbit; Langkah 2 diterapkan (reklasifikasi), menunggu verifikasi owner.
**Priority:** MEDIUM
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Kualitas Lokus K4
**Terkait:** TASK-242 (K4 5 kolom), TASK-243 (koreksi OCR)

---

## 1. Langkah 1 — Label PREAMBLE (selesai, terbit)

Sebelumnya 3 baris PREAMBLE tampil sebagai `bidang tidak terpetakan di baseline`.
Kini `k2_lokus_parts` mengenali jenis `preamble` dan kolom Naskah Asli menampilkan
konsiderans dari `uu23_2014_naskah_asli.json`:

| ID | Lokus | Tampilan |
| :--- | :--- | :--- |
| `SARM-DAERAH-14-001` | Preamble | Menimbang 5 butir + Mengingat 1 butir |
| `SARM-DAERAH-16-002` | Menimbang | Menimbang 5 butir |
| `SARM-DAERAH-16-003` | Mengingat | Mengingat 1 butir |

- Sorting: preamble ditempatkan setelah lampiran, sebelum tanpa lokus.
- Verifikasi: `bidang tidak terpetakan` di K4 = 0; pytest 33 passed; terbit 2026-10-21.

## 2. Langkah 2 — Audit 25 baris Madiun + BPOM (selesai, belum diterapkan)

Laporan: `storage/reports/task-244-audit-madiun-bpom.md`.

**Hasil:** 25/25 lokus berhasil dipulihkan.
- Madiun 16 → Bidang **Pemberdayaan Masyarakat dan Desa** (4 sub-urusan; level Pusat/Provinsi/Kab-Kota).
- BPOM 9 → **Kesehatan** (B.3 Sediaan Farmasi; sub-urusan baru Makanan dan Minuman) dan **Perdagangan** (D.5 Standardisasi dan Perlindungan Konsumen).

**Simulasi pipeline** (jika `target_uu23` diubah ke `LAMPIRAN_URUSAN`):
- 19 baris → **II** (16 Madiun + BPOM 005/006/009)
- 5 baris → **K4** (BPOM 001/003/004/007/008 — Tetap/Relokasi/Restrukturisasi)
- 1 baris → **K2** (BPOM 002 — penghapusan UKOT)
- Total tetap **778**; komposisi menjadi II 225 · K2 117 · K4 104.

**Tiga opsi penerapan** (dipilih: reklasifikasi pipeline).

### Penerapan (2026-10-21)

- Skrip: `workspace/evaluasi-uu23-2014/scripts/apply_lokus_madiun_bpom.py`.
- Data: batch (daerah squad5, KL squad2), master JSON/JSONL, peta strict.
- Hasil: **14 Madiun + 3 BPOM → II** · **BPOM 002 → K2** · **5 BPOM + 2 Madiun (011/012) tetap K4**.
- Seksi akhir: **I 158 · II 223 · K1 75 · K2 117 · K3 99 · K4 106 = 778**.
- K4 tanpa lokus **45 → 20 baris**; komposisi: 57 tetap · 23 restrukturisasi · 10 relokasi ·
  8 tanpa lokus · 3 preamble · 2 bukan usulan · 2 tidak diatur · 1 salvage.
- Gate: `storage/reports/task-244-gate-migrasi.md`; pytest 33 passed; ruff bersih; PII 0.

**Penyimpangan dari simulasi:** `SARM-DAERAH-11-011/012` berisi "(Tidak diatur)" sehingga tidak
layak masuk II; keduanya tetap K4 dengan badge `Tidak diatur — bukan usulan`. Karena itu hasilnya
223/117/106, bukan 225/117/104.

## 3. Acceptance Criteria

- [x] Preamble tidak lagi berlabel "bidang tidak terpetakan".
- [x] 25 baris audit terpetakan dengan bukti sumber (PDF Madiun Hal. 4–6; XLSX BPOM).
- [x] Keputusan owner: reklasifikasi pipeline diterapkan (dengan 2 pengecualian kualitas).
- [x] Gate 778, tes 33 passed, publikasi ulang, PII 0.

## 4. Referensi

- Snapshot preamble: `storage/backups/task-244-preamble-20261021_124351`
- Sumber Madiun: `storage/processed/saran_masukan_atomik/markdown/daerah/SARM_DAERAH_11_Madiun_clean.md`
- Sumber BPOM: `storage/raw_documents/gdrive_data/BPOM/MATRIKS USULAN PERUBAHAN UU 23 TAHUN 2014 BPOM_KIRIM.xlsx`

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-21 | ACTIVE | agent | Preamble dipetakan + konsiderans tampil; audit 25 baris selesai; penerapan menunggu keputusan |
| 2026-10-21 | ACTIVE | agent | Reklasifikasi pipeline diterapkan: II 223 · K2 117 · K4 106; 011/012 tetap K4 (tidak diatur); pytest 33; terbit |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
