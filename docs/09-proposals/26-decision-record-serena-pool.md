# 26 — Decision Record: Pool Serena 8200–8220 (DITANGGUHKAN)

> **Status keputusan:** **DITANGGUHKAN (deferred)** — 3 Desember 2026
> **Pemilik keputusan:** aseps · **Pencatat:** Cline (audit TASK-345)
> **Rujukan:** `tasks/02_completed/TASK-345-…md` §8b, `.agents/skills/serena-orchestrator-manager/SKILL.md`,
> `config/port-registry.json`, `deployments/services/serena/`

---

## 1. Konteks

Skill `serena-orchestrator-manager` menyatakan pool instance Serena memakai port **8200–8220**
dan "terdaftar di `config/port-registry.json`". Audit TASK-345 menemukan klaim itu **tidak benar**:

| Klaim | Fakta terverifikasi (3 Des 2026) |
|---|---|
| Pool 8200–8220 terdaftar | `grep 8200 config/*.json` → **0 hasil**; registry punya 57 entri nyata, terdekat 8105–8111 |
| Serena berjalan | `ss -ltnp` → **tidak ada listener** di 8200–8220 |
| Terhubung ke klien | Tidak ada entri Serena di `.mcp.json` maupun `config/global/*` |
| State proyek tersedia | `.serena/` hanya berisi `cache/`; **tidak ada** `memories/` |
| Terpasang | `serena-agent 0.1.4` (editable) di `deployments/services/serena/` (clone upstream + `Dockerfile`, `compose.yaml`, `sync.py`) |

Klaim di SKILL sudah dikoreksi pada TASK-345 Fase 5c (commit `470f7b85`).

## 2. Keputusan

1. **Serena tidak diaktifkan** pada siklus ini.
2. **Port 8200–8220 tidak direservasi** di `config/port-registry.json`.
3. Utang ini berstatus **deferred by decision**, bukan "belum jelas".

## 3. Alasan

| # | Alasan |
|---|---|
| 1 | **Overlap fungsional**: `read_file`, `grep_files` (regex lintas berkas), dan LSP editor sudah menutup kebutuhan harian. Yang belum ada hanya *symbol-level refactor*, dan belum ada bukti kebutuhan. |
| 2 | **Registry = sumber kebenaran mesin.** Mereservasi 21 port untuk layanan yang tidak berjalan menurunkan nilai registry dan menciptakan drift spekulatif. |
| 3 | **Serena stateful per proyek** (1 project aktif per instance) → biaya operasional nyata (pool, isolasi cache, health probe) tanpa manfaat terukur saat ini. |
| 4 | **Tanpa entri klien**: mengaktifkan Serena tanpa `.mcp.json` tidak memberi manfaat apa pun bagi agen. |

## 4. Kriteria aktivasi (semua wajib terpenuhi sebelum dibuka kembali)

- [ ] **A1. Kebutuhan nyata**: ada tugas *symbol-level* (rename lintas berkas / refactor terukur / analisis referensi) yang tidak selesai dengan `grep_files` + `read_file` + LSP editor.
- [ ] **A2. Port minimal**: daftarkan **hanya 8200** (repo MCP) di `config/port-registry.json` dengan `service`, `owner`, `path`, `description`; `8201+` didaftarkan *on-demand* saat benar-benar dipakai.
- [ ] **A3. Entri klien**: tambahkan ke `.mcp.json` dengan `--context agent`, token/otorisasi, dan `PYTHONPATH` eksplisit.
- [ ] **A4. Operasional**: runner/systemd terdaftar (`config/modular-servers.json` atau `infrastructure/systemd/`), health probe, dan rotasi log.
- [ ] **A5. Bukti**: handshake lolos skill `mcp-handshake-diagnostics` (stdio/SSE) + 1 tugas symbol-level end-to-end dengan bukti output.

## 5. Konsekuensi

- TASK-345 §8b butir Serena tetap **terbuka**, tetapi berstatus *deferred* dengan syarat yang jelas.
- Tidak ada perubahan pada `config/port-registry.json`, `.mcp.json`, maupun kode.
- `deployments/services/serena/` **dipertahankan** sebagai aset; jangan diasumsikan berjalan.
