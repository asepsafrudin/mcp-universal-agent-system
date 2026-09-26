#!/usr/bin/env python3
"""
serena_health_check.py — Centralized Health Check Module untuk Serena MCP Server.

Dipakai oleh:
  - serena_manager.sh    → cek readiness setelah start
  - run_serena_remote_bridge.py → verifikasi remote Serena hidup sebelum proxy aktif
  - SerenaInstancePool   → health polling per instance

Fitur:
  1. SSE endpoint handshake verification (dengan Bearer token)
  2. Process liveness check via poll() / kill -0
  3. Polling loop with timeout (bukan sleep static)
  4. Structured SerenaHealthStatus dataclass
  5. CLI mode untuk digunakan dari bash script

Penggunaan:
    # Dari Python
    from scripts.serena_health_check import wait_until_ready, check_sse_handshake

    # Dari bash
    python3 scripts/serena_health_check.py --url https://serena.supd2.net/sse --timeout 60
    python3 scripts/serena_health_check.py --quiet   # exit code 0 = healthy
"""

import argparse
import json
import os
import signal
import sys
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# ─── Konfigurasi Default ────────────────────────────────────────────────────

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_AI_FILE = PROJECT_ROOT / "config" / "env" / ".env.ai"
ENV_FILE = PROJECT_ROOT / ".env"

DEFAULT_SERENA_URL = "https://serena.supd2.net/sse"
DEFAULT_TIMEOUT = 60       # detik maksimum menunggu Serena ready
DEFAULT_POLL_INTERVAL = 2  # detik antar polling
HTTP_TIMEOUT = 8           # detik per HTTP request


# ─── Helpers ────────────────────────────────────────────────────────────────

def _read_env(key: str, fallback: str = "") -> str:
    """Baca env var dari environment atau file .env / .env.ai."""
    val = os.environ.get(key, "")
    if val:
        return val
    for env_file in [ENV_AI_FILE, ENV_FILE]:
        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line.startswith(f"{key}=") and not line.startswith("#"):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return fallback


# ─── Data Model ─────────────────────────────────────────────────────────────

@dataclass
class SerenaHealthStatus:
    """Status kesehatan satu instance Serena MCP."""
    alive: bool                          # True jika endpoint merespons normal
    url: str                             # URL SSE yang dicek
    status_code: int = 0                 # HTTP status code terakhir
    latency_ms: float = 0.0             # Round-trip latency dalam ms
    auth_valid: bool = False             # True jika token diterima (bukan 401/403)
    error: str = ""                      # Pesan error jika ada
    checked_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    process_pid: Optional[int] = None   # PID lokal jika diketahui
    process_alive: bool = False          # True jika proses lokal masih berjalan

    def to_dict(self) -> dict:
        return asdict(self)


# ─── Fungsi Utama ────────────────────────────────────────────────────────────

def check_process_alive(pid: int) -> bool:
    """
    Verifikasi apakah proses dengan PID tertentu masih berjalan.
    Menggunakan kill -0 (tidak membunuh proses, hanya cek eksistensi).
    """
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except (ProcessLookupError, OSError):
        return False


