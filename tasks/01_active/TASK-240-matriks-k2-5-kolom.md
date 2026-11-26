# TASK-240: Matriks K2 5 Kolom (Kajian Permasalahan)

**Dibuat:** 2026-10-21
**Status:** WAITING_VERIFICATION 2026-11-26 — terbit 2026-10-21; menunggu verifikasi visual owner.
**Priority:** HIGH
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Konsistensi Format Matriks Kajian
**Terkait:** TASK-239 (format 5 kolom K1)

**Target Komponen:**
- Generator: `workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py`
- Renderer: `scripts/render_matriks_html.py`
- Sumber: `strict-presentasi.jsonl`, `sarmak_master_atomik.json`, `uu23_2014_naskah_asli.json`, `matriks_komparasi_lampiran_uu23.json`

---

## 1. Latar Belakang

K2 (Kajian Permasalahan) masih memakai tabel per-lokus 5 kolom lama (`No | ID | Alasan/Badge |
Kajian | Verifikasi`), tanpa naskah asli. Studi 2026-10-21 menunjukkan format 5 kolom K1 dapat
diterapkan dan memberi nilai tambah karena **lokus K2 nyata** (bukan inferensi):

| Aspek | Angka |
| :--- | ---: |
| Baris K2 | 116 |
| Lokus Pasal | 46 (teks asli tersedia 46/46) |
| Lokus BAB | 47 baris / 21 BAB |
| Lokus bidang/sub-urusan | 19 |
| Lokus lampiran | 3 |
| Tanpa lokus | 1 |
| `pokok_masalah` | 93 |
| `usulan_norma_baru` | 91 (11 identik pokok) |
| `keterangan` bermakna | 32 (30 bernilai "-") |
| `substansi_sumber` | 96 (21 termuat di teks utama) |
| `kolom_tambahan` | 6 |

---

## 2. Tujuan

1. Menyeragamkan K2 dengan format 5 kolom K1 (datar + kolom Lokus).
2. Menampilkan naskah asli: teks Pasal untuk 46 baris, konteks struktural untuk 47 baris BAB,
   baseline Lampiran untuk 19 baris bidang.
3. Tidak menampilkan kutipan palsu untuk lokus BAB/lampiran — beri label eksplisit.
4. Menjaga zero-loss 778 dan menghapus placeholder PII.

## 3. Ruang Lingkup

**Termasuk:**
- Parser lokus K2 (Pasal, BAB termasuk `XVIA`, bidang, lampiran, tanpa lokus).
- Renderer C3: teks pasal (`<details>`), daftar pasal per BAB, baseline bidang.
- C4 dengan dedup: usulan == pokok (11), substansi termuat (21), keterangan "-" (30).
- C5 memakai `k1_sumber_cell` (instansi, surat, tanggal, penandatangan tanpa NIP, lokasi, ID).
- Gate + publikasi.

**Di luar lingkup:**
- Mengubah master/peta presentasi.
- Mengubah K1, K3, K4.

## 4. Subtasks

- [x] **240-A — Studi kelayakan.** Profil data + pemetaan kolom + risiko.
- [x] **240-B — Renderer K2.** `k2_lokus_parts`, `k2_table`, `_pasal_eksisting_cell`,
  `_bab_eksisting_cell`, `_k2_bidang_cell`, `k2_kajian_cell`, `k2_no_cell`; refactor
  `_eksisting_subs` dipakai bersama K1/K2.
- [x] **240-C — Gate + publikasi.** Gate G1–G10, pytest, ruff, publish, arsip, HTTP 200.

## 5. Acceptance Criteria

- [x] 116 baris × 5 sel; urut Pasal numerik → BAB → bidang → lampiran → tanpa lokus.
- [x] 46 teks pasal tersedia (total 52.464 karakter); 46 BAB menampilkan daftar pasal.
- [x] 19 bidang memakai baseline Lampiran; 3 lampiran dan 1 BAB XVIA diberi label eksplisit.
- [x] 0 `**`/backtick/placeholder PII; 778 ID; PII 0.
- [x] Tanpa overflow desktop/mobile; pytest hijau; ruff bersih.

## 6. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| BAB 40% tanpa teks tunggal | Tampilkan konteks struktural + label, bukan kutipan rekaan |
| Lokus kotor (135 char, duplikat "LAMPIRAN HURUF C.") | Normalisasi `k2_lokus_parts` (potong pernyataan masalah, dedup prefix) |
| Duplikasi isi | Dedup usulan/substansi/keterangan terhadap teks utama |
| Penomoran K2 lama berulang per grup | Anchor stabil `k2-{idx}` + `k2-{id_usulan}` |
| Ukuran halaman bertambah | Semua teks panjang di `<details>` (177 details, 0 terbuka) |

## 7. Referensi

- Gate: `workspace/evaluasi-uu23-2014/storage/reports/task-240-gate-k2.md`
- Kontrak K1: `workspace/evaluasi-uu23-2014/docs/239-F1-kontrak-kolom-k1.md`
- Snapshot: `storage/backups/task-240-k2-20261021_102341`

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-21 | ACTIVE | agent | Studi + implementasi + publikasi; 116 baris, 5 kolom, gate G1–G10 lulus; pytest 31 passed |
| 2026-10-21 | ACTIVE | agent | Judul + komposisi: K1 "(NARATIF LAMPIRAN)" — 73 bidang · 1 tanpa · 1 campuran; K2 "(BATANG TUBUH & LAMPIRAN)" — 93 batang tubuh · 22 Lampiran · 1 tanpa lokus. Anchor lama dipertahankan (`bagian-k1-kajian-eksplisit`, `bagian-k2-kajian-permasalahan`); pytest 31 passed |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
