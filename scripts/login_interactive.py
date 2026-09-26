#!/usr/bin/env python3
import sys
import os
import asyncio
import json
from pathlib import Path

sys.path.insert(0, '/home/aseps/MCP')
sys.path.insert(0, '/home/aseps/MCP/core/mcp-unified')

try:
    from scripts.load_env import load_env
    load_env()
except Exception:
    pass

from playwright.async_api import async_playwright
from core.browser.srikandi.auth_manager import srikandi_auth_manager, SRIKANDI_BASE_URL, SRIKANDI_LOGIN_URL

async def main():
    profile = srikandi_auth_manager.get_profile('default')
    sess_file = srikandi_auth_manager.get_session_file('default')
    
    print("\n" + "="*65)
    print("🔑 MEMBUKA BROWSER SRIKANDI UNTUK LOGIN & REFRESH TOKEN")
    print("="*65)
    print("1. Jendela browser Chromium akan terbuka di layar.")
    print("2. Silakan login / masukkan OTP.")
    print("3. Begitu masuk ke Beranda, sesi akan otomatis disimpan.")
    print("="*65 + "\n", flush=True)

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=False,
            args=[
                '--no-sandbox',
                '--disable-setuid-sandbox',
                '--disable-blink-features=AutomationControlled',
                '--disable-dev-shm-usage',
            ],
            ignore_default_args=['--enable-automation']
        )
        context = await browser.new_context(
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
            viewport={'width': 1440, 'height': 900}
        )
        
        # Anti-bot stealth
        await context.add_init_script('''() => {
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            window.navigator.chrome = { runtime: {} };
        }''')
        
        page = await context.new_page()
        await page.goto(SRIKANDI_LOGIN_URL, wait_until='domcontentloaded')
        
        # Pre-fill credentials if available
        if profile and profile.username:
            try:
                await page.locator('input[type="text"]').first.fill(profile.username)
            except Exception:
                pass
        if profile and profile.password:
            try:
                await page.locator('input[type="password"]').first.fill(profile.password)
            except Exception:
                pass
                
        print("⏳ Menunggu Anda menyelesaikan login di browser (Timeout: 5 menit)...", flush=True)
        
        start_time = asyncio.get_event_loop().time()
        logged_in = False
        while (asyncio.get_event_loop().time() - start_time) < 300:
            await asyncio.sleep(2)
            cur_url = page.url
            
            has_token = await page.evaluate('''() => {
                const t = localStorage.getItem('@secure.s.access_token') || localStorage.getItem('token');
                const u = localStorage.getItem('@secure.s.users');
                return Boolean((t && t.length > 20) || (u && u.length > 20));
            }''')
            
            is_dashboard = "/auth/" not in cur_url and ("/beranda" in cur_url or "/dashboard" in cur_url or "/pembuatan-naskah" in cur_url or "/surat" in cur_url)
            
            if has_token and is_dashboard:
                print(f"\n🎉 LOGIN BERHASIL! URL: {cur_url}", flush=True)
                print("💾 Menyimpan session state baru...", flush=True)
                await asyncio.sleep(3)
                
                # Save storage state
                await context.storage_state(path=str(sess_file))
                
                # Capture extra localStorage & sessionStorage
                extra = await page.evaluate('''() => {
                    const ss = {};
                    for (let i = 0; i < sessionStorage.length; i++) {
                        const k = sessionStorage.key(i);
                        if (k) ss[k] = sessionStorage.getItem(k);
                    }
                    const ls = {};
                    for (let i = 0; i < localStorage.length; i++) {
                        const k = localStorage.key(i);
                        if (k) ls[k] = localStorage.getItem(k);
                    }
                    return { sessionStorage: ss, raw_localStorage: ls };
                }''')
                
                try:
                    with open(sess_file, "r") as sf:
                        s_data = json.load(sf)
                    s_data.update(extra)
                    with open(sess_file, "w") as sf:
                        json.dump(s_data, sf, indent=2)
                except Exception:
                    pass
                    
                print(f"✅ Sesi baru tersimpan di: {sess_file}", flush=True)
                logged_in = True
                break
                
        if not logged_in:
            print("⚠️ Timeout: Login belum diselesaikan.", flush=True)
            
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