def check_sse_handshake(url: str, token: str = "") -> SerenaHealthStatus:
    """
    Verifikasi bahwa endpoint SSE Serena hidup dan menerima request.

    Serena SSE endpoint akan mengirimkan event-stream pertama (atau HTTP 200)
    dalam waktu singkat. Kita baca hanya sebagian kecil untuk konfirmasi.

    Args:
        url:   URL endpoint SSE (misal https://serena.supd2.net/sse)
        token: Bearer token untuk autentikasi (dari SERENA_API_TOKEN)

    Returns:
        SerenaHealthStatus dengan detail hasil cek
    """
    headers: dict[str, str] = {
        "User-Agent": "SerenaHealthCheck/1.0",
        "Accept": "text/event-stream, application/json, */*",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    start = time.time()
    try:
        req = urllib.request.Request(url, headers=headers, method="GET")
        with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
            latency_ms = round((time.time() - start) * 1000, 1)
            status_code = resp.status
            content_type = resp.headers.get("Content-Type", "")

            # Untuk SSE, kita tidak block-read semua — cukup baca beberapa byte
            is_sse = "text/event-stream" in content_type or url.rstrip("/").endswith("/sse")
            if is_sse:
                # Baca bytes pertama untuk konfirmasi stream aktif
                try:
                    first_chunk = resp.read(256)
                    body_preview = first_chunk.decode("utf-8", errors="replace").strip()
                except Exception:
                    body_preview = ""
            else:
                body = resp.read(4096)
                body_preview = body.decode("utf-8", errors="replace").strip()

            alive = status_code in (200, 201, 202)
            auth_valid = status_code not in (401, 403)

            return SerenaHealthStatus(
                alive=alive,
                url=url,
                status_code=status_code,
                latency_ms=latency_ms,
                auth_valid=auth_valid,
            )

    except urllib.error.HTTPError as e:
        latency_ms = round((time.time() - start) * 1000, 1)
        auth_valid = e.code not in (401, 403)
        # 401/403 berarti server hidup tapi token salah/tidak ada
        alive = e.code not in (502, 503, 504, 521, 530)  # CF tunnel errors = down
        return SerenaHealthStatus(
            alive=alive,
            url=url,
            status_code=e.code,
            latency_ms=latency_ms,
            auth_valid=auth_valid,
            error=f"HTTP {e.code}: {e.reason}",
        )

    except urllib.error.URLError as e:
        latency_ms = round((time.time() - start) * 1000, 1)
        return SerenaHealthStatus(
            alive=False,
            url=url,
            latency_ms=latency_ms,
            error=f"URLError: {e.reason}",
        )

    except TimeoutError:
        latency_ms = round((time.time() - start) * 1000, 1)
        return SerenaHealthStatus(
            alive=False,
            url=url,
            latency_ms=latency_ms,
            error=f"Timeout setelah {HTTP_TIMEOUT}s",
        )

    except Exception as e:
        latency_ms = round((time.time() - start) * 1000, 1)
        return SerenaHealthStatus(
            alive=False,
            url=url,
            latency_ms=latency_ms,
            error=str(e),
        )


def wait_until_ready(
    url: str,
    token: str = "",
    timeout: int = DEFAULT_TIMEOUT,
    poll_interval: int = DEFAULT_POLL_INTERVAL,
    pid: Optional[int] = None,
    verbose: bool = True,
) -> SerenaHealthStatus:
    """
    Polling loop: tunggu sampai Serena siap atau timeout.

    Berbeda dari `sleep 2`, fungsi ini secara aktif polling endpoint
    setiap `poll_interval` detik dan berhenti segera saat server ready.

    Args:
        url:           SSE URL Serena
        token:         Bearer token autentikasi
        timeout:       Maksimum detik menunggu
        poll_interval: Interval antar coba (detik)
        pid:           PID lokal Serena untuk liveness check (opsional)
        verbose:       Print progress ke stderr

    Returns:
        SerenaHealthStatus terakhir (alive=True jika berhasil)
    """
    deadline = time.time() + timeout
    attempt = 0

    while time.time() < deadline:
        attempt += 1

        # Cek process PID dulu jika tersedia (lebih cepat dari HTTP)
        if pid and pid > 0:
            if not check_process_alive(pid):
                status = SerenaHealthStatus(
                    alive=False,
                    url=url,
                    error=f"Proses PID {pid} sudah tidak berjalan (crash saat startup)",
                    process_pid=pid,
                    process_alive=False,
                )
                if verbose:
                    print(f"❌ [Serena Health] PID {pid} tidak ditemukan. Serena crash.", file=sys.stderr)
                return status

        # HTTP check ke SSE endpoint
        status = check_sse_handshake(url, token)
        status.process_pid = pid
        status.process_alive = check_process_alive(pid) if pid else False

        if status.alive:
            if verbose:
                print(
                    f"✅ [Serena Health] READY setelah {attempt} attempt ({status.latency_ms}ms)",
                    file=sys.stderr,
                )
            return status

        # Diagnosa khusus berdasarkan error
        if verbose:
            remaining = round(deadline - time.time())
            if status.status_code in (401, 403):
                print(
                    f"🔒 [Serena Health] Auth error ({status.status_code}) — cek SERENA_API_TOKEN. "
                    f"Timeout dalam {remaining}s",
                    file=sys.stderr,
                )
            elif status.status_code in (502, 503, 530):
                print(
                    f"⏳ [Serena Health] Tunnel belum siap ({status.status_code}). "
                    f"Attempt {attempt}, timeout dalam {remaining}s",
                    file=sys.stderr,
                )
            else:
                print(
                    f"⏳ [Serena Health] Attempt {attempt}: {status.error or status.status_code}. "
                    f"Timeout dalam {remaining}s",
                    file=sys.stderr,
                )

        time.sleep(poll_interval)

    # Timeout habis — kembalikan status terakhir
    status.error = f"Timeout setelah {timeout}s menunggu Serena ready"
    if verbose:
        print(f"❌ [Serena Health] {status.error}", file=sys.stderr)
    return status


# ─── CLI Interface ───────────────────────────────────────────────────────────

def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Health check untuk Serena MCP Server endpoint.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exit codes:
  0  Serena sehat dan siap
  1  Serena tidak merespons atau timeout
  2  Auth error (token salah/tidak ada)

Contoh:
  python3 serena_health_check.py
  python3 serena_health_check.py --url http://localhost:8009/sse
  python3 serena_health_check.py --quiet          # hanya exit code
  python3 serena_health_check.py --json           # output JSON
  python3 serena_health_check.py --wait --timeout 90
        """,
    )
    parser.add_argument(
        "--url",
        default=_read_env("SERENA_SSE_URL", DEFAULT_SERENA_URL),
        help="URL SSE Serena (default: $SERENA_SSE_URL atau https://serena.supd2.net/sse)",
    )
    parser.add_argument(
        "--token",
        default=_read_env("SERENA_API_TOKEN", ""),
        help="Bearer token autentikasi (default: $SERENA_API_TOKEN)",
    )
    parser.add_argument(
        "--pid",
        type=int,
        default=0,
        help="PID proses Serena lokal untuk liveness check",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT,
        help=f"Timeout polling dalam detik (default: {DEFAULT_TIMEOUT})",
    )
    parser.add_argument(
        "--poll-interval",
        type=int,
        default=DEFAULT_POLL_INTERVAL,
        help=f"Interval polling dalam detik (default: {DEFAULT_POLL_INTERVAL})",
    )
    parser.add_argument(
        "--wait",
        action="store_true",
        help="Aktifkan polling loop sampai ready atau timeout (default: single check)",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Tidak ada output — hanya exit code (cocok untuk bash)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output dalam format JSON",
    )
    return parser.parse_args()


def main() -> int:
    """Entry point CLI. Return exit code."""
    args = _parse_args()

    if args.wait:
        status = wait_until_ready(
            url=args.url,
            token=args.token,
            timeout=args.timeout,
            poll_interval=args.poll_interval,
            pid=args.pid if args.pid else None,
            verbose=not args.quiet,
        )
    else:
        status = check_sse_handshake(args.url, args.token)
        if args.pid:
            status.process_pid = args.pid
            status.process_alive = check_process_alive(args.pid)

    # Output
    if args.json:
        print(json.dumps(status.to_dict(), indent=2))
    elif not args.quiet:
        icon = "✅" if status.alive else "❌"
        auth_icon = "🔓" if status.auth_valid else "🔒"
        print(f"{icon} Serena MCP Status: {'READY' if status.alive else 'NOT READY'}")
        print(f"   URL       : {status.url}")
        print(f"   HTTP      : {status.status_code} ({status.latency_ms}ms)")
        print(f"   Auth      : {auth_icon} {'Valid' if status.auth_valid else 'INVALID (401/403)'}")
        if status.process_pid:
            proc_icon = "✅" if status.process_alive else "❌"
            print(f"   Process   : {proc_icon} PID {status.process_pid}")
        if status.error:
            print(f"   Error     : {status.error}")

    # Exit code
    if not status.alive:
        if status.status_code in (401, 403):
            return 2  # auth error khusus
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
