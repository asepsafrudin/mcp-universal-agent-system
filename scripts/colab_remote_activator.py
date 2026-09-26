#!/usr/bin/env python3
"""
colab_remote_activator.py — Headless Browser & Remote Runtime Activator untuk Google Colab.

Fitur:
  1. Otomasi headless browser (Playwright) untuk membuka Colab notebook dan trigger "Run all" (Ctrl+F9).
  2. Persistent profile context di ~/.config/colab_browser_profile (menyimpan session cookie Google).
  3. Interactive setup mode (--setup-login) untuk login Google satu kali saja.
  4. Active polling ke serena_health_check & ollama_health_check hingga dual runtime ready.
  5. CLI & Python API untuk integrasi ke MCP tool `colab_runtime_activate`.
"""

import argparse
import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

ENV_AI_FILE = PROJECT_ROOT / "config" / "env" / ".env.ai"
PROFILE_DIR = Path.home() / ".config" / "colab_browser_profile"

def _get_default_colab_url() -> str:
    url = os.getenv("COLAB_NOTEBOOK_URL", "")
    if url:
        return url
    if ENV_AI_FILE.exists():
        for line in ENV_AI_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("COLAB_NOTEBOOK_URL=") and not line.startswith("#"):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return "https://colab.research.google.com/drive/1DXLE0ilAdt2omhW13MbDFLEZ1YoDhB2i#scrollTo=WTcECGcQc0xx"

DEFAULT_NOTEBOOK_URL = _get_default_colab_url()


def ensure_playwright_installed() -> bool:
    """Pastikan library playwright terpasang."""
    try:
        import playwright
        return True
    except ImportError:
        print("[Activator] 📥 Menginstall playwright ke virtualenv...")
        import subprocess
        r = subprocess.run([sys.executable, "-m", "pip", "install", "playwright", "-q"], check=False)
        if r.returncode == 0:
            subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=False)
            return True
        return False


def setup_login_session(notebook_url: str = DEFAULT_NOTEBOOK_URL):
    """
    Mode interaktif (GUI browser) untuk login ke akun Google pertama kali.
    Sesi dan cookies akan disimpan di ~/.config/colab_browser_profile.
    """
    if not ensure_playwright_installed():
        print("❌ Gagal menginstall playwright.")
        return False

    from playwright.sync_api import sync_playwright

    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    print("=" * 65)
    print("🔐 GOOGLE COLAB LOGIN SETUP WIZARD")
    print("=" * 65)
    print(f"🔹 Profile path: {PROFILE_DIR}")
    print("🔹 Jendela browser Chromium akan terbuka.")
    print("🔹 Silakan login ke akun Google Anda.")
    print("🔹 Setelah notebook Colab terbuka dan login berhasil, tutup browser.")
    print("=" * 65)

    STEALTH_ARGS = [
        "--disable-blink-features=AutomationControlled",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--disable-infobars",
        "--lang=id-ID,id,en-US,en",
    ]
    USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"

    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=False,  # Buka GUI agar user bisa login
            ignore_default_args=["--enable-automation"],
            args=STEALTH_ARGS,
            user_agent=USER_AGENT,
            viewport={"width": 1280, "height": 800},
        )
        page = browser.new_page()
        # Override navigator.webdriver di level browser context
        page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
            window.chrome = {
                runtime: {},
                loadTimes: function() {},
                csi: function() {},
                app: {}
            };
        """)
        page.goto(notebook_url)
        print("\n⏳ Selesaikan login Google & 2FA di jendela browser yang terbuka.")
        print("💡 Jika diminta Security Code, buka g.co/sc di ponsel / browser utama Anda.")
        print("-" * 65)
        try:
            input("👉 Tekan ENTER di terminal ini SETELAH berhasil login dan masuk ke Colab...")
        except (KeyboardInterrupt, EOFError):
            pass
        finally:
            try:
                browser.close()
            except Exception:
                pass

    print("\n✅ Profil sesi Google tersimpan di: " + str(PROFILE_DIR))
    print("🎉 Anda sekarang bisa menjalankan aktivasi headless secara mandiri!")
    return True


def trigger_colab_run_all(
    notebook_url: str = DEFAULT_NOTEBOOK_URL,
    headless: bool = True,
    wait_ready: bool = True,
    timeout: int = 120
) -> dict:
    """
    Buka Google Colab secara headless dan tekan Run All (Ctrl+F9).
    """
    if not ensure_playwright_installed():
        return {"success": False, "error": "Playwright tidak terpasang di environment."}

    from playwright.sync_api import sync_playwright

    if not PROFILE_DIR.exists():
        return {
            "success": False,
            "error": (
                f"Profil login Google belum ditemukan di {PROFILE_DIR}. "
                "Jalankan 'python3 scripts/colab_remote_activator.py --setup-login' terlebih dahulu."
            )
        }

    print(f"[Activator] 🚀 Membuka Colab Notebook ({'Headless' if headless else 'GUI'})...")
    print(f"   URL: {notebook_url}")

    STEALTH_ARGS = [
        "--disable-blink-features=AutomationControlled",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--disable-infobars",
        "--lang=id-ID,id,en-US,en",
    ]
    USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"

    start_time = time.time()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch_persistent_context(
                user_data_dir=str(PROFILE_DIR),
                headless=headless,
                ignore_default_args=["--enable-automation"],
                args=STEALTH_ARGS,
                user_agent=USER_AGENT,
                viewport={"width": 1280, "height": 800},
            )
            page = browser.new_page()
            page.add_init_script("""
                Object.defineProperty(navigator, 'webdriver', {
                    get: () => undefined
                });
                window.chrome = {
                    runtime: {},
                    loadTimes: function() {},
                    csi: function() {},
                    app: {}
                };
            """)
            page.goto(notebook_url, timeout=45000)
            page.wait_for_load_state("domcontentloaded")
            time.sleep(5)

            print("[Activator] ⌨️  Mengirim shortcut Ctrl+F9 (Run all)...")
            page.keyboard.press("Control+F9")
            time.sleep(3)

            # Coba tangani dialog konfirmasi jika muncul (misal GPU warning / author warning)
            try:
                btn = page.query_selector("colab-dialog paper-button.main") or page.query_selector("paper-button#ok")
                if btn:
                    print("[Activator] 🔘 Mengklik dialog konfirmasi Colab...")
                    btn.click()
            except Exception:
                pass

            # Tunggu 10 detik agar proses cell mulai tereksekusi
            time.sleep(10)
            browser.close()

    except Exception as e:
        return {"success": False, "error": f"Browser automation error: {str(e)}"}

    # ─── Verifikasi kesiapan via Health Check Module ─────────────────────────
    if wait_ready:
        print("[Activator] ⏳ Memantau aktivasi endpoint Cloudflare Tunnel...")
        from scripts.serena_health_check import wait_until_ready as wait_serena, _read_env
        from scripts.ollama_health_check import check_ollama_health

        serena_url = _read_env("SERENA_SSE_URL", "https://serena.supd2.net/sse")
        serena_token = _read_env("SERENA_API_TOKEN", "")
        s_status = wait_serena(url=serena_url, token=serena_token, timeout=timeout, poll_interval=3, verbose=True)
        o_status = check_ollama_health(timeout=5)

        total_elapsed = round(time.time() - start_time, 1)
        if s_status.alive or o_status.alive:
            return {
                "success": True,
                "message": f"Colab Runtime berhasil diaktifkan dalam {total_elapsed}s",
                "serena_online": s_status.alive,
                "ollama_online": o_status.alive,
                "serena_latency_ms": s_status.latency_ms,
                "ollama_latency_ms": o_status.latency_ms,
                "elapsed_seconds": total_elapsed
            }
        else:
            return {
                "success": False,
                "message": f"Colab dipicu, namun endpoint belum merespons setelah {timeout}s",
                "error": s_status.error or o_status.error
            }

    return {"success": True, "message": "Trigger Ctrl+F9 terkirim ke Google Colab."}


def main():
    parser = argparse.ArgumentParser(description="Google Colab Remote Runtime Headless Activator")
    parser.add_argument("--setup-login", action="store_true", help="Buka browser interaktif untuk login Google satu kali")
    parser.add_argument("--url", default=DEFAULT_NOTEBOOK_URL, help="URL Google Colab Notebook")
    parser.add_argument("--gui", action="store_true", help="Jalankan browser dengan UI (non-headless) untuk debugging")
    parser.add_argument("--no-wait", action="store_true", help="Jangan menunggu health check (langsung exit)")
    parser.add_argument("--timeout", type=int, default=120, help="Timeout menunggu services ready (detik)")
    parser.add_argument("--json", action="store_true", help="Output format JSON")

    args = parser.parse_args()

    if args.setup_login:
        setup_login_session(args.url)
        sys.exit(0)

    result = trigger_colab_run_all(
        notebook_url=args.url,
        headless=not args.gui,
        wait_ready=not args.no_wait,
        timeout=args.timeout
    )

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print("\n" + "=" * 60)
        print("🚀 HASIL AKTIVASI REMOTE COLAB")
        print("=" * 60)
        print(f"Status   : {'✅ BERHASIL' if result.get('success') else '❌ GAGAL'}")
        print(f"Pesan    : {result.get('message') or result.get('error')}")
        if result.get("success"):
            print(f"Serena   : {'ONLINE' if result.get('serena_online') else 'OFFLINE'}")
            print(f"Ollama   : {'ONLINE' if result.get('ollama_online') else 'OFFLINE'}")
        print("=" * 60)

    sys.exit(0 if result.get("success") else 1)


if __name__ == "__main__":
    main()
