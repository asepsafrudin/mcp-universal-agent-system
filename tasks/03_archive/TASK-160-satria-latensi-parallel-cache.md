# TASK-160: Optimasi Latensi — Parallel Tool Calling + Semantic Cache

**Dibuat:** 2026-10-05  
**Status:** BACKLOG  
**Priority:** MEDIUM (P2 — Laporan SATRIA `a4e06315-798b-49`, Area 5)  
**Assignee:** TBD  
**Sumber Insight:** `storage/reports/wa_reports/Laporan_SATRIA_1790860711224_a4e06315-798b-49.html` — Area 5 (Optimasi Latensi & Respons)

---

## Deskripsi

Panggilan tool berantai (sequential) memperlambat respons. Laporan meminta *parallel tool calling* + *caching* hasil query yang sering diulang. Infrastruktur sudah ada untuk observability: `deep_tracer.py` (`LatencyBreakdown`, `TraceSpan`) dan `timeout_guard.py` — task ini menambahkan eksekusi paralel & lapisan cache.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` / `symbol_search` sebelum membaca atau memodifikasi file >100 baris.
- [ ] (Wajib) Menggunakan `MAFCodeAgent` / runner (Microsoft Agent Framework) jika modifikasi menyangkut arsitektur kompleks atau >2 file sekaligus.
- [ ] Tool yang independen dalam satu turn dieksekusi paralel (`asyncio.gather` dengan `return_exceptions=True`); urutan/dependensi dipertahankan bila ada.
- [ ] Semantic cache: key = hash(normalized query + tool + namespace), TTL configurable (`SATRIA_CACHE_TTL_SECONDS`, default ≥ 1 jam), hit/miss dihitung oleh `deep_tracer`.
- [ ] Cache tidak menyimpan output yang mengandung PII sensitif tanpa redaksi (selaras TASK-163).
- [ ] Baseline latensi terukur sebelum/sesudah (p95 dari `deep_tracer`) terdokumentasi; target p95 turun ≥30% untuk query berulang.
- [ ] Behavior fallback aman: jika satu tool paralel gagal, turn tetap dijawab (lihat pola fail-fast TASK-143).
- [ ] Tests: paralelisme (urutan tak terpengaruh), cache hit/miss/TTL, kegagalan parsial.

## Subtasks

- [ ] 160-A: Baseline latensi per intent dari `deep_tracer` / log interaksi 7 hari terakhir.
- [ ] 160-B: Executor paralel untuk tool calls di `legal_madya_handler.py` (identifikasi dependency graph antar tool).
- [ ] 160-C: Semantic cache (Redis bila tersedia / SQLite fallback) + instrumentasi hit/miss.
- [ ] 160-D: Perbandingan p95 sebelum/sesudah + laporan.
- [ ] 160-E: Tests unit + beban ringan.

## Dependensi

- Depends on: None
- Blocks: TASK-162 (dashboard menampilkan metrik cache & latensi)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Eksekusi paralel menimbulkan race pada state sesi | Kunci per phone_number untuk mutasi sesi; tool murni-baca saja yang diparalelkan |
| Cache menyajikan jawaban basi/berubah | Key mencakup namespace + versi indeks; TTL pendek untuk regulasi terbaru |

## Catatan

Dilarang blocking `requests` di level tools/controllers — gunakan pola async yang sudah berlaku (httpx.AsyncClient) sesuai aturan TASK-155.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-05 | BACKLOG | cline-agent | Task dibuat dari analisis laporan SATRIA a4e06315-798b-49 |
