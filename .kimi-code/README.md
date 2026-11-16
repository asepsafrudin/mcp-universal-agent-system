# Konfigurasi Kimi Code MCP untuk mcp-unified

File konfigurasi ini menghubungkan Kimi Code CLI (agentic IDE) dengan server MCP lokal `mcp-unified` agar tools-nya tersedia sebagai `mcp__mcp-unified__<tool>`.

## Server yang Dikonfigurasi

### 1. `mcp-unified` (stdio, default)
- **Transport**: stdio
- **Entry point**: `/home/aseps/MCP/core/mcp-unified/kimi_stdio_wrapper.sh`
- **CWD**: `/home/aseps/MCP/core/mcp-unified`
- **Keunggulan**: Kimi Code menjalankan dan mengelola prosesnya secara otomatis; tidak bergantung pada server HTTP yang harus berjalan manual.
- **Timeout**: startup 60 s, tool call 120 s.

### 2. `mcp-unified-sse` (SSE, disabled)
- **Transport**: SSE
- **URL**: `http://127.0.0.1:8000/sse`
- **Status**: `enabled: false`
- **Gunakan** hanya jika Anda sudah menjalankan `mcp_server_sse.py` secara manual dan ingin menghubungkannya tanpa stdio.

## Wrapper Script

`kimi_stdio_wrapper.sh` menangani:
- Penggunaan interpreter Python dari virtual environment.
- Set `PYTHONPATH` agar import modul lokal (`execution`, `core`, `memory`, dll.) berhasil.
- Fallback ke `/home/aseps/MCP/.venv/bin/python` jika `.venv311` tidak tersedia.

## Permission Rules

Di `~/.kimi-code/config.toml` ditambahkan aturan berikut:

- **Allow**: `memory_search`, `memory_list`, `scheduler_list_jobs`, `scheduler_get_job` (read-only / aman).
- **Deny**: `scheduler_delete_job` (destructive).
- Sisanya meminta approval manual saat pertama kali dipanggil.

## Masalah yang Sering Muncul dan Solusinya

| Masalah | Kemungkinan Penyebab | Solusi |
|--------|----------------------|--------|
| `Module 'mcp' not found` saat start | Virtual environment belum terpasang atau path salah | Pastikan `/home/aseps/MCP/.venv/bin/python` dapat mengimpor `mcp`; jalankan `pip install mcp>=1.0.0` di venv |
| `ModuleNotFoundError: No module named 'execution'` | `PYTHONPATH` tidak di-set | Wrapper sudah mengatur `PYTHONPATH=/home/aseps/MCP/core/mcp-unified`; pastikan wrapper dieksekusi, bukan `mcp_server.py` langsung |
| Startup timeout | Inisialisasi komponen memakan waktu lama | `startupTimeoutMs` sudah di-set 60.000 ms; jika masih timeout, naikkan nilai ini |
| Memory tools gagal | PostgreSQL tidak berjalan | Server tetap jalan dalam mode degraded; jalankan `sudo service postgresql start` untuk fitur memori penuh, atau aktifkan `MEMORY_MODE=disabled` di wrapper |
| SSE `ReadError` / 404 session | Transport SSE kurang stabil pada server ini atau session expired | Gunakan server `mcp-unified` (stdio) sebagai default; aktifkan SSE hanya jika server SSE sudah running |
| Tool tidak muncul di `/mcp` | Session dibuka sebelum konfigurasi | Tutup dan buka ulang session Kimi Code, atau jalankan `/reload` |
| Approval muncul terus untuk tool aman | Permission rule belum cocok | Pastikan nama server di `mcp.json` (`mcp-unified`) sama dengan nama di pattern `mcp__mcp-unified__*`, lalu restart session |

## Verifikasi

Setelah membuka session Kimi Code baru, jalankan:

```
/mcp
```

Anda seharusnya melihat server `mcp-unified` terhubung dan daftar tools tersedia.

Untuk mengecek handshake manual:

```bash
/home/aseps/MCP/.venv/bin/python /tmp/mcp_handshake_manual.py
```

## Mengaktifkan SSE Fallback

Jika ingin beralih ke SSE, edit `/home/aseps/MCP/.kimi-code/mcp.json`:

```json
{
  "mcpServers": {
    "mcp-unified": { "enabled": false },
    "mcp-unified-sse": { "enabled": true }
  }
}
```

Pastikan server SSE sudah berjalan:

```bash
python3 /home/aseps/MCP/core/mcp-unified/mcp_server_sse.py
```

Kemudian buka ulang session Kimi Code.
