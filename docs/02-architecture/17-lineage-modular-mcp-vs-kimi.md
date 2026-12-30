# 17. Lineage Arsitektur: `services/modular-mcp` ↔ Repo Publik `multiple-mcp-server-by-kimi`

> **Status:** ✅ Diunifikasi & Diarsipkan (TASK-310, 2026-11-16)  
> **Catatan Pembaruan:** Dualitas `services/modular-mcp/` telah resmi dihentikan. Seluruh server modular kini dipusatkan ke `servers/` dengan dukungan transport ganda (FastAPI/SSE & Stdio via `servers/stdio_runner.py`). Direktori `services/modular-mcp/` telah dipindahkan ke `storage/archive/legacy_modular_mcp/`. Penyebutan `core/mcp-unified` dan `LangGraph` pada tabel perbandingan di bawah merupakan potret historis September 2026 (sebelum pensiun monolit TASK-314 dan migrasi `services/ai-orchestrator` ke MAF v1.19.0).  
> **Review ulang 2026-12-30:** komit repo publik `d522be9` (29 Des 2026) menambah komponen Rust baru (`rust/fs-mcp`, `rust/mcp-core`, `rust/cli-anything`, `servers/octofs`, Hindsight). Evaluasi & keputusan ada di [Proposal 42](../09-proposals/42-adopsi-selektif-repo-kimi-fs-mcp-cli-anything.md) dan §11 di bawah.

**Status Awal:** ✅ Terverifikasi (dengan PoC)
**Versi:** 1.0
**Dibuat:** 2026-09-28
**Konteks:** Review eksternal repo `asepsafrudin/multiple-mcp-server-by-kimi` untuk membandingkan arsitekturnya dengan hub `/home/aseps/MCP`.
**Tindak lanjut:** [TASK-135](../../tasks/04_backlog/TASK-135-lineage-hardening-epic.md) (epic induk).

---

## 1. Ringkasan Eksekutif

Repo `multiple-mcp-server-by-kimi` **bukan proyek pihak ketiga**. Ia adalah lineage lanjutan dari `services/modular-mcp/` (Modular MCP Suite) yang berada di dalam hub ini, kemudian di-eksternalisasi menjadi produk standalone (dokumentasi, packaging, CI, laporan operasional). Dua konsekuensi penting:

1. Temuan keamanan di repo tersebut **sebagian besar berlaku juga untuk hub** karena beberapa file masih byte-identical.
2. Repo publik itu adalah **origin** dari checkout `services/modular-mcp/` di mesin ini, sehingga patch keamanan harus disinkronkan dua arah.

---

## 2. Bukti Lineage

| Bukti | Perintah verifikasi | Hasil |
|---|---|---|
| Origin checkout | `git -C services/modular-mcp remote -v` | `https://github.com/asepsafrudin/multiple-mcp-server-by-kimi` |
| Commit SHA identik di kedua riwayat | `git log --oneline` (kedua repo) | `f53db0d`, `ba494b2`, `ac8a970`, `a1e66b2`, `e0e8c0f`, `7446ee6`, `06c6afe` |
| File byte-identical (md5 sama) | `md5sum` pada kedua repo | `shared/security.py`, `servers/memory/engine.py`, `servers/skills/engine.py` |
| File yang sudah bercabang | `wc -l` pada kedua repo | `shared/config.py` (103 vs 104), `servers/knowledge/harvester.py` (223 vs 238), `servers/core/shell.py` (115 vs 130) |
| Status di hub | `git check-ignore -v services/modular-mcp` | `.gitignore:119` → nested checkout (bukan submodule resmi; `.gitmodules` hanya `core` & `deployments`) |
| Branch di repo publik | GitHub API `list_branches` | `main` (`06bef3a`) + `workspace-antigravity` (`a764212` = HEAD lokal kita) |

---

## 3. Perbandingan Arsitektur (13 Dimensi)

