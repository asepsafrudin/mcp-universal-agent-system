# Prompt Sesi 234 — Hardening Retrieval pgvector (HNSW + Filter Namespace)

**Task:** [TASK-234](../../../tasks/02_completed/TASK-234-hardening-retrieval-pgvector-hnsw-filter.md)
**Status:** COMPLETED (2026-10-20)
**Dibuat:** 2026-10-19
**Sifat:** prompt arsip — task sudah dieksekusi. Lihat [`sesi-234-hasil.md`](sesi-234-hasil.md).

> **Catatan:** prompt ini disimpan sebagai jejak eksekusi. Jangan dijalankan ulang tanpa
> keputusan owner baru; residual/verifikasi ada di status report dan task file.

---

## 1. Ringkasan

Verifikasi pasca-sinkronisasi vector menemukan query semantic terfilter namespace bisa
mengembalikan **0 baris** pada pgvector 0.6.0, meskipun data ada dan exact scan mengembalikan
hasil relevan. Penyebabnya HNSW post-filter + filter namespace. Task ini mengukur, memilih
strategi (rekomendasi: upgrade pgvector ≥0.8 + `hnsw.iterative_scan`), menerapkan, dan
menambahkan regression test recall.

## 2. Prompt siap paste

```text
Lanjutkan proyek Evaluasi UU 23/2014 — sesi baru: TASK-234 (Hardening Retrieval pgvector: HNSW + Filter Namespace).

## BACA DULU (urutan wajib, jangan mulai sebelum selesai)
1. workspace/evaluasi-uu23-2014/docs/prompt-sesi-234-hardening-retrieval-pgvector.md
2. tasks/02_completed/TASK-234-hardening-retrieval-pgvector-hnsw-filter.md
3. tasks/05_status_reports/TASK-234-status.md
4. core/mcp-unified/knowledge/stores/pgvector.py (search_similar, sekitar baris 185–205)
5. core/mcp-unified/knowledge/rag_engine.py
6. core/mcp-unified/integrations/telegram/services/knowledge_service.py (sekitar baris 184–203)
7. services/telegram-bot/services/knowledge_service.py (sekitar baris 180–199; lihat TASK-092: ns dihitung tetapi tidak dipakai di SQL)
8. core/mcp-unified/integrations/whatsapp/legal_madya_handler.py
9. services/ai-orchestrator/mcp_tools.py
10. scripts/optimize_pgvector_hnsw.py (definisi index HNSW + metadata/namespace)
11. tasks/04_backlog/TASK-092-fix-namespace-filter-telegram.md
12. storage/reports/pgvector-uu23-sync-20261019_165416.md (provenans sync; data sudah benar)

## KONDISI AWAL TERVERIFIKASI (2026-10-19)
- Ekstensi: pgvector 0.6.0 (belum punya hnsw.iterative_scan; fitur itu ada di 0.8.x).
- Index pada knowledge_documents:
  - idx_knowledge_documents_hnsw — HNSW (embedding vector_cosine_ops) m=16, ef_construction=64
  - idx_knowledge_embedding — HNSW (embedding vector_cosine_ops)
  - idx_knowledge_namespace + idx_knowledge_documents_namespace — btree(namespace)
- Distribusi namespace relevan: legal_regulations 584; puu:regulasi:pencari 1.448; shared_legal 46.
- Reproduksi: query "usulan Sulawesi Selatan pembagian urusan perindustrian"
  pada namespace puu:regulasi:pencari → 0 baris dengan planner default.
  Exact scan (SET LOCAL enable_indexscan=off; enable_bitmapscan=off) → hasil relevan:
  daerah_sarmak_06_tab_2_row_15 (0.2670), daerah_sarmak_08_tab_2_row_19 (0.2723),
  daerah_sarmak_08_tab_3_row_2 (0.2753).
- Query pada legal_regulations berjalan normal — jangan jadikan bukti bahwa tidak ada masalah.
- SELECT name FROM pg_settings WHERE name LIKE 'hnsw%' mengembalikan 0 baris; verifikasi apakah
  GUC benar-benar terdaftar/aktif dan di schema mana ekstensi dipasang.
- Data vector sudah tersinkron dan TIDAK boleh diubah: baseline 584, daerah 823, KL 625;
  dry-run ulang 0 aksi. Task ini hanya menyentuh index/config/query path.

## GATE 0 — minta keputusan owner (jangan menebak)
D1. Strategi: A) upgrade pgvector ≥0.8 + hnsw.iterative_scan (REKOMENDASI);
    B) naikkan hnsw.ef_search per sesi (1000–2000);
    C) index HNSW parsial per namespace;
    D) query rewrite: materialisasi subset namespace + exact scan.
D2. Cakupan konsumen: semua konsumen RAG (REKOMENDASI) vs hanya core/mcp-unified.
D3. Anggaran latensi: p95 ≤ 500 ms (REKOMENDASI) — konfirmasi atau ganti.
D4. Konsolidasi index: evaluasi apakah dua index HNSW perlu dipertahankan; rekomendasi
    pertahankan satu setelah benchmark. Drop index wajib backup definisi + rollback + persetujuan.
D5. Token: SETUJU TASK-234 <token>; catat token + sha256 di laporan/metrik/status.
Jika token belum ada: BERHENTI setelah Fase 0. Jangan mengubah index/config.

## FASE & GATE
- Fase 0: read-only. Bangun query set tetap (minimal 20 query per namespace prioritas:
  legal_regulations, puu:regulasi:pencari, shared_legal). Ukur zero-result rate, recall@10 vs
  exact scan, dan p95 latency pada planner default. Inventaris semua konsumen + cara filter
  namespace. Tulis artefak metrik.
  Gate 0: baseline metrik terdokumentasi; ≥1 kasus zero-result tereproduksi; daftar konsumen lengkap;
  D1–D5 + token; nol mutasi.
- Fase 1: terapkan opsi D1 di lingkungan uji. Pastikan parameter benar-benar berlaku pada sesi
  nyata (verifikasi dengan SHOW + query nyata, bukan asumsi). Uji jalur negatif: namespace kosong,
  embedding NULL, query yang memang tidak punya hasil.
  Gate 1: zero-result rate turun ke 0 untuk query yang seharusnya punya hasil; tidak ada error.
- Fase 2: ukur ulang recall@10 dan p95; bandingkan before/after per namespace; siapkan dan uji rollback
  (drop index / restore config / downgrade bila memungkinkan). Simpan metrik.
  Gate 2: recall@10 ≥ 0,90 (target 1,0 untuk namespace < 1.000 baris); p95 dalam anggaran; rollback teruji.
- Fase 3: tambah regression test recall ke gate repo; terapkan jalur query yang sama ke semua konsumen
  dan uji end-to-end satu panggilan nyata per konsumen; dokumentasikan penyebab/opsi/metrik/prosedur;
  laporan + status + gate repo.
  Gate 3: test menggigit saat index/config dikembalikan ke kondisi lama; semua konsumen terbukti;
  make tasks-check & make lint hijau.

## BATASAN KERAS
- Jangan mengubah isi atau embedding knowledge_documents.
- Jangan menjalankan re-embedding atau mengganti model embedding.
- Jangan drop/create index tanpa backup definisi + rollback + persetujuan owner.
- Jangan mengklaim "SET berhasil" tanpa verifikasi SHOW pada koneksi yang sama.
- Jangan menyimpulkan perbaikan dari satu query; gunakan query set dan metrik before/after.
- Jangan membuka kembali TASK-233 (relasional baseline) di sesi ini.
- Tanpa sudo; Python lewat /home/aseps/MCP/.venv/bin/python.
- Jika upgrade ekstensi butuh maintenance window, ajukan jadwal; jangan lakukan implisit.

## PERINTAH TERSEDIA
cd /home/aseps/MCP
.venv/bin/python scripts/check_rag_status.py
.venv/bin/python scripts/benchmark_pgvector_filtered.py --dry-run          # dibuat di Fase 0
.venv/bin/python scripts/benchmark_pgvector_filtered.py --measure --out storage/reports/task-234_measure_before.json
.venv/bin/python scripts/optimize_pgvector_hnsw.py                          # hanya setelah keputusan + backup
.venv/bin/python -m pytest tests/test_tasks_manifest.py -q
make tasks-check && make lint

## ARTEFAK
- storage/reports/task-234_query_set.json
- storage/reports/task-234_measure_before.json
- storage/reports/task-234_consumer_inventory.md
- storage/reports/task-234_measure_after.json
- storage/reports/task-234_report.md
- storage/backups/task-234-index-<timestamp>.sql
- workspace/evaluasi-uu23-2014/docs/sesi-234-hasil.md

## DEFINISI SELESAI
- Query reproduksi pada puu:regulasi:pencari menghasilkan >0 baris.
- Zero-result rate pada query set yang seharusnya punya hasil = 0 (atau dijelaskan per kasus).
- Recall@10 vs exact scan ≥ 0,90 (target 1,0 untuk namespace < 1.000 baris).
- p95 latency dalam anggaran yang disetujui owner.
- Semua konsumen RAG memakai jalur query terpilih dan lolos uji end-to-end.
- Regression test recall tersedia di gate repo dan gagal pada kondisi lama.
- Tidak ada perubahan isi knowledge_documents; rollback teruji.
- make tasks-check dan make lint hijau; laporan + status diperbarui.

## MULAI DENGAN
Fase 0 read-only: bangun query set tetap, reproduksi zero-result, ukur zero-result/recall/latency
vs exact scan, inventaris konsumen, lalu tulis artefak metrik.
Setelah itu BERHENTI di Gate 0 dan ajukan D1–D5 beserta token.
```

---

## 3. Catatan penggunaan

- Paste blok di atas ke sesi baru; jangan mencampur dengan TASK-233.
- Fase 0 read-only; jangan membuat/menghapus index sebelum token dan rollback siap.
- Rekomendasi default: opsi A (upgrade pgvector ≥0.8 + `hnsw.iterative_scan`), dengan opsi D
  sebagai fallback aman bila upgrade tidak memungkinkan.
- Metrik before/after wajib disimpan sebagai artefak; klaim tanpa angka tidak diterima.
