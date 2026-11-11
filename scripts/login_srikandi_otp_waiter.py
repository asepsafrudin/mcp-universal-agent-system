#!/usr/bin/env python3
"""
scripts/login_srikandi_otp_waiter.py — Pre-opens Srikandi, solves CAPTCHA, and waits at OTP screen.
"""
import sys
from pathlib import Path
REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "core" / "mcp-unified"))

import os
import asyncio
import io
import base64
import re
from PIL import Image
import easyocr
import numpy as np
from playwright.async_api import async_playwright

from scripts.load_env import load_env
load_env()
from core.browser.srikandi.auth_manager import srikandi_auth_manager, SRIKANDI_LOGIN_URL

OTP_READY_FLAG = Path("/tmp/srikandi_otp_ready.flag")
OTP_INPUT_FILE = Path("/tmp/srikandi_otp.txt")
OTP_RESULT_FILE = Path("/tmp/srikandi_otp_result.json")

async def run_waiter(profile_id: str = "default", timeout_seconds: int = 180):
    if OTP_READY_FLAG.exists():
        OTP_READY_FLAG.unlink()
    if OTP_INPUT_FILE.exists():
        OTP_INPUT_FILE.unlink()
    if OTP_RESULT_FILE.exists():
        OTP_RESULT_FILE.unlink()

    prof = srikandi_auth_manager.get_profile(profile_id)
    if not prof:
        print(f"❌ Profil {profile_id} tidak ditemukan.")
        return

    reader = easyocr.Reader(["en"], gpu=False)

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-setuid-sandbox", "--disable-gpu"]
        )
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            viewport={"width": 1440, "height": 900}
        )
        page = await context.new_page()

        print("🌐 Membuka halaman login Srikandi...")
        await page.goto(SRIKANDI_LOGIN_URL, wait_until="domcontentloaded", timeout=25000)
        try:
            await page.wait_for_selector('input[name="username"], input[type="text"]', state="visible", timeout=10000)
        except Exception:
            pass

        otp_screen_reached = False
        for attempt in range(1, 4):
            print(f"🔄 Percobaan login ({attempt}/3)...")
            await asyncio.sleep(1)

            # Fill username
            user_inp = page.locator('input[name="username"] >> visible=true').first
            if await user_inp.is_visible(timeout=1000):
                await user_inp.click()
                await user_inp.fill(prof.username)

            # Fill password
            pass_inp = page.locator('input[name="password"] >> visible=true').first
            if await pass_inp.is_visible(timeout=1000):
                await pass_inp.click()
                await pass_inp.fill(prof.password)

            # Extract canvas CAPTCHA
            b64 = await page.evaluate('''() => {
                const canvases = Array.from(document.querySelectorAll("canvas"));
                const canvas = canvases.find(c => c.offsetParent !== null) || canvases[0];
                if (!canvas) return null;
                const tempCanvas = document.createElement("canvas");
                tempCanvas.width = canvas.width;
                tempCanvas.height = canvas.height;
                const ctx = tempCanvas.getContext("2d");
                ctx.fillStyle = "#FFFFFF";
                ctx.fillRect(0, 0, tempCanvas.width, tempCanvas.height);
                ctx.drawImage(canvas, 0, 0);
                return tempCanvas.toDataURL("image/png").split(",")[1];
            }''')

            if b64:
                img_data = base64.b64decode(b64)
                img = Image.open(io.BytesIO(img_data)).convert('RGB')
                res = reader.readtext(
                    np.array(img),
                    detail=0,
                    allowlist='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
                )
                captcha_text = re.sub(r'[^a-zA-Z0-9]', '', "".join(res)).strip()
                print(f"🔤 CAPTCHA terdeteksi: {captcha_text}")
                cap_inp = page.locator('input[placeholder*="Captcha" i] >> visible=true').first
                if await cap_inp.is_visible(timeout=1000):
                    await cap_inp.fill(captcha_text)

            btn = page.locator('button:has-text("Masuk") >> visible=true').first
            if await btn.is_visible(timeout=1000):
                await btn.click()
            else:
                await page.keyboard.press("Enter")

            # Check if OTP screen reached
            otp_inp = page.locator('input[placeholder*="Kode OTP" i], input[name="code"] >> visible=true').first
            try:
                await otp_inp.wait_for(state="visible", timeout=6000)
                otp_screen_reached = True
                print("🎯 Layar input OTP berhasil terbuka dan siap menerima kode!")
                break
            except Exception:
                print(f"⚠️ Belum masuk layar OTP pada percobaan {attempt}, mengulang...")
                if attempt < 3:
                    await page.goto(SRIKANDI_LOGIN_URL, wait_until="domcontentloaded", timeout=25000)

        if not otp_screen_reached:
            print("❌ Gagal mencapai layar OTP setelah 3 percobaan.")
            await browser.close()
            return

        # Write ready flag
        OTP_READY_FLAG.write_text("ready")
        print("⏳ Menunggu kode OTP ditulis ke /tmp/srikandi_otp.txt...")

        start_wait = asyncio.get_event_loop().time()
        otp_code = None
        while (asyncio.get_event_loop().time() - start_wait) < timeout_seconds:
            if OTP_INPUT_FILE.exists():
                code = OTP_INPUT_FILE.read_text().strip()
                if len(code) == 6 and code.isdigit():
                    otp_code = code
                    break
            await asyncio.sleep(0.3)

        if not otp_code:
            print("⌛ Waktu tunggu kode OTP habis.")
            await browser.close()
            return

        print(f"🚀 Menerima kode OTP: {otp_code}, langsung mengisi form...")
        otp_inp = page.locator('input[placeholder*="Kode OTP" i], input[name="code"] >> visible=true').first
        await otp_inp.click()
        await otp_inp.press_sequentially(otp_code, delay=30)

        # Check remember device
        try:
            cb = page.locator('input[type="checkbox"] >> visible=true').first
            if await cb.is_visible(timeout=1000):
                await cb.check()
        except Exception:
            pass

        await asyncio.sleep(0.3)
        lanjut_btn = page.locator('button:has-text("LANJUTKAN") >> visible=true').first
        try:
            await lanjut_btn.click(timeout=3000)
        except Exception:
            await page.evaluate("""() => {
                const btn = Array.from(document.querySelectorAll('button')).find(b => b.innerText.includes('LANJUTKAN') && b.offsetParent !== null);
                if (btn) btn.click();
            }""")

        # Wait for redirect or token
        success = False
        session_file = srikandi_auth_manager.get_session_file(profile_id)
        for _ in range(12):
            await asyncio.sleep(1)
            has_token = await page.evaluate("""() => {
                return !!(localStorage.getItem('@secure.s.access_token') || localStorage.getItem('token') || localStorage.getItem('access_token'));
            }""")
            if "/auth/login" not in page.url or has_token:
                await context.storage_state(path=str(session_file))
                print(f"🎉 LOGIN BERHASIL! Sesi disimpan ke {session_file}")
                success = True
                break

        if not success:
            err = await page.evaluate("""() => {
                const el = document.querySelector('.MuiAlert-message, .error, [role="alert"]');
                return el ? el.innerText : 'Unknown error';
            }""")
            print(f"❌ Verifikasi OTP gagal: {err}")

        await browser.close()
        import json
        OTP_RESULT_FILE.write_text(json.dumps({"success": success, "session_file": str(session_file)}))

if __name__ == "__main__":
    asyncio.run(run_waiter("default"))

