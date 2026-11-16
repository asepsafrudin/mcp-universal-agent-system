# TASK-115: Foundation & Shared Infra for Modular MCP

**Dibuat:** 2026-09-29
**Status:** COMPLETED (Fase 1-8 selesai; disempurnakan oleh TASK-310)
**Priority:** HIGH
**Assignee:** Cline IDE Agent

---

## Deskripsi
Implementasi upgrade arsitektur MCP modular bertahap: infrastruktur bersama (`shared/`), registry auto-discovery, dan server-server modular di bawah `servers/`.

## Acceptance Criteria
- [x] Folder `shared/` dengan modul `config_loader.py`, `embedding_client.py`, dan `cache.py` selesai.
- [x] `Makefile` memperlihatkan target `setup` yang menginstall dependencies tanpa `sudo`.
- [x] Skrip migrasi basis data SQLite dengan mode WAL berhasil dijalankan.
- [x] Unit test untuk setiap modul di `shared/` lulus 100%.
- [x] Dokumentasi `docs/09-proposals/proposal_modular_mcp.md` diperbarui dengan diagram arsitektur fase 1.
- [x] Isolasi namespace tool per-server (tanpa kebocoran registry antar server).

## Subtasks
- [x] 115-A: Buat folder `shared/` dan struktur paket Python.
- [x] 115-B: Implementasi `config_loader.py` (YAML/JSON env).
- [x] 115-C: Implementasi `embedding_client.py` menggunakan Ollama HTTP API.
- [x] 115-D: Implementasi `cache.py` dengan Redis wrapper.
- [x] 115-E: Tambah `Makefile` target `setup` dan `test`.
- [x] 115-F: Tulis unit tests di `shared/tests/`.
- [x] 115-G: Update `tasks_manifest.json` entry.
- [x] 115-H: Buat skrip migrasi SQLite WAL (untuk Phase 3 Memory Server).
- [x] 115-I: Buat skeleton 8 server dengan health endpoints.
- [x] 115-J: Update proposal document dengan Phase 1 architecture diagram.
- [x] 115-K: **Phase 2: Core Server** — 12 tools (read_file, write_file, list_dir, copy_file, move_file, delete_file, grep_files, run_shell, validate_path, validate_command, check_rate_limit, http_request) + auto-discovery registry.
- [x] 115-L: **Phase 3: Memory Server** — SQLite + sqlite-vec, WAL mode, 6 tools (memory_save, memory_search, memory_list, memory_delete, memory_quantize, memory_evaluate), stats endpoint.
- [x] 115-M: **Phase 4: Knowledge Server** — file indexing, chunking, hybrid keyword search, incremental sync via SHA256 hash, 5 tools (knowledge_index, knowledge_search, knowledge_reindex, knowledge_forget_project, knowledge_stats).
- [x] 115-N: Refactor base classes ke `servers/base.py` (neutral module) untuk mencegah kebocoran registry antar server.
- [x] 115-O: Registrasi port modular di `config/port-registry.json` (8002 core, 8004 memory, 8005 knowledge).
- [x] 115-P: **Phase 5: Skills Server** — SQLite skill registry (WAL), 7 tools (skill_register, skill_recall, skill_list, skill_load, skill_update, skill_delete, skill_load_registry), bulk-load dari `skills/registry/`, hybrid recall scoring, whitelist field update.
- [x] 115-Q: **Phase 6: Document Server** — wraps docTR OCR service (127.0.0.1:8090) + PDF handling; 2 tools (ocr_extract_text, ocr_parse_document); mode mapping, large-PDF chunking, local fallback, VLM honest-failure, `GET /backends`.
- [x] 115-R: **Phase 7: Bridge Server** — 17 tools (Gemini, Telegram ×3, Gmail ×3, Vision, MikroTik ×8, bridge_status); redaction-first credential layer (layered env, masking, conflict detection, error scrubbing); header-based API keys; Gemini credential fallback; Gmail token-scope fix.
- [x] 115-S: **Phase 8: Decision & Orchestrator** — Decision Server (port 8009, 6 tools) dengan **ML inference asli (TASK-146 Opsi A)**: TF-IDF+LogReg, dataset 220 sampel bilingual, CV accuracy 90.9% (stratified 5-fold, diukur bukan diklaim), latensi ~1.1 ms; risk/priority/fallback deterministik; degraded eksplisit; anti-deception guard (larangan `time.sleep`). Orchestrator Server (port 8010, 5 tools) fail-fast (TASK-143): planning via Decision Server, retry + fallback chain, every-attempt recorded, `orchestrator_delegate` end-to-end diverifikasi (ML → memory server, record nyata).