| Dimensi | Hub (`/home/aseps/MCP`) | Repo `multiple-mcp-server-by-kimi` |
|---|---|---|
| Peran | Platform hub monorepo (hub + 2 submodule + 8 services) | Produk standalone "modular MCP suite" |
| Skala kode | 13.498 file `.py` / 75.551 LOC / 18 direktori top-level | 88 file `.py` / 9.864 LOC / 133 file / 285 KB |
| Topologi MCP | Monolitik `core/mcp-unified` (±145 `@register_tool`) + modular suite (79 tool) + bridge | 11 server terpisah, ±56 tool |
| Tool unik | github 15, supabase 10, openhands 4 | document 2, decision 1, orchestrator wrapper |
| LTM / storage | PostgreSQL 16 + pgvector, 82 tabel | SQLite + sqlite-vec + FTS5 (3 DB) |
| Skala data nyata | `knowledge_documents` 5.498 · `vision_results` 1.631 · `memories` 408 · `uu23_pasal` 411 · butir kewenangan 565 · `token_usage` 291 | belum ada data produksi (DB gitignored) |
| Orkestrasi | `services/ai-orchestrator` (LangGraph) + `tools/hybrid_router.py` (`run_ide_agent`) | MAF Orchestrator + SemIf (mayoritas stub/mock) |
| Otomasi background | 18 systemd unit (timer db-backup, reembed, sync antigravity, WA briefing) + scheduler PG-backed | 1 GHA cron (rusak) + `start-all.sh` (SSE) |
| Governansi agent | 3 persona (Cline / Supervisor / Docs Maintainer) + Antigravity knowledge tier + `tasks_manifest.json` | `.clinerules` tunggal + `TASKS.md` checklist manual |
| Integrasi eksternal | GitHub, Supabase, OpenHands, WAHA, Telegram, Gmail, Gemini, Vision, RunPod, Colab | MikroTik REST+SSH, Gmail, Telegram, Gemini, Vision |
| Deployment | systemd + Docker + submodule `deployments/` + RunPod/Colab | docker-compose (ollama+redis) + Makefile |
| Kualitas | 17 file test + golden eval + load test SATRIA (belum di CI) | 13 file test; `make test` gagal collection; 67 passed |
| Visibilitas repo | **private** | **public** |

---

## 4. Capability Dua Arah (siapa unggul di mana)

**Hanya di hub** (belum ada di repo publik): `servers/bridge/github_server.py` (15 tool), `servers/bridge/supabase_server.py` (10 tool), `servers/bridge/openhands/{orchestrator,config,prompt_templates,schemas}.py` + `openhands_server.py` (4 tool), `scripts/sync_postgres_to_sqlite.py` (jembatan PostgreSQL→SQLite), registry monolitik ±145 tool.

**Hanya di repo publik** (belum ada di hub): `servers/document/` (PyMuPDF: ekstraksi teks + render halaman), `servers/memory/hindsight_engine.py` (retain/reflect/advice), `servers/core/sandbox.py` (Docker persisten), `servers/orchestrator/` (MAF + `dashboard_api` + HITL), `servers/decision/` (SemIf triage), 3 boilerplate skill `.md`, `.agent/workflows/remote-ssh-connection.md`, 20 script ops MikroTik, `tasks/01-10_*.md` (spesifikasi task terstruktur).

> Catatan kualitas: mayoritas fitur "hanya di repo publik" **belum matang**. `fullstack_graph.py` seluruh fasenya masih berupa stub, `fullstack_agents.py` memakai `tools=[]` dan mengimpor `smolagents` (tidak terpasang), `decision` memakai `time.sleep(1.1)` sebagai emulasi "Qwen3-0.6B", dan `hindsight_engine` selalu gagal karena skema vektor 1536-d sementara embedding Ollama 768-d. Nilainya terletak pada **blueprint/desain**, bukan implementasi siap pakai.

---

## 5. Cacat Keamanan yang Diwarisi Hub (terverifikasi di `services/modular-mcp`)

Karena beberapa berkas byte-identical, temuan di repo publik otomatis berlaku untuk hub:

| Cacat | Lokasi di hub | Bukti |
|---|---|---|
| Prefix-match bypass sandbox path | `services/modular-mcp/shared/security.py:30` | PoC: dengan allowed `/tmp/allowed`, path `/tmp/allowed-evil/secret.txt` **diterima** dan isinya terbaca |
| Prefix-match bypass direktori kerja shell | `services/modular-mcp/servers/core/shell.py:80` | Pembacaan kode (`str(workdir).startswith(str(a))`) |
| `knowledge_index(root=...)` tanpa validasi sandbox | `services/modular-mcp/servers/knowledge/server.py:29-36` | Parameter menerima path absolut bebas, lalu mengindeks + mengirim konten ke Ollama |
| FTS5 `MATCH` memakai query mentah tanpa sanitasi | `memory/engine.py:296`, `knowledge/engine.py:283`, `skills/engine.py:307` | PoC: query `C++`, `(test`, `search OR`, `"quote` → `sqlite3.OperationalError` |

Akar masalah yang pertama: `Path.startswith` berbasis string, sehingga `/data/allowed-evil` lolos terhadap allowed `/data/allowed`. Perbaikan yang benar adalah `resolved.is_relative_to(allowed)` (dan pembandingan `==` untuk kasus direktori itu sendiri).

