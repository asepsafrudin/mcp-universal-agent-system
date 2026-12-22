# TASK-162: Dashboard Observabilitas & Feedback Loop SATRIA

**Dibuat:** 2026-10-05  
**Status:** BACKLOG  
**Priority:** LOW (P3 — Roadmap Laporan SATRIA `a4e06315-798b-49`)  
**Assignee:** TBD  
**Sumber Insight:** `storage/reports/wa_reports/Laporan_SATRIA_1790860711224_a4e06315-798b-49.html` — Area 7 (Observabilitas & Umpan Balik)

---

## Deskripsi

Belum ada dashboard metrik (akurasi, latensi, tingkat adopsi) dan mekanisme feedback per jawaban. Sumber data sudah tersedia: `deep_tracer.py` (TokenUsage, LatencyBreakdown), `interaction_logger.py` (JSONL harian), `storage/satria_feedback/` (sudah ditulis `non_service_handler.py`), plus `read_activity_log` (TASK-157).

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` / `symbol_search` sebelum membaca atau memodifikasi file >100 baris.
- [ ] (Wajib) Menggunakan `MAFCodeAgent` / runner (Microsoft Agent Framework) jika modifikasi menyangkut arsitektur kompleks atau >2 file sekaligus.
- [ ] Halaman dashboard (HTML statis di `storage/reports/` atau endpoint ringan) menampilkan: volume interaksi/hari, distribusi intent, p50/p95 latensi, tool hit rate, cache hit rate, jumlah feedback.
- [ ] Mekanisme feedback per jawaban: user membalas emoji 👍/👎 (atau kata kunci) → dicatat ke `storage/satria_feedback/` dengan korelasi turn_id/intent.
- [ ] Metrik "akurasi" minimal proxy: rasio feedback positif + fallback/`clarification` rate.
- [ ] Data dashboard tidak mengekspos PII (nomor dimasking) — akses whitelist admin.
- [ ] Refresh data on-demand (tanpa dependency berat); dokumentasi cara membuka dashboard.

## Subtasks

- [ ] 162-A: Skema agregasi dari JSONL interaksi + feedback yang sudah ada.
- [ ] 162-B: Pipeline agregasi → JSON ringkas untuk dashboard.
- [ ] 162-C: Handler 👍/👎 di `legal_madya_handler.py` + penyimpanan feedback berkorelasi.
- [ ] 162-D: Render dashboard HTML (light/dark, ramah cetak, konsisten gaya laporan SATRIA).
- [ ] 162-E: Tests (agregasi, masking) + verifikasi visual.

## Dependensi

- Depends on: TASK-157 (sumber log terstruktur), TASK-160 (metrik cache/latensi), TASK-163 (akses & retensi)
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Dashboard jadi beban proses handler | Agregasi di job terpisah / on-demand read-only, tanpa blocking siklus pesan |
| Bias feedback (hanya user marah yang komentar) | Tampilkan feedback sebagai proxy, bukan angka "akurasi mutlak" |

## Catatan

Metrik harus diturunkan dari data yang sudah diproduksi — jangan menambah logging baru yang mahal bila tidak perlu.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-05 | BACKLOG | cline-agent | Task dibuat dari analisis laporan SATRIA a4e06315-798b-49 |
