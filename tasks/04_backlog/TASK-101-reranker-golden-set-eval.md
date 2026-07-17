# TASK-101: Reranker Multilingual + Golden-Set Evaluation + Kalibrasi Threshold

**Dibuat:** 2026-07-17  
**Status:** BACKLOG  
**Priority:** HIGH  
**Assignee:** TBD

---

## Deskripsi

Dua komponen kualitas yang masih nol di sistem ini:

1. **Reranker** — hasil vector top-k langsung dipakai tanpa penyaringan ulang. Riset Contextual Retrieval menunjukkan reranker cross-encoder adalah win tunggal terbesar (penurunan kegagalan retrieval hingga 67% jika digabung hybrid). Untuk korpus Bahasa Indonesia: `bge-reranker-v2-m3` (multilingual, bisa jalan lokal via Ollama/sentence-transformers/TEI).
2. **Evaluasi** — semua threshold (0.7 global, 0.55/0.40 GHS) adalah tebakan; tidak ada golden set, tidak ada metrik retrieval. Audit internal 7 Juli sudah mencatat observability 0% — evaluasi retrieval adalah kelanjutannya.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [ ] (Wajib) Menggunakan `run_coding_task` (OpenHands) untuk integrasi reranker ke modul retrieval.
- [ ] Reranker multilingual terintegrasi di modul retrieval (TASK-099): kandidat top-30 dari fallback chain → rerank → top-5. Bisa dinonaktifkan via config (`RERANK_ENABLED`).
- [ ] Golden set minimal **30 Q&A per namespace prioritas** (`legal_regulations`, `arsip_knowledge`, `ghs_rbac`) di `tests/golden/` (format: query, expected_doc_ids/pasal, expected_answer_contains).
- [ ] Harness evaluasi: context recall@k, precision@k, hit-rate per stage fallback; output laporan markdown ke `docs/reports/eval/`.
- [ ] Threshold T1/T2 dikalibrasi dari distribusi skor golden set (bukan hardcode), dan didokumentasikan di `knowledge/config.py`.
- [ ] Eval berjalan terjadwal (cron mingguan) + hasil ter-log ke observability; regresi kualitas memicu alert.

## Subtasks

- [ ] 101-A: Integrasi reranker ke retrieval module
- [ ] 101-B: Susun golden set per namespace (dibantu LLM, verifikasi manual)
- [ ] 101-C: Harness eval + kalibrasi threshold
- [ ] 101-D: Jadwalkan eval mingguan + alerting regresi

## Dependensi

- Depends on: TASK-099
- Blocks: TASK-102 (migrasi embedding butuh baseline eval untuk perbandingan objektif)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Reranker menambah latency 100–300ms per query | Aktifkan hanya untuk kanal chat (bukan batch); cache hasil; ukur p95 sebelum/sesudah |
| Golden set bias karena dibuat LLM | Minimal 50% diverifikasi manual oleh user; versi-kan golden set |

## Catatan

Metrik fallback-stage (berapa % query butuh stage keyword) adalah sinyal diagnostik penting: jika tinggi, embedding perlu diganti (TASK-102) — bukan threshold yang diturunkan terus.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-17 | BACKLOG | kimi-audit | Task dibuat dari hasil audit eksternal |