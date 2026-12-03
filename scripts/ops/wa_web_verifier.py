#!/usr/bin/env python3
"""Verifikasi READ-ONLY WhatsApp Web: status sesi, perangkat tertaut, tangkapan layar.

Skrip ini **tidak mengirim pesan** dan **tidak mengubah pengaturan akun**. Ia hanya
membuka `web.whatsapp.com` dengan profil browser persisten (disimpan di `storage/`,
bukan direktori source), mengambil tangkapan layar, dan — bila diminta — membuka panel
Perangkat Tertaut untuk dokumentasi audit.

Profil persisten membuat sesi verifikasi bertahan, sehingga tidak perlu memindai QR
berulang kali. Sesi ini adalah perangkat tertaut tersendiri; gunakan hanya untuk
observasi, bukan untuk pengiriman.

Contoh:
  .venv/bin/python scripts/ops/wa_web_verifier.py --devices
  .venv/bin/python scripts/ops/wa_web_verifier.py --headless --require-login --json
  .venv/bin/python scripts/ops/wa_web_verifier.py --browser firefox
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROFILE_ROOT = ROOT / "storage" / "browser_profiles" / "wa-web"
ARTIFACT_ROOT = ROOT / "storage" / "reports" / "wa-verifier"
WA_URL = "https://web.whatsapp.com/"

# Daftar putih aksi: verifier tidak boleh mengirim atau mengubah apa pun.
READ_ONLY_ACTIONS = frozenset({"navigate", "screenshot", "open-linked-devices"})

QR_SELECTORS = (
    "canvas[aria-label*='Scan']",
    "div[data-ref]",
    "[data-testid='qrcode']",
)
CHAT_SELECTORS = (
    "#pane-side",
    "[data-testid='chat-list']",
    "[aria-label='Chat list']",
    "[aria-label='Daftar chat']",
)
SETTINGS_SELECTORS = (
    "[data-testid='settings-menu']",
    "#side [aria-label='Settings']",
    "#side [aria-label='Setelan']",
)
LINKED_DEVICES_SELECTORS = (
    "[data-testid='linked-devices']",
    "li:has-text('Perangkat tertaut')",
    "li:has-text('Linked devices')",
)


def assert_read_only(action: str) -> None:
    """Tolak aksi apa pun di luar daftar baca-saja."""
    if action not in READ_ONLY_ACTIONS:
        raise PermissionError(f"aksi '{action}' ditolak: verifier bersifat read-only")


def profile_dir(browser: str) -> Path:
    """Profil per browser agar sesi chromium dan firefox tidak saling merusak."""
    return PROFILE_ROOT / browser


def artifact_paths(
    browser: str,
    when: str | None = None,
    root: Path = ARTIFACT_ROOT,
) -> dict[str, Path]:
    stamp = when or datetime.now().strftime("%Y%m%d-%H%M%S")
    folder = root / f"{stamp}-{browser}"
    return {
        "folder": folder,
        "main": folder / "whatsapp-web.png",
        "devices": folder / "perangkat-tertaut.png",
        "report": folder / "verifikasi.json",
    }


def classify_state(*, has_qr: bool, has_chat_list: bool) -> str:
    """Terjemahkan hasil deteksi selector menjadi status yang mudah dibaca."""
    if has_qr:
        return "BUTUH_PINDAI"
    if has_chat_list:
        return "TERTAUT"
    return "TIDAK_DIKENALI"


def mask_numbers(text: str) -> str:
    """Samarkan nomor panjang pada log (PDP), mis. 62852…038."""
    return re.sub(r"\b(\+?62|0)(8\d{2})\d+(\d{3})\b", r"\1\2…\3", text)


def _first_visible(page, selectors: tuple[str, ...], timeout_ms: int = 2500) -> str | None:
    for selector in selectors:
        try:
            page.locator(selector).first.wait_for(state="visible", timeout=timeout_ms)
            return selector
        except Exception:  # noqa: BLE001 - selector berbeda antar-versi UI
            continue
    return None


def run(args) -> int:
    assert_read_only("navigate")
    paths = artifact_paths(args.browser)
    paths["folder"].mkdir(parents=True, exist_ok=True)
    profile = profile_dir(args.browser)
    profile.mkdir(parents=True, exist_ok=True)

    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:  # noqa: BLE001
        print(f"❌ Playwright tidak tersedia: {exc}", file=sys.stderr)
        return 1

    report: dict[str, object] = {
        "dijalankan": datetime.now().isoformat(timespec="seconds"),
        "browser": args.browser,
        "profil": str(profile),
        "url": WA_URL,
        "mode": "headless" if args.headless else "headed",
        "read_only": True,
        "state": None,
        "screenshot": None,
        "screenshot_perangkat": None,
        "catatan": [],
    }
    notes: list[str] = report["catatan"]  # type: ignore[assignment]

    with sync_playwright() as p:
        browser_type = getattr(p, args.browser)
        launch_args = ["--disable-blink-features=AutomationControlled"] if args.browser == "chromium" else []
        context = browser_type.launch_persistent_context(
            str(profile),
            headless=args.headless,
            viewport={"width": 1280, "height": 900},
            args=launch_args,
        )
        try:
            page = context.pages[0] if context.pages else context.new_page()
            page.goto(WA_URL, wait_until="domcontentloaded", timeout=args.timeout * 1000)
            page.wait_for_timeout(args.settle_ms)

            has_qr = _first_visible(page, QR_SELECTORS) is not None
            has_chat = _first_visible(page, CHAT_SELECTORS) is not None
            state = classify_state(has_qr=has_qr, has_chat_list=has_chat)
            report["state"] = state

            assert_read_only("screenshot")
            page.screenshot(path=str(paths["main"]), full_page=False)
            report["screenshot"] = str(paths["main"])

            if state == "BUTUH_PINDAI":
                notes.append("Sesi belum tertaut: pindai QR dari tangkapan layar atau buka browser headed.")
            elif state == "TIDAK_DIKENALI":
                notes.append("Selector QR/daftar chat tidak ditemukan; periksa tangkapan layar manual.")

            if args.devices:
                if state != "TERTAUT":
                    notes.append("Panel perangkat tertaut dilewati karena sesi belum tertaut.")
                else:
                    assert_read_only("open-linked-devices")
                    try:
                        menu = _first_visible(page, SETTINGS_SELECTORS)
                        if menu:
                            page.locator(menu).first.click()
                            page.wait_for_timeout(1200)
                        target = _first_visible(page, LINKED_DEVICES_SELECTORS)
                        if target:
                            page.locator(target).first.click()
                            page.wait_for_timeout(2500)
                        page.screenshot(path=str(paths["devices"]), full_page=False)
                        report["screenshot_perangkat"] = str(paths["devices"])
                        if not menu or not target:
                            notes.append(
                                "Selector panel perangkat tertaut tidak ditemukan; "
                                "tangkapan layar tetap disimpan untuk peninjauan manual."
                            )
                    except Exception as exc:  # noqa: BLE001
                        notes.append(f"Gagal membuka panel perangkat tertaut: {exc}")
        finally:
            context.close()

    paths["report"].write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    state = str(report["state"])
    print(f"Status: {state}")
    print(f"Layar: {report['screenshot']}")
    if report["screenshot_perangkat"]:
        print(f"Perangkat tertaut: {report['screenshot_perangkat']}")
    print(f"Laporan: {paths['report']}")
    for note in notes:
        print(f"  - {mask_numbers(note)}")
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.require_login and state != "TERTAUT":
        print("❌ Sesi verifikasi belum tertaut (--require-login).", file=sys.stderr)
        return 2
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--browser", choices=["chromium", "firefox"], default="chromium")
    ap.add_argument("--headless", action="store_true", help="Tanpa jendela (screenshot tetap dibuat)")
    ap.add_argument("--devices", action="store_true", help="Buka panel Perangkat Tertaut lalu tangkap layar")
    ap.add_argument("--timeout", type=int, default=60, help="Batas waktu navigasi (detik)")
    ap.add_argument("--settle-ms", type=int, default=4000, help="Jeda setelah halaman dimuat (ms)")
    ap.add_argument("--require-login", action="store_true", help="Keluar 2 bila sesi belum tertaut")
    ap.add_argument("--json", action="store_true")
    return run(ap.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
