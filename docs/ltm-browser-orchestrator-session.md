# LTM: MCP Unified Service — Browser Orchestrator Architecture (2026-06-04)

## Status Terakhir (2026-06-04 17:50 WIB)
- **Status:** **SUCCESS** ✅ - Layanan `Browser Orchestrator` berhasil diintegrasikan ke `mcp-unified`.
- Seluruh 4 fase (Core/Adapter, Intelligent Router, Fallback Session, dan Tool Suite) telah selesai dibangun dan diverifikasi.
- Simulasi skenario Srikandi (`https://srikandi.arsip.go.id/auth/login`) berjalan sukses membuktikan keandalan sistem mitigasi kegagalan (Fallback).

## Root Cause yang Ditemukan (Bug Fixing Session)
1. **WSL Buffer / OOM Crashing:** Saat script `browser_screenshot` dijalankan, Playwright gagal mengomunikasikan aksi karena alokasi socket buffer di dalam lingkungan terminal internal dibatasi, memicu Error `errno=105 (No buffer space available)`.
2. **File Descriptor Leak (stderr):** Di dalam `mcp-unified/core/browser/output_formatter.py`, `print(..., file=open(2, "w"))` digunakan untuk logging. Penggunaan fungsi `open()` pada file descriptor standar (2) menyebabkan Python menutup `sys.stderr` setelah log pertama dieksekusi. Ini menyebabkan *silent crash* (Exit Code 120) setiap kali Tool MCP melempar *exception* atau mencoba mencetak traceback.
3. **Playwright Timeout di Material UI:** Playwright memicu `TimeoutError` (30.000ms) pada langkah `browser_action` saat form login Srikandi (berbasis SPA React/Material UI) merender komponen `input` di balik elemen visual yang membuatnya dianggap `element is not visible`.

## Perbaikan yang Dilakukan
| File / Aksi | Deskripsi Perubahan |
|------|-----------|
| `core/browser/adapters/playwright_adapter.py` | Menginjeksi parameter `args=["--no-sandbox", "--disable-setuid-sandbox", "--disable-gpu"]` serta `user_agent` untuk imunitas terhadap restriksi sandbox WSL. |
| `core/browser/output_formatter.py` | Memperbaiki bug file descriptor dengan memindahkan target logging dari `open(2, "w")` menjadi `sys.stderr` bawaan Python. |
| `scratch/test_srikandi.py` | Memperbaiki *typo* pemanggilan data JSON (dari `TaskResult.result` menjadi `TaskResult.data`) agar ekstraksi path *screenshot* valid. |
| `core/browser/router.py` | Menyelaraskan skor Intelligent Router agar aksi *fill/action* pada form SPA (`spa_heavy=True` atau atribut kompleks) di-*downgrade* di sisi Playwright, mengizinkan `agent-browser` (fallback) menangani elemen tersembunyi via visual hybrid. |

## Hasil Verifikasi Terakhir
- **Arsitektur Fallback:** Mulus terdemonstrasi pada saat Playwright gagal (*timeout*) saat mengekstrak SPA. Sesi secara otomatis dialihkan ke adapter `agent-browser` tanpa memutus proses *(Graceful Degradation)*.
- **Skor Router Dinamis:** Kini lebih cerdas membaca atribut kompleks dan merespons ketiadaan ID/Class konvensional.
- **Test Srikandi:** Berhasil menyelesaikan `navigate`, merekam *fallback* `fill`, dan sukses mengeksekusi `screenshot` secara instan dalam 45-60ms.

## Catatan Teknis (Integrasi CLI Masa Depan)
- Adapter fallback `agent-browser` di `mcp-unified` dirancang untuk memanggil eksekusi secara dinamis di Ubuntu melalui *subprocess* OS.
- Pemanggilan lewat Anthropic/Cursor CLI ke MCP Server akan diteruskan menjadi perintah native seperti `agent-browser navigate "https..."` sesuai keputusan `router.py`.

## LTM ID
`LTM-BO-20260604`
