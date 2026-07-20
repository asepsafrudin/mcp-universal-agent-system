# TASK-113: Integrasi Redis MCP Server sebagai Short Term Memory

**Dibuat:** 2026-07-20
**Status:** BACKLOG
**Priority:** MEDIUM
**Assignee:** TBD

---

## Deskripsi

Berdasarkan diskusi mengenai optimalisasi *workflow* MCP dan manajemen *state* agen, diperlukan integrasi Redis MCP Server ke dalam ekosistem. Saat ini, sistem menggunakan PostgreSQL (`pgvector`) untuk *Long Term Memory* (LTM). Namun, ada kebutuhan mendesak untuk *Short Term Memory* (STM) yang berkecepatan tinggi, ephemeral, dan dapat digunakan untuk pertukaran *state* antar agen secara *real-time*, *caching*, dan *rate limiting*.

Tugas ini mencakup instalasi, konfigurasi, dan pengujian integrasi Redis MCP Server agar dapat dipanggil dan digunakan oleh agen-agen dalam ekosistem.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) jika membaca atau memodifikasi file konfigurasi yang kompleks.
- [ ] Redis MCP Server berhasil diinstal dan dikonfigurasi di lingkungan kerja, dengan `redis.conf` tersetting `maxmemory` dan `maxmemory-policy volatile-lru`.
- [ ] Konfigurasi MCP *client* diperbarui untuk memuat Redis MCP Server.
- [ ] Pengujian dasar berhasil dilakukan: *set/get key*, pembuktian otomatis hapus dengan *expiration (TTL)*, dan *pub/sub*.
- [ ] Aturan operasional "Protokol Short Term Memory (Redis)" (seperti kewajiban TTL `SETEX` dan penamaan kunci `{project_namespace}:{session_id}:*`) telah ditambahkan ke `AGENTS.md` atau `mcp-ltm-manager/SKILL.md`.

## Subtasks

- [ ] 113-A: Riset dan instalasi dependensi Redis dan package Redis MCP Server.
- [ ] 113-B: Konfigurasi server Redis (implementasi mitigasi anti-bloat via *eviction policy*).
- [ ] 113-C: Pengujian koneksi dan pengujian eksekusi *tool* Redis oleh agen.
- [ ] 113-D: Pembaruan dokumen operasional (`AGENTS.md` & `mcp-ltm-manager/SKILL.md`) mencakup batasan Kuantisasi (LTM) dan kewajiban TTL (STM).

## Dependensi

- Depends on: None
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Redis memakan *memory* host berlebihan (OOM). | Konfigurasi `maxmemory-policy volatile-lru` di `redis.conf` dan paksa Agen selalu gunakan `SETEX` (kunci ber-TTL). |
| Kesalahan Penempatan Data (LTM vs STM). | Terapkan "Batas Kuantisasi": Agen dilarang memindahkan log *scratchpad* (Redis) ke LTM (Postgres) tanpa proses kompresi semantik (JSON padat). |

## Catatan

Pastikan mengikuti prinsip isolasi arsitektur, dan terapkan usulan mitigasi pada file `stm_ltm_operational_rules.md` (artefak riset).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-20 | BACKLOG | Antigravity | Task dibuat berdasarkan inisiatif usulan *Short Term Memory*. |
| 2026-07-20 | BACKLOG | Kimi | Rename TASK-107 → TASK-113 untuk menyelesaikan duplikasi ID dengan TASK-107 (antiban-send-queue, COMPLETED). |
