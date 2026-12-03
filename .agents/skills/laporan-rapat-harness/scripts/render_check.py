#!/usr/bin/env python3
"""Uji render brief HTML: error konsol, overflow, tab/filter, target sentuh."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("html")
    ap.add_argument("--screenshots", help="Folder untuk menyimpan PNG")
    ap.add_argument("--width", type=int, default=1440)
    ap.add_argument("--height", type=int, default=1000)
    args = ap.parse_args()

    path = Path(args.html)
    if not path.is_file():
        print(f"❌ HTML tidak ditemukan: {path}", file=sys.stderr)
        return 1

    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:  # noqa: BLE001
        print(f"❌ Playwright tidak tersedia: {exc}", file=sys.stderr)
        return 1

    errors: list[str] = []
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as exc:  # noqa: BLE001
            print(f"❌ Chromium tidak dapat dijalankan: {exc}", file=sys.stderr)
            return 1

        page = browser.new_page(viewport={"width": args.width, "height": args.height})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(path.resolve().as_uri())
        page.wait_for_timeout(500)

        overflow = page.evaluate(
            "document.documentElement.scrollWidth > document.documentElement.clientWidth"
        )
        if overflow:
            errors.append("overflow horizontal pada desktop")

        tabs = page.locator('[role="tab"]')
        for i in range(tabs.count()):
            tab = tabs.nth(i)
            tab.click()
            target = tab.get_attribute("aria-controls")
            if target and not page.is_visible(f"#{target}"):
                errors.append(f"tab {tab.inner_text()!r}: panel {target} tidak tampil")

        chips = page.locator("button.chip")
        if chips.count():
            chips.nth(chips.count() - 1).click()

        targets = page.evaluate("""(() => {
          const out=[];
          document.querySelectorAll('button, summary, a').forEach(el=>{
            const r=el.getBoundingClientRect();
            if(r.width>0 && r.height>0 && (r.height<44 || r.width<44)) out.push(el.tagName);
          });
          return out;
        })()""")
        if targets:
            errors.append(f"{len(targets)} target sentuh < 44px")

        if args.screenshots:
            out = Path(args.screenshots)
            out.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(out / "brief-desktop.png"), full_page=True)
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(250)
            mobile_overflow = page.evaluate(
                "document.documentElement.scrollWidth > document.documentElement.clientWidth"
            )
            if mobile_overflow:
                errors.append("overflow horizontal pada mobile")
            page.screenshot(path=str(out / "brief-mobile.png"), full_page=True)

        print(f"ℹ️  judul: {page.title()}")
        print(f"ℹ️  svg: {page.locator('svg').count()} | tab: {tabs.count()} | chip: {chips.count()}")
        print(f"ℹ️  overflow desktop: {overflow}")
        browser.close()

    if errors:
        for e in errors:
            print(f"❌ {e}")
        return 1
    print("✅ Render valid: tanpa error konsol dan tanpa overflow.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