## Port Allocation (registered)
| Port | Server |
|------|--------|
| 8002 | mcp-core-server |
| 8004 | mcp-memory-server |
| 8005 | mcp-knowledge-server |
| 8006 | mcp-skills-server |
| 8007 | mcp-document-server |
| 8008 | mcp-bridge-server |
| 8009 | mcp-decision-server |
| 8010 | mcp-orchestrator-server |

## Temuan Keamanan (Phase 7)
- Bridge Gemini stdio lama **membocorkan API key** di teks error 401 (key ditaruh di query `?key=`).
  Key tersebut **wajib dirotasi**, bukan hanya disembunyikan. Bridge Server baru tidak pernah
  menaruh key di URL.
- **Kebocoran via log**: `httpx` menulis URL request penuh pada level INFO, sedangkan Telegram Bot API
  menaruh token di path URL (`/bot<token>/...`) → token bocor ke log. Diperbaiki dengan
  `credentials.install_log_redaction()` (filter redaksi pada root logger + handler, plus menurunkan
  level `httpx`/`httpcore`/`urllib3` ke WARNING). Diverifikasi: log bersih dari secret.
- `GEMINI_API_KEY` berisi kredensial OAuth (`AQ.…`) → 401; `GOOGLE_API_KEY` & `GOOGLE_VISION_API_KEY`
  → 400 "API key not valid"/"expired". Integrasi Gemini/Vision **tidak dapat berfungsi** sampai key
  valid di-provision.
- `token_user.json` hanya punya scope Drive/Docs/Sheets (tanpa Gmail) → Gmail bridge tidak dapat
  mengakses Gmail sampai OAuth flow dijalankan ulang dengan scope Gmail.

## Rotasi Credential (2026-09-29)

**Koreksi premis**: key yang bocor adalah **`GEMINI_API_KEY`** (`AQ.…Hg`), **bukan** `GOOGLE_API_KEY`.
`GOOGLE_API_KEY` justru key yang **valid dan berfungsi** — merotasinya akan mematikan integrasi.

| Key | Nilai (masked) | Status sebelum | Status sesudah |
|-----|----------------|----------------|----------------|
| `GEMINI_API_KEY` | `AQ.…Hg` (53) | ❌ 401 + **BOCOR** | 🔴 di-retire (dikosongkan + komentar) |
| `GOOGLE_API_KEY` | `AQ.…Qw` (53) | ⚠️ gagal karena model deprecated | ✅ **BERFUNGSI** |
| `GEMINI_API_KEY_HAIDIR` | `AQ.…Qw` (53) | duplikat nilai `GOOGLE_API_KEY` | ⚠️ perlu konsolidasi |
| `GOOGLE_VISION_API_KEY` | `AIz…PE` (39) | ❌ 400 invalid/expired | ❌ masih rusak |

Root cause kegagalan Gemini adalah **nama model deprecated** (`gemini-2.5-flash` ditutup untuk user
baru) → diperbaiki ke `gemini-3.5-flash-lite`. Verifikasi akhir: `gemini_generate` → `'ROTATION-OK'`,
`credential_used=GOOGLE_API_KEY`.

