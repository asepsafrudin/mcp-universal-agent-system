#!/usr/bin/env python3
"""CLI remote pencarian & ekstraksi data media sosial melalui Chrome DevTools Protocol (CDP).

Menghubungkan ke instance Remote Chrome yang sudah berjalan (default: http://127.0.0.1:9333)
dan memanfaatkan sesi login yang sudah aktif pada tab browser untuk mencari serta mengekstrak
data dari X (Twitter), TikTok, dan Instagram.

Contoh penggunaan:
    .venv/bin/python scripts/ops/medsos_search_cli.py tabs
    .venv/bin/python scripts/ops/medsos_search_cli.py search x "pemda" --limit 10
    .venv/bin/python scripts/ops/medsos_search_cli.py search tiktok "kemendagri" --scroll 3 --save
    .venv/bin/python scripts/ops/medsos_search_cli.py extract --platform instagram --format json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus, urlparse

import httpx
import websockets

DEFAULT_CDP_URL = os.environ.get("CHROME_CDP_URL", "http://127.0.0.1:9333")
DEFAULT_STORAGE_DIR = Path("storage/reports/medsos")
DEFAULT_CATALOG_PATH = Path("storage/reports/go_id_merged_catalog.json")
DEFAULT_PROBE_PATH = Path("storage/reports/go_id_probe_results.json")
DEFAULT_EXTRA_SOURCES_PATH = Path("config/ig_bumn_trusted_sources.json")
DEFAULT_IG_INDEX_PATH = DEFAULT_STORAGE_DIR / "ig_official_accounts.json"
MAX_WS_MESSAGE_BYTES = 16 * 1024 * 1024

# Pemetaan hint pencarian untuk domain akronim pendek atau nama lama di katalog go.id
DOMAIN_QUERY_HINTS: dict[str, str] = {
    "bi.go.id": "bank indonesia",
    "bps.go.id": "badan pusat statistik",
    "dephub.go.id": "kementerian perhubungan",
    "bpk.go.id": "bpk ri",
    "kpk.go.id": "kpk ri",
    "ojk.go.id": "ojk indonesia",
    "tni.mil.id": "puspen tni",
    "dpr.go.id": "dpr ri",
    "mpr.go.id": "mpr ri",
    "dpd.go.id": "dpd ri",
    "bmkg.go.id": "info bmkg",
    "pu.go.id": "kementerian pu",
    "kemlu.go.id": "kemlu ri",
    "kominfo.go.id": "komdigi",
    "menpan.go.id": "kemenpanrb",
    "setneg.go.id": "kemensetneg",
    "setkab.go.id": "sekretariat kabinet",
    "kemenkeu.go.id": "kemenkeuri",
    "kemenkes.go.id": "kemenkes ri",
    "kemenag.go.id": "kemenag ri",
    "kemenkumham.go.id": "kemenkum",
    "polri.go.id": "divisihumaspolri",
    "kejaksaan.go.id": "kejaksaan.ri",
}

OFFICIAL_SUBTITLE_KEYWORDS: tuple[str, ...] = (
    "kementerian",
    "badan",
    "direktorat",
    "pemerintah",
    "pemprov",
    "pemkab",
    "pemkot",
    "humas",
    "indonesia",
    "official",
    "resmi",
    "bank",
    "bps",
    "bpk",
    "ojk",
    "pertamina",
    "pln",
    "telkom",
    "bpjs",
)


@dataclass(frozen=True)
class PlatformConfig:
    """Konfigurasi deteksi domain, URL pencarian, dan skrip ekstraksi DOM per platform."""

    name: str
    hosts: tuple[str, ...]
    search_url_template: str
    latest_suffix: str = ""


PLATFORM_CONFIGS: dict[str, PlatformConfig] = {
    "x": PlatformConfig(
        name="x",
        hosts=("x.com", "twitter.com"),
        search_url_template="https://x.com/search?q={query}&src=typed_query",
        latest_suffix="&f=live",
    ),
    "tiktok": PlatformConfig(
        name="tiktok",
        hosts=("tiktok.com",),
        search_url_template="https://www.tiktok.com/search?q={query}",
    ),
    "instagram": PlatformConfig(
        name="instagram",
        hosts=("instagram.com",),
        search_url_template="https://www.instagram.com/explore/search/keyword/?q={query}",
    ),
}


@dataclass
class ChromeTab:
    """Representasi ringkas tab Chrome dari endpoint CDP `/json/list`."""

    tab_id: str
    title: str
    url: str
    ws_url: str
    tab_type: str
    platform: str | None


@dataclass
class MedsosItem:
    """Item hasil ekstraksi standar lintas platform media sosial."""

    platform: str
    author: str
    handle: str
    text: str
    url: str
    timestamp: str
    metrics: dict[str, str]


def detect_platform(url: str) -> str | None:
    """Deteksi nama platform medsos berdasarkan hostname URL."""
    hostname = (urlparse(url).hostname or "").lower()
    if not hostname:
        return None
    for name, cfg in PLATFORM_CONFIGS.items():
        if any(hostname == host or hostname.endswith(f".{host}") for host in cfg.hosts):
            return name
    return None


def build_search_url(platform: str, query: str, sort: str = "top") -> str:
    """Bangun URL pencarian untuk platform tertentu."""
    if platform not in PLATFORM_CONFIGS:
        raise ValueError(f"Platform tidak didukung: {platform}")
    cfg = PLATFORM_CONFIGS[platform]
    encoded = quote_plus(query.strip())
    url = cfg.search_url_template.format(query=encoded)
    if sort == "latest" and cfg.latest_suffix:
        url = f"{url}{cfg.latest_suffix}"
    return url


def deduplicate_items(items: list[MedsosItem], limit: int) -> list[MedsosItem]:
    """Hapus duplikasi item berdasarkan URL atau kombinasi author+teks, lalu batasi jumlah."""
    seen: set[str] = set()
    unique: list[MedsosItem] = []
    for item in items:
        key = item.url.strip() or f"{item.platform}:{item.handle}:{item.text[:100]}"
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
        if len(unique) >= limit:
            break
    return unique


# Ekstraktor JS dijalankan di konteks halaman Chrome melalui Runtime.evaluate.
# Data yang diekstrak diperlakukan murni sebagai data pasif.
JS_EXTRACTORS: dict[str, str] = {
    "x": r"""
(() => {
  const articles = Array.from(document.querySelectorAll('article[data-testid="tweet"], article'));
  const seen = new Set();
  const results = [];
  for (const el of articles) {
    if (seen.has(el)) continue;
    seen.add(el);
    const statusLink = el.querySelector('a[href*="/status/"]');
    const url = statusLink ? statusLink.href : '';
    const userBox = el.querySelector('[data-testid="User-Name"]');
    const textEl = el.querySelector('[data-testid="tweetText"]');
    const timeEl = el.querySelector('time');

    let author = '';
    let handle = '';
    let text = '';
    let timestamp = timeEl ? (timeEl.getAttribute('datetime') || timeEl.innerText.trim()) : '';

    if (userBox && textEl) {
      const rawUser = userBox.innerText.split('\n').map(s => s.trim()).filter(Boolean);
      author = rawUser[0] || '';
      handle = rawUser.find(s => s.startsWith('@')) || '';
      text = textEl.innerText.trim();
    } else {
      const lines = (el.innerText || '').split('\n').map(s => s.trim()).filter(Boolean);
      const handleIdx = lines.findIndex(s => /^@[A-Za-z0-9_]+$/.test(s));
      if (handleIdx >= 0) {
        author = handleIdx > 0 ? lines[handleIdx - 1] : '';
        handle = lines[handleIdx];
        const rest = lines.slice(handleIdx + 1);
        if (rest.length > 0 && !timestamp && rest[0].length <= 24) {
          timestamp = rest.shift() || '';
        }
        text = rest.join(' ').trim();
      } else {
        text = lines.join(' ').trim();
      }
      if (!handle && url) {
        const m = url.match(/x\.com\/([^/]+)\/status\//);
        if (m) handle = '@' + m[1];
      }
    }

    const metricVal = (tid) => {
      const node = el.querySelector(`[data-testid="${tid}"]`);
      return node ? node.innerText.trim() : '';
    };
    const metrics = {
      reply: metricVal('reply'),
      retweet: metricVal('retweet'),
      like: metricVal('like'),
    };
    if (!text && !url) continue;
    results.push({
      platform: 'x',
      author,
      handle,
      text: text.slice(0, 600),
      url,
      timestamp,
      metrics,
    });
  }
  return results;
})()
""",
    "tiktok": r"""
(() => {
  const links = Array.from(document.querySelectorAll('a[href*="/video/"]'));
  const seenUrls = new Set();
  const results = [];
  for (const link of links) {
    const url = link.href || '';
    if (!url || seenUrls.has(url)) continue;
    seenUrls.add(url);
    const card = link.closest('[data-e2e="search_top-item"], [data-e2e="search-card-desc"], div[class*="DivItemContainer"], div[class*="ItemContainer"]') || link.parentElement;
    const authorLink = card ? card.querySelector('a[href^="/@"]') : null;
    const handleMatch = url.match(/\/@([^/]+)\/video\//);
    const handle = authorLink ? authorLink.innerText.trim() : (handleMatch ? '@' + handleMatch[1] : '');
    const img = link.querySelector('img');
    const imgAlt = img ? (img.getAttribute('alt') || '').trim() : '';
    const descEl = card ? card.querySelector('[data-e2e="search-card-desc"], [data-e2e="video-desc"]') : null;
    const rawCardText = card ? (card.innerText || '').trim() : '';
    const text = imgAlt || (descEl ? descEl.innerText.trim() : '') || (link.getAttribute('title') || '').trim() || rawCardText;
    const countMatch = rawCardText.match(/^\d+(?:[.,]\d+)?[KMB]?$/i);
    const likeEl = card ? card.querySelector('[data-e2e="search-card-like-container"], strong[data-e2e="like-count"]') : null;
    const metricCount = likeEl ? likeEl.innerText.trim() : (countMatch ? countMatch[0] : '');
    results.push({
      platform: 'tiktok',
      author: handle.replace(/^@/, ''),
      handle,
      text: text.slice(0, 500),
      url,
      timestamp: '',
      metrics: metricCount ? { count: metricCount } : {},
    });
  }
  return results.filter(item => item.url);
})()
""",
    "instagram": r"""
(() => {
  const postLinks = Array.from(document.querySelectorAll('a[href*="/p/"], a[href*="/reel/"]'));
  const seenUrls = new Set();
  const results = [];
  for (const link of postLinks) {
    const url = link.href || '';
    if (!url || seenUrls.has(url)) continue;
    seenUrls.add(url);
    const img = link.querySelector('img');
    const container = link.closest('article') || link.parentElement;
    const text = (img && img.getAttribute('alt')) || (container ? container.innerText.trim() : '') || '';
    const authorEl = container ? container.querySelector('header a, a[role="link"] span') : null;
    let author = authorEl ? authorEl.innerText.trim() : '';
    if (!author && text) {
      const m = text.match(/(?:Photo|Video|Reel) by (.+?) on /i);
      if (m) author = m[1].trim();
    }
    results.push({
      platform: 'instagram',
      author,
      handle: author && !author.includes(' ') ? '@' + author.replace(/^@/, '') : '',
      text: text.slice(0, 500),
      url,
      timestamp: '',
      metrics: {},
    });
  }
  return results;
})()
""",
    "generic": r"""
(() => {
  const anchors = Array.from(document.querySelectorAll('a[href]')).slice(0, 30);
  return anchors.map(a => ({
    platform: 'web',
    author: '',
    handle: '',
    text: (a.innerText || '').trim().slice(0, 300),
    url: a.href || '',
    timestamp: '',
    metrics: {},
  })).filter(item => item.text && item.url.startsWith('http'));
})()
""",
}


class CDPClient:
    """Klien ringan untuk berkomunikasi dengan Remote Chrome melalui HTTP & WebSocket CDP."""

    def __init__(self, cdp_url: str = DEFAULT_CDP_URL, timeout: float = 15.0) -> None:
        self.cdp_url = cdp_url.rstrip("/")
        self.timeout = timeout

    async def list_tabs(self) -> list[ChromeTab]:
        """Ambil daftar tab page aktif dari `/json/list`."""
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(f"{self.cdp_url}/json/list")
            resp.raise_for_status()
            raw_tabs = resp.json()

        tabs: list[ChromeTab] = []
        for entry in raw_tabs:
            if entry.get("type") != "page":
                continue
            url = entry.get("url", "")
            tabs.append(
                ChromeTab(
                    tab_id=entry.get("id", ""),
                    title=entry.get("title", ""),
                    url=url,
                    ws_url=entry.get("webSocketDebuggerUrl", ""),
                    tab_type=entry.get("type", ""),
                    platform=detect_platform(url),
                )
            )
        return tabs

    async def create_tab(self, url: str = "about:blank") -> ChromeTab:
        """Buka tab baru di Remote Chrome menggunakan endpoint `/json/new`."""
        endpoint = f"{self.cdp_url}/json/new?{quote_plus(url)}"
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.put(endpoint)
            if resp.status_code == 405:
                resp = await client.get(endpoint)
            resp.raise_for_status()
            entry = resp.json()
        return ChromeTab(
            tab_id=entry.get("id", ""),
            title=entry.get("title", ""),
            url=entry.get("url", url),
            ws_url=entry.get("webSocketDebuggerUrl", ""),
            tab_type=entry.get("type", "page"),
            platform=detect_platform(entry.get("url", url)),
        )

    async def close_tab(self, tab_id: str) -> None:
        """Tutup tab sementara berdasarkan ID."""
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            await client.get(f"{self.cdp_url}/json/close/{tab_id}")


class CDPTabSession:
    """Sesi WebSocket CDP ke satu tab spesifik untuk navigasi, scroll, dan evaluasi JS."""

    def __init__(self, ws_url: str) -> None:
        self.ws_url = ws_url
        self._msg_id = 0
        self._ws: Any = None

    async def __aenter__(self) -> CDPTabSession:
        self._ws = await websockets.connect(self.ws_url, max_size=MAX_WS_MESSAGE_BYTES)
        await self.call("Page.enable")
        await self.call("Runtime.enable")
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self._ws is not None:
            await self._ws.close()
            self._ws = None

    async def call(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """Kirim perintah CDP dan tunggu respons dengan ID yang cocok."""
        if self._ws is None:
            raise RuntimeError("Sesi WebSocket CDP belum terbuka")
        self._msg_id += 1
        target_id = self._msg_id
        payload = {"id": target_id, "method": method, "params": params or {}}
        await self._ws.send(json.dumps(payload))

        while True:
            raw = await self._ws.recv()
            data = json.loads(raw)
            if data.get("id") != target_id:
                continue
            if "error" in data:
                raise RuntimeError(f"CDP error pada {method}: {data['error']}")
            return data.get("result", {})

    async def navigate(self, url: str, wait_seconds: float = 4.0) -> None:
        """Arahkan tab ke URL target lalu tunggu render awal halaman dinamis."""
        await self.call("Page.navigate", {"url": url})
        await asyncio.sleep(wait_seconds)

    async def evaluate(self, expression: str) -> Any:
        """Eksekusi JavaScript pada tab dan kembalikan nilai JSON-nya."""
        res = await self.call(
            "Runtime.evaluate",
            {
                "expression": expression,
                "returnByValue": True,
                "awaitPromise": True,
            },
        )
        if "exceptionDetails" in res:
            raise RuntimeError(f"JS evaluation error: {res['exceptionDetails']}")
        return res.get("result", {}).get("value")

    async def scroll_down(self, wait_seconds: float = 1.8) -> None:
        """Gulir halaman ke bawah untuk memuat konten lazy-load."""
        await self.evaluate("window.scrollBy(0, Math.floor(window.innerHeight * 0.9))")
        await asyncio.sleep(wait_seconds)

    async def clear_and_insert_text(self, text: str) -> None:
        """Kosongkan input yang sedang fokus (Ctrl+A + Backspace) lalu ketik teks via CDP."""
        await self.call(
            "Input.dispatchKeyEvent",
            {
                "type": "keyDown",
                "modifiers": 2,
                "key": "a",
                "code": "KeyA",
                "windowsVirtualKeyCode": 65,
            },
        )
        await self.call(
            "Input.dispatchKeyEvent",
            {
                "type": "keyUp",
                "modifiers": 2,
                "key": "a",
                "code": "KeyA",
                "windowsVirtualKeyCode": 65,
            },
        )
        await self.call(
            "Input.dispatchKeyEvent",
            {
                "type": "keyDown",
                "key": "Backspace",
                "code": "Backspace",
                "windowsVirtualKeyCode": 8,
            },
        )
        await self.call(
            "Input.dispatchKeyEvent",
            {
                "type": "keyUp",
                "key": "Backspace",
                "code": "Backspace",
                "windowsVirtualKeyCode": 8,
            },
        )
        await self.call("Input.insertText", {"text": text})


def _select_tab(
    tabs: list[ChromeTab],
    platform: str | None = None,
    tab_id: str | None = None,
) -> ChromeTab | None:
    """Pilih tab terbaik berdasarkan `tab_id` atau kecocokan `platform`."""
    if tab_id:
        for tab in tabs:
            if tab.tab_id == tab_id or tab.tab_id.startswith(tab_id):
                return tab
        return None
    if platform:
        for tab in tabs:
            if tab.platform == platform:
                return tab
        return None
    return tabs[0] if tabs else None


async def extract_from_tab(
    tab: ChromeTab,
    platform: str | None = None,
    scrolls: int = 1,
    limit: int = 20,
    wait_seconds: float = 1.8,
) -> list[MedsosItem]:
    """Ekstrak item medsos dari tab yang sudah terbuka dengan scroll bertahap."""
    if not tab.ws_url:
        raise RuntimeError(f"Tab {tab.tab_id} tidak memiliki webSocketDebuggerUrl")

    resolved_platform = platform or tab.platform or "generic"
    js_code = JS_EXTRACTORS.get(resolved_platform, JS_EXTRACTORS["generic"])
    collected: list[MedsosItem] = []

    async with CDPTabSession(tab.ws_url) as session:
        for step in range(max(1, scrolls + 1)):
            raw_items = await session.evaluate(js_code) or []
            for row in raw_items:
                collected.append(
                    MedsosItem(
                        platform=str(row.get("platform", resolved_platform)),
                        author=str(row.get("author", "")),
                        handle=str(row.get("handle", "")),
                        text=str(row.get("text", "")),
                        url=str(row.get("url", "")),
                        timestamp=str(row.get("timestamp", "")),
                        metrics={str(k): str(v) for k, v in (row.get("metrics") or {}).items() if v},
                    )
                )
            if len(deduplicate_items(collected, limit)) >= limit or step >= scrolls:
                break
            await session.scroll_down(wait_seconds=wait_seconds)

    return deduplicate_items(collected, limit)


async def search_platform(
    client: CDPClient,
    platform: str,
    query: str,
    *,
    sort: str = "top",
    scrolls: int = 2,
    limit: int = 15,
    wait_load: float = 4.5,
    new_tab: bool = False,
    tab_id: str | None = None,
) -> list[MedsosItem]:
    """Jalankan pencarian pada satu platform medsos via tab Remote Chrome."""
    tabs = await client.list_tabs()
    target_tab = None if new_tab else _select_tab(tabs, platform=platform, tab_id=tab_id)
    search_url = build_search_url(platform, query, sort=sort)

    created_new = False
    if target_tab is None:
        target_tab = await client.create_tab(search_url)
        created_new = True
        await asyncio.sleep(wait_load)
    else:
        async with CDPTabSession(target_tab.ws_url) as session:
            await session.navigate(search_url, wait_seconds=wait_load)

    try:
        return await extract_from_tab(
            target_tab,
            platform=platform,
            scrolls=scrolls,
            limit=limit,
        )
    finally:
        if created_new and new_tab and target_tab.tab_id:
            await client.close_tab(target_tab.tab_id)


def _truncate(text: str, max_len: int = 90) -> str:
    """Ringkas teks satu baris untuk tampilan tabel terminal."""
    single_line = " ".join(text.split())
    if len(single_line) <= max_len:
        return single_line
    return single_line[: max_len - 3] + "..."


def _print_tabs(tabs: list[ChromeTab], fmt: str) -> None:
    """Tampilkan daftar tab dalam format JSON atau tabel ringkas."""
    if fmt == "json":
        print(json.dumps([asdict(t) for t in tabs], indent=2, ensure_ascii=False))
        return
    if not tabs:
        print("Tidak ada tab halaman yang terbuka.")
        return
    print(f"Ditemukan {len(tabs)} tab aktif:\n")
    for idx, tab in enumerate(tabs, start=1):
        plat = tab.platform or "-"
        print(f"{idx}. [{plat}] {tab.title or '(tanpa judul)'}")
        print(f"   ID : {tab.tab_id[:12]}  URL: {tab.url}")


def _print_items(items: list[MedsosItem], fmt: str) -> None:
    """Tampilkan hasil ekstraksi medsos dalam format JSON atau tabel ringkas."""
    if fmt == "json":
        print(json.dumps([asdict(item) for item in items], indent=2, ensure_ascii=False))
        return
    if not items:
        print("Tidak ada item yang berhasil diekstrak (coba naikkan --wait atau pastikan sudah login).")
        return
    print(f"Total hasil: {len(items)}\n")
    for idx, item in enumerate(items, start=1):
        who = item.handle or item.author or "-"
        meta = " ".join(f"{k}:{v}" for k, v in item.metrics.items() if v)
        print(f"{idx}. [{item.platform}] {who}" + (f" | {item.timestamp}" if item.timestamp else ""))
        if item.text:
            print(f"   {_truncate(item.text, 120)}")
        if item.url:
            print(f"   URL: {item.url}" + (f"  ({meta})" if meta else ""))


def _save_results(items: list[MedsosItem], label: str, out_path: str | None) -> Path:
    """Simpan hasil ekstraksi ke JSON di `storage/reports/medsos/`."""
    if out_path:
        dest = Path(out_path)
        if not dest.is_absolute():
            dest = DEFAULT_STORAGE_DIR / dest
    else:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        safe_label = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in label).strip("_") or "medsos"
        dest = DEFAULT_STORAGE_DIR / f"{safe_label}_{stamp}.json"

    dest.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total": len(items),
        "items": [asdict(item) for item in items],
    }
    dest.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return dest


JS_IG_ACCOUNT_EXTRACT = r"""
(() => {
  const reserved = /^\/(explore|reels|direct|accounts|p|reel|popular|directory|legal|privacy|about|stories)\//;
  const links = Array.from(document.querySelectorAll("a[href^='/']"));
  const seen = new Set();
  const out = [];
  for (const a of links) {
    const href = a.getAttribute("href") || "";
    if (!/^\/[A-Za-z0-9._]+\/$/.test(href) || reserved.test(href)) continue;
    const username = href.slice(1, -1);
    if (seen.has(username)) continue;
    const lines = (a.innerText || "").split("\n").map(s => s.trim()).filter(Boolean);
    if (lines.length === 0) continue;
    seen.add(username);
    const verified = Boolean(a.querySelector("svg[aria-label*='Verified' i], svg[aria-label*='Terverifikasi' i]"));
    const subtitle = lines.slice(1).join(" • ");
    const displayName = lines.length > 1 ? lines[1].split("•")[0].trim() : username;
    out.push({
      username,
      display_name: displayName,
      verified,
      profile_url: "https://www.instagram.com" + href,
      subtitle,
    });
  }
  return out;
})()
"""


def derive_ig_query(site: dict[str, Any]) -> str:
    """Turunkan kata kunci pencarian Instagram dari entri katalog atau file ekstra."""
    explicit = str(site.get("query") or "").strip()
    if explicit:
        return explicit
    domain = str(site.get("domain") or "").strip().lower()
    if domain in DOMAIN_QUERY_HINTS:
        return DOMAIN_QUERY_HINTS[domain]
    if not domain:
        return str(site.get("name") or site.get("jenis") or "").strip()
    slug = domain.split(".")[0]
    if len(slug) >= 4:
        return slug
    jenis = str(site.get("jenis") or "").strip()
    if jenis and jenis.lower() != domain:
        return jenis
    return f"{slug} ri"


def score_ig_candidate(
    candidate: dict[str, Any],
    *,
    query: str,
    label: str = "",
    domain: str = "",
) -> int:
    """Hitung skor kecocokan kandidat akun Instagram terhadap entitas target."""
    username = str(candidate.get("username") or "").lower()
    subtitle = str(candidate.get("subtitle") or candidate.get("display_name") or "").lower()
    combined = f"{username} {subtitle}"
    score = 100 if candidate.get("verified") else 0

    tokens = {
        tok
        for tok in f"{query} {label} {domain.split('.')[0]}".lower().replace("_", " ").replace("-", " ").split()
        if len(tok) >= 3 and tok not in {"ministry", "and", "the", "for", "indonesia", "ri"}
    }
    matched_tokens = sum(1 for tok in tokens if tok in combined)
    score += matched_tokens * 35

    if any(kw in combined for kw in OFFICIAL_SUBTITLE_KEYWORDS):
        score += 25
    if tokens and matched_tokens == 0:
        score -= 40
    return score


async def _ensure_ig_search_focused(session: CDPTabSession) -> None:
    """Pastikan panel Search Instagram terbuka dan input pencarian dalam keadaan fokus."""
    has_input = await session.evaluate(
        r"""
        (() => {
          const inp = document.querySelector("input[aria-label*='Search' i], input[aria-label*='Cari' i], input[placeholder*='Search' i], input[placeholder*='Cari' i]");
          if (inp) { inp.focus(); return true; }
          const svg = document.querySelector("svg[aria-label='Search'], svg[aria-label='Cari']");
          const btn = svg ? (svg.closest("a, button, div[role='button']") || svg.parentElement) : null;
          if (btn) btn.click();
          return false;
        })()
        """
    )
    if not has_input:
        await asyncio.sleep(1.0)
        focused = await session.evaluate(
            r"""
            (() => {
              const inp = document.querySelector("input[aria-label*='Search' i], input[aria-label*='Cari' i], input[placeholder*='Search' i], input[placeholder*='Cari' i]");
              if (!inp) return false;
              inp.focus();
              return true;
            })()
            """
        )
        if not focused:
            raise RuntimeError("Input pencarian Instagram tidak ditemukan; pastikan tab sudah login.")


async def search_ig_accounts_in_session(
    session: CDPTabSession,
    query: str,
    *,
    limit: int = 5,
    wait_seconds: float = 2.2,
    label: str = "",
    domain: str = "",
) -> list[dict[str, Any]]:
    """Cari kandidat akun Instagram menggunakan panel Search UI pada sesi aktif."""
    await _ensure_ig_search_focused(session)
    # Gunakan nativeInputValueSetter agar state React Instagram selalu ter-update
    await session.evaluate(
        r"""
        (() => {
          const inp = document.querySelector("input[aria-label*='Search' i], input[aria-label*='Cari' i], input[placeholder*='Search' i], input[placeholder*='Cari' i]");
          if (!inp) return;
          const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
          setter.call(inp, '');
          inp.dispatchEvent(new Event('input', {bubbles: true}));
          inp.focus();
        })()
        """
    )
    await asyncio.sleep(0.25)
    await session.evaluate(
        f"""
        (() => {{
          const inp = document.querySelector("input[aria-label*='Search' i], input[aria-label*='Cari' i], input[placeholder*='Search' i], input[placeholder*='Cari' i]");
          if (!inp) return;
          const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
          setter.call(inp, {json.dumps(query)});
          inp.dispatchEvent(new Event('input', {{bubbles: true}}));
        }})()
        """
    )
    await asyncio.sleep(wait_seconds)
    raw = await session.evaluate(JS_IG_ACCOUNT_EXTRACT) or []
    for cand in raw:
        cand["score"] = score_ig_candidate(cand, query=query, label=label, domain=domain)
    sorted_accounts = sorted(raw, key=lambda x: int(x.get("score", 0)), reverse=True)
    return sorted_accounts[:limit]


async def search_ig_accounts(
    client: CDPClient,
    query: str,
    *,
    limit: int = 5,
    wait_seconds: float = 2.2,
    tab_id: str | None = None,
) -> list[dict[str, Any]]:
    """Cari akun Instagram untuk satu kata kunci melalui tab Instagram aktif."""
    tabs = await client.list_tabs()
    ig_tab = _select_tab(tabs, platform="instagram", tab_id=tab_id)
    if ig_tab is None:
        raise RuntimeError("Tidak ada tab Instagram yang terbuka di Remote Chrome.")
    async with CDPTabSession(ig_tab.ws_url) as session:
        return await search_ig_accounts_in_session(
            session,
            query,
            limit=limit,
            wait_seconds=wait_seconds,
        )


def load_catalog_targets(
    catalog_path: Path,
    probe_path: Path,
    *,
    tier: str = "kl",
    only_ok: bool = True,
    extra_file: Path | None = None,
) -> list[dict[str, Any]]:
    """Muat daftar target dari katalog `go_id_merged_catalog.json` + opsional file ekstra."""
    targets: list[dict[str, Any]] = []
    if catalog_path.exists():
        cat = json.loads(catalog_path.read_text(encoding="utf-8"))
        ok_domains: set[str] | None = None
        if only_ok and probe_path.exists():
            probe = json.loads(probe_path.read_text(encoding="utf-8"))
            ok_domains = {
                r["domain"]
                for r in probe.get("results", [])
                if (r.get("browser_ua") or {}).get("ok")
            }
        for site in cat.get("sites", []):
            if tier != "all" and site.get("tier") != tier:
                continue
            domain = site.get("domain", "")
            if ok_domains is not None and domain not in ok_domains:
                continue
            targets.append(
                {
                    "key": domain,
                    "domain": domain,
                    "tier": site.get("tier", tier),
                    "label": site.get("jenis") or domain,
                    "query": derive_ig_query(site),
                }
            )

    if extra_file and extra_file.exists():
        raw_extra = json.loads(extra_file.read_text(encoding="utf-8"))
        for entry in raw_extra:
            if isinstance(entry, str):
                entry_tier = "custom"
                if tier not in ("all", entry_tier):
                    continue
                targets.append({"key": entry, "domain": "", "tier": entry_tier, "label": entry, "query": entry})
            elif isinstance(entry, dict):
                entry_tier = str(entry.get("tier") or "custom")
                if tier not in ("all", entry_tier):
                    continue
                key = str(entry.get("key") or entry.get("domain") or entry.get("name") or entry.get("query") or "")
                targets.append(
                    {
                        "key": key,
                        "domain": str(entry.get("domain") or ""),
                        "tier": entry_tier,
                        "label": str(entry.get("name") or entry.get("label") or key),
                        "query": derive_ig_query(entry),
                    }
                )
    return targets


async def discover_instagram_catalog(
    client: CDPClient,
    *,
    catalog_path: Path = DEFAULT_CATALOG_PATH,
    probe_path: Path = DEFAULT_PROBE_PATH,
    out_path: Path = DEFAULT_IG_INDEX_PATH,
    tier: str = "kl",
    only_ok: bool = True,
    limit: int = 10,
    per_query_limit: int = 3,
    delay: float = 2.2,
    refresh: bool = False,
    extra_file: Path | None = None,
    tab_id: str | None = None,
) -> dict[str, Any]:
    """Jalankan discovery akun resmi Instagram secara idempoten dari indeks katalog."""
    targets = load_catalog_targets(
        catalog_path,
        probe_path,
        tier=tier,
        only_ok=only_ok,
        extra_file=extra_file,
    )

    existing_records: dict[str, dict[str, Any]] = {}
    if out_path.exists() and not refresh:
        prev = json.loads(out_path.read_text(encoding="utf-8"))
        for rec in prev.get("records", []):
            if rec.get("key"):
                existing_records[rec["key"]] = rec

    pending = [t for t in targets if t["key"] not in existing_records][:limit]
    tabs = await client.list_tabs()
    ig_tab = _select_tab(tabs, platform="instagram", tab_id=tab_id)
    if ig_tab is None:
        raise RuntimeError("Tidak ada tab Instagram yang terbuka di Remote Chrome.")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    if pending:
        async with CDPTabSession(ig_tab.ws_url) as session:
            for item in pending:
                accounts = await search_ig_accounts_in_session(
                    session,
                    item["query"],
                    limit=per_query_limit,
                    wait_seconds=delay,
                    label=item.get("label", ""),
                    domain=item.get("domain", ""),
                )
                best = accounts[0] if accounts else None
                existing_records[item["key"]] = {
                    **item,
                    "probed_at": datetime.now(timezone.utc).isoformat(),
                    "candidates": accounts,
                    "best_match": best,
                    "verified_match": next((a for a in accounts if a.get("verified")), None),
                }
                payload = {
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                    "total_records": len(existing_records),
                    "records": list(existing_records.values()),
                }
                out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    return {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "processed_now": len(pending),
        "total_records": len(existing_records),
        "out_path": str(out_path),
        "records": [existing_records[t["key"]] for t in pending if t["key"] in existing_records],
    }


def build_parser() -> argparse.ArgumentParser:
    """Bangun parser argumen CLI."""
    parser = argparse.ArgumentParser(
        description="CLI remote pencarian & ekstraksi medsos via Chrome DevTools Protocol.",
    )
    parser.add_argument(
        "--cdp-url",
        default=DEFAULT_CDP_URL,
        help=f"URL endpoint CDP Remote Chrome (default: {DEFAULT_CDP_URL})",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    tabs_p = subparsers.add_parser("tabs", help="Daftar tab yang sedang terbuka di Remote Chrome")
    tabs_p.add_argument("--format", choices=("table", "json"), default="table")

    search_p = subparsers.add_parser("search", help="Cari kata kunci di platform medsos")
    search_p.add_argument(
        "platform",
        choices=("x", "tiktok", "instagram", "all"),
        help="Target platform medsos atau 'all' untuk semua platform yang didukung",
    )
    search_p.add_argument("query", help="Kata kunci pencarian")
    search_p.add_argument("--sort", choices=("top", "latest"), default="top", help="Urutan hasil (khusus X)")
    search_p.add_argument("--limit", type=int, default=15, help="Maksimal item per platform")
    search_p.add_argument("--scroll", type=int, default=2, help="Jumlah scroll tambahan setelah halaman termuat")
    search_p.add_argument("--wait", type=float, default=4.5, help="Waktu tunggu render awal (detik)")
    search_p.add_argument("--new-tab", action="store_true", help="Buka tab baru alih-alih memakai tab platform aktif")
    search_p.add_argument("--tab-id", help="Gunakan ID tab tertentu (prefix didukung)")
    search_p.add_argument("--format", choices=("table", "json"), default="table")
    search_p.add_argument("--save", action="store_true", help="Simpan hasil JSON ke storage/reports/medsos/")
    search_p.add_argument("--out", help="Nama/path file output JSON (relatif terhadap storage/reports/medsos/)")

    extract_p = subparsers.add_parser("extract", help="Ekstrak data dari tab yang sedang terbuka tanpa navigasi")
    extract_p.add_argument("--platform", choices=("x", "tiktok", "instagram"), help="Pilih tab berdasarkan platform")
    extract_p.add_argument("--tab-id", help="Pilih tab berdasarkan ID (prefix didukung)")
    extract_p.add_argument("--limit", type=int, default=20, help="Maksimal item")
    extract_p.add_argument("--scroll", type=int, default=1, help="Jumlah scroll tambahan")
    extract_p.add_argument("--format", choices=("table", "json"), default="table")
    extract_p.add_argument("--save", action="store_true", help="Simpan hasil JSON ke storage/reports/medsos/")
    extract_p.add_argument("--out", help="Nama/path file output JSON")

    ig_acc_p = subparsers.add_parser("ig-accounts", help="Cari akun Instagram (termasuk status Verified)")
    ig_acc_p.add_argument("query", help="Kata kunci akun/instansi")
    ig_acc_p.add_argument("--limit", type=int, default=5, help="Maksimal kandidat akun")
    ig_acc_p.add_argument("--wait", type=float, default=2.2, help="Waktu tunggu hasil Search UI (detik)")
    ig_acc_p.add_argument("--tab-id", help="ID tab Instagram tertentu")
    ig_acc_p.add_argument("--format", choices=("table", "json"), default="table")

    disc_p = subparsers.add_parser("discover-ig", help="Pemetaan batch akun resmi Instagram dari indeks master")
    disc_p.add_argument(
        "--tier",
        choices=("kl", "pemda", "bumn", "trusted_source", "all"),
        default="kl",
        help="Filter tier katalog",
    )
    disc_p.add_argument("--all-status", action="store_true", help="Sertakan domain yang tidak HTTP 200 di probe")
    disc_p.add_argument("--limit", type=int, default=10, help="Jumlah entitas per batch")
    disc_p.add_argument("--per-query-limit", type=int, default=3, help="Kandidat akun disimpan per entitas")
    disc_p.add_argument("--delay", type=float, default=2.2, help="Jeda antar query (detik)")
    disc_p.add_argument("--refresh", action="store_true", help="Ulangi entitas yang sudah pernah diprobe")
    disc_p.add_argument("--include-bumn", action="store_true", help="Sertakan config/ig_bumn_trusted_sources.json")
    disc_p.add_argument("--extra-file", help="Path file JSON tambahan (BUMN / media terpercaya)")
    disc_p.add_argument("--out", default=str(DEFAULT_IG_INDEX_PATH), help="Path file output JSON indeks")
    disc_p.add_argument("--tab-id", help="ID tab Instagram tertentu")
    disc_p.add_argument("--format", choices=("table", "json"), default="table")

    return parser


async def async_main(argv: list[str] | None = None) -> int:
    """Entry point asinkron CLI."""
    parser = build_parser()
    args = parser.parse_args(argv)
    client = CDPClient(cdp_url=args.cdp_url)

    try:
        if args.command == "tabs":
            tabs = await client.list_tabs()
            _print_tabs(tabs, args.format)
            return 0

        if args.command == "search":
            platforms = list(PLATFORM_CONFIGS.keys()) if args.platform == "all" else [args.platform]
            all_items: list[MedsosItem] = []
            for plat in platforms:
                items = await search_platform(
                    client,
                    plat,
                    args.query,
                    sort=args.sort,
                    scrolls=args.scroll,
                    limit=args.limit,
                    wait_load=args.wait,
                    new_tab=args.new_tab,
                    tab_id=args.tab_id if args.platform != "all" else None,
                )
                all_items.extend(items)
            _print_items(all_items, args.format)
            if args.save or args.out:
                saved = _save_results(all_items, f"search_{args.platform}_{args.query}", args.out)
                print(f"\nDisimpan ke: {saved}", file=sys.stderr)
            return 0

        if args.command == "extract":
            tabs = await client.list_tabs()
            target_tab = _select_tab(tabs, platform=args.platform, tab_id=args.tab_id)
            if target_tab is None:
                print("Tab target tidak ditemukan.", file=sys.stderr)
                return 1
            items = await extract_from_tab(
                target_tab,
                platform=args.platform or target_tab.platform,
                scrolls=args.scroll,
                limit=args.limit,
            )
            _print_items(items, args.format)
            if args.save or args.out:
                label = f"extract_{args.platform or target_tab.platform or 'web'}"
                saved = _save_results(items, label, args.out)
                print(f"\nDisimpan ke: {saved}", file=sys.stderr)
            return 0

        if args.command == "ig-accounts":
            accounts = await search_ig_accounts(
                client,
                args.query,
                limit=args.limit,
                wait_seconds=args.wait,
                tab_id=args.tab_id,
            )
            if args.format == "json":
                print(json.dumps(accounts, indent=2, ensure_ascii=False))
            else:
                for idx, acc in enumerate(accounts, start=1):
                    badge = " [VERIFIED]" if acc.get("verified") else ""
                    print(f"{idx}. @{acc['username']}{badge} — {acc.get('subtitle') or acc.get('display_name')}")
                    print(f"   URL: {acc['profile_url']}")
            return 0

        if args.command == "discover-ig":
            extra_path: Path | None = None
            if args.extra_file:
                extra_path = Path(args.extra_file)
            elif args.include_bumn or args.tier in ("bumn", "trusted_source"):
                extra_path = DEFAULT_EXTRA_SOURCES_PATH
            summary = await discover_instagram_catalog(
                client,
                out_path=Path(args.out),
                tier=args.tier,
                only_ok=not args.all_status,
                limit=args.limit,
                per_query_limit=args.per_query_limit,
                delay=args.delay,
                refresh=args.refresh,
                extra_file=extra_path,
                tab_id=args.tab_id,
            )
            if args.format == "json":
                print(json.dumps(summary, indent=2, ensure_ascii=False))
            else:
                print(
                    f"Diproses: {summary['processed_now']} | Total di indeks: {summary['total_records']} "
                    f"-> {summary['out_path']}\n"
                )
                for rec in summary["records"]:
                    bm = rec.get("best_match") or rec.get("verified_match")
                    if bm:
                        tag = "[VERIFIED]" if bm.get("verified") else "(unverified)"
                        print(f"- {rec['domain'] or rec['key']} => @{bm['username']} {tag} ({bm['profile_url']})")
                    else:
                        print(f"- {rec['domain'] or rec['key']} => (tidak ditemukan)")
            return 0

    except httpx.HTTPError as exc:
        print(f"Gagal terhubung ke Remote Chrome ({args.cdp_url}): {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001
        print(f"Kesalahan eksekusi: {exc}", file=sys.stderr)
        return 1

    return 0


def main() -> None:
    """Wrapper sinkron CLI."""
    raise SystemExit(asyncio.run(async_main()))


if __name__ == "__main__":
    main()
