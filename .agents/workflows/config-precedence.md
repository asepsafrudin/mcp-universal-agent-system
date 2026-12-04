---
description: Baseline konfigurasi MCP dan instruksi multi-agent.
---

# Baseline Konfigurasi Multi-Agent

Dokumen ini membedakan instruksi agent dari konfigurasi yang benar-benar menghubungkan server MCP ke klien.

## Sumber kebenaran

1. Instruksi perilaku agent:
   - `AGENTS.md` dan `.agents/AGENTS.md`
   - `.github/copilot-instructions.md`
   - `.agents/workflows/` dan `.agents/skills/`
2. Manifest runtime server:
   - `config/modular-servers.json` untuk domain, port, dan jumlah tools suite modular.
3. Konfigurasi Copilot workspace:
   - `.mcp.json` di root workspace, format portable dengan key `mcpServers`.
   - `.vscode/settings.json` mengaktifkan `chat.mcp.workspaceRootConfig.enabled`.
4. Konfigurasi klien lain:
   - `.vscode/mcp.json` hanya untuk Local/legacy harness yang membacanya.
   - `.cursor/mcp.json` dan konfigurasi Gemini berlaku bagi klien masing-masing.

Instruksi di `.agents/` memandu agent, tetapi tidak mendaftarkan atau menyalakan server MCP. Untuk Copilot workspace, koneksi berasal dari `.mcp.json`.

## Baseline MCP

- Root workspace: `/home/aseps/MCP`
- Python: `/home/aseps/MCP/.venv/bin/python`
- Transport stdio: `python -m servers.stdio_runner <domain>`
- Daftar domain dan port: `config/modular-servers.json`
- SSE hanya tersedia pada server modular yang mendukungnya. Gunakan port server terkait, bukan port `8000`.
- Monolit `core/mcp-unified` telah dipensiunkan; jangan mengonfigurasikannya sebagai runtime aktif.

## Aturan sinkronisasi

1. Gunakan `config/modular-servers.json` sebagai sumber daftar domain dan port.
2. Daftarkan di `.mcp.json` hanya server yang disetujui untuk tersedia bagi Copilot.
3. Jika `.vscode/mcp.json` dipertahankan untuk klien legacy, selaraskan domain stdio-nya dan jangan menambahkan entri `mcp-unified` atau endpoint monolit `:8000`.
4. Jangan menaruh credential literal di konfigurasi bersama; gunakan loader dan sumber env yang sudah tersedia.
5. Jangan menganggap konfigurasi satu klien otomatis dipakai klien lain.

## Checklist troubleshooting

1. Validasi JSON dan cocokkan nama server dengan manifest.
2. Pastikan `chat.mcp.workspaceRootConfig.enabled` aktif, lalu uji handshake stdio: `.venv/bin/python .agents/skills/mcp-handshake-diagnostics/scripts/stdio_handshake.py <domain>`.
3. Periksa output MCP di VS Code dan pastikan `initialize` serta `tools/list` berhasil. Respons `/health` HTTP saja bukan bukti handshake Copilot.
