# TASK-157: MCP Tool `read_activity_log` + Registrasi Hub & Kebijakan Retensi

**Dibuat:** 2026-10-05  
**Status:** WAITING_VERIFICATION 2026-11-26 — status lama menyatakan ✅ namun checklist 0/13 dicentang; perlu bukti/verifikasi pemilik sebelum ditutup
**Priority:** HIGH (P1 — Roadmap Laporan SATRIA `a4e06315-798b-49`)  
**Assignee:** TBD  
**Sumber Insight:** `storage/reports/wa_reports/Laporan_SATRIA_1790860711224_a4e06315-798b-49.html` — Area 2 & 3 (RAG + Perkakas MCP)

---

## Deskripsi

SATRIA belum memiliki akses ke log interaksinya sendiri (audit analitik: siapa, kapan, apa). Laporan meminta tool `read_activity_log`. Sumber data **sudah tersedia**: `integrations/whatsapp/interaction_logger.py` menulis JSONL harian (async, non-blocking) ke `INTERACTIONS_DIR`. Task ini membangun tool MCP `read_activity_log`, mendaftarkannya ke MCP Universal Hub (`core/mcp-unified/mcp_server_sse.py` / registry tool), dan menetapkan kebijakan akses/retensi yang patuh UU 27/2022 PDP.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` / `symbol_search` sebelum membaca atau memodifikasi file >100 baris.
- [ ] (Wajib) Menggunakan `MAFCodeAgent` / runner jika modifikasi menyangkut arsitektur kompleks atau >2 file sekaligus.
- [ ] Tool `read_activity_log(days, phone_masked, intent, limit)` terdaftar di MCP Universal Hub dan terdeteksi oleh agen (dicek via `list tools` / health endpoint).
- [ ] Output berisi ringkasan: total interaksi, distribusi intent, latensi rata-rata, jam sibuk — bukan dump mentah PII.
- [ ] Redaksi PII wajib: nomor WhatsApp dimasking (`62812***`), isi pesan hanya diambil bila param `include_content=true` + role admin.
- [ ] Kebijakan retensi terdokumentasi (default 90 hari, env `SATRIA_LOG_RETENTION_DAYS`) + job pembersihan JSONL lewat.
- [ ] Akses dibatasi whitelist admin (`whitelist_guard.py`).
- [ ] Unit test: parsing JSONL, masking, filter intent, retensi.

## Subtasks

- [ ] 157-A: Audit format entri `interaction_logger._write_entry` + sampling data JSONL eksisting.
- [ ] 157-B: Implementasi `tools/admin/read_activity_log.py` (agregasi + filter + masking).
- [ ] 157-C: Registrasi tool ke MCP Universal Hub + penambahan ke tool schema yang dilihat `tool_selector.py` / handler.
- [ ] 157-D: Kebijakan retensi & PDP: script cleanup + dokumentasi di `docs/`.
- [ ] 157-E: Tests + verifikasi live (panggil tool dari hub, bandingkan dengan data JSONL).

## Dependensi

- Depends on: None (redaksi PDP wajib inline sejak awal)
- Blocks: TASK-162 (dashboard memakai tool/sumber yang sama), TASK-163 (audit trail)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Kebocoran isi percakapan lewat tool | Default `include_content=false`; masking nomor; whitelist admin |
| File JSONL rotasi harian tidak konsisten | Gunakan abstraction `InteractionLogger.load_recent_interactions(days)` |

## Catatan

`grep -rn read_activity_log core/mcp-unified --include='*.py'` saat ini **0 hasil** — tool benar-benar baru, bukan perubahan perilaku yang ada.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-05 | BACKLOG | cline-agent | Task dibuat dari analisis laporan SATRIA a4e06315-798b-49 |
