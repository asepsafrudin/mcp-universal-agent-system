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

### Acceptance Criteria — Hardening & Keamanan Workflow Eksisting

- [ ] **Additive-only:** Integrasi bersifat murni tambahan — tidak mengubah/memutus path memori eksisting (PostgreSQL tetap *source of truth* untuk LTM). Semua workflow yang berjalan saat ini **wajib tetap hijau dengan Redis MCP dimatikan**.
- [ ] **Feature flag / opt-in:** Redis MCP dimuat dalam mode non-aktif atau *shadow mode* terlebih dahulu; STM baru dijadikan default setelah exit criteria rollout terpenuhi.
- [ ] **Graceful degradation:** Jika Redis unreachable/timeout, agen *fallback* ke perilaku tanpa STM (workflow tetap berjalan, bukan crash/menggantung). Mekanisme fallback teruji secara eksplisit dengan mematikan Redis saat pengujian.
- [ ] **Isolasi instance & namespace:** Redis STM menggunakan logical DB/instance terpisah dari layanan lain di host (tidak bentrok port), dengan prefix kunci wajib `mcp_unified:stm:*`.
- [ ] **Keamanan:** Redis bind ke localhost/private network + AUTH aktif; kredensial via env/secret manager (dilarang hardcode — wajib lolos gitleaks); didokumentasikan bahwa Redis bukan penyimpan data sensitif permanen.
- [ ] **Observability:** Monitoring metrik dasar tersedia (`used_memory`, `evicted_keys`, hit-rate) dengan alert saat eviksi mulai sering terjadi.
- [ ] **Sizing terukur:** Nilai `maxmemory` dihitung dari RAM aktual host, bukan asumsi default.
- [ ] **Rollback plan terdokumentasi:** Satu langkah untuk menonaktifkan Redis MCP (hapus dari config MCP client) tanpa residu terhadap workflow.

## Subtasks

- [ ] 113-A: Riset dan instalasi dependensi Redis dan package Redis MCP Server.
- [ ] 113-B: Konfigurasi server Redis (implementasi mitigasi anti-bloat via *eviction policy*).
- [ ] 113-C: Pengujian koneksi dan pengujian eksekusi *tool* Redis oleh agen.
- [ ] 113-D: Pembaruan dokumen operasional (`AGENTS.md` & `mcp-ltm-manager/SKILL.md`) mencakup batasan Kuantisasi (LTM) dan kewajiban TTL (STM).
- [ ] 113-E: **Hardening & Rollout Terkendali** — mencakup:
  - Verifikasi tidak ada bentrok instance/port Redis dengan layanan lain di host; setup logical DB/instance terpisah + prefix namespace `mcp_unified:stm:*`.
  - Implementasi feature flag / shadow mode dan mekanisme fallback (circuit breaker) saat Redis down, beserta pengujian fallback.
  - Hardening keamanan: bind localhost, AUTH, kredensial via env/secret manager.
  - Sizing `maxmemory` berdasarkan RAM aktual host + setup monitoring (`used_memory`, `evicted_keys`, hit-rate) dan alert eviksi.
  - Soak test 3–7 hari dengan workflow eksisting berjalan normal.
  - Penyusunan rollback plan satu langkah.

## Dependensi

- Depends on: None
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Redis memakan *memory* host berlebihan (OOM). | Konfigurasi `maxmemory-policy volatile-lru` di `redis.conf` dan paksa Agen selalu gunakan `SETEX` (kunci ber-TTL). Sizing `maxmemory` dari RAM aktual host + alert eviksi. |
| Kesalahan Penempatan Data (LTM vs STM). | Terapkan "Batas Kuantisasi": Agen dilarang memindahkan log *scratchpad* (Redis) ke LTM (Postgres) tanpa proses kompresi semantik (JSON padat). |
| Redis menjadi titik kegagalan tunggal (single point of failure) yang merusak workflow eksisting saat down. | Graceful degradation: agen fallback ke mode tanpa STM; feature flag/shadow mode; additive-only (path LTM tidak diubah). |
| Key STM tabrakan dengan penggunaan Redis lain di host yang sama. | Logical DB/instance terpisah + prefix namespace wajib `mcp_unified:stm:*`. |
| Kredensial Redis bocor (hardcoded) atau instance terekspos ke jaringan publik. | Bind localhost/private network + AUTH; kredensial via env/secret manager; verifikasi gitleaks pada setiap commit terkait. |
| Rollout terburu-buru mengubah perilaku agen secara tidak terduga. | Soak test 3–7 hari + exit criteria terukur sebelum STM dijadikan default; rollback plan satu langkah terdokumentasi. |

## Exit Criteria Rollout (sebelum STM dijadikan default)

1. Soak test 3–7 hari selesai dengan workflow eksisting berjalan normal (nol regresi).
2. Nol error tak terduga pada mekanisme fallback selama periode uji.
3. Nol eviksi tak terduga (eviksi hanya dari TTL/eviction policy yang memang dirancang).
4. Monitoring dan alert eviksi terbukti berfungsi.
5. Rollback plan sudah diuji minimal satu kali di lingkungan non-produksi.

## Catatan

Pastikan mengikuti prinsip isolasi arsitektur, dan terapkan usulan mitigasi pada file `stm_ltm_operational_rules.md` (artefak riset).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-20 | BACKLOG | Antigravity | Task dibuat berdasarkan inisiatif usulan *Short Term Memory*. |
| 2026-07-20 | BACKLOG | Kimi | Rename TASK-107 → TASK-113 untuk menyelesaikan duplikasi ID dengan TASK-107 (antiban-send-queue, COMPLETED). |
| 2026-07-20 | BACKLOG | Kimi | Tambah subtask 113-E (Hardening & Rollout Terkendali), AC hardening, risiko baru (SPOF, tabrakan namespace, keamanan kredensial), dan exit criteria rollout — atas permintaan owner untuk meminimalisir dampak terhadap workflow eksisting. |
