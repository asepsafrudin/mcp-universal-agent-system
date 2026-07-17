# TASK-090: RAG & Retrieval Hardening — Epic (Hasil Audit Eksternal 2026-07-17)

**Dibuat:** 2026-07-17  
**Status:** BACKLOG  
**Priority:** CRITICAL  
**Assignee:** TBD (koordinator: user)

---

## Deskripsi

Epic ini merangkum seluruh tindak lanjut dari **audit RAG eksternal** (oleh asisten AI Kimi, 17 Juli 2026) terhadap dua repo:

- `asepsafrudin/mcp-universal-agent-system` (hub)
- `asepsafrudin/mcp-core-unified` (core engine, submodule `core/`)

Audit menemukan: **4 temuan P0 lama** (secret ter-commit, bug filter namespace di kanal Telegram, abstraksi Quantize-2 tanpa embedding, dua silent-failure), **5 isu baru** dari commit 17 Juli (authz admin GHS via substring nama profil, semantic cache tanpa invalidasi, 4 implementasi retrieval paralel, tabel `ghs_ad_art` tidak dipakai, path hardcode ke folder IDE), dan **gap kualitas retrieval** (belum ada hybrid search proper, reranker, evaluasi, embedding multilingual).

Seluruh task anak berada di `tasks/04_backlog/`. Pindahkan ke `tasks/01_active/` saat mulai dikerjakan dan buat status file via `python3 scripts/task-manager.py create-status {NNN}`.

## Peta Task

| Task | Judul | Priority | Wave | Depends on |
|------|-------|----------|------|------------|
| TASK-091 | Purge secrets & hygiene repo | CRITICAL | 1 | - |
| TASK-092 | Fix filter namespace knowledge_service Telegram | CRITICAL | 1 | - |
| TASK-096 | Authz admin GHS berbasis segment (bukan substring nama) | CRITICAL | 1 | - |
| TASK-093 | Backfill embedding abstraksi Quantize-2 | HIGH | 2 | - |
| TASK-094 | Hapus hash pseudo-embedding fallback | HIGH | 2 | - |
| TASK-095 | Perbaiki/nonaktifkan sync_knowledge_periodic (stub) | HIGH | 2 | - |
| TASK-097 | Invalidasi SemanticQueryCache saat write | HIGH | 2 | - |
| TASK-098 | Pindahkan two_way_contacts_sync ke repo | MEDIUM | 2 | - |
| TASK-099 | Unified Retrieval Module (konsolidasi 4 implementasi + hybrid tsvector/RRF) | HIGH | 3 | 092, 093 |
| TASK-100 | Routing deterministik pasal (ghs_ad_art + UU23 static) | HIGH | 3 | 099 |
| TASK-101 | Reranker multilingual + golden-set eval + kalibrasi threshold | HIGH | 4 | 099 |
| TASK-102 | Migrasi embedding multilingual (bge-m3) + unifikasi dimensi | MEDIUM | 4 | 101 |
| TASK-103 | Chunking & ingestion improvements (sentence-aware, arsip tail, incremental) | MEDIUM | 4 | - |

## Gelombang Eksekusi

- **Wave 1 (keamanan & kebenaran):** 091, 092, 096 — bisa paralel.
- **Wave 2 (integritas data & hygiene):** 093, 094, 095, 097, 098.
- **Wave 3 (konsolidasi retrieval):** 099 → 100.
- **Wave 4 (kualitas & skala):** 101 → 102; 103 kapan saja.

## Definition of Done (Epic)

- [ ] Semua task anak COMPLETED dengan review di `docs/reviews/YYYY-MM-DD/`.
- [ ] `gitleaks detect` bersih; tidak ada secret di repo.
- [ ] `SELECT COUNT(*) FROM knowledge_documents WHERE embedding IS NULL` = 0.
- [ ] Hanya ada SATU jalur retrieval (core) yang dipakai semua kanal (Telegram, WhatsApp, MCP tools).
- [ ] Golden-set eval berjalan terjadwal dan threshold terkalibrasi dari data, bukan tebakan.

## Catatan untuk Monitoring

Setiap commit perbaikan WAJIB mencantumkan `Refs: TASK-{NNN}` di pesan commit agar perkembangan bisa dilacak dari luar repo (audit ulang via GitHub API). Update status file di `tasks/05_status_reports/` setiap selesai sesi kerja.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-17 | BACKLOG | kimi-audit | Epic dibuat dari hasil audit eksternal |