# TASK-095: Perbaiki atau Nonaktifkan sync_knowledge_periodic (Stub)

**Dibuat:** 2026-07-17  
**Status:** BACKLOG  
**Priority:** HIGH  
**Assignee:** TBD

---

## Deskripsi

`scripts/sync_knowledge_periodic.py` terdaftar sebagai sinkronisasi knowledge terjadwal (via `run_knowledge_sync.sh` + cron), tetapi `ingest_file()`-nya hanyalah **stub**: menjalankan `python3 -c` yang men-print JSON `{"doc_id": ..., "namespace": ..., "bytes": ...}` tanpa menulis apa pun ke knowledge base. Ini memberi rasa "freshness" palsu — sistem monitoring menganggap knowledge ter-update, kenyataannya tidak.

Masalah sekunder: `run_rag_scheduled.py` memakai pola *sleep-in-process sampai jam 21:00* di dalam loop asyncio — rapuh (mati saat restart, menghambat systemd). Penjadwalan seharusnya murni via cron/systemd timer.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [ ] Keputusan eksplisit salah satu: **(A)** implementasi nyata — `ingest_file()` memanggil engine core (`knowledge.rag_engine.RAGEngine.add_document` atau tool `knowledge_ingest_text`) dengan chunking yang benar; atau **(B)** nonaktifkan cron + hapus script agar tidak menipu monitoring.
- [ ] Jika (A): ingestion incremental berbasis content-hash (skip file yang tidak berubah), bukan insert ulang seluruh file setiap run.
- [ ] Penjadwalan pindah sepenuhnya ke cron/systemd timer; tidak ada lagi `asyncio.sleep` berjam-jam di dalam proses.
- [ ] Status sync terakhir (sukses/gagal, jumlah dok) tercatat ke observability agar bisa dipantau.

## Subtasks

- [ ] 095-A: Ambil keputusan A/B bersama user
- [ ] 095-B: Implementasi / penonaktifan
- [ ] 095-C: Migrasi penjadwalan ke cron murni + logging hasil sync

## Dependensi

- Depends on: None (jika implementasi nyata, idealnya setelah TASK-099 agar memakai jalur retrieval/ingestion terpadu)
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Implementasi nyata menduplikasi dokumen setiap run | doc_id deterministik dari hash path+mtime atau content-hash; ON CONFLICT DO UPDATE |

## Catatan

Rekomendasi auditor: pilih **(A)** tapi setelah TASK-099 selesai, agar ingestion dan retrieval memakai satu modul yang sama. Jadikan task ini BLOCKED-by-099 jika memilih (A).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-17 | BACKLOG | kimi-audit | Task dibuat dari hasil audit eksternal |