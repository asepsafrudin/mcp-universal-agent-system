# TASK-116: Integrasi Native MemForge ke MCP Unified Hub (Triple-Layer Memory)

**Dibuat:** 2026-10-01  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** Antigravity

---

## Deskripsi

### Latar Belakang & PRD
Saat ini, AI Orchestrator dan WhatsApp Bot di `mcp-universal-agent-system` berjalan *stateless*. MemForge diusulkan untuk menjadi Lapisan Memori Agen (Agentic Memory Layer) agar setiap agen memiliki *stateful memory* persisten per agen dengan isolasi *namespace*.
Alih-alih mendeploy PostgreSQL 17 terpisah dan container Docker baru (usulan awal yang redundan), kita akan menggunakan pendekatan **Adaptasi Native**. Pendekatan ini menggabungkan logika bisnis MemForge dengan backend arsitektur kita yang sudah matang (Triple-Layer Memory).

### Objektif Native Integration (TDD High-Level)
1. **Database:** Menggunakan PostgreSQL 16 eksisting (`mcp_knowledge`) dengan ekstensi pgvector + Apache AGE/Graph.
2. **Kuantisasi Wajib:** Menerapkan fungsi kuantisasi (*memory quantization*) menjadi JSON padat sebelum menyimpan observasi ke LTM untuk mencegah *vector noise*.
3. **Backend API:** Membangun *tools native* di `mcp-unified` (FastAPI) untuk melayani fungsi `remember`, `recall`, dan `forget` (meniru API MemForge).
4. **Integrasi Klien:** Memodifikasi *memory hook* di LangGraph `ai-orchestrator` agar memanggil *tools native* tersebut via protokol MCP eksisting.

---

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [ ] (Wajib) Menggunakan `MAFCodeAgent` / runner (Microsoft Agent Framework) jika modifikasi menyangkut arsitektur kompleks atau >2 file sekaligus.
- [ ] Skema tabel memori (Entity, Relationship) terintegrasi pada PostgreSQL 16 eksisting (`mcp_knowledge`).
- [ ] Native Tools `remember`, `recall`, `forget` tersedia di `mcp-unified` dan berfungsi.
- [ ] Fungsi kuantisasi (JSON padat) aktif pada alur penyimpanan `remember` sesuai standar `AGENTS.md`.
- [ ] Data LTM (*snapshot*) rutin dicadangkan ke direktori `storage/admin_data/ltm_snapshots/`.
- [ ] Isolasi *namespace* per agen (contoh: `puu:regulasi:pencari`) terverifikasi tanpa kebocoran data (*zero leakage*).
- [ ] Semua proses backend berjalan dengan izin file `aseps:aseps` (tanpa intervensi `sudo`).

---

## Subtasks

### EPIC 1: Database & Backend Native API (MCP Unified) ✅ SELESAI
- [x] 116-A: Verifikasi `pgvector` v0.6.0 aktif. Migration SQL dijalankan: kolom `importance`, `memory_type`, `agent_id`, `updated_at` + tabel `puu_agent_audit_log` + indeks namespace dibuat.
- [x] 116-B: Sub-modul kuantisasi diimplementasikan (`_quantize_memory_local` + LLM fallback via orchestrator_bridge).
- [x] 116-C: Native tool `agent_remember` — upsert ke `memories`, embedding optional, entity → `graph_nodes`, audit log.
- [x] 116-D: Native tool `agent_recall` — hybrid search (vector cosine + BM25 keyword), grouped by `memory_type`, `token_budget` dihormati.
- [x] 116-E: Native tool `agent_forget` — CASCADE ke `graph_nodes`, verifikasi kepemilikan namespace, audit log.

### EPIC 2: Client Integration (ai-orchestrator) ✅ SELESAI
- [x] 116-F: Package `memory/` diinisialisasi di `services/ai-orchestrator/` dengan `__init__.py` + versi.
- [x] 116-G: `namespace_map.py` dibuat — pemetaan 10 agen, fungsi `get_namespace`, `is_access_allowed`, reverse lookup, alias support.
- [x] 116-H: `native_memory_client.py` dibuat — wrapper `NativeMemoryClient` async + graceful degradation + isolasi enforcement.
- [x] 116-I: Unit tests `tests/test_memory_isolation.py` — **33/33 passed**, 0 leakage terdeteksi.

### EPIC 3: LangGraph Hook & Observability ✅ SELESAI
- [x] 116-J: Buat *hook* logika `recall_context` (awal agen) dan `remember_result` (akhir agen) di `services/ai-orchestrator/memory/hooks.py`.
- [x] 116-K: Tempelkan *hook* tersebut ke arsitektur utama LangGraph (`graph.py`) pada `complex_task_node` & `general_chat_node` (awal sesi) serta `context_memory_node` (akhir sesi background).
- [x] 116-L: Validasi rutinitas ekspor file memori (*storage isolation*) ke `storage/admin_data/ltm_snapshots/` via `scripts/export_ltm_snapshots.py` (48 namespaces diekspor, rotasi otomatis, index JSON).
- [x] 116-M: Dokumentasikan API internal ([`docs/04-operations/task116-memforge-runbook.md`](file:///home/aseps/MCP/docs/04-operations/task116-memforge-runbook.md)) dan buat endpoint metrik `/metrics` (Prometheus exposition) serta `/api/v1/memory/stats` di `main.py`. **43/43 tests passed**.

---

## Dependensi

- Depends on: None
- Blocks: Integrasi `whatsapp-bot-ai` Memory (Phase 2 Lanjutan)

---

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| *Resource contention* pada PostgreSQL 16 | Pantau beban kueri dengan metrik, prioritaskan indeks parsial pada pencarian hybrid jika performa < 1s |
| Ekstensi Apache AGE bermasalah/tidak aktif | Buat lapisan abstraksi graf agar *graceful fallback* ke relasi tabel SQL standar dapat dilakukan |
| Artefak state LTM diklaim oleh `root` | Wajibkan servis berjalan sebagai user `aseps`, jangan panggil dependensi via sudo |

---

## Catatan

- Adaptasi ini murni meniru **Logika Bisnis MemForge** (remember, recall, forget) tanpa mereplikasi infrastrukturnya yang *silo*. 
- Skema vektor `all-minilm` (384-dimensi) yang diusulkan selaras dengan tabel `memories` di arsitektur Triple-Layer MCP kita. 

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-01 | ACTIVE | Antigravity | Dokumen PRD, TDD, dan Task Breakdown Adaptasi Native selesai digabung dan didaftarkan |
| 2026-10-01 | ACTIVE | Antigravity | **EPIC 1 SELESAI** — Migration DB, modul `agent_memory_tools.py` (remember/recall/forget/stats) dibuat, didaftarkan ke `tools/__init__.py`, semua acceptance criteria diverifikasi via psql. |
| 2026-10-01 | ACTIVE | Antigravity | **EPIC 2 SELESAI** — Package `memory/` dibuat: `namespace_map.py`, `native_memory_client.py`, `NativeMemoryClient` dengan graceful degradation. 33/33 unit tests passed (zero-leakage verified). |
| 2026-10-01 | COMPLETED | Antigravity | **EPIC 3 SELESAI** — Hooks LangGraph (`hooks.py`), integrasi `graph.py` (recall & remember), script ekspor storage isolation (`export_ltm_snapshots.py`), Prometheus metrics & stats endpoint di `main.py`, runbook operasional. Seluruh 43/43 tests passed. TASK-116 Selesai Penuh. |
