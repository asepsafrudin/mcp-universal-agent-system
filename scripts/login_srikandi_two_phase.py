import asyncio
import logging
import os
import re
import sys
from pathlib import Path

# Add project root to sys.path
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "core" / "mcp-unified"))

# Load environment
try:
    from scripts.load_env import load_env
    load_env()
except Exception:
    pass

from playwright.async_api import async_playwright
from core.browser.srikandi.auth_manager import srikandi_auth_manager, SRIKANDI_BASE_URL, SRIKANDI_LOGIN_URL
from core.browser.captcha_solver import solve_text_captcha

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger("srikandi_two_phase")

READY_FILE = Path("/tmp/srikandi_otp_ready")
CODE_FILE = Path("/tmp/srikandi_otp_code.txt")


async def run_two_phase_login(profile_id: str = "default"):
    # Bersihkan file temporer lama
    if READY_FILE.exists():
        READY_FILE.unlink()
    if CODE_FILE.exists():
        CODE_FILE.unlink()

    profile = srikandi_auth_manager.get_profile(profile_id)
    if not profile or not profile.username or not profile.password:
        logger.error(f"Profil '{profile_id}' tidak valid atau tidak memiliki kredensial.")
        return False

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu",
                "--disable-blink-features=AutomationControlled",
            ]
        )
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            viewport={"width": 1440, "height": 900},
        )
        page = await context.new_page()

        logger.info(f"Membuka halaman login SRIKANDI: {SRIKANDI_LOGIN_URL}")
        await page.goto(SRIKANDI_LOGIN_URL, wait_until="networkidle", timeout=30000)

        # Loop pemecahan CAPTCHA dan submit
        max_attempts = 3
        otp_field_visible = False

        for attempt in range(1, max_attempts + 1):
            logger.info(f"Mencoba proses login & CAPTCHA (Attempt {attempt}/{max_attempts})...")

            # Isi kredensial
            user_input = page.locator('input[placeholder*="Username" i], input[type="text"]:not([placeholder*="Captcha" i]) >> visible=true').first
            pass_input = page.locator('input[type="password"] >> visible=true').first

            await user_input.fill(profile.username)
            await pass_input.fill(profile.password)

            # Ekstrak canvas CAPTCHA
            captcha_input = page.locator('input[placeholder*="Captcha" i] >> visible=true').first
            if await captcha_input.is_visible():
                logger.info("Mengekstrak gambar CAPTCHA dari canvas...")
                b64_data = await page.evaluate('''() => {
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

                if b64_data:
                    captcha_text = solve_text_captcha(b64_data, allowlist="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz")
                    logger.info(f"Hasil EasyOCR CAPTCHA: '{captcha_text}'")
                    if captcha_text:
                        await captcha_input.fill(captcha_text)

            # Submit tombol masuk
            submit_btn = page.locator('button:has-text("Masuk"), button[type="submit"], button:has-text("Login") >> visible=true').first
            if await submit_btn.is_visible():
                await submit_btn.click()
            else:
                await page.keyboard.press("Enter")

            await asyncio.sleep(4)

            # Cek apakah layar OTP sudah muncul
            otp_inp = page.locator('input[placeholder*="Kode OTP" i], input[name="code"] >> visible=true').first
            try:
                if await otp_inp.is_visible(timeout=5000):
                    otp_field_visible = True
                    logger.info("✅ Layar OTP (MFA) berhasil dicapai! Sesi browser tetap aktif...")
                    break
            except Exception:
                pass

            # Cek jika langsung login berhasil tanpa OTP
            has_token = await page.evaluate("""() => {
                return !!(localStorage.getItem('@secure.s.access_token') || localStorage.getItem('token') || localStorage.getItem('access_token'));
            }""")
            if "/auth/login" not in page.url or has_token:
                session_file = srikandi_auth_manager.get_session_file(profile_id)
                await context.storage_state(path=str(session_file))
                logger.info(f"✅ Login langsung berhasil tanpa OTP. Sesi disimpan di: {session_file}")
                await browser.close()
                return True

            logger.warning(f"Percobaan {attempt} belum berhasil membuka form OTP. Mengulang...")
            await page.reload(wait_until="networkidle")
            await asyncio.sleep(2)

        if not otp_field_visible:
            logger.error("❌ Gagal mencapai form OTP setelah 3 percobaan.")
            await browser.close()
            return False

        # Tulis sinyal bahwa form OTP sudah siap & standby
        READY_FILE.write_text("READY")
        print("\n" + "=" * 60)
        print(">>> READY_FOR_OTP <<<")
        print("Sesi browser sedang standby di form OTP. Menunggu kode OTP...")
        print("=" * 60 + "\n", flush=True)

        # Polling menunggu kode OTP di file CODE_FILE (Maksimal 5 menit)
        otp_code = None
        for _ in range(600):  # 600 * 0.5 detik = 300 detik (5 menit)
            if CODE_FILE.exists():
                content = CODE_FILE.read_text().strip()
                if content:
                    otp_code = content
                    break
            await asyncio.sleep(0.5)

        if not otp_code:
            logger.error("❌ Timeout: Tidak menerima kode OTP dalam waktu yang ditentukan.")
            if READY_FILE.exists():
                READY_FILE.unlink()
            await browser.close()
            return False

        logger.info(f"Menerima kode OTP: {otp_code}. Mengisi form secara instan...")
        otp_inp = page.locator('input[placeholder*="Kode OTP" i], input[name="code"] >> visible=true').first
        await otp_inp.click()
        await otp_inp.press_sequentially(otp_code, delay=30)

        # Centang checkbox Ingat perangkat ini
        try:
            cb = page.locator('input[type="checkbox"] >> visible=true').first
            if await cb.is_visible(timeout=1000):
                await cb.check()
        except Exception:
            pass

        await asyncio.sleep(0.5)

        # Klik tombol Lanjutkan / Masuk
        lanjut_btn = page.locator('button:has-text("LANJUTKAN"), button:has-text("Lanjutkan"), button:has-text("Masuk") >> visible=true').first
        try:
            await lanjut_btn.click(timeout=3000)
        except Exception:
            await page.keyboard.press("Enter")

        # Tunggu redirect keluar dari /auth/login menuju /beranda atau dashboard
        logger.info("Menunggu verifikasi OTP dari server SRIKANDI...")
        login_success = False
        for i in range(20):
            await asyncio.sleep(1)
            current_url = page.url
            if "/auth/login" not in current_url:
                login_success = True
                logger.info(f"Berhasil dialihkan ke: {current_url}")
                break

        if login_success:
            # Tunggu SPA selesai memuat state dan menyimpan access token baru
            await asyncio.sleep(3)
            session_file = srikandi_auth_manager.get_session_file(profile_id)
            await context.storage_state(path=str(session_file))
            logger.info(f"🎉 Login BERHASIL dengan OTP! Sesi disimpan di: {session_file}")
            print(f"SUCCESS:{session_file}", flush=True)
            res = True
        else:
            otp_err = await page.evaluate("""() => {
                const el = document.querySelector('.MuiAlert-message, .error, [role="alert"]');
                return el ? el.innerText : '';
            }""")
            logger.error(f"❌ Verifikasi OTP gagal: {otp_err or 'Redirect timeout (masih di /auth/login)'}")
            print(f"FAILED:{otp_err or 'Timeout'}", flush=True)
            res = False

        if READY_FILE.exists():
            READY_FILE.unlink()
        if CODE_FILE.exists():
            CODE_FILE.unlink()

        await browser.close()
        return res


if __name__ == "__main__":
    profile = sys.argv[1] if len(sys.argv) > 1 else "default"
    success = asyncio.run(run_two_phase_login(profile))
    sys.exit(0 if success else 1)