## 6. Cacat yang TIDAK Diwarisi Hub (hanya ada di repo publik)

- `hindsight_vec` dideklarasikan `FLOAT[1536]` sementara embedding `nomic-embed-text` 768-d → `hindsight_reflect_and_learn` selalu gagal. *(Historis; sudah diperbaiki di commit `d522be9` — `_vec_schema_sql(dimension)` + rebuild/backfill di `ensure_db()`; lihat §11 dan TASK-369.)*
- Tool tanpa sandbox: `document_extract_text`, `document_view_page`, `vision_ocr`, `skill_load_registry`.
- `dashboard_api.py` tanpa autentikasi (`0.0.0.0:8090`, endpoint HITL terbuka) + CORS `allow_origins=["*"]` dengan `allow_credentials=True`.
- `core/sandbox.py` me-mount `allowed_directories[0]` (root repo, termasuk `.env`) ke container `node:20-bullseye` lalu menjalankan `bash -c` bebas.
- Kebocoran peta infrastruktur (hostname `idn23.tunnel.id`, port 3227/3228, IP Tailscale) pada repo publik.

## 7. Cara Memverifikasi Ulang Temuan Ini

```bash
# 1. Bukti lineage
git -C services/modular-mcp remote -v
md5sum services/modular-mcp/shared/security.py \
       /home/aseps/reviews/multiple-mcp-server-by-kimi/shared/security.py

# 2. Cacat diwarisi (prefix-match bypass)
grep -n 'startswith(str(a))' services/modular-mcp/shared/security.py \
                             services/modular-mcp/servers/core/shell.py

# 3. FTS5 rentan
grep -n 'MATCH ?' services/modular-mcp/servers/*/engine.py

# 4. Kredensial bocor (tanpa menampilkan nilainya)
grep -rInE 'postgresql://[a-z_]+:[^@]+@' --include='*.py' . \
  | grep -v '\.venv\|node_modules'
```

## 8. Keputusan Arsitektur

> **KEPUTUSAN (2026-10-13): Opsi A** — hub sebagai induk; repo publik sebagai downstream distribusi ringan. Diformalisasi via ADR [`../09-proposals/05-adr-lineage-hub-vs-repo-publik.md`](../09-proposals/05-adr-lineage-hub-vs-repo-publik.md) (K1–K3 disetujui user).

| Opsi | Status |
|---|---|
| **A. Hub sebagai induk, repo publik sebagai downstream distribusi ringan** | ✅ **DIPILIH** — patch keamanan bersama disinkronkan (prosedur ADR §6); `shared/` tetap diduplikasi |
| **B. Migrasi fitur bernilai (document server, Docker sandbox, spesifikasi `tasks/01-10`) ke hub, lalu arsipkan repo publik** | ❌ ditolak — kehilangan kanal distribusi publik |
| **C. Divergen bebas, hanya menyatukan `shared/security.py`** | ❌ ditolak — risiko drift berlanjut |

**Adopsi selektif (disetujui):** `servers/document/` (sudah hub-native, §10), pola spesifikasi task `tasks/01-10_*.md`, dan blueprint MAF/SemIf/Hindsight **tanpa kode stub**-nya.

**Prosedur sinkronisasi patch (disetujui):** lihat ADR §6 — patch dikerjakan di hub lalu disalin **selektif per-region** ke repo publik (jangan `cp` buta; repo publik bisa **lebih baru**), commit menyertakan `Refs: TASK-{NNN}`, dan **review per sesi hardening** (checklist: md5 `shared/security.py` kedua repo identik).

> **Riwayat:** Opsi A dieksekusi 2026-09-30 (§10); diformalisasi sebagai keputusan pada 2026-10-13 (TASK-141).

## 9. Referensi

- Epic tindak lanjut: [TASK-135](../../tasks/04_backlog/TASK-135-lineage-hardening-epic.md)
- Audit sebelumnya (scope 2 repo): [TASK-090](../../tasks/04_backlog/TASK-090-rag-retrieval-hardening-epic.md), [TASK-091](../../tasks/02_completed/TASK-091-secrets-purge-repo-hygiene.md)
- Kebijakan kredensial: [SECURITY_NOTICE.md](../00-meta/SECURITY_NOTICE.md)
- Aturan operasional agent: [02-agent-operational-rules.md](../00-meta/02-agent-operational-rules.md)

---

## 10. Serena Decommissioned — Document Server Now Hub-Native (2026-09-30)

### Keputusan
Serena service **dihapus** dari ekosistem hub. Semua fungsi yang bernilai telah dimigrasikan ke komponen hub-native.

### Komponen yang Dimigrasikan

