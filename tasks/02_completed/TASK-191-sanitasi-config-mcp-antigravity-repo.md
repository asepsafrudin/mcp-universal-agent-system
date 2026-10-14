# TASK-191: Sanitasi & Sinkronisasi Config MCP Antigravity Tingkat Repo (.gemini/.vscode/.cursor)

**Dibuat:** 2026-10-14  
**Status:** COMPLETED ✅  
**Priority:** HIGH  
**Assignee:** Command Code Agent

---

## Deskripsi

Verifikasi audit config Antigravity menemukan `/home/aseps/MCP/.gemini/settings.json`
(stale sejak 2026-05-21) yang **menyimpang dari source-of-truth repo**:
entry `mcp-unified` memakai `command: "wsl"` + `args: [.../mcp_server.py]` sehingga
mem-bypass launcher kanonik (yang memuat `config/env/` hierarkis dan menetapkan
`PYTHONPATH` penuh), masih menyimpan kredensial plaintext di blok `env`, mendaftarkan
server `serena` yang **sudah di-retired**, dan memberi scope `--allow-write /` yang
terlalu lebar. Pola `serena` + scope FS yang sama juga ada di `.vscode/mcp.json`
(serena masih aktif) dan `.cursor/mcp.json`.

Task ini menyelaraskan & menyucikan config MCP **tingkat repo** agar sesuai launcher
kanonik (`scripts/run_mcp_unified_stdio.py`) dan prinsip least-privilege. Sanitasi
config **global** `~/.gemini/config/mcp_config.json` ditangani terpisah di TASK-192.

## Acceptance Criteria

- [x] (Wajib) Backup bertimestamp setiap file yang diubah ke `config/backups/` **sebelum** edit.
- [x] Fase disambiguasi (Subtask 191-A) selesai: file MCP otoritatif **dibuktikan** dari transkrip IDE (bukan diasumsikan) — hasil dicatat di status report.
- [x] `.gemini/settings.json`: entry `mcp-unified` diarahkan ke launcher kanonik (`command=/home/aseps/MCP/.venv/bin/python`, `args=["/home/aseps/MCP/scripts/run_mcp_unified_stdio.py"]`), **seluruh blok `env` berisi kredensial dihapus** (digantikan `load_env()` launcher); key skema dipertahankan (`servers`) karena file ini bukan config MCP IDE (lihat 191-A).
- [x] Entry `serena` dihapus dari `.gemini/settings.json` **dan** `.vscode/mcp.json`; entry `.cursor/mcp.json` (sudah `enabled:false`) ikut dibersihkan.
- [x] Arg `"/"` pada `rust-mcp-filesystem` dihapus (sisakan `/home/aseps`) di ketiga file.
- [x] `chmod 600` diterapkan pada `.gemini/settings.json`.
- [x] `docs/03-development/02-config-precedence.md` diperbarui (serena retired; `.gemini/settings.json` = compatibility profile; catatan config otoritatif Antigravity).
- [x] Verifikasi fungsional pasca-edit: `.venv/bin/python scripts/run_mcp_unified_stdio.py` handshake `initialize`+`tools/list` sukses (268 tools).

## Subtasks

- [x] TASK-191-A: **Disambiguasi file otoritatif** — hasil: config MCP otoritatif Antigravity IDE = `~/.gemini/config/mcp_config.json` (key `mcpServers`), dibuktikan dari transkrip `~/.gemini/antigravity-ide/brain/.../transcript.jsonl` (`VIEW_FILE` ke `file:///home/aseps/.gemini/config/mcp_config.json`). `.gemini/settings.json` proyek (key `servers`) bukan config IDE. `~/.gemini/antigravity/mcp_config.json` = `{}` (bukan otoritatif).
- [x] TASK-191-B: **Sanitasi `.gemini/settings.json`** — launcher kanonik, blok `env` secret dihapus, `serena` dihapus, scope FS dipersempit, `chmod 600`.
- [x] TASK-191-C: **Sinkronisasi tetangga** — `.vscode/mcp.json` & `.cursor/mcp.json`: `serena` dihapus, `rust-mcp-filesystem` dipersempit.
- [x] TASK-191-D: **Perbarui `docs/03-development/02-config-precedence.md`** (serena retired, catatan precedence `.gemini`).

## Dependensi

- Depends on: None
- Blocks: TASK-193

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Salah menebak file otoritatif → mengubah file yang tak dipakai / melewatkan yang dipakai. | 191-A diselesaikan dengan bukti transkrip IDE, bukan tebakan. |
| Menghapus kredensial dari config yang ternyata masih menjadi satu-satunya pasokan env. | Launcher kanonik sudah memuat `config/env/`; verifikasi fungsional handshake (268 tools) setelah edit. |
| `.gemini/` di-`.gitignore` (baris 22) → perubahan tak terlacak git. | Backup bertimestamp ke `config/backups/antigravity-config-20261014_091137/` + catat di status report. |

## Catatan

- **Dilarang `sudo`** — semua file milik `aseps:aseps`.
- **Jangan cetak nilai rahasia** ke stdout/laporan — sebut nama kunci + masked preview saja (`POSTGRES_PASSWORD` `…<redacted-stale-pw>` bersifat **stale**, sudah dirotasi via TASK-136).
- Temuan bahwa config **global** `~/.gemini/config/mcp_config.json` memuat kredensial aktif (terlewat audit awal) ditindaklanjuti di TASK-192; rotasinya di TASK-193.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-14 | BACKLOG | Command Code Agent | Task dibuat dari verifikasi audit config Antigravity. |
| 2026-10-14 | COMPLETED | Command Code Agent | Dieksekusi: 191-A via bukti transkrip IDE (otoritatif = `~/.gemini/config/mcp_config.json`); sanitasi 3 config repo (launcher kanonik, hapus env secret & `serena`, persempit scope FS, `chmod 600`); update doc precedence. Bukti: JSON valid, 0 sisa secret, handshake 268 tools. Backup: `config/backups/antigravity-config-20261014_091137/`. |
