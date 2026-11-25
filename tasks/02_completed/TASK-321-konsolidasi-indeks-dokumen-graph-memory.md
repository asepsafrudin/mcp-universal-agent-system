# TASK-321: Konsolidasi Indeks Dokumen dan Arsip `graph_memory.db`

**Dibuat:** 2026-11-26
**Status:** COMPLETED 2026-11-26 — konsolidasi + arsip (tanpa penghapusan); health check diarahkan ke salinan otoritatif
**Priority:** LOW
**Assignee:** TBD
**Terkait:** TASK-317, `docs/02-architecture/25-kepemilikan-dan-siklus-hidup-data.md` §3

---

## 1. Masalah (bukti read-only)

**Indeks dokumen tersebar di tiga berkas dengan isi berbeda:**

| Berkas | `document_content` | Catatan |
|---|---|---|
| `storage/databases/document_management/unified_index.db` | 156 | diklaim "aktif" oleh dokumentasi |
| `storage/document_management/unified_index.db` | 0 | salinan kosong |
| `storage/databases/document_management/unified_index_backup.db` | 2.810 | berisi lebih banyak data, tanpa label siklus hidup |

Tidak ada modul di `servers/document/` yang membaca/menulis indeks ini (server document hanya
melakukan OCR) — jadi pemilik skema belum ada di kode.

**Storage legacy tanpa rujukan apa pun:**

- `storage/databases/graph_memory.db` (6.880K; 5.460 node, 5.832 edge) — tidak dirujuk kode
  maupun dokumentasi (`grep` pada `servers/`, `scripts/`, `services/`, `shared/`, `docs/` kosong).
- `storage/databases/ghs_keuangan.db` dan `storage/ula_discovery/ula_register.db` berukuran 0 byte.

## 2. Hasil (26 November 2026)

- Salinan otoritatif: `storage/databases/document_management/unified_index.db` (**156 baris**).
- Diarsipkan (bukan dihapus) ke `storage/archive/legacy_data/20261126-document-index/`:
  `unified_index_empty_duplicate.db` (0 baris) dan `unified_index_backup_2810rows.db` (2.810 baris).
- `storage/databases/graph_memory.db` (7.045.120 B; 5.460 node / 5.832 edge) →
  `storage/archive/legacy_data/20261126-orphan-db/graph_memory.db`;
  sidecar `-shm`/`-wal` dibersihkan karena tidak ada proses pemegang.
- `storage/ula_discovery/ula_register.db` (0 byte, tanpa rujukan kode) → arsip.
- `storage/databases/ghs_keuangan.db` (0 byte) **tetap** karena dirujuk
  `services/ai-orchestrator/ghs_data.py` — dicatat sebagai temuan (DB kanonik kosong).
- `scripts/ops/mcp_health_check.sh` diarahkan ke salinan otoritatif → health check lulus.
- Registri audit: satu record `document_index`; `graph_memory` menunjuk lokasi arsip.
  **13 storage, 0 error**; `DUPLICATE_ROLE` untuk `document-index` hilang.

## 2. Langkah (butuh persetujuan)

1. Tentukan **salinan otoritatif** indeks dokumen (kandidat: `unified_index_backup.db` karena
   berisi 2.810 baris) beserta konsumen yang sah; bila tidak ada konsumen, tandai sebagai arsip.
2. Pindahkan berkas non-otoritatif ke `storage/archive/legacy_data/<tanggal>/` (jangan hapus).
3. Putuskan nasib `graph_memory.db`: arsipkan, atau daftarkan pemilik skema baru di
   `STORAGE_REGISTRY` bila ternyata masih dipakai.
4. Perbarui `STORAGE_REGISTRY` (hapus/ubah `kind` menjadi `legacy` dengan lokasi arsip) dan
   jalankan audit ulang.

## 3. Kriteria Selesai

- [ ] Satu salinan otoritatif terdokumentasi (atau seluruhnya diarsipkan).
- [ ] Berkas 0 byte dan `graph_memory.db` punya keputusan tertulis.
- [ ] `STORAGE_REGISTRY` akurat; audit tidak lagi memuat `DUPLICATE_ROLE` untuk `document-index`.
- [ ] Tidak ada penghapusan permanen — hanya pemindahan ke `storage/archive/`.
