"""Adapter CLI Harness v2 untuk aplikasi web CAKRA Kemendagri.

Mendukung dua mode autentikasi browser sesuai kesepakatan:
1. Playwright `storageState` di `storage/admin_data/cakra_sessions/<profile>.json`
   (di-seed lewat login manual pengguna).
2. Chrome DevTools Protocol (`--cdp-url`, khusus loopback localhost/127.0.0.1).

Seluruh teks yang diekstrak dari DOM dibungkus sebagai data pasif anti-prompt-injection.
Aksi mutasi (`upload_spt_tim`, `draft_manual_indikator`, `draft_pengukuran_kinerja`)
selalu default `--dry-run` dan membutuhkan `--apply --confirm-hitl`.
"""
from __future__ import annotations

import os
import re
import urllib.error
import urllib.request
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncIterator, Dict, Optional
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parents[2]
CAKRA_BASE_URL = "https://cakra.kemendagri.go.id"
DEFAULT_SESSION_DIR = REPO_ROOT / "storage/admin_data/cakra_sessions"
DEFAULT_SCREENSHOT_DIR = REPO_ROOT / "storage/reports/cli_anything/cakra"

CASCADING_ROUTES: Dict[str, str] = {
    "iku": "/cascading/iku",
    "ikp": "/cascading/ikp",
    "ikk": "/cascading/ikk",
    "tim_kerja": "/cascading/tim-kerja",
    "indikator_ka_tim": "/cascading/tim-kerja",
    "matriks_kinerja": "/cascading/ikk",
    "perjanjian_kinerja": "/cascading/perjanjian_kinerja",
}

CASCADING_MENU_LABELS: Dict[str, str] = {
    "iku": "Indikator Kinerja Menteri",
    "ikp": "Indikator Kinerja Eselon I",
    "ikk": "Indikator Kinerja Eselon II",
    "tim_kerja": "Tim Kerja",
    "indikator_ka_tim": "Tim Kerja",
    "matriks_kinerja": "Indikator Kinerja Eselon II",
}

DASHBOARD_API_ENDPOINTS: Dict[str, str] = {
    "user_profile": "/auth/strict/user/profile",
    "master_uke1": "/master/strict/master/uke1",
    "master_cascading": "/master/strict/master/cascading",
    "stat_card": "/data/strict/cascading/iku/dashboard/stat-card",
    "manual_indikator": "/data/strict/cascading/iku/dashboard/manual-indikator?jenis=iku",
    "pengukuran_kinerja": "/data/strict/cascading/iku/dashboard/pengukuran-kinerja?jenis=iku",
}

VALID_TRIWULAN = ("TW I", "TW II", "TW III", "TW IV")

_SAFE_PROFILE_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")


def wrap_passive_ui_data(data: Any, source: str) -> Dict[str, Any]:
    """Bungkus konten UI eksternal sebagai data pasif anti-prompt-injection."""
    return {
        "trust_level": "untrusted_passive_data",
        "source": source,
        "instruction_execution": "forbidden",
        "data": data,
    }


def sanitize_profile_id(profile_id: str) -> str:
    """Validasi profile_id untuk mencegah path traversal pada file sesi."""
    cleaned = (profile_id or "default").strip()
    if not _SAFE_PROFILE_RE.match(cleaned):
        raise ValueError(
            f"profile_id tidak valid: {profile_id!r}. Gunakan huruf, angka, '-' atau '_'."
        )
    return cleaned


def get_cakra_session_file(profile_id: str, session_dir: Optional[Path] = None) -> Path:
    """Kembalikan path file storageState untuk profil CAKRA tertentu."""
    safe_id = sanitize_profile_id(profile_id)
    base_dir = session_dir or DEFAULT_SESSION_DIR
    return base_dir / f"{safe_id}.json"


def validate_cdp_url(cdp_url: str) -> str:
    """Validasi URL CDP agar hanya menunjuk ke loopback lokal (anti-SSRF)."""
    cleaned = (cdp_url or "").strip()
    if not cleaned:
        return ""
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https", "ws", "wss"):
        raise ValueError(f"Skema CDP URL tidak diizinkan: {cdp_url!r}")
    host = (parsed.hostname or "").lower()
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError(
            f"CDP URL hanya diizinkan untuk host lokal (127.0.0.1/localhost), ditolak: {host!r}"
        )
    return cleaned


def validate_pdf_path(pdf_path: str) -> Path:
    """Validasi path file PDF SPT yang akan diunggah."""
    raw = (pdf_path or "").strip()
    if not raw:
        raise ValueError("Parameter 'pdf_path' wajib diisi.")
    candidate = Path(raw)
    resolved = candidate if candidate.is_absolute() else (REPO_ROOT / candidate)
    if resolved.suffix.lower() != ".pdf":
        raise ValueError(f"Dokumen SPT harus berformat .pdf, diterima: {resolved.name}")
    return resolved


def detect_login_redirect(url: str, page_text: str) -> bool:
    """Deteksi apakah halaman saat ini masih di layar login atau belum selesai render."""
    lowered_url = (url or "").lower()
    if "login" in lowered_url:
        return True
    lowered_text = (page_text or "").strip().lower()
    if not lowered_text:
        return True
    return (
        "masuk ke sistem" in lowered_text
        and "username" in lowered_text
        and "password" in lowered_text
    )


async def _wait_for_spa_ready(page: Any, timeout_ms: int = 15000) -> None:
    """Tunggu hingga SPA CAKRA merender teks DOM (menghindari race setelah domcontentloaded)."""
    try:
        await page.wait_for_function(
            "() => Boolean(document.body && document.body.innerText && document.body.innerText.trim().length > 0)",
            timeout=timeout_ms,
        )
    except Exception:  # noqa: BLE001
        pass


def _probe_http(url: str, timeout: float = 4.0) -> Dict[str, Any]:
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return {"reachable": True, "http_status": resp.status, "final_url": resp.geturl()}
    except urllib.error.HTTPError as exc:
        return {"reachable": True, "http_status": exc.code, "error": str(exc)}
    except Exception as exc:  # noqa: BLE001
        return {"reachable": False, "http_status": 0, "error": str(exc)}


def _load_playwright_async():
    try:
        from playwright.async_api import async_playwright  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "Playwright belum tersedia pada interpreter Python ini. "
            "Jalankan menggunakan '.venv/bin/python scripts/ops/cli_anything.py cakra ...'."
        ) from exc
    return async_playwright


@asynccontextmanager
async def _open_cakra_page(
    *,
    profile_id: str,
    cdp_url: str = "",
    session_dir: Optional[Path] = None,
    timeout_ms: int = 30000,
) -> AsyncIterator[tuple[Any, Any, str]]:
    """Buka halaman CAKRA via CDP lokal atau Playwright storageState."""
    async_playwright = _load_playwright_async()
    safe_cdp = validate_cdp_url(cdp_url)
    session_file = get_cakra_session_file(profile_id, session_dir=session_dir)

    async with async_playwright() as p:
        if safe_cdp:
            browser = await p.chromium.connect_over_cdp(safe_cdp)
            contexts = browser.contexts
            context = contexts[0] if contexts else await browser.new_context()
            page = None
            for existing in context.pages:
                if existing.url.startswith(CAKRA_BASE_URL):
                    page = existing
                    break
            created_page = False
            if page is None:
                page = await context.new_page()
                created_page = True
                await page.goto(CAKRA_BASE_URL, wait_until="domcontentloaded", timeout=timeout_ms)
                await _wait_for_spa_ready(page, timeout_ms=min(timeout_ms, 15000))
            try:
                yield context, page, "cdp"
            finally:
                if created_page:
                    await page.close()
        else:
            if not session_file.is_file():
                raise FileNotFoundError(
                    f"Sesi CAKRA untuk profil '{profile_id}' belum tersedia di {session_file}. "
                    "Jalankan 'cakra seed_session' atau gunakan '--cdp-url http://127.0.0.1:9222'."
                )
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(storage_state=str(session_file))
            page = await context.new_page()
            try:
                await page.goto(CAKRA_BASE_URL, wait_until="domcontentloaded", timeout=timeout_ms)
                await _wait_for_spa_ready(page, timeout_ms=min(timeout_ms, 15000))
                yield context, page, "storage_state"
            finally:
                await browser.close()


async def _extract_dashboard_snapshot(page: Any) -> Dict[str, Any]:
    """Ekstrak ringkasan teks, metrik kartu, dan menu sidebar dari Dashboard CAKRA."""
    return await page.evaluate(
        """() => {
            const title = document.title || '';
            const url = window.location.href || '';
            const bodyText = (document.body && document.body.innerText) ? document.body.innerText : '';
            const links = Array.from(document.querySelectorAll('a, button'))
                .map(el => ({
                    text: (el.innerText || '').trim(),
                    href: el.getAttribute('href') || ''
                }))
                .filter(item => item.text.length > 0)
                .slice(0, 60);
            const headings = Array.from(document.querySelectorAll('h1, h2, h3, h4, .card-title, .info-box-text, .info-box-number'))
                .map(el => (el.innerText || '').trim())
                .filter(Boolean)
                .slice(0, 40);
            return { title, url, headings, links, body_excerpt: bodyText.slice(0, 3000) };
        }"""
    )


async def _extract_table_snapshot(page: Any, limit: int = 50) -> Dict[str, Any]:
    """Ekstrak tabel HTML aktif di halaman CAKRA ke struktur headers + rows."""
    return await page.evaluate(
        """(maxRows) => {
            const tables = Array.from(document.querySelectorAll('table'));
            if (tables.length === 0) {
                const bodyText = (document.body && document.body.innerText) ? document.body.innerText : '';
                return { table_count: 0, headers: [], rows: [], body_excerpt: bodyText.slice(0, 2000) };
            }
            const table = tables[0];
            const headers = Array.from(table.querySelectorAll('thead th'))
                .map(th => (th.innerText || '').trim());
            const bodyRows = Array.from(table.querySelectorAll('tbody tr')).slice(0, maxRows);
            const rows = bodyRows.map(tr =>
                Array.from(tr.querySelectorAll('td')).map(td => (td.innerText || '').trim())
            );
            return {
                table_count: tables.length,
                headers,
                row_count_returned: rows.length,
                rows
            };
        }""",
        max(1, min(limit, 200)),
    )


async def _fetch_dashboard_apis(page: Any, tahun: str = "", id_uke1: str = "") -> Dict[str, Any]:
    """Ambil data JSON terstruktur dari endpoint dashboard & master CAKRA via sesi browser aktif."""
    endpoints = dict(DASHBOARD_API_ENDPOINTS)
    year_val = (tahun or str(datetime.now(timezone.utc).year)).strip()
    if year_val.isdigit():
        endpoints["penilaian_menteri"] = f"/data/strict/cascading/iku/dashboard/penilaian-kinerja-menteri?tahun={year_val}"
        endpoints["penilaian_menteri_detail"] = (
            f"/data/strict/cascading/iku/dashboard/penilaian-kinerja-menteri-detail?tahun={year_val}"
        )
        endpoints["penilaian_uke1"] = f"/data/strict/cascading/iku/dashboard/penilaian-kinerja-uke1?tahun={year_val}"
        if (id_uke1 or "").strip().isdigit():
            uid = id_uke1.strip()
            endpoints["master_uke2"] = f"/master/strict/master/uke2/{uid}"
            endpoints["penilaian_uke1_detail"] = (
                f"/data/strict/cascading/iku/dashboard/penilaian-kinerja-uke1-detail?tahun={year_val}&id_uke1={uid}"
            )
    return await page.evaluate(
        """async (endpoints) => {
            const match = document.cookie.match(/(?:^|;\\s*)X-APP-PU-TK=([^;]+)/);
            const tk = match ? decodeURIComponent(match[1]) : '';
            const headers = tk ? { Authorization: 'Bearer ' + tk } : {};
            const results = {};
            for (const [key, path] of Object.entries(endpoints)) {
                try {
                    const resp = await fetch(path, { headers, credentials: 'include' });
                    if (resp.ok) {
                        results[key] = await resp.json();
                    } else {
                        results[key] = { _http_status: resp.status };
                    }
                } catch (err) {
                    results[key] = { _error: String(err) };
                }
            }
            return results;
        }""",
        endpoints,
    )


async def _navigate_cakra_route(page: Any, route: str, timeout_ms: int) -> None:
    """Navigasi langsung ke route CAKRA dan tunggu SPA selesai render."""
    target = CAKRA_BASE_URL.rstrip("/") + "/" + route.lstrip("/")
    await page.goto(target, wait_until="domcontentloaded", timeout=timeout_ms)
    await _wait_for_spa_ready(page, timeout_ms=min(timeout_ms, 15000))


async def _select_combobox_by_hint(page: Any, hint: str, value: str, timeout_ms: int) -> bool:
    """Pilih nilai pada React combobox berdasarkan deskripsi/placeholder jika ditemukan."""
    if not value:
        return False
    combo = page.get_by_role("combobox", name=re.compile(re.escape(hint), re.IGNORECASE)).first
    if await combo.count() == 0:
        combo = page.locator(f'[role="combobox"][aria-description*="{hint}" i]').first
    if await combo.count() == 0:
        return False
    await combo.click(timeout=timeout_ms)
    await page.keyboard.type(value, delay=30)
    await page.wait_for_timeout(450)
    option = page.get_by_role("option", name=re.compile(re.escape(value), re.IGNORECASE)).first
    if await option.count() > 0:
        await option.click(timeout=timeout_ms)
    else:
        await page.keyboard.press("Enter")
    return True


async def _select_unit_and_show(
    page: Any,
    unit_kerja: str,
    timeout_ms: int,
    *,
    uke2: str = "",
    tahun: str = "",
    triwulan: str = "",
) -> bool:
    """Pilih dropdown UKE1/Unit Kerja (wajib), UKE2, Tahun, Triwulan lalu klik Tampilkan.

    Mengembalikan True jika filter UKE1/unit dipilih dan tombol Tampilkan diklik.
    Pada halaman /cascading/*, menekan Tampilkan tanpa memilih UKE1 memicu HTTP 500.
    """
    if not unit_kerja:
        return False

    selected = False
    selects = page.locator("select")
    count = await selects.count()
    for idx in range(count):
        sel = selects.nth(idx)
        options = await sel.locator("option").all_inner_texts()
        matched = next((opt for opt in options if unit_kerja.lower() in opt.lower()), None)
        if matched:
            await sel.select_option(label=matched)
            selected = True
            break

    if not selected:
        selected = await _select_combobox_by_hint(page, "uke1", unit_kerja, timeout_ms)
        if not selected:
            combobox = page.get_by_role("combobox").first
            if await combobox.count() > 0:
                await combobox.click(timeout=timeout_ms)
                await page.keyboard.type(unit_kerja, delay=30)
                await page.wait_for_timeout(500)
                option = page.get_by_role("option", name=re.compile(re.escape(unit_kerja), re.IGNORECASE)).first
                if await option.count() > 0:
                    await option.click(timeout=timeout_ms)
                else:
                    await page.keyboard.press("Enter")
                selected = True

    if selected:
        if uke2:
            await _select_combobox_by_hint(page, "uke2", uke2, timeout_ms)
        if tahun:
            await _select_combobox_by_hint(page, "tahun", tahun, timeout_ms)
        if triwulan and triwulan.upper() in VALID_TRIWULAN:
            tw_btn = page.get_by_role("button", name=re.compile(rf"^{re.escape(triwulan)}$", re.IGNORECASE)).first
            if await tw_btn.count() > 0:
                await tw_btn.click(timeout=timeout_ms)
        tampilkan_btn = page.get_by_role("button", name=re.compile(r"tampilkan", re.IGNORECASE))
        if await tampilkan_btn.count() > 0:
            await tampilkan_btn.first.click(timeout=timeout_ms)
            await page.wait_for_timeout(1200)
    return selected


async def cakra_status(
    app_cfg: Dict[str, Any],
    *,
    profile_id: str = "default",
    cdp_url: str = "",
    check_live: bool = False,
) -> Dict[str, Any]:
    """Periksa kesiapan sesi storageState, endpoint CDP lokal, dan status live CAKRA."""
    session_dir_cfg = app_cfg.get("session_dir")
    session_dir = (REPO_ROOT / session_dir_cfg) if session_dir_cfg else DEFAULT_SESSION_DIR
    session_file = get_cakra_session_file(profile_id, session_dir=session_dir)
    safe_cdp = validate_cdp_url(cdp_url)

    info: Dict[str, Any] = {
        "profile_id": sanitize_profile_id(profile_id),
        "session_file": str(session_file),
        "session_file_exists": session_file.is_file(),
        "cdp_url": safe_cdp or None,
    }
    if session_file.is_file():
        stat = session_file.stat()
        info["session_size_bytes"] = stat.st_size
        info["session_modified_at"] = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat()

    if safe_cdp:
        cdp_probe = _probe_http(safe_cdp.rstrip("/") + "/json/version", timeout=2.5)
        info["cdp_probe"] = cdp_probe

    if check_live:
        info["http_probe"] = _probe_http(CAKRA_BASE_URL, timeout=5.0)
        if safe_cdp or session_file.is_file():
            try:
                async with _open_cakra_page(
                    profile_id=profile_id,
                    cdp_url=safe_cdp,
                    session_dir=session_dir,
                ) as (_, page, auth_mode):
                    body_text = await page.inner_text("body")
                    is_login = detect_login_redirect(page.url, body_text)
                    info["live_session"] = {
                        "auth_mode": auth_mode,
                        "current_url": page.url,
                        "authenticated": not is_login,
                    }
            except Exception as exc:  # noqa: BLE001
                info["live_session"] = {"authenticated": False, "error": str(exc)}

    return {"success": True, "app": "cakra", "action": "status", "data": wrap_passive_ui_data(info, "cakra.status")}


