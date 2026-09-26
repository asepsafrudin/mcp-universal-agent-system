#!/usr/bin/env python3
import os
import sys
import json
import asyncio
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "core" / "mcp-unified"))

from playwright.async_api import async_playwright
from core.browser.srikandi.auth_manager import srikandi_auth_manager, SRIKANDI_BASE_URL

async def debug_network():
    profile_id = "default"
    session_file = srikandi_auth_manager.get_session_file(profile_id)
    
    async with async_playwright() as p:
        browser, context = await srikandi_auth_manager.create_browser_context(
            p, profile_id=profile_id, headless=True
        )
        page = await context.new_page()
        
        async def on_request(req):
            if "api" in req.url or "auth" in req.url or "user" in req.url:
                print(f"[REQ] {req.method} {req.url}")
                # print headers preview
                headers = req.headers
                if "authorization" in headers:
                    print(f"      Auth header present (len: {len(headers['authorization'])})")
                else:
                    print("      NO auth header!")
                    
        async def on_response(resp):
            if "api" in resp.url or "auth" in resp.url or "user" in resp.url:
                print(f"[RESP] {resp.status} {resp.url}")
                try:
                    text = await resp.text()
                    print(f"       Body: {text[:200]}")
                except Exception:
                    pass

        page.on("request", on_request)
        page.on("response", on_response)
        page.on("console", lambda m: print(f"[CONSOLE {m.type.upper()}] {m.text}"))

        print("Navigating to https://srikandi.arsip.go.id/beranda ...")
        await page.goto(f"{SRIKANDI_BASE_URL}/beranda", wait_until="domcontentloaded", timeout=25000)
        await asyncio.sleep(5)
        print(f"Final URL: {page.url}")
        
        await context.close()
        await browser.close()

if __name__ == "__main__":
    asyncio.run(debug_network())
