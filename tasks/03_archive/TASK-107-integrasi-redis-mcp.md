# TASK-107: Integrasi Redis MCP Server sebagai Short Term Memory

**Dibuat:** 2026-07-20
**Status:** ARCHIVED — DIBATALKAN 2026-12-08 (superseded oleh `servers/memory`; Redis datastore tetap dipakai `satria-mcp`)
**Priority:** MEDIUM
**Assignee:** —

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

- [ ] 107-A: Riset dan instalasi dependensi Redis dan package Redis MCP Server.
- [ ] 107-B: Konfigurasi server Redis (implementasi mitigasi anti-bloat via *eviction policy*).
- [ ] 107-C: Pengujian koneksi dan pengujian eksekusi *tool* Redis oleh agen.
- [ ] 107-D: Pembaruan dokumen operasional (`AGENTS.md` & `mcp-ltm-manager/SKILL.md`) mencakup batasan Kuantisasi (LTM) dan kewajiban TTL (STM).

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

## Keputusan Penutupan (2026-12-08) — DIBATALKAN

**Alasan:** *dropped — superseded by `servers/memory` (LTM SQLite/vec + pgvector); Redis
datastore tetap dipakai `satria-mcp` untuk kuota & job queue.*

Dua hal berbeda yang dulu tercampur di task ini:

1. **Redis sebagai datastore** (`127.0.0.1:6379/2`) **tetap hidup dan dipakai**:
   `services/satria-mcp/src/server.py:92-113` memakai `RedisQuotaManager` + `RedisJobQueue`;
   `config.py:38` menetapkan default `redis://127.0.0.1:6379/2` sehingga backend eksternal
   aktif secara default (fallback in-memory hanya bila Redis mati → kuota & antrean job
   hilang saat restart dan tak berbagi antar-worker).
2. **`services/redis-mcp` (MCP `redis-stm-server`) tidak diperlukan**: tidak terdaftar di
   `config/modular-servers.json`, tak dirujuk `deployments/`, `.github/`, `scripts/`, tak
   dipakai klien MCP mana pun, dan fungsinya (set/get/expire/publish) tercakup
   `servers/memory`. Kode **dihapus** pada TASK-351 batch **B2**
   (arsip: `storage/archive/legacy_mcp_unused_20261208/`).

Tindak lanjut keamanan (dikoreksi 2026-12-08, TASK-351 P3): Redis **bukan** proses host
terbuka — ia container Docker `mcp-redis` dengan **publish loopback-only**
`127.0.0.1:6379->6379/tcp` (terverifikasi `ss -ltnp`), AUTH aktif, AOF `yes`. Angka
`0.0.0.0:6379` pada `ps` adalah bind **di dalam container** yang wajib untuk port-mapping,
bukan eksposur LAN. Sisa rekomendasi nyata: policy `maxmemory-policy allkeys-lru` dapat
mengusir key antrean job tanpa TTL (kandidat `noeviction`), dan password terlihat di
`docker inspect` karena dikirim sebagai argumen `--requirepass`.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-20 | BACKLOG | Antigravity | Task dibuat berdasarkan inisiatif usulan *Short Term Memory*. |
| 2026-12-08 | ARCHIVED — DIBATALKAN | Cline | Digantikan `servers/memory`; `services/redis-mcp` dihapus via TASK-351 B2 (arsip `storage/archive/legacy_mcp_unused_20261208/`). Redis datastore tetap dipakai `satria-mcp`. |
