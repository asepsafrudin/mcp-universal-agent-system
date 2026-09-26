#!/usr/bin/env python3
"""
run_serena_remote_bridge.py — Remote Bridge untuk Serena MCP Server (Colab/SSE).

Mem-proxy stdio (Antigravity IDE / Cline) ke remote Serena SSE endpoint.
Konsumsi RAM < 15 MB; semua heavy Language Servers berjalan di Colab GPU.

Peningkatan dari versi awal:
  1. Bearer token autentikasi (via SERENA_API_TOKEN)
  2. Readiness polling sebelum proxy aktif (bukan sleep static)
  3. Reconnect dengan exponential backoff
"""
import asyncio
import os
import sys
from pathlib import Path

# Tambah project root ke path agar bisa import serena_health_check
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_PROJECT_ROOT))

from mcp.client.sse import sse_client
from mcp.server.stdio import stdio_server

# ─── Konfigurasi ─────────────────────────────────────────────────────────────

SERENA_REMOTE_URL = os.getenv(
    "SERENA_SSE_URL",
    os.getenv("SERENA_REMOTE_URL", "https://serena.supd2.net/sse"),
)
SERENA_API_TOKEN = os.getenv("SERENA_API_TOKEN", "")

# Readiness check settings
READINESS_TIMEOUT     = int(os.getenv("SERENA_READINESS_TIMEOUT", "90"))    # detik
READINESS_POLL_SECS   = int(os.getenv("SERENA_READINESS_POLL", "3"))        # detik
RECONNECT_MAX_RETRIES = int(os.getenv("SERENA_RECONNECT_RETRIES", "3"))
RECONNECT_BACKOFF_SEC = float(os.getenv("SERENA_RECONNECT_BACKOFF", "5.0"))


def _check_readiness() -> bool:
    """
    Verifikasi Serena remote endpoint siap sebelum proxy dimulai.
    Menggunakan polling aktual — bukan sleep statis.

    Return True jika ready, False jika timeout/gagal.
    """
    try:
        from scripts.serena_health_check import wait_until_ready
    except ImportError:
        # Fallback jika module tidak tersedia: lanjutkan tanpa check
        print(
            "[Bridge] ⚠️  serena_health_check tidak tersedia. Lanjutkan tanpa readiness check.",
            file=sys.stderr,
        )
        return True

    print(
        f"[Bridge] 🔍 Memeriksa kesiapan Serena di {SERENA_REMOTE_URL}...",
        file=sys.stderr,
    )

    status = wait_until_ready(
        url=SERENA_REMOTE_URL,
        token=SERENA_API_TOKEN,
        timeout=READINESS_TIMEOUT,
        poll_interval=READINESS_POLL_SECS,
        verbose=True,
    )

    if not status.alive:
        print(
            f"[Bridge] ❌ Serena tidak siap setelah {READINESS_TIMEOUT}s: {status.error}",
            file=sys.stderr,
        )
        if not status.auth_valid:
            print(
                "[Bridge] 🔒 Auth error — pastikan SERENA_API_TOKEN sudah diset dan valid.",
                file=sys.stderr,
            )
        return False

    print(
        f"[Bridge] ✅ Serena READY ({status.latency_ms}ms). Memulai proxy...",
        file=sys.stderr,
    )
    return True


async def _run_proxy() -> None:
    """
    Forward pesan antara stdio (IDE) dan SSE (Serena remote).
    """
    headers: dict[str, str] = {
        "User-Agent": "Antigravity-Serena-Bridge/2.0",
        "Accept": "text/event-stream",
    }
    if SERENA_API_TOKEN:
        headers["Authorization"] = f"Bearer {SERENA_API_TOKEN}"
    else:
        print(
            "[Bridge] ⚠️  SERENA_API_TOKEN tidak diset. Koneksi tanpa autentikasi.",
            file=sys.stderr,
        )

    async with sse_client(SERENA_REMOTE_URL, headers=headers) as (read_sse, write_sse):
        async with stdio_server() as (read_stdio, write_stdio):

            async def forward_to_sse(reader, writer):
                try:
                    async for message in reader:
                        await writer.send(message)
                except Exception as e:
                    print(f"[Bridge Error Stdio→SSE]: {e}", file=sys.stderr)

            async def forward_to_stdio(reader, writer):
                try:
                    async for message in reader:
                        await writer.send(message)
                except Exception as e:
                    print(f"[Bridge Error SSE→Stdio]: {e}", file=sys.stderr)

            await asyncio.gather(
                forward_to_sse(read_stdio, write_sse),
                forward_to_stdio(read_sse, write_stdio),
            )


async def main() -> None:
    """Entry point dengan readiness check dan reconnect logic."""
    # Cek kesiapan dulu sebelum buka proxy
    if not _check_readiness():
        sys.exit(1)

    # Coba koneksi dengan retry + exponential backoff
    for attempt in range(1, RECONNECT_MAX_RETRIES + 1):
        try:
            await _run_proxy()
            # Proxy selesai normal (koneksi ditutup dari sisi Serena)
            print("[Bridge] 🔌 Koneksi SSE ditutup.", file=sys.stderr)
            return
        except Exception as e:
            print(
                f"[Bridge] ❌ Koneksi gagal (attempt {attempt}/{RECONNECT_MAX_RETRIES}): {e}",
                file=sys.stderr,
            )
            if attempt < RECONNECT_MAX_RETRIES:
                wait = RECONNECT_BACKOFF_SEC * (2 ** (attempt - 1))  # backoff eksponensial
                print(f"[Bridge] ⏳ Retry dalam {wait:.1f}s...", file=sys.stderr)
                await asyncio.sleep(wait)

    print(
        f"[Bridge] ❌ Gagal konek ke {SERENA_REMOTE_URL} setelah {RECONNECT_MAX_RETRIES} percobaan.",
        file=sys.stderr,
    )
    sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