**Perbaikan bug loader yang ditemukan saat rotasi** (keduanya sempat membuat perubahan credential
tampak tidak berefek):
1. Glob `config/env/.env.*` ikut memuat file **backup** → `.env.ai.bak-rotate-…` (sortir setelah
   `.env.ai`) menimpa config live dan **menghidupkan kembali key yang sudah di-retire**.
   Diperbaiki: hanya `.env.<nama-lowercase>` yang dimuat; backup dipindah ke
   `config/env/.backup-rotate-<ts>/`.
2. Ambient process env menimpa file → `GOOGLE_API_KEY` basi dari `~/.bashrc` (baris 119) menutupi
   nilai valid. Diperbaiki: file menjadi **otoritatif**; ambient hanya dipakai bila
   `BRIDGE_ENV_OVERRIDE=1`, dan perbedaannya dilaporkan via `process_env_shadowed`.

Tooling: `scripts/rotate_gemini_key.py` (`backup → write → live-verify → rollback`), sudah diuji:
rollback memulihkan file byte-for-byte (sha256 identik) dan mempertahankan mode 600.

### Penyelesaian (lanjutan, 2026-09-29)

**Gemini** ✅ — user mengganti `GOOGLE_API_KEY` (`AQ.…FA`). Diverifikasi: `HTTP 200`, dan via Bridge
Server `gemini_generate` → `'FINAL OK'` dengan `credential_used=GOOGLE_API_KEY`,
model `gemini-3.5-flash-lite`.

**Vision** ✅ — ternyata rusak karena **dua** sebab:
1. **Cloud Vision menolak API key sama sekali**: `401 API keys are not supported by this API.
   Expected OAuth2 access token...`. Jadi `GOOGLE_VISION_API_KEY` (bahkan yang diperbarui) tidak akan
   pernah bekerja. `_resolve_auth()` diubah: **service-account OAuth jadi jalur utama**, API key hanya
   fallback.
2. **File service account yang dipasang punya key material yang tidak cocok** dengan key ID-nya:
   `invalid_grant: Invalid JWT Signature`. Semua metadata cocok (key ID `682b788e…` terdaftar & aktif,
   PEM valid 2048-bit, clock skew −10.7s, tidak ada proxy/DNS override) tetapi tanda tangan ditolak —
   konsisten dengan key material yang rusak/tercampur. Dibuat key baru via
   `gcloud iam service-accounts keys create` → self-check sign/verify OK → token exchange OK →
   `vision_ocr` `HTTP 200` **157 anotasi**, `auth_mode=service_account`.

**Perbaikan path SA**: `GOOGLE_WORKSPACE_CREDENTIALS_PATH` juga dipakai untuk file OAuth client, jadi
dipakai path relatif (bukan mengubah base):
- `GOOGLE_WORKSPACE_SERVICE_ACCOUNT_FILE` → `asepsafrudin/sa-new-mcp-unified.json`
- `GOOGLE_WORKSPACE_TOKEN_FILE` → `asepsafrudin/token.json`

**Pengerasan izin**: file berisi private key / refresh token / client secret diubah dari `644`/`755`
menjadi **`600`** (SA JSON, token.json, token_user.json, token_contacts.json, 2× client_secret).

**Pembersihan**: `GEMINI_API_KEY_HAIDIR` (nilai lama yang sempat tercetak di transkrip) dikosongkan;
SA key rusak `682b788e…` **dihapus di GCP**; file JSON-nya diarsipkan ke
`.../asepsafrudin/.archive/` (mode 600). Tidak ada referensi kode ke `GEMINI_API_KEY_HAIDIR`
(hanya peta penempatan env di `scripts/consolidate_env_v2.py`).

**Sisa (butuh akses Google)**: revoke key `AQ.…Hg` (mantan `GEMINI_API_KEY`) di AI Studio.

> Catatan: port 8003 sudah dipakai proyek lain (DASHTU-SUPD-II), sehingga Memory Server menggunakan 8004.

