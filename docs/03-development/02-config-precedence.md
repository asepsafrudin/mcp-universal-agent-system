# CONFIG_PRECEDENCE_MAP — Multi-Agent Config Baseline

Dokumen ini menetapkan urutan prioritas konfigurasi saat bekerja di workspace `/home/aseps/MCP`, agar perilaku agent konsisten lintas tool (Codex, Cursor, Gemini, Serena).

## Tujuan

1. Mencegah konflik konfigurasi antar-agent.
2. Menjamin path, env, dan endpoint MCP yang dipakai konsisten.
3. Memudahkan debugging saat ada perbedaan perilaku antar IDE/agent.

## Urutan Prioritas (Highest -> Lowest)

1. Instruksi runtime sesi aktif (system/developer/user instruction).
2. Dokumen operasional wajib di repo:
   - `docs/MANDATORY_CHECKS.md`
   - `docs/tinjauan_kritis.md`
3. Workspace config utama:
   - `.vscode/settings.json`
   - `.vscode/mcp.json`
4. Config agent lain sebagai enrichment/fallback:
   - `.cursor/mcp.json`
   - `.gemini/settings.json`
5. Runtime Python environment:
   - `.venv/pyvenv.cfg`
   - executable pada `.venv/bin/*`
6. ~~Konfigurasi internal Serena~~ **RETIRED (2026-10-12)** — Serena MCP diisolasi/dipensiunkan; navigasi kode memakai `symbol-indexer`/`semantic-tools` native `mcp-unified`. Lihat `.agents/AGENTS.md` §6.

## Baseline yang Harus Dipatuhi

1. Root workspace: `/home/aseps/MCP`
2. Python environment default: `/home/aseps/MCP/.venv`
3. MCP server baseline:
   - `mcp-unified` digantikan suite modular: gunakan `python -m servers.stdio_runner <domain>` (lihat `.mcp.json`). Launcher lama `scripts/ops/run_mcp_unified_stdio.py` kini hanya shim ke runner modular (TASK-314).
   - `rust-mcp-filesystem` aktif (scope terbatas: `/home/aseps`)
   - ~~`serena`~~ **RETIRED (2026-10-12)** → digantikan `symbol-indexer`/`semantic-tools`
4. Untuk scope `korespondensi-server`, referensi tambahan boleh memakai entry di `.cursor/mcp.json`.

## Aturan Sinkronisasi

1. Jika `.vscode/mcp.json` dan `.cursor/mcp.json` berbeda:
   - Jadikan `.vscode/mcp.json` sebagai source of truth utama.
   - Ambil entry tambahan dari `.cursor/mcp.json` hanya jika belum ada di `.vscode`.
2. Jika `.gemini/settings.json` berbeda:
   - Perlakukan sebagai compatibility profile, bukan sumber utama.
3. Jika ada perubahan endpoint/credential penting:
   - Update minimal di `.vscode/*` dan satu config fallback (`.cursor` atau `.gemini`) agar tidak drift jauh.

## Checklist Awal Sesi

1. Jalankan health check:
   - `/home/aseps/MCP/scripts/ops/mcp_health_check.sh`
2. Pastikan env Python:
   - `/home/aseps/MCP/.venv/bin/python3 --version`
3. Validasi config MCP utama:
   - `.vscode/mcp.json`
4. Bandingkan cepat fallback:
   - `.cursor/mcp.json`
   - `.gemini/settings.json`

## Catatan Implementasi

- Dokumen ini mengatur cara membaca dan memprioritaskan konfigurasi.
- Dokumen ini tidak menggantikan kebijakan keamanan/operasional yang sudah ada.
- **Antigravity IDE**: config MCP otoritatifnya adalah `~/.gemini/config/mcp_config.json` (key `mcpServers`) — dibuktikan dari transkrip IDE (2026-10-14). `.gemini/settings.json` **proyek** (key `servers`) bukan config MCP IDE; ia hanya profil compatibility/fallback. Sanitasi env & entrypoint-nya tetap dilakukan sebagai higiene (lihat TASK-191/TASK-192).
- **Antigravity IDE — Rules & Skills**: IDE membaca `GEMINI.md` **dan** `AGENTS.md` secara hierarkis (CWD → root repo) plus `.agents/rules/*.md`, serta skill dari `.agents/skills/` (proyek) dan `~/.gemini/config/skills/` (global). Aturan global `~/.gemini/GEMINI.md` **di-generate** dari sumber kanonik repo `config/global/GEMINI.md` (anti-drift) — lihat [`docs/00-meta/09-antigravity-native-config.md`](../00-meta/09-antigravity-native-config.md) dan `scripts/sync_global_agent_config.py`.

---

Last Updated: 2026-10-14