| Sumber Serena | Target Hub-Native | Status |
|---|---|---|
| `servers/document/` (OCR + PDF) | `servers/document/tools/` → didaftarkan di `core/mcp-unified/core/bootstrap.py` (§5k1) via `servers.base.discover_tools` | ✅ Aktif |
| Instance pool + status tool | Dihapus — tidak diperlukan karena document tools berjalan in-process di orchestrator | ✅ Dihapus |
| SSE endpoint remote (Colab) | Dihapus — RunPod serverless OCR menggantikan kebutuhan GPU remote | ✅ Dihapus |

### Artefak yang Didecommission

| Artefak | Tindakan |
|---|---|
| `core/mcp-unified/tools/serena/` (serena_status_tool, instance_pool) | Import dihapus dari `tools/__init__.py` |
| Crontab entry `uv run serena-mcp-server` (Jumat 21:00) | Dihapus dari crontab system + `config/cron-registry.json` |
| `config/local/blackbox_mcp_settings.json` entry `serena` | Dihapus |
| `config/env/.env.core` PYTHONPATH entry `connectors/services/serena/src` | Dihapus |
| `config/env/.env.ai` `SERENA_API_TOKEN` + `SERENA_SSE_URL` | Di-comment (deprecated) |
| `.serena/` config dirs | Tetap di-preserve (tidak mengganggu operasi) |
| `deployments/services/serena/` | Tetap di-preserve sebagai arsip referensi |

### Dampak
- **Tidak ada breaking change** pada AI Orchestrator, WhatsApp bot, atau dashboard.
- Document tools (`ocr_extract_text`, `ocr_parse_document`) kini berjalan in-process saat `initialize_all_components()` dipanggil, menghilangkan overhead network hop ke Serena instance.
- Port 9121/24282 yang sebelumnya dialokasikan Serena kini bebas.

---

## 11. Review Ulang 2026-12-30 — Komponen Baru Repo Publik (`d522be9`)

**Pemicu:** komit `d522be9` (2026-12-29) di repo publik menambah komponen yang belum ada di hub. Keputusan Opsi A ADR 05 tetap berlaku (hub = induk; repo publik = distribusi ringan); komponen baru dievaluasi di [Proposal 42](../09-proposals/42-adopsi-selektif-repo-kimi-fs-mcp-cli-anything.md).

| Komponen baru | Keputusan | Bukti/tindak lanjut |
|---|---|---|
| `rust/fs-mcp` toolset `octofs` (8 tool) | ✅ **Diadopsi** sebagai modul aditif `fs` di `services/mcp-rust-hub` (`--module fs`, port 8020); `servers/core` tidak diganti | [TASK-367](../../tasks/02_completed/TASK-367-fase-b-integrasi-octofs-fs-mcp-modul-fs.md) (2026-12-30, selesai); fallback Python `servers/fs/`; baseline `servers/tests/baselines/fs.json` |
| `rust/cli-anything` + facade | ⏸️ **Dihentikan (belum diadopsi)** — Gerbang G1 tidak lulus | [TASK-366](../../tasks/02_completed/TASK-366-fase-a-pengukuran-token-skema-mcp-lokal.md): klien aktif 34 tool = 3.431 token (<5.000; setelah `fs` 42 tool = 4.413 token, tetap <5.000); proyeksi hemat hanya ~18–25% (coverage gap) |
| `rust/mcp-core` | ❌ Ditolak sebagai pengganti `servers/core` (22 tool hub lebih kaya) | Proposal 42 K3 |
| Hindsight (`hindsight_engine.py`/`pg_hindsight_engine.py`) | ✅ **Diadopsi ke modul `memory`** (verifikasi 2026-12-30: bug 1536→768 sudah diperbaiki di repo publik) | [TASK-369](../../tasks/02_completed/TASK-369-integrasi-hindsight-fase-d.md): route `POST /hindsight/experience`, hook best-effort `octofs_edit`/`octofs_patch`, SQLite terpisah `hindsight_v2.db` 768-d + FTS; laporan `storage/reports/hindsight-verification-2026-12-30.md` |
| `servers/orchestrator`/`decision`/`document` repo | ❌ Ditolak (hub lebih matang) | Proposal 42 K3 |
| Dokumen (`OCTOFS.md`, `docs/plan_rust_fs_mcp.md`, `docs/proposal_rmcp.md`) | 📘 Referensi | Dipakai saat porting `fs`; referensi Gelombang 2 PRD 41 |

**Tidak ada perubahan** pada prosedur sinkronisasi ADR 05 §6; `shared/security.py` acuan tetap disinkronkan per sesi hardening.

