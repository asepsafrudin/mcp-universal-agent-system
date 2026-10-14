# TASK-192 Status

**Task:** [TASK-192: Sanitasi Config MCP Global Antigravity (~/.gemini) & Purge Backup Basi](../02_completed/TASK-192-sanitasi-config-mcp-global-antigravity.md)  
**Last Updated:** 2026-10-14 09:20  
**Updated By:** Command Code Agent

---

## Current Status: COMPLETED

## Ringkasan

Config MCP global `~/.gemini/config/mcp_config.json` disanitasi (secret `RUNPOD_API_KEY` dihapus,
entry `runpod` dialihkan lewat wrapper `scripts/run_runpod_mcp.sh`), dan **7 varian backup basi**
yang memuat token mati (`ghp_…`, `sbp_…`) dipurge. Entry `mcp-unified` kanonik dipertahankan utuh.

## Perubahan

| # | Item | Perubahan |
|---|------|-----------|
| A | `~/.gemini/config/mcp_config.json` | `runpod.env.RUNPOD_API_KEY` dihapus → `{"command":"/bin/bash","args":[.../run_runpod_mcp.sh]}`; `chmod 600` |
| B | `scripts/run_runpod_mcp.sh` | **Baru** — wrapper muat `RUNPOD_API_KEY` dari `config/env/` (pola `run_github_mcp.sh`) |
| C | 7 varian backup basi | **Dihapus** (`mcp_config_backup.json`, `.bak`, `mcp_config.json.bak`, `.bak2`, `.bak3`, `.backup.20260930_091815`, `backup-20260818/mcp_config.json`) |
| D | Backup pre-edit | `config/env/.backup-20261014_091701/mcp_config.json.pre-task192` (mode 600) |

## Verification

| Aspek | Status | Detail |
|-------|--------|--------|
| JSON valid | ✅ | `mcp_config.json` lolos `json.load`; 17 server utuh |
| `mcp-unified` utuh | ✅ | `command=.venv/bin/python`, `args=[.../run_mcp_unified_stdio.py]`, `cwd=core/mcp-unified` |
| `runpod` → wrapper | ✅ | `{"command":"/bin/bash","args":["/home/aseps/MCP/scripts/run_runpod_mcp.sh"]}` |
| Wrapper fungsional | ✅ | Uji masked: `RUNPOD_API_KEY` termuat (`prefix=rpa_…`, len 50); `bash -n` OK |
| Sisa pola rahasia | ✅ | `~/.gemini/config/` = **0** (`ghp_`/`sbp_`/`rpa_`) |
| Perms | ✅ | `mcp_config.json` → `600` (config.json juga 600) |

## Blockers

None.

## Next Steps

1. **TASK-193** — rotasi kredensial terekspos (`rpa_…` di `.env.cloud`, `ghp_…`/`sbp_…` lama) — manual oleh pemilik.
2. Verifikasi fungsional IDE: restart Antigravity, pastikan `runpod` & `mcp-unified` termuat (diserahkan ke pemilik).
3. Finding tambahan (di luar scope): `config/backups/cline-sync-20260819-193050/cline-cli.json` memuat pw PG stale (`<redacted>`) — sudah **diredaksi 2026-10-14**; `ghp_` sudah dibersihkan lebih dulu (TASK-136).
