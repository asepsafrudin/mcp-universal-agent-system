#!/usr/bin/env python3
"""Verifikasi READ-ONLY WhatsApp Web: status sesi, perangkat tertaut, tangkapan layar.

Skrip ini **tidak mengirim pesan** dan **tidak mengubah pengaturan akun**. Ia hanya
membuka `web.whatsapp.com` dengan profil browser persisten (disimpan di `storage/`,
bukan direktori source), mengambil tangkapan layar, dan — bila diminta — membuka panel
Perangkat Tertaut untuk dokumentasi audit.

Profil persisten membuat sesi verifikasi bertahan, sehingga tidak perlu memindai QR
berulang kali. Sesi ini adalah perangkat tertaut tersendiri; gunakan hanya untuk
observasi, bukan untuk pengiriman.

Pembersihan sesi: `--logout-self --confirm` me-logout sesi verifier ini saja (di luar
daftar read-only, hanya berjalan dengan konfirmasi eksplisit).

Contoh:
  .venv/bin/python scripts/ops/wa_web_verifier.py --devices
  .venv/bin/python scripts/ops/wa_web_verifier.py --headless --require-login --json
  .venv/bin/python scripts/ops/wa_web_verifier.py --browser firefox
  .venv/bin/python scripts/ops/wa_web_verifier.py --logout-self --confirm
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROFILE_ROOT = ROOT / "storage" / "browser_profiles" / "wa-web"
ARTIFACT_ROOT = ROOT / "storage" / "reports" / "wa-verifier"
WA_URL = "https://web.whatsapp.com/"

# WhatsApp menolak UA yang memuat "HeadlessChrome"; ganti dengan UA Chrome biasa
# saat berjalan tanpa jendela. Mode berjendela (WSLg) tidak memerlukan ini.
HEADLESS_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
UNSUPPORTED_MARKERS = (
    "update chrome",
    "works with google chrome",
    "perbarui chrome",
    "actualiza chrome",
)

# Daftar putih aksi: verifier tidak boleh mengirim atau mengubah apa pun.
READ_ONLY_ACTIONS = frozenset({"navigate", "screenshot", "open-linked-devices"})
# Satu-satunya aksi di luar read-only: logout sesi verifier itu sendiri, dan hanya
# boleh berjalan bila pengguna menyebut --confirm secara eksplisit.
DESTRUCTIVE_ACTIONS = frozenset({"logout-self"})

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
    "[aria-label='Search input textbox']",
    "[contenteditable='true'][data-tab='3']",
)
# Indikator sesi sudah tertaut (muncul di halaman chat WhatsApp Web).
# Frasa "terenkripsi end-to-end" sengaja TIDAK dipakai: kalimat itu juga muncul di
# halaman login sehingga menimbulkan salah klasifikasi.
LOGIN_MARKERS = (
    "obrolan baru",
    "new chat",
    "ketik pesan",
    "type a message",
)
# Indikator halaman login/QR.
LOGIN_PAGE_MARKERS = (
    "pindai kode qr",
    "scan the qr code",
    "pindai untuk login",
    "login dengan nomor telepon",
    "link with phone number",
)
SETTINGS_SELECTORS = (
    "[aria-label='Anda']",
    "[aria-label='Menu']",
    "[data-testid='settings-menu']",
    "[data-icon='settings']",
    "button[aria-label='Settings']",
    "#side [aria-label='Settings']",
)
LINKED_DEVICES_SELECTORS = (
    "text=Perangkat tertaut",
    "div[role='button']:has-text('Perangkat tertaut')",
    "li:has-text('Perangkat tertaut')",
    "[data-testid='linked-devices']",
    "text=Linked devices",
)
ACCOUNT_SELECTORS = (
    "div[role='button']:has-text('Akun')",
    "text=Akun",
    "div[role='button']:has-text('Account')",
    "text=Account",
)
LOGOUT_SELECTORS = (
    "[aria-label='Logout']",
    "text=Logout",
    "[aria-label='Keluar']",
    "text=Keluar",
)
LOGOUT_CONFIRM_SELECTORS = (
    "div[role='dialog'] button:has-text('Logout')",
    "div[role='dialog'] button:has-text('Keluar')",
    "button:has-text('Logout')",
    "button:has-text('Keluar')",
)


def assert_read_only(action: str) -> None:
    """Tolak aksi apa pun di luar daftar baca-saja."""
    if action not in READ_ONLY_ACTIONS:
        raise PermissionError(f"aksi '{action}' ditolak: verifier bersifat read-only")


def assert_confirmed(action: str, confirmed: bool) -> None:
    """Aksi destruktif terdaftar hanya boleh berjalan dengan konfirmasi eksplisit."""
    if action not in DESTRUCTIVE_ACTIONS:
        raise PermissionError(f"aksi '{action}' bukan aksi destruktif terdaftar")
    if not confirmed:
        raise PermissionError(f"aksi '{action}' memerlukan --confirm")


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
        "qr": folder / "qr-verifier.png",
        "devices": folder / "perangkat-tertaut.png",
        "logout": folder / "logout-verifier.png",
        "report": folder / "verifikasi.json",
    }


def classify_state(
    *,
    has_qr: bool,
    has_chat_list: bool,
    unsupported_browser: bool = False,
) -> str:
    """Terjemahkan hasil deteksi menjadi status yang mudah dibaca."""
    if unsupported_browser:
        return "BROWSER_TIDAK_DIDUKUNG"
    if has_qr:
        return "BUTUH_PINDAI"
    if has_chat_list:
        return "TERTAUT"
    return "TIDAK_DIKENALI"


def mask_numbers(text: str) -> str:
    """Samarkan nomor panjang pada log (PDP), mis. 62852…038."""
    return re.sub(r"\b(\+?62|0)(8\d{2})\d+(\d{3})\b", r"\1\2…\3", text)


def looks_unsupported(text: str) -> bool:
    """Deteksi halaman penolakan browser dari WhatsApp Web."""
    lowered = text.lower()
    return any(marker in lowered for marker in UNSUPPORTED_MARKERS)


def looks_logged_in(text: str) -> bool:
    """Deteksi halaman chat (sesi sudah tertaut) dari teks yang tampak."""
    lowered = text.lower()
    return any(marker in lowered for marker in LOGIN_MARKERS)


def looks_login_page(text: str) -> bool:
    """Deteksi halaman login/QR (sesi belum tertaut) dari teks yang tampak."""
    lowered = text.lower()
    return any(marker in lowered for marker in LOGIN_PAGE_MARKERS)


def state_now(page) -> tuple[str, str | None]:
    """Baca status halaman saat ini; mengembalikan (status, selector QR)."""
    qr_selector = _first_visible(page, QR_SELECTORS)
    has_chat = _first_visible(page, CHAT_SELECTORS) is not None
    try:
        body_text = page.inner_text("body")[:4000]
    except Exception:  # noqa: BLE001
        body_text = ""
    state = classify_state(
        has_qr=qr_selector is not None or looks_login_page(body_text),
        has_chat_list=has_chat or looks_logged_in(body_text),
        unsupported_browser=looks_unsupported(body_text),
    )
    return state, qr_selector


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
            viewport={"width": 1280, "height": 1000},
            user_agent=HEADLESS_USER_AGENT if args.headless else None,
            args=launch_args,
        )
        try:
            page = context.pages[0] if context.pages else context.new_page()
            page.goto(WA_URL, wait_until="domcontentloaded", timeout=args.timeout * 1000)
            page.wait_for_timeout(args.settle_ms)

            state, qr_selector = state_now(page)
            report["state"] = state

            assert_read_only("screenshot")
            page.screenshot(path=str(paths["main"]), full_page=False)
            report["screenshot"] = str(paths["main"])

            if state == "BUTUH_PINDAI":
                notes.append("Sesi belum tertaut: pindai QR dari tangkapan layar atau buka browser headed.")
                if qr_selector:
                    try:
                        page.locator(qr_selector).first.screenshot(path=str(paths["qr"]))
                        report["qr"] = str(paths["qr"])
                    except Exception as exc:  # noqa: BLE001
                        notes.append(f"Gagal menangkap elemen QR: {exc}")
            elif state == "BROWSER_TIDAK_DIDUKUNG":
                notes.append(
                    "WhatsApp menolak browser ini. Jalankan tanpa --headless (WSLg) "
                    "atau gunakan --browser firefox."
                )
            elif state == "TIDAK_DIKENALI":
                notes.append("Selector QR/daftar chat tidak ditemukan; periksa tangkapan layar manual.")

            if args.wait_login and state in ("BUTUH_PINDAI", "TIDAK_DIKENALI"):
                tenggat = time.monotonic() + args.wait_login
                while time.monotonic() < tenggat:
                    page.wait_for_timeout(3000)
                    state, qr_selector = state_now(page)
                    if state == "TERTAUT":
                        break
                    if qr_selector:
                        try:
                            page.locator(qr_selector).first.screenshot(path=str(paths["qr"]))
                            report["qr"] = str(paths["qr"])
                        except Exception:  # noqa: BLE001
                            pass
                report["state"] = state
                page.screenshot(path=str(paths["main"]))
                report["screenshot"] = str(paths["main"])
                if state == "TERTAUT":
                    notes.append("Sesi verifier berhasil tertaut selama masa tunggu.")
                else:
                    notes.append("Masa tunggu habis; sesi verifier belum tertaut.")

            if args.logout_self:
                assert_confirmed("logout-self", args.confirm)
                if _first_visible(page, LOGOUT_SELECTORS, timeout_ms=1200) is None:
                    panel = _first_visible(page, SETTINGS_SELECTORS)
                    if panel:
                        page.locator(panel).first.click()
                        page.wait_for_timeout(1500)
                        page.mouse.wheel(0, 700)  # item Logout ada di bawah lipatan panel
                        page.wait_for_timeout(700)
                tombol = _first_visible(page, LOGOUT_SELECTORS)
                if not tombol:
                    notes.append("Tombol Logout tidak ditemukan; sesi tidak diubah.")
                else:
                    target_logout = page.locator(tombol).first
                    try:
                        target_logout.scroll_into_view_if_needed(timeout=4000)
                    except Exception:  # noqa: BLE001
                        pass
                    target_logout.click()
                    page.wait_for_timeout(1800)
                    konfirmasi = _first_visible(page, LOGOUT_CONFIRM_SELECTORS)
                    if konfirmasi:
                        page.locator(konfirmasi).first.click()
                        page.wait_for_timeout(4500)
                    state_setelah, _ = state_now(page)
                    berhasil = state_setelah != "TERTAUT"
                    report["logout_state"] = state_setelah
                    report["logout_berhasil"] = berhasil
                    report["screenshot_logout"] = str(paths["logout"])
                    page.screenshot(path=str(paths["logout"]), full_page=False)
                    notes.append(
                        "Sesi verifier sudah di-logout."
                        if berhasil
                        else "Logout belum terverifikasi; periksa tangkapan layar."
                    )
            elif args.devices:
                if state != "TERTAUT":
                    notes.append("Panel perangkat tertaut dilewati karena sesi belum tertaut.")
                else:
                    assert_read_only("open-linked-devices")
                    try:
                        langkah: list[str] = []
                        menu = _first_visible(page, SETTINGS_SELECTORS)
                        if menu:
                            page.locator(menu).first.click()
                            page.wait_for_timeout(1500)
                            langkah.append("pengaturan")
                        akun = _first_visible(page, ACCOUNT_SELECTORS)
                        if akun:
                            page.locator(akun).first.click()
                            page.wait_for_timeout(1800)
                            langkah.append("akun")
                        target = _first_visible(page, LINKED_DEVICES_SELECTORS)
                        if target:
                            page.locator(target).first.click()
                            page.wait_for_timeout(2500)
                            langkah.append("perangkat-tertaut")
                        page.screenshot(path=str(paths["devices"]), full_page=False)
                        report["screenshot_perangkat"] = str(paths["devices"])
                        report["langkah_panel"] = langkah
                        if len(langkah) < 3:
                            notes.append(
                                "Navigasi panel tidak lengkap ("
                                + " → ".join(langkah)
                                + "); tangkapan layar tetap disimpan untuk peninjauan manual."
                            )
                    except Exception as exc:  # noqa: BLE001
                        notes.append(f"Gagal membuka panel perangkat tertaut: {exc}")
        finally:
            context.close()

    paths["report"].write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    state = str(report["state"])
    print(f"Status: {state}")
    print(f"Layar: {report['screenshot']}")
    if report.get("qr"):
        print(f"QR sesi verifier: {report['qr']}")
    if report["screenshot_perangkat"]:
        print(f"Perangkat tertaut: {report['screenshot_perangkat']}")
    if report.get("screenshot_logout"):
        print(
            f"Logout: {report['screenshot_logout']} | berhasil: {report.get('logout_berhasil')}"
        )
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
    ap.add_argument(
        "--wait-login",
        type=int,
        default=0,
        help="Tahan browser terbuka N detik sambil menunggu QR dipindai",
    )
    ap.add_argument("--require-login", action="store_true", help="Keluar 2 bila sesi belum tertaut")
    ap.add_argument(
        "--logout-self",
        action="store_true",
        help="Logout sesi verifier ini (di luar read-only; wajib disertai --confirm)",
    )
    ap.add_argument("--confirm", action="store_true", help="Konfirmasi eksplisit aksi destruktif")
    ap.add_argument("--json", action="store_true")
    return run(ap.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
