# CONFIG_PRECEDENCE_MAP — Multi-Agent Config Baseline

Dokumen ini menetapkan urutan prioritas konfigurasi saat bekerja di workspace `/home/aseps/MCP`, agar perilaku agent konsisten lintas tool (Codex, Cursor, Gemini, Serena).

## Tujuan

1. Mencegah konflik konfigurasi antar-agent.
2. Menjamin path, env, dan endpoint MCP yang dipakai konsisten.
3. Memudahkan debugging saat ada perbedaan perilaku antar IDE/agent.

## Urutan Prioritas

1. Instruksi runtime sesi aktif (system/developer/user instruction).
2. Manifest arsitektur runtime:
   - `config/modular-servers.json` menetapkan domain, port, dan jumlah tool.
3. Sumber koneksi MCP Copilot workspace:
   - `.mcp.json` di root repo untuk definisi server.
   - `.vscode/settings.json` mengaktifkan `chat.mcp.workspaceRootConfig.enabled`.
4. Konfigurasi klien lain, yang tidak otomatis dibaca Copilot:
   - `.vscode/mcp.json` untuk Local/legacy harness yang membacanya.
   - `.cursor/mcp.json` dan konfigurasi Gemini untuk klien masing-masing.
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

1. Gunakan `config/modular-servers.json` sebagai sumber daftar domain dan port.
2. Untuk Copilot workspace, daftarkan server yang disetujui di `.mcp.json`; pastikan pengaturan workspace root aktif dan uji `initialize` serta `tools/list`.
3. Jika `.vscode/mcp.json` dipertahankan untuk klien Local/legacy, selaraskan entri domain stdio dengan `.mcp.json`. Entri tambahan khusus klien boleh tetap berbeda.
4. Jangan menaruh credential literal di konfigurasi bersama; gunakan loader dan sumber env yang sudah tersedia.
5. Jangan menganggap konfigurasi satu klien otomatis dipakai klien lain. Health HTTP bukan bukti handshake stdio Copilot.

## Checklist Awal Sesi

1. Periksa health suite modular:
   - `/home/aseps/MCP/scripts/ops/mcp_health_check.sh`
2. Pastikan env Python:
   - `/home/aseps/MCP/.venv/bin/python3 --version`
3. Validasi `.mcp.json` dan `chat.mcp.workspaceRootConfig.enabled` di `.vscode/settings.json`.
4. Uji handshake tiap domain yang berubah melalui skrip `mcp-handshake-diagnostics`; periksa konfigurasi klien lain hanya bila klien tersebut menjadi target.

## Catatan Implementasi

- Dokumen ini mengatur cara membaca dan memprioritaskan konfigurasi.
- Dokumen ini tidak menggantikan kebijakan keamanan/operasional yang sudah ada.
- **Antigravity IDE**: config MCP otoritatifnya adalah `~/.gemini/config/mcp_config.json` (key `mcpServers`) — dibuktikan dari transkrip IDE (2026-10-14). `.gemini/settings.json` **proyek** (key `servers`) bukan config MCP IDE; ia hanya profil compatibility/fallback. Sanitasi env & entrypoint-nya tetap dilakukan sebagai higiene (lihat TASK-191/TASK-192).
- **Antigravity IDE — Rules & Skills**: IDE membaca `GEMINI.md` **dan** `AGENTS.md` secara hierarkis (CWD → root repo) plus `.agents/rules/*.md`, serta skill dari `.agents/skills/` (proyek) dan `~/.gemini/config/skills/` (global). Aturan global `~/.gemini/GEMINI.md` **di-generate** dari sumber kanonik repo `config/global/GEMINI.md` (anti-drift) — lihat [`docs/00-meta/09-antigravity-native-config.md`](../00-meta/09-antigravity-native-config.md) dan `scripts/sync_global_agent_config.py`.

---

Pembaruan terakhir: 2026-12-18