---

## Phase 9: Deployment & Dev Experience (COMPLETE — 2026-09-30)

**Status: IN_PROGRESS → COMPLETE** ✅

### Acceptance Criteria
- [x] `config/modular-servers.json` (single source of truth for all 8 servers)
- [x] `scripts/mcp_servers.py` (process manager with health verification, port checks, dependency ordering)
- [x] `scripts/mcp_health_gate.py` (systemd ExecStartPost verification)
- [x] `scripts/generate_systemd_units.py` (generates units from manifest)
- [x] `scripts/install-modular-servers-service.sh` (systemd installer)
- [x] `Makefile` updated with portable runtime targets (`make start/stop/status/health`)
- [x] `deployments/modular-mcp/` (Dockerfile + docker-compose.yml)
- [x] `.github/workflows/ci.yml` (lint + test)
- [x] `requirements-ci.txt` (lightweight CI deps)
- [x] `.dockerignore` (new)
- [x] `.editorconfig` (new — universal editor config)
- [x] **Consistency tests** (`servers/tests/test_modular_manifest.py`) — 24 tests, all passing
- [x] **Docker smoke test** — `mcp-smoke` container responds to `/health` with all 12 core tools (including `http_request` after `aiohttp` dependency fix)
- [x] **Cross-container ML routing** — orchestrator → decision (ML, 17.78 ms) → memory server verified in Docker Compose topology
- [x] **Local CI simulation** — `make lint` (ruff) + `make test` (88 tests) both pass
- [x] Documentation updated: `docs/09-proposals/proposal_modular_mcp.md` Phase 9 section added

### Key Fixes Applied
1. **Docker `aiohttp` missing** — `http_request` tool silently skipped in container (11/12 tools). Added `aiohttp>=3.9` to Dockerfile and `requirements-ci.txt`. Verified: 12/12 tools, 0 skipped imports.
2. **CI environment parity** — `requirements-ci.txt` now mirrors Dockerfile dependencies exactly. Local `make lint`/`make test` now pass with 88 tests.

### Files Created/Modified
| File | Action | Purpose |
|------|--------|---------|
| `config/modular-servers.json` | NEW | Single source of truth for all 8 servers |
| `scripts/mcp_servers.py` | NEW | Process manager with health verification |
| `scripts/mcp_health_gate.py` | NEW | systemd ExecStartPost gate |
| `scripts/generate_systemd_units.py` | NEW | Generates units from manifest |
| `scripts/install-modular-servers-service.sh` | NEW | systemd installer |
| `deployments/modular-mcp/Dockerfile` | NEW | Container image for all 8 servers |
| `deployments/modular-mcp/docker-compose.yml` | NEW | Multi-container orchestration |
| `.github/workflows/ci.yml` | NEW | Lint + test CI pipeline |
| `requirements-ci.txt` | NEW | Lightweight CI deps |
| `.dockerignore` | NEW | Docker build context filter |
| `.editorconfig` | NEW | Universal editor configuration |
| `servers/tests/conftest.py` | NEW | Pytest bootstrap for servers/ namespace |
| `servers/tests/test_modular_manifest.py` | NEW | 24 consistency tests |
| `Makefile` | MODIFIED | Added `start/stop/status/health` targets |
| `docs/09-proposals/proposal_modular_mcp.md` | MODIFIED | Added Phase 9 section |

### Final Test Results
```
$ make lint
All checks passed!

$ make test
88 passed, 7 warnings in 2.05s

$ docker run modular-mcp:dev
{"status":"ok","tools_available":12,"tools":["read_file","write_file","list_dir","copy_file","move_file","delete_file","grep_files","run_shell","validate_path","validate_command","check_rate_limit","http_request"]}
```

### Remaining
- [ ] Revoke `GEMINI_API_KEY` (AQ.…Hg) in AI Studio (requires user action)
- [ ] Run full `make start` with systemd units on target host
