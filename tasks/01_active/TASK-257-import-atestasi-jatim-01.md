# TASK-257: Impor Atestasi HITL Jatim 01 + KOSONGKAN 01-004

**Dibuat:** 2026-10-21
**Status:** WAITING_VERIFICATION 2026-11-26 — diterapkan & terbit; menunggu verifikasi owner.
**Priority:** MEDIUM
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — HITL Field Review
**Terkait:** TASK-256 (Bagian I), TASK-209 (review harness)

---

## 1. Berkas Masuk

`SARM_DAERAH_01_Jatim_clean.jsonl` (dari Downloads) diimpor ke
`storage/attestations/SARM_DAERAH_01_Jatim_clean.jsonl`:

- **32 baris** (8 record × 4 field) · reviewer `Asep1`.
- Verdict: **31 SETUJU · 1 KOSONGKAN**.
- Validator `review/validate_attestations.py` → **32/32 sah · GATE LULUS**.
- Hash master di berkas menunjuk snapshot lama (`962bb9e0…`), tetapi 8 record Jatim
  **identik** dengan master aktif (`4e7f5a6b…`) — isinya tidak basi.

Satu-satunya perubahan: `SARM-DAERAH-01-004 / usulan_norma_baru` (198 → 0 karakter).

## 2. Penerapan

- `usulan_norma_baru` dikosongkan di `pilot_sarmak_atomik.jsonl` + master JSON/JSONL.
- Karena Bagian I membutuhkan teks normatif, record dipindah **I → K2**:
  reason `KOSONGKAN_HITL`, badge **"Field dikosongkan HITL — kajian"**.
- `bunyi_rekomendasi_saran` (Menyisipkan ayat (5) dan (6) pada Pasal 86…) tetap menjadi kajian;
  kolom naskah menampilkan teks Pasal 86 (1.388 karakter).

## 3. Hasil

- Seksi: **I 134 · II 224 · K1 75 · K2 146 · K3 99 · K4 100 = 778**.
- K2: 117 batang tubuh · 29 Lampiran · 70 teks pasal.
- pytest 33 passed; ruff bersih; PII 0; footer publik 0.

## 4. Catatan Proses

- `apply_attestations.py` resmi berjalan dry-run (1 field berubah); penerapan dilakukan
  lewat skrip khusus agar batch + peta strict ikut sinkron dan reklasifikasi I→K2 tercatat.
- Verdict `KOSONGKAN` tidak boleh diterapkan tanpa reklasifikasi: jika tetap di I,
  validator akan menolak "I/II tanpa teks normatif".

## 5. Referensi

- Skrip: `workspace/evaluasi-uu23-2014/scripts/apply_attestasi_jatim01.py`
- Atestasi: `storage/attestations/SARM_DAERAH_01_Jatim_clean.jsonl`
- Backup data: `storage/backups/task-257-jatim01-20261021_174322`
- Backup publikasi: `storage/backups/task-257-publish-20261021_174405`
- Laporan: `storage/reports/task-257-jatim01-attestasi.md`

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-21 | ACTIVE | agent | Impor 32 atestasi; KOSONGKAN 01-004 diterapkan; I 134 · K2 146 · 778 |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
