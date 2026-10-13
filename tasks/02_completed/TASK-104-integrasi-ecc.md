# TASK-104: Integrasi ECC (Everything Claude Code) — Skills, Rules & Agent Personas

**Dibuat:** 2026-07-17
**Status:** COMPLETED ✅
**Priority:** MEDIUM
**Assignee:** TBD

---

## Deskripsi

Mengintegrasikan komponen terpilih dari repositori [affaan-m/ECC](https://github.com/affaan-m/ECC) (Everything Claude Code, lisensi **MIT**) ke dalam hub `mcp-universal-agent-system`: 12 skills, 3 paket rules, dan 8 agent personas. Integrasi mengikuti konvensi yang sudah ada (`.agents/skills/`, `services/ai-orchestrator`, KB PUU namespace `shared_tech`) dan **tidak** merusak pipeline LTM, struktur submodule, maupun stack LLM yang berjalan (Groq + Gemini + Ollama embeddings).

Dokumen ini adalah **versi koreksi** dari rencana integrasi awal. Koreksi utama:

| # | Rencana Awal (Salah) | Koreksi di TASK-104 |
|---|---|---|
| 1 | Edit `orchestrator/config/skills_config.py` | Path riil: `services/ai-orchestrator/` (flat module: `graph.py`, `mcp_tools.py`) |
| 2 | Edit `mcp-unified/src/...` dan `deployments/...` langsung di hub | `core/` & `deployments/` adalah **submodule** — perubahan kode di sana wajib PR terpisah di repo `mcp-core-unified` / `mcp-service-connectors` |
| 3 | Copy `hooks/strategic-compact/*.js` | Tidak ada di ECC (`strategic-compact` adalah *skill*, bukan hook). Hooks ECC **di-skip** karena duplikat dengan pipeline LTM (`quantize_stm_to_ltm.py`, `ltm_snapshots/`) |
| 4 | Agent ECC dijalankan via `ollama.chat` polos (phi4-mini) | Agent ECC mengasumsikan tool `Read/Grep/Glob/Task` — dijalankan sebagai **persona preset** di LangGraph (`graph.py`) dengan tool binding nyata via `mcp_tools.py`, LLM tetap stack existing |
| 5 | Tanpa atribusi lisensi | MIT **mewajibkan** copyright notice → subtask 104-B |
| 6 | `use_mlock: true`, `num_thread: 12` untuk semua | Model lokal hanya opsional (fallback offline), tanpa mlock agresif — PC 16GB sudah menjalankan PostgreSQL+pgvector, WA bot, orchestrator, Ollama embeddings |

**Referensi verifikasi (2026-07-17):** seluruh skill/agent/rules target telah dicek eksis di ECC@`ed38744`; lisensi MIT (copyright Affaan Mustafa 2026); struktur hub @`d45f300` (`.agents/skills/` berisi 3 skill: `cloudflare-tunnel-manager`, `mcp-etl-operator`, `mcp-ltm-manager`).

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [ ] (Wajib) Menggunakan `run_coding_task` (OpenHands) jika modifikasi menyangkut arsitektur kompleks atau >2 file sekaligus.
- [ ] 12 skill ECC tersalin di `.agents/skills/` mengikuti konvensi direktori existing (satu folder per skill, berisi `SKILL.md`), tanpa bentrok nama dengan 3 skill existing.
- [ ] Rules ECC (`common`, `typescript`, `python`) tersalin di `.agents/rules/ecc/` dan ter-ingest ke KB PUU dengan namespace `shared_tech` (bukan `default`).
- [ ] 8 agent persona dapat dipanggil melalui ai-orchestrator dengan tool binding nyata (bukan sekadar system prompt ke LLM tanpa tool).
- [ ] `NOTICE-ECC.md` ada di root repo dan setiap file hasil salinan memuat header provenance.
- [ ] Tidak ada perubahan kode di dalam `core/` atau `deployments/` yang ter-commit di hub tanpa PR di repo submodule masing-masing.
- [ ] `README.md` hub dan `tasks/tasks_manifest.json` diperbarui.

## Subtasks

- [ ] **104-A: Persiapan & Branch** (~30 mnt)
  - `git checkout -b feature/TASK-104-integrasi-ecc`
  - Clone ECC sebagai referensi **di luar** repo: `git clone --depth 1 https://github.com/affaan-m/ECC.git ~/temp-ecc-reference`
  - Jangan tambahkan ECC sebagai submodule — copy terkurasi, bukan sinkronisasi penuh.

- [ ] **104-B: Atribusi MIT** (~15 mnt)
  - Buat `NOTICE-ECC.md` di root: pernyataan bahwa komponen di `.agents/skills/ecc-*`, `.agents/rules/ecc/`, dan `services/ai-orchestrator/personas/` diadaptasi dari affaan-m/ECC, disertai salinan teks lisensi MIT + copyright notice.
  - Tambahkan header provenance di setiap file hasil salinan: `<!-- Adapted from affaan-m/ECC (MIT) — https://github.com/affaan-m/ECC -->`

- [ ] **104-C: Integrasi 12 Skills** (~2 jam)
  - Target (semua terverifikasi ada): `coding-standards`, `tdd-workflow`, `e2e-testing`, `security-review`, `backend-patterns`, `frontend-patterns`, `postgres-patterns`, `database-migrations`, `deployment-patterns`, `docker-patterns`, `mcp-server-patterns`, `article-writing`.
  - Salin sebagai direktori per skill: `.agents/skills/ecc-coding-standards/SKILL.md`, dst. (prefix `ecc-` untuk menghindari bentrok dengan skill native).
  - Tambahkan seksi `## Integrasi MCP` singkat di tiap SKILL.md: kapan skill dipakai di ekosistem ini (ai-orchestrator / KB PUU), bukan mengubah isi inti.

- [ ] **104-D: Integrasi Rules ke KB PUU** (~1-2 jam)
  - Salin `rules/common`, `rules/typescript`, `rules/python` → `.agents/rules/ecc/{common,typescript,python}/`.
  - Ingest ke KB PUU via mekanisme ingestion yang sudah ada, namespace `shared_tech`, embedding `nomic-embed-text` (768 dim) untuk tabel `knowledge_documents` — patuhi `.agents/AGENTS.md` §5 (dilarang salah dimensi vektor).
  - Koordinasi dengan pendekatan chunking TASK-103 jika rules ingin ikut pipeline ingestion baru; tidak blocking.

- [ ] **104-E: Agent Personas di ai-orchestrator** (~3-4 jam)
  - Buat `services/ai-orchestrator/personas/` berisi 8 file persona (`.md`) dari ECC: `planner`, `code-reviewer`, `architect`, `tdd-guide`, `security-reviewer`, `build-error-resolver`, `python-reviewer`, `typescript-reviewer`.
  - Tambahkan loader persona di `graph.py`: persona disuntikkan sebagai system prompt pada node/subgraph terkait; tool calling tetap melalui binding yang ada di `mcp_tools.py`.
  - Pemilihan persona: parameter eksplisit dari caller (mis. `persona="code-reviewer"`), bukan auto-routing LLM di awal.
  - Jika ternyata butuh tool baru di sisi MCP server → kerjakan di repo `mcp-core-unified` dengan PR terpisah, lalu bump pointer submodule di hub.

- [ ] **104-F: (OPSIONAL) Fallback Model Lokal** (~1 jam, boleh dilewati)
  - Hanya jika butuh mode offline: pakai instance Ollama yang sudah berjalan, model kecil q4, `num_ctx 4096`, **tanpa** `use_mlock`, `num_thread` ≤ setengah thread fisik.
  - Default task ini: tetap Groq (orchestrator) + Gemini (quantization) sesuai konvensi existing.

- [ ] **104-G: Validasi, Dokumentasi & PR** (~1-2 jam)
  - Skrip validasi ringan di `tests/` (atau `scripts/`): assert 12 SKILL.md ter-parse, frontmatter valid, rules ter-ingest (hitung dokumen namespace `shared_tech`), dan 1 uji panggil persona `code-reviewer` via orchestrator.
  - Update `README.md` (seksi ECC Integration + bump versi 2.7) dan `tasks/tasks_manifest.json`.
  - Commit terpisah per area: `.agents/`, `services/ai-orchestrator/`, `NOTICE-ECC.md`+docs. Push branch, buat PR.

## Dependensi

- Depends on: None
- Blocks: None
- Related: TASK-090 (RAG & Retrieval Hardening), TASK-103 (chunking & ingestion) — untuk jalur ingestion rules di 104-D

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Perubahan tak sengaja masuk submodule `core/`/`deployments/` | Cek `git status` menampilkan "modified: core (new commits)" sebelum commit; kode submodule hanya via PR terpisah |
| Duplikasi memori (hooks ECC vs pipeline LTM existing) | Hooks ECC tidak diintegrasikan sama sekali (out of scope) |
| Skill bloat membebani context window agent | Hanya 12 skill; loader membaca on-demand, bukan preload semua |
| Pelanggaran lisensi MIT | 104-B wajib sebelum 104-C/D/E dimulai |
| Konflik stack LLM (phi4-mini vs Groq/Gemini existing) | 104-F opsional; default tetap stack existing |
| Nama skill bentrok dengan 3 skill native | Prefix `ecc-` pada semua skill hasil integrasi |

## Catatan

- **Out of scope:** hooks ECC (`memory-persistence` — duplikat LTM; `strategic-compact` — bukan hook), 240+ skill ECC lainnya, commands ECC, mekanisme plugin/installer ECC.
- Skill ECC adalah markdown statis → tidak memakan RAM saat idle; kekhawatiran performa di rencana awal sebagian besar tidak relevan untuk Fase skills/rules.
- Jika nanti ingin update dari upstream ECC, ulangi proses copy terkurasi manual (konsekuensi tidak memakai submodule).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-17 | BACKLOG | agent | Task dibuat — versi koreksi dari rencana integrasi ECC awal; seluruh path & komponen ECC terverifikasi via GitHub API |