async def cakra_seed_session(
    app_cfg: Dict[str, Any],
    *,
    profile_id: str = "default",
    cdp_url: str = "",
    timeout_seconds: int = 180,
) -> Dict[str, Any]:
    """Simpan sesi login CAKRA ke storageState dari CDP aktif atau browser interaktif."""
    async_playwright = _load_playwright_async()
    session_dir_cfg = app_cfg.get("session_dir")
    session_dir = (REPO_ROOT / session_dir_cfg) if session_dir_cfg else DEFAULT_SESSION_DIR
    session_file = get_cakra_session_file(profile_id, session_dir=session_dir)
    session_file.parent.mkdir(parents=True, exist_ok=True)
    safe_cdp = validate_cdp_url(cdp_url)

    async with async_playwright() as p:
        if safe_cdp:
            browser = await p.chromium.connect_over_cdp(safe_cdp)
            contexts = browser.contexts
            if not contexts:
                return {"success": False, "error": "cdp_no_context", "message": "Tidak ada context browser aktif pada CDP."}
            context = contexts[0]
            tmp_file = session_file.with_suffix(".json.tmp")
            await context.storage_state(path=str(tmp_file))
            os.replace(tmp_file, session_file)
            return {
                "success": True,
                "app": "cakra",
                "action": "seed_session",
                "mode": "cdp",
                "session_file": str(session_file),
            }

        if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
            return {
                "success": False,
                "error": "no_display_for_interactive_login",
                "message": (
                    "Lingkungan headless tanpa DISPLAY. Buka Chrome di mesin lokal dengan "
                    "'--remote-debugging-port=9222', login manual ke https://cakra.kemendagri.go.id/, "
                    "lalu jalankan 'cakra seed_session --cdp-url http://127.0.0.1:9222'."
                ),
            }

        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()
        try:
            await page.goto(CAKRA_BASE_URL, wait_until="domcontentloaded", timeout=30000)
            await _wait_for_spa_ready(page, timeout_ms=15000)
            deadline = datetime.now(timezone.utc).timestamp() + max(30, timeout_seconds)
            authenticated = False
            while datetime.now(timezone.utc).timestamp() < deadline:
                body_text = await page.inner_text("body")
                if not detect_login_redirect(page.url, body_text):
                    await page.wait_for_timeout(1000)
                    body_text_confirm = await page.inner_text("body")
                    if not detect_login_redirect(page.url, body_text_confirm):
                        authenticated = True
                        break
                await page.wait_for_timeout(1500)
            if not authenticated:
                return {
                    "success": False,
                    "error": "login_timeout",
                    "message": "Batas waktu login manual habis sebelum sesi terautentikasi terdeteksi.",
                }
            tmp_file = session_file.with_suffix(".json.tmp")
            await context.storage_state(path=str(tmp_file))
            os.replace(tmp_file, session_file)
            return {
                "success": True,
                "app": "cakra",
                "action": "seed_session",
                "mode": "interactive_browser",
                "session_file": str(session_file),
            }
        finally:
            await browser.close()


async def cakra_inspect(
    app_cfg: Dict[str, Any],
    action: str,
    *,
    profile_id: str = "default",
    cdp_url: str = "",
    submenu: str = "",
    unit_kerja: str = "",
    uke2: str = "",
    tahun: str = "",
    triwulan: str = "",
    limit: int = 50,
) -> Dict[str, Any]:
    """Jalankan inspeksi read-only pada Dashboard, Cascading Kinerja, atau Pengukuran Kinerja."""
    session_dir_cfg = app_cfg.get("session_dir")
    session_dir = (REPO_ROOT / session_dir_cfg) if session_dir_cfg else DEFAULT_SESSION_DIR
    nav_ms = int((app_cfg.get("timeouts_seconds") or {}).get("navigation", 30)) * 1000
    act_ms = int((app_cfg.get("timeouts_seconds") or {}).get("action", 15)) * 1000

    try:
        async with _open_cakra_page(
            profile_id=profile_id,
            cdp_url=cdp_url,
            session_dir=session_dir,
            timeout_ms=nav_ms,
        ) as (_, page, auth_mode):
            body_text = await page.inner_text("body")
            if detect_login_redirect(page.url, body_text):
                return {
                    "success": False,
                    "error": "session_not_authenticated",
                    "current_url": page.url,
                    "message": (
                        "Sesi CAKRA belum login atau sudah kedaluwarsa. "
                        "Login manual oleh pengguna diperlukan (seed_session atau --cdp-url)."
                    ),
                }

            if action == "inspect_dashboard":
                snap = await _extract_dashboard_snapshot(page)
                snap["auth_mode"] = auth_mode
                snap["api_data"] = await _fetch_dashboard_apis(page, tahun=tahun, id_uke1=unit_kerja)
                return {
                    "success": True,
                    "app": "cakra",
                    "action": action,
                    "data": wrap_passive_ui_data(snap, "cakra.inspect_dashboard"),
                }

            if action == "inspect_cascading":
                sub_key = (submenu or "").strip().lower()
                if sub_key not in CASCADING_ROUTES:
                    raise ValueError(
                        f"Submenu cascading tidak dikenal: {submenu!r}. "
                        f"Pilihan: {sorted(CASCADING_ROUTES)}"
                    )
                await _navigate_cakra_route(page, CASCADING_ROUTES[sub_key], nav_ms)
                filtered = await _select_unit_and_show(
                    page, unit_kerja, act_ms, uke2=uke2, tahun=tahun, triwulan=triwulan
                )
                table_data = await _extract_table_snapshot(page, limit=limit)
                return {
                    "success": True,
                    "app": "cakra",
                    "action": action,
                    "submenu": sub_key,
                    "route": CASCADING_ROUTES[sub_key],
                    "unit_kerja": unit_kerja,
                    "uke2": uke2,
                    "tahun": tahun,
                    "filter_applied": filtered,
                    "data": wrap_passive_ui_data(table_data, f"cakra.inspect_cascading:{sub_key}"),
                }

            if action == "inspect_pengukuran":
                route = CASCADING_ROUTES["perjanjian_kinerja"]
                await _navigate_cakra_route(page, route, nav_ms)
                filtered = await _select_unit_and_show(
                    page, unit_kerja, act_ms, uke2=uke2, tahun=tahun, triwulan=triwulan
                )
                table_data = await _extract_table_snapshot(page, limit=limit)
                return {
                    "success": True,
                    "app": "cakra",
                    "action": action,
                    "route": route,
                    "unit_kerja": unit_kerja,
                    "uke2": uke2,
                    "tahun": tahun,
                    "triwulan": triwulan,
                    "filter_applied": filtered,
                    "data": wrap_passive_ui_data(table_data, "cakra.inspect_pengukuran"),
                }

            raise ValueError(f"Aksi inspeksi CAKRA tidak dikenal: {action}")
    except FileNotFoundError as exc:
        return {"success": False, "error": "session_not_found", "message": str(exc)}


