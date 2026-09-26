#!/usr/bin/env python3
import asyncio
from playwright.async_api import async_playwright
from core.browser.srikandi.auth_manager import srikandi_auth_manager, SRIKANDI_BASE_URL

async def inspect_bundle():
    async with async_playwright() as p:
        browser, context = await srikandi_auth_manager.create_browser_context(p, profile_id="default", headless=True)
        page = await context.new_page()
        
        # Intercept JS files
        async def on_response(resp):
            if ".js" in resp.url and "srikandi" in resp.url:
                try:
                    txt = await resp.text()
                    if "@secure.s" in txt or "SecureLS" in txt or "secret" in txt.lower():
                        print(f"Found match in {resp.url} (size {len(txt)})")
                        # search index of @secure.s
                        idx = txt.find("@secure.s")
                        if idx != -1:
                            print("Context around @secure.s:")
                            print(txt[max(0, idx-200): min(len(txt), idx+300)])
                except Exception:
                    pass
                    
        page.on("response", on_response)
        await page.goto(f"{SRIKANDI_BASE_URL}/auth/login", wait_until="networkidle")
        await browser.close()

if __name__ == "__main__":
    asyncio.run(inspect_bundle())
