# TASK-192: Sanitasi Config MCP Global Antigravity (~/.gemini) & Purge Backup Basi

**Dibuat:** 2026-10-14  
**Status:** COMPLETED ✅  
**Priority:** HIGH  
**Assignee:** Command Code Agent

---

## Deskripsi

Config MCP **global** Antigravity `/home/aseps/.gemini/config/mcp_config.json`
(non-kosong, memakai launcher kanonik — bagian ini sehat) **memuat kredensial
plaintext** yang **terlewat** dari audit awal, dan terletak **di luar repo**
sehingga tak terlindungi `.gitignore`:

- `mcp_config.json` → `RUNPOD_API_KEY: rpa_…`
- `mcp_config_backup.json` → `GITHUB_PERSONAL_ACCESS_TOKEN: ghp_…` + token Supabase `sbp_…`
- `backup-20260818/mcp_config.json` → token Supabase `sbp_…`
- Varian basi lain: `mcp_config.json.bak`, `.bak2`, `.bak3`, `mcp_config.json.backup.<ts>`, `mcp_config_backup.json.bak`.

Task ini menyucikan config global + mempurge varian backup basi, **tanpa merusak**
entry `mcp-unified` yang sudah kanonik. Rotasi kredensialnya sendiri ditangani
terpisah di TASK-193 (wajib manual oleh pemilik).

## Acceptance Criteria

- [x] (Wajib) Backup bertimestamp tiap file ke `config/env/.backup-YYYYMMDD_HHMMSS/` **sebelum** edit (`config/env/.backup-20261014_091701/`, mode 600).
- [x] `RUNPOD_API_KEY` (`rpa_…`) dihapus dari `mcp_config.json`; entry `runpod` dipertahankan **dialihkan via wrapper** `scripts/run_runpod_mcp.sh` (muat key dari `config/env/`, pola `run_github_mcp.sh`) — keputusan disetujui pemilik.
- [x] `mcp_config_backup.json` (memuat `ghp_…` + `sbp_…`) **dihapus**.
- [x] `backup-20260818/mcp_config.json` (`sbp_…`) dihapus; seluruh varian `mcp_config*.bak*` & `*.backup.*` disapu (7 file).
- [x] `chmod 600` pada `~/.gemini/config/mcp_config.json`.
- [x] Verifikasi: entry `mcp-unified` masih utuh (`command=/home/aseps/MCP/.venv/bin/python`, `args=[.../scripts/run_mcp_unified_stdio.py]`, `cwd=core/mcp-unified`); `grep` pola rahasia pada `~/.gemini/config/` = 0.
- [x] Tidak ada file kredensial yang dicetak isinya tanpa redaksi selama proses (nama kunci + masked preview saja).

## Subtasks

- [x] TASK-192-A: **Backup** → `config/env/.backup-20261014_091701/mcp_config.json.pre-task192`.
- [x] TASK-192-B: **Sanitasi `mcp_config.json`** — blok `env.RUNPOD_API_KEY` dihapus; `runpod` → `{"command":"/bin/bash","args":[.../run_runpod_mcp.sh]}`; `mcp-unified` dipertahankan.
- [x] TASK-192-C: **Purge varian backup** — 7 file dihapus: `mcp_config_backup.json`, `mcp_config_backup.json.bak`, `mcp_config.json.bak`, `mcp_config.json.bak2`, `mcp_config.json.bak3`, `mcp_config.json.backup.20260930_091815`, `backup-20260818/mcp_config.json`.
- [x] TASK-192-D: **Verifikasi** — JSON valid, 17 server utuh, 0 pola rahasia, wrapper memuat key (masked: `rpa_…`, len 50).

## Dependensi

- Depends on: None
- Blocks: TASK-193

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Menghapus backup yang ternyata masih dirujuk Antigravity. | Backup bertimestamp dulu; verifikasi JSON + entry `mcp-unified` tetap utuh. |
| Merusak entry `mcp-unified` yang sudah benar. | Edit bedah via JSON load/dump (hanya menyentuh `runpod`); validasi JSON. |
| File di luar repo → tak ada backup git. | Backup bertimestamp (`config/env/.backup-…`, 600) + catat jejak di status report. |
| Wrapper gagal memuat key → RunPod MCP mati. | Uji fungsional wrapper (masked) memastikan `RUNPOD_API_KEY` termuat (len 50). |

## Catatan

- **Dilarang `sudo`**. **Jangan cetak nilai rahasia** — sebut nama kunci + masked preview.
- Finding tambahan (di luar scope): `config/backups/cline-sync-20260819-193050/cline-cli.json` (**tracked**, bukan gitignored) memuat pw PG stale (`<redacted>`) — sudah **diredaksi 2026-10-14**; token `ghp_` di file itu sudah dibersihkan lebih dulu (TASK-136).
- Bersama TASK-191, task ini prasyarat TASK-193 (rotasi kredensial).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-14 | BACKLOG | Command Code Agent | Task dibuat dari verifikasi audit config Antigravity (temuan terlewat audit awal). |
| 2026-10-14 | COMPLETED | Command Code Agent | Dieksekusi: `runpod` dialihkan ke wrapper `scripts/run_runpod_mcp.sh` (tanpa key literal), 7 varian backup basi dipurge, `chmod 600`. Bukti: JSON valid, `mcp-unified` utuh, 0 pola rahasia, wrapper memuat key. Backup: `config/env/.backup-20261014_091701/`. |
