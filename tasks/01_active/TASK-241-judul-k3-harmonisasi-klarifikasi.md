# TASK-241: Judul & Komposisi K3 (Harmonisasi & Klarifikasi)

**Dibuat:** 2026-10-21
**Status:** WAITING_VERIFICATION 2026-11-26 — terbit 2026-10-21; menunggu verifikasi visual owner.
**Priority:** MEDIUM
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Konsistensi Judul Bagian
**Terkait:** TASK-239 (K1), TASK-240 (K2)

**Target Komponen:**
- Generator: `workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py`
- Sumber: `strict-presentasi.jsonl`, `sarmak_master_atomik.json`

---

## 1. Gagasan K3

K3 menghimpun usulan yang **secara kodrati tidak dapat masuk redline**: sinkronisasi dengan
regulasi lain/putusan MK, penegasan norma yang ambigu, ditambah kasus struktural dan transisi.
Bukan "usulan belum selesai" (itu K2), melainkan "catatan harmonisasi".

**Komposisi terukur (99 baris):**

| Kategori | Jumlah |
| :--- | ---: |
| Harmonisasi regulasi | 74 |
| Harmonisasi putusan MK | 4 |
| Klarifikasi/penegasan | 19 |
| Struktur BAB baru | 1 |
| Catatan transisi | 1 |

**Lokus:** 60 Pasal · 12 BAB (72 batang tubuh) · 20 bidang · 1 lampiran huruf (21 Lampiran) · 6 tanpa lokus.

Catatan: label `ROUTING` (63 baris) adalah artefak pipeline `ROUTING_NON_REDLINE`, bukan tema;
isinya 44 harmonisasi regulasi + 19 klarifikasi/penegasan. `tipe_perubahan` juga tidak dapat
dipakai sebagai penentu tema karena 62 baris bertipe `MODIFIKASI`.

## 2. Perubahan

- Judul: `⚖️ BAGIAN K3 — HARMONISASI & KLARIFIKASI (SINKRONISASI REGULASI & PENEGASAN NORMA)`.
- Baris cakupan dinamis: 78 harmonisasi (74 regulasi · 4 putusan MK) · 19 klarifikasi/penegasan ·
  1 struktur BAB baru · 1 catatan transisi; lokus 72 batang tubuh · 21 Lampiran · 6 tanpa lokus.
- Anchor lama `bagian-k3-harmonisasi-klarifikasi` dipertahankan; slug baru juga tersedia.
- **Format tabel diseragamkan** dengan K2: 5 kolom datar (No · Lokus · Naskah Asli Eksisting ·
  Harmonisasi & Klarifikasi · Pengusul & Sumber), urut Pasal → BAB → bidang → lampiran → tanpa lokus.
  Renderer digeneralisasi menjadi `kajian_table()` dengan `k2_table`/`k3_table` sebagai pembungkus.

## 3. Acceptance Criteria

- [x] Judul & cakupan tampil, angka dihitung dinamis dari data.
- [x] Anchor lama masih mendarat tepat di heading (top = 0).
- [x] K3 diseragamkan ke 5 kolom: 99 baris · 495 sel · 90 blok eksisting · 9 void eksplisit.
- [x] K4 tidak berubah (53 heading lokus, 2 badge).
- [x] pytest hijau (33), ruff bersih, PII 0, 778 ID.

## 4. Referensi

- Snapshot: `storage/backups/task-240-k3-20261021_104305`
- Komposisi helper: `k3_composition()` (pola selaras `build_modifikasi_preview.CATEGORIES`)

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-21 | ACTIVE | agent | Judul + komposisi K3; format tabel tetap; pytest 32 passed |
| 2026-10-21 | ACTIVE | agent | Format 5 kolom diterapkan (datar, `kajian_table`): 99 baris · 60 teks pasal · 12 BAB · 17 bidang · 9 void; K4 tetap 53 heading; pytest 33 passed; snapshot `task-241-k3table-20261021_105439` |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