def validate_cakra_mutating_payload(action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Validasi payload dan prasyarat bisnis CAKRA sebelum dry-run/apply."""
    if action == "upload_spt_tim":
        tim_kerja = str(payload.get("tim_kerja") or "").strip()
        if not tim_kerja:
            raise ValueError("Payload 'tim_kerja' wajib diisi untuk upload_spt_tim.")
        pdf_resolved = validate_pdf_path(str(payload.get("pdf_path") or ""))
        return {
            "tim_kerja": tim_kerja,
            "unit_kerja": str(payload.get("unit_kerja") or "").strip(),
            "pdf_path": str(pdf_resolved),
            "pdf_exists": pdf_resolved.is_file(),
        }

    if action == "draft_manual_indikator":
        indikator = str(payload.get("indikator") or "").strip()
        fields = payload.get("fields")
        if not indikator or not isinstance(fields, dict) or not fields:
            raise ValueError("Payload 'indikator' dan objek 'fields' wajib diisi untuk draft_manual_indikator.")
        return {"indikator": indikator, "submenu": str(payload.get("submenu") or "ikk"), "fields": fields}

    if action == "draft_pengukuran_kinerja":
        indikator = str(payload.get("indikator") or "").strip()
        fields = payload.get("fields")
        if not indikator or not isinstance(fields, dict) or not fields:
            raise ValueError("Payload 'indikator' dan objek 'fields' wajib diisi untuk draft_pengukuran_kinerja.")
        if not bool(payload.get("manual_indikator_completed", False)):
            raise ValueError(
                "Prasyarat CAKRA: Pengukuran Kinerja hanya dapat diisi setelah Manual Indikator "
                "terisi (sertakan 'manual_indikator_completed': true setelah diverifikasi)."
            )
        return {"indikator": indikator, "fields": fields, "manual_indikator_completed": True}

    raise ValueError(f"Aksi mutasi CAKRA tidak dikenal: {action}")


async def cakra_mutate(
    app_cfg: Dict[str, Any],
    action: str,
    payload: Dict[str, Any],
    *,
    profile_id: str = "default",
    cdp_url: str = "",
    apply_mode: bool = False,
) -> Dict[str, Any]:
    """Eksekusi aksi mutasi CAKRA: default dry-run, atau apply via Playwright saat HITL terkonfirmasi."""
    validated = validate_cakra_mutating_payload(action, payload)
    if not apply_mode:
        return {
            "success": True,
            "mode": "dry_run",
            "executed": False,
            "app": "cakra",
            "action": action,
            "target_origin": CAKRA_BASE_URL,
            "planned_payload": validated,
            "message": (
                "Dry-run CAKRA selesai. Tidak ada perubahan pada aplikasi. "
                "Gunakan --apply --confirm-hitl setelah persetujuan manusia."
            ),
        }

    if action == "upload_spt_tim" and not validated["pdf_exists"]:
        raise FileNotFoundError(f"File PDF SPT tidak ditemukan: {validated['pdf_path']}")

    session_dir_cfg = app_cfg.get("session_dir")
    session_dir = (REPO_ROOT / session_dir_cfg) if session_dir_cfg else DEFAULT_SESSION_DIR
    nav_ms = int((app_cfg.get("timeouts_seconds") or {}).get("navigation", 30)) * 1000
    act_ms = int((app_cfg.get("timeouts_seconds") or {}).get("action", 15)) * 1000

    async with _open_cakra_page(
        profile_id=profile_id,
        cdp_url=cdp_url,
        session_dir=session_dir,
        timeout_ms=nav_ms,
    ) as (_, page, auth_mode):
        body_text = await page.inner_text("body")
        if detect_login_redirect(page.url, body_text):
            return {
                "success": False,
                "mode": "apply",
                "executed": False,
                "error": "session_not_authenticated",
                "message": "Sesi CAKRA belum login atau kedaluwarsa.",
            }

        DEFAULT_SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        screenshot_path = DEFAULT_SCREENSHOT_DIR / f"{action}_{stamp}.png"

        if action == "upload_spt_tim":
            await _navigate_cakra_route(page, CASCADING_ROUTES["tim_kerja"], nav_ms)
            await _select_unit_and_show(page, validated["unit_kerja"], act_ms)
            row = page.locator("tr", has_text=validated["tim_kerja"]).first
            await row.get_by_text("Aksi", exact=False).first.click(timeout=act_ms)
            await page.get_by_text("Upload SPT Tim", exact=False).first.click(timeout=act_ms)
            await page.locator('input[type="file"]').first.set_input_files(validated["pdf_path"])
            await page.get_by_role("button", name=re.compile(r"simpan", re.IGNORECASE)).first.click(timeout=act_ms)
            await page.wait_for_timeout(1500)
            await page.screenshot(path=str(screenshot_path), full_page=True)
            return {
                "success": True,
                "mode": "apply",
                "executed": True,
                "app": "cakra",
                "action": action,
                "auth_mode": auth_mode,
                "screenshot": str(screenshot_path),
            }

        # draft_manual_indikator / draft_pengukuran_kinerja
        submenu_key = str(validated.get("submenu") or "ikk").strip().lower()
        target_route = CASCADING_ROUTES.get(submenu_key, CASCADING_ROUTES["ikk"])
        await _navigate_cakra_route(page, target_route, nav_ms)
        row = page.locator("tr", has_text=validated["indikator"]).first
        await row.get_by_text("Aksi", exact=False).first.click(timeout=act_ms)
        menu_text = "Manual Indikator" if action == "draft_manual_indikator" else "Pengukuran Kinerja"
        await page.get_by_text(menu_text, exact=False).first.click(timeout=act_ms)
        for field_name, field_val in validated["fields"].items():
            locator = page.locator(f'[name="{field_name}"], #{field_name}').first
            await locator.fill(str(field_val), timeout=act_ms)
        await page.get_by_role("button", name=re.compile(r"simpan", re.IGNORECASE)).first.click(timeout=act_ms)
        await page.wait_for_timeout(1500)
        await page.screenshot(path=str(screenshot_path), full_page=True)
        return {
            "success": True,
            "mode": "apply",
            "executed": True,
            "app": "cakra",
            "action": action,
            "auth_mode": auth_mode,
            "screenshot": str(screenshot_path),
        }
