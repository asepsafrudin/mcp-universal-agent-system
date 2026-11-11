#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""serve_reports.py — server statis read-only kanal baca proyek Evaluasi UU 23 2014.

TASK-209. Menyajikan HTML turunan proyek (saran/masukan, arsip matriks/laporan,
harness review) agar dapat dibaca dari sisi luar WSL. Server TIDAK mengubah data:
hanya membaca berkas HTML yang sudah digenerate.

Konten yang dilayani lewat jaringan WAJIB teredaksi PII (keputusan #21/D4).

Pemakaian:
    PYTHONPATH=. /home/aseps/MCP/.venv/bin/python -m uvicorn serve.serve_reports:app \
        --host 0.0.0.0 --port 8085
    # atau: /home/aseps/MCP/.venv/bin/python serve/serve_reports.py

Env (opsional):
    UU23_SERVE_PORT          default 8085
    UU23_SERVE_DOKUMEN_DIR   default <repo>/storage/reports/saran_masukan_html_publik
    UU23_SERVE_ARSIP_DIR     default <repo>/public/assets
    UU23_SERVE_REVIEW_DIR    default <project>/review/out
"""

import html
import json
import os
import re
import time
from collections import deque
from pathlib import Path
from urllib.parse import quote

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import (
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
    StreamingResponse,
)
from starlette.background import BackgroundTask
from fastapi.staticfiles import StaticFiles

MCP_ROOT = Path("/home/aseps/MCP")
PROJECT = MCP_ROOT / "workspace/evaluasi-uu23-2014"
MODE = os.environ.get("UU23_SERVE_MODE", "internal").strip().lower()
PUBLIC_MODE = MODE == "public"
PORT = int(os.environ.get("UU23_SERVE_PORT", "8086" if PUBLIC_MODE else "8085"))
PUBLIC_BASE = os.environ.get("UU23_PUBLIC_BASE", "http://localhost:8086").rstrip("/")
RATE_LIMIT = int(os.environ.get("UU23_RATE_LIMIT", "30"))
RATE_WINDOW = float(os.environ.get("UU23_RATE_WINDOW", "60"))
TRUST_PROXY = os.environ.get("UU23_TRUST_PROXY", "0").strip() == "1"

SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; base-uri 'self'; object-src 'none'; "
        "frame-ancestors 'none'; form-action 'self'; "
        "img-src 'self' data:; font-src 'self' data: https://fonts.gstatic.com; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; script-src 'self' 'unsafe-inline' "
        "https://static.cloudflareinsights.com https://cdn.jsdelivr.net; "
        "connect-src 'self' https://cloudflareinsights.com https://*.cloudflareinsights.com"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
    "X-Robots-Tag": "noindex, nofollow",
}

_RATE_BUCKETS: dict[str, deque[float]] = {}

ACCESS_COOKIE = "uu23_access"
ACCESS_URL = os.environ.get("UU23_ACCESS_URL", "http://127.0.0.1:8105").rstrip("/")
SATRIA_STUDIO_URL = os.environ.get("SATRIA_STUDIO_URL", "http://127.0.0.1:8105").rstrip("/")
ACCESS_COOKIE_SECURE = os.environ.get("UU23_ACCESS_COOKIE_SECURE", "1") == "1"
ACCESS_ENABLED = os.environ.get("UU23_ACCESS_ENABLED", "1") == "1"
ACCESS_CACHE_TTL = float(os.environ.get("UU23_ACCESS_CACHE_TTL", "30"))
ACCESS_SESSION_MAX_AGE = 8 * 3600
_ACCESS_CACHE: dict[str, tuple[float, dict | None]] = {}

SECTIONS = [
    ("dokumen", "Dokumen Saran/Masukan (teredaksi)", Path(os.environ.get(
        "UU23_SERVE_DOKUMEN_DIR", MCP_ROOT / "storage/reports/saran_masukan_html_publik"))),
    ("arsip", "Arsip Matriks & Laporan (teredaksi)", Path(os.environ.get(
        "UU23_SERVE_ARSIP_DIR", MCP_ROOT / "storage/reports/arsip_html_publik"))),
    ("review", "Harness Review HITL (teredaksi)", Path(os.environ.get(
        "UU23_SERVE_REVIEW_DIR", MCP_ROOT / "storage/reports/review_html_publik"))),
]

REVIEW_ARSIP_DIR = MCP_ROOT / "storage/reports/review_html_arsip"
DASHBOARD = PROJECT / "storage/reports/dashboard_status.json"

app = FastAPI(title="Evaluasi UU 23 2014 — Kanal Baca", docs_url=None, redoc_url=None,
              openapi_url=None)

# Kanal ini hanya boleh menyajikan HTML teredaksi. Direktori seksi memuat
# subdirektori `sumber/` berisi PDF mentah pengusul; StaticFiles me-mount
# seluruh isi direktori sehingga berkas itu ikut terbuka. Guard ini menolak
# semua permintaan non-HTML di bawah seksi.
_SEKSI = ("/dokumen/", "/arsip/") if PUBLIC_MODE else ("/dokumen/", "/arsip/", "/review/")


@app.middleware("http")
async def _hanya_html(request, call_next):
    path = request.url.path
    if path.startswith(_SEKSI) and not (path.endswith("/") or path.endswith(".html")):
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    return await call_next(request)


def _client_ip(request) -> str:
    if TRUST_PROXY:
        for header in ("cf-connecting-ip", "x-forwarded-for"):
            value = request.headers.get(header)
            if value:
                return value.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _access_secret() -> str:
    return os.environ.get("ACCESS_SHARED_SECRET", "").strip()


async def _satria_call(method: str, path: str, payload: dict | None = None,
                       token: str | None = None) -> tuple[int, dict]:
    secret = _access_secret()
    if not ACCESS_URL or not secret:
        return 503, {"detail": "access_not_configured"}
    headers = {"X-Access-Secret": secret}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.request(
                method, f"{ACCESS_URL}{path}", json=payload, headers=headers
            )
        try:
            data = resp.json()
        except Exception:
            data = {}
        return resp.status_code, data
    except Exception:
        return 502, {"detail": "access_unavailable"}


async def _session_user(token: str | None) -> dict | None:
    if not token:
        return None
    now = time.monotonic()
    cached = _ACCESS_CACHE.get(token)
    if cached and now - cached[0] < ACCESS_CACHE_TTL:
        return cached[1]
    status, data = await _satria_call("GET", "/api/v1/access/session", token=token)
    user = data if status == 200 else None
    _ACCESS_CACHE[token] = (now, user)
    if len(_ACCESS_CACHE) > 5000:
        cutoff = now - ACCESS_CACHE_TTL
        for key in [k for k, (ts, _v) in _ACCESS_CACHE.items() if ts < cutoff]:
            _ACCESS_CACHE.pop(key, None)
    return user


def _set_access_cookie(response, token: str, request: Request) -> None:
    secure = ACCESS_COOKIE_SECURE or request.headers.get("x-forwarded-proto", "").lower() == "https"
    response.set_cookie(
        ACCESS_COOKIE,
        token,
        max_age=ACCESS_SESSION_MAX_AGE,
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/",
    )


def _access_error(status: int) -> str:
    return {401: "invalid_code", 429: "too_many_attempts", 404: "flow_not_found"}.get(
        status, "access_failed"
    )


@app.middleware("http")
async def _rate_limit(request, call_next):
    if RATE_LIMIT > 0 and request.url.path.startswith("/api/usulan"):
        ip = _client_ip(request)
        now = time.monotonic()
        bucket = _RATE_BUCKETS.setdefault(ip, deque())
        while bucket and now - bucket[0] > RATE_WINDOW:
            bucket.popleft()
        if len(bucket) >= RATE_LIMIT:
            retry = max(1, int(RATE_WINDOW - (now - bucket[0])) + 1)
            return JSONResponse({"detail": "Too Many Requests"}, status_code=429,
                                headers={"Retry-After": str(retry)})
        bucket.append(now)
        if len(_RATE_BUCKETS) > 5000:
            for key in [k for k, v in _RATE_BUCKETS.items() if not v]:
                _RATE_BUCKETS.pop(key, None)
    return await call_next(request)


@app.middleware("http")
async def _akses_gate(request, call_next):
    if not PUBLIC_MODE or not ACCESS_ENABLED:
        return await call_next(request)
    path = request.url.path
    if path == "/akses" or path.startswith("/api/akses") or path in (
        "/health",
        "/robots.txt",
        "/openapi.json",
    ):
        return await call_next(request)
    if path.startswith("/preview/canvas/") and (
        ("/page/" in path and request.query_params.get("rt"))
        or request.query_params.get("auth")
    ):
        return await call_next(request)
    protected = (
        path == "/"
        or path in ("/peta", "/peta/")
        or path.startswith("/dokumen/")
        or path.startswith("/arsip/")
        or path.startswith("/insight")
        or path.startswith("/api/usulan")
        or path.startswith("/preview/")
    )
    if not protected:
        return await call_next(request)
    token = request.cookies.get(ACCESS_COOKIE)
    user = await _session_user(token) if token else None
    if not user:
        if path.startswith("/api/"):
            return JSONResponse({"detail": "unauthorized"}, status_code=401)
        return RedirectResponse(f"/akses?next={quote(path, safe='/')}", status_code=303)
    request.state.user = user
    return await call_next(request)


@app.middleware("http")
async def _security_headers(request, call_next):
    response = await call_next(request)
    for key, value in SECURITY_HEADERS.items():
        if key not in response.headers:
            response.headers[key] = value
    ctype = response.headers.get("content-type", "")
    if ctype.startswith(("text/html", "application/json")):
        if "cache-control" not in response.headers:
            response.headers["Cache-Control"] = "no-cache"
    if "server" in response.headers:
        del response.headers["server"]
    return response


def _load_sidebar():
    import importlib.util

    spec = importlib.util.spec_from_file_location("uu23_sidebar", Path(__file__).resolve().parent / "sidebar.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SB = _load_sidebar()


def _load_insight():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "uu23_insight", Path(__file__).resolve().parent / "insight.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_canvas_preview():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "uu23_canvas_preview", Path(__file__).resolve().parent / "canvas_preview.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


INSIGHT = _load_insight()
app.include_router(INSIGHT.router)

CANVAS_PREVIEW = _load_canvas_preview()
app.include_router(CANVAS_PREVIEW.router)


def _panels():
    """Panel menu lengkap dari direktori seksi yang tersedia."""
    short = {"dokumen": "Dokumen", "arsip": "Arsip", "review": "Review"}
    panels = []
    for key, label, path in SECTIONS:
        if not path.is_dir():
            continue
        n = len([p for p in path.glob("*.html") if p.name != "index.html"])
        if not n:
            continue
        panels.append({"title": f"{short.get(key, label)} ({n})",
                       "links": SB.scan(path, f"/{key}/"), "search": key == "dokumen"})
    return panels


def _section_status():
    status = []
    for key, label, path in SECTIONS:
        exists = path.is_dir()
        n_html = len([p for p in path.glob("*.html") if p.name != "index.html"]) if exists else 0
        status.append({"key": key, "label": label, "path": str(path),
                       "exists": exists, "n_html": n_html})
    return status


@app.get("/robots.txt", response_class=PlainTextResponse)
def robots():
    return "User-agent: *\nDisallow: /\n"


@app.get("/health")
def health():
    if PUBLIC_MODE:
        return JSONResponse({"status": "ok"})
    sections = [{"key": s["key"], "exists": s["exists"], "n_html": s["n_html"]}
                for s in _section_status()]
    return JSONResponse({"status": "ok", "port": PORT, "sections": sections})


ACCESS_PAGE = PROJECT / "design/akses.html"
STUDIO_PAGE = PROJECT / "design/studio.html"


@app.get("/studio", response_class=HTMLResponse)
def studio_page():
    """Halaman Web Studio Canvas untuk Omnichannel Handoff (TASK-303)."""
    if not STUDIO_PAGE.is_file():
        return HTMLResponse("<p>Halaman Studio Canvas belum tersedia.</p>", status_code=503)
    return HTMLResponse(
        STUDIO_PAGE.read_text(encoding="utf-8"),
        headers={"Cache-Control": "no-cache"},
    )


@app.api_route("/api/v1/studio/{path:path}", methods=["GET", "POST", "PUT"])
async def studio_api_proxy(request: Request, path: str):
    """Mem-proxy pemanggilan API studio ke backend Satria (port 8105)."""
    satria_target = f"{SATRIA_STUDIO_URL}/api/v1/studio/{path}"
    if request.url.query:
        satria_target += f"?{request.url.query}"

    body = await request.body()
    headers = {
        k: v for k, v in request.headers.items()
        if k.lower() not in ("host", "content-length")
    }

    client = httpx.AsyncClient(timeout=60.0)
    try:
        req = client.build_request(request.method, satria_target, headers=headers, content=body)
        resp = await client.send(req, stream=True)
        return StreamingResponse(
            resp.aiter_raw(),
            status_code=resp.status_code,
            headers=dict(resp.headers),
            background=BackgroundTask(client.aclose),
        )
    except Exception as e:
        await client.aclose()
        return JSONResponse({"detail": f"Gagal menghubungi Satria Studio: {e}"}, status_code=502)


@app.get("/akses", response_class=HTMLResponse)
def access_page():
    if not ACCESS_PAGE.is_file():
        return HTMLResponse("<p>Halaman akses belum tersedia.</p>", status_code=503)
    return HTMLResponse(
        ACCESS_PAGE.read_text(encoding="utf-8"),
        headers={"Cache-Control": "no-cache"},
    )


@app.post("/api/akses/start")
async def access_start(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    phone = str(body.get("phone", "")).strip()
    if not phone:
        return JSONResponse({"detail": "invalid_phone"}, status_code=400)
    status, data = await _satria_call(
        "POST", "/api/v1/access/start", {"phone": phone}
    )
    if status != 200:
        return JSONResponse({"detail": "access_failed"}, status_code=502)
    return JSONResponse(data)


@app.get("/api/akses/flow/{flow_id}")
async def access_flow(flow_id: str):
    status, data = await _satria_call(
        "GET", f"/api/v1/access/flow/{quote(flow_id, safe='')}"
    )
    if status != 200:
        return JSONResponse({"detail": _access_error(status)}, status_code=404)
    return JSONResponse(data)


@app.post("/api/akses/complete")
async def access_complete(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    flow_id = str(body.get("flow_id", "")).strip()
    code = str(body.get("code", "")).strip()
    if not flow_id or not code:
        return JSONResponse({"detail": "invalid_request"}, status_code=400)
    status, data = await _satria_call(
        "POST",
        f"/api/v1/access/flow/{quote(flow_id, safe='')}/complete",
        {"code": code},
    )
    if status == 200 and data.get("token"):
        response = JSONResponse({"user": data.get("user")})
        _set_access_cookie(response, data["token"], request)
        return response
    return JSONResponse(
        {"detail": _access_error(status)},
        status_code=status if status in (401, 429, 404) else 502,
    )


@app.post("/api/akses/otp/request")
async def access_otp_request(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    phone = str(body.get("phone", "")).strip()
    if not phone:
        return JSONResponse({"detail": "invalid_phone"}, status_code=400)
    status, _data = await _satria_call(
        "POST", "/api/v1/access/otp/request", {"phone": phone}
    )
    if status != 200:
        return JSONResponse({"detail": "access_failed"}, status_code=502)
    return JSONResponse({"status": "sent"})


@app.post("/api/akses/otp/verify")
async def access_otp_verify(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    phone = str(body.get("phone", "")).strip()
    code = str(body.get("code", "")).strip()
    if not phone or not code:
        return JSONResponse({"detail": "invalid_request"}, status_code=400)
    status, data = await _satria_call(
        "POST", "/api/v1/access/otp/verify", {"phone": phone, "code": code}
    )
    if status == 200 and data.get("token"):
        response = JSONResponse({"user": data.get("user")})
        _set_access_cookie(response, data["token"], request)
        return response
    return JSONResponse(
        {"detail": _access_error(status)},
        status_code=status if status in (401, 429) else 502,
    )


@app.get("/api/akses/session")
async def access_session(request: Request):
    token = request.cookies.get(ACCESS_COOKIE)
    if not token:
        return JSONResponse({"detail": "unauthorized"}, status_code=401)
    status, data = await _satria_call(
        "GET", "/api/v1/access/session", token=token
    )
    if status != 200:
        return JSONResponse({"detail": "unauthorized"}, status_code=401)
    return JSONResponse(data)


@app.post("/api/akses/logout")
async def access_logout(request: Request):
    token = request.cookies.get(ACCESS_COOKIE)
    if token:
        await _satria_call("POST", "/api/v1/access/logout", token=token)
        _ACCESS_CACHE.pop(token, None)
    response = Response(status_code=204)
    response.delete_cookie(ACCESS_COOKIE, path="/")
    return response


PETA_PAGE = PROJECT / "design/landing-enduser.html"


def _load_peta():
    import importlib.util

    spec = importlib.util.spec_from_file_location("uu23_peta_data", Path(__file__).resolve().parent / "peta_data.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PETA = _load_peta()


@app.get("/", response_class=HTMLResponse)
def peta_substansi():
    if not PETA_PAGE.is_file():
        return HTMLResponse("<p>Halaman peta substansi belum dibangun.</p>", status_code=503)
    html_text = PETA.render(PETA_PAGE.read_text(encoding="utf-8"))
    if PUBLIC_MODE:
        html_text = re.sub(r'\s*·\s*<a href="/internal">.*?</a>', "", html_text, flags=re.IGNORECASE)
    last_modified = time.strftime("%a, %d %b %Y %H:%M:%S GMT",
                                 time.gmtime(PETA_PAGE.stat().st_mtime))
    return HTMLResponse(html_text, headers={"Last-Modified": last_modified,
                                            "Cache-Control": "no-cache"})


@app.get("/peta")
def peta_alias():
    return RedirectResponse("/", status_code=307)


@app.get("/peta/")
def peta_alias_slash():
    return RedirectResponse("/", status_code=307)


@app.get("/api/usulan")
def api_usulan(objek: str, id: str, sort: str = "instansi", arah: str = "asc", jenis: str = ""):
    try:
        data = PETA.daftar_usulan(objek, id, sort, arah, jenis)
    except KeyError as exc:
        return JSONResponse({"detail": str(exc).strip("'")}, status_code=400)
    return JSONResponse(data, headers={"Cache-Control": "no-cache"})


@app.get("/api/usulan/{rid}")
def api_detail(rid: str):
    try:
        data = PETA.detail_usulan(rid)
    except KeyError as exc:
        return JSONResponse({"detail": str(exc).strip("'")}, status_code=404)
    return JSONResponse(data, headers={"Cache-Control": "no-cache"})


def _load_dashboard():
    try:
        return json.loads(DASHBOARD.read_text(encoding="utf-8"))
    except Exception:
        return None


def _n(value):
    try:
        return f"{int(value):,}".replace(",", ".")
    except Exception:
        return str(value)


def _render_dashboard(d):
    s, h, k = d.get("summary", {}), d.get("hitl", {}), d.get("kualitas", {})
    pii = k.get("pii", {})
    lint = k.get("lint_master", {})
    progress = min(max(float(h.get("progress_pct", 0)), 0), 100)
    generated = html.escape(str(d.get("generated_at", "-")))
    sha = html.escape(str(d.get("master_sha256", ""))[:12])

    cards = [
        ("Dokumen", f'{_n(s.get("dokumen"))}', f'{_n(s.get("dokumen_daerah"))} daerah · {_n(s.get("dokumen_kl"))} K/L', ""),
        ("Record aktif", f'{_n(s.get("record_aktif"))}', f'{_n(s.get("record"))} total · {_n(s.get("digabung"))} digabung · {_n(s.get("fragmen"))} fragmen', ""),
        ("Terverifikasi", f'{_n(h.get("terverifikasi"))}/{_n(s.get("dokumen"))}', f'{h.get("progress_pct", 0)}% · {_n(h.get("belum"))} belum', "ok"),
        ("Review aktif", f'{_n(h.get("antrean"))}',
         f'{_n(h.get("belum"))} dokumen belum · riwayat {_n(h.get("riwayat"))}', ""),
        ("Arsip proyek", f'{_n(d.get("kanal", {}).get("arsip"))}', "project-scoped", ""),
        ("Lampiran aktif", f'{_n(s.get("lampiran_aktif"))}', f'{_n(s.get("lampiran"))} total', ""),
    ]
    card_html = "".join(
        f'<div class="card {cls}"><div class="k">{html.escape(t)}</div>'
        f'<div class="v">{v}</div><div class="s">{st}</div></div>'
        for t, v, st, cls in cards
    )

    art_rows = "".join(
        f'<tr><td><code>{html.escape(name)}</code></td><td>{_n(a.get("dokumen"))}</td>'
        f'<td>{_n(a.get("record"))}</td><td>{_n(a.get("record_aktif"))}</td>'
        f'<td>{_n(a.get("digabung"))}</td><td>{_n(a.get("fragmen"))}</td>'
        f'<td>{_n(a.get("lampiran"))}</td></tr>'
        for name, a in d.get("artefak", {}).items()
    )

    target_labels = {"BATANG_TUBUH": "Batang Tubuh", "LAMPIRAN_URUSAN": "Lampiran Urusan",
                     "KAJIAN_NARATIF": "Kajian Naratif"}
    target_rows = "".join(
        f'<tr><td>{html.escape(label)}</td><td>{_n(d.get("target_record", {}).get(key, 0))}</td></tr>'
        for key, label in target_labels.items()
    )
    kat_rows = "".join(
        f'<tr><td>{html.escape(str(key))}</td><td>{_n(val)}</td></tr>'
        for key, val in d.get("kategori_record", {}).items()
    )

    recent = "".join(
        f'<li><code>{html.escape(r.get("nama", ""))}</code> '
        f'<span class="muted">· {html.escape(str(r.get("mtime", "")))}</span></li>'
        for r in d.get("recent", [])
    )

    lint_batch = f'{_n(k.get("lint_batch_lolos"))}/{_n(k.get("lint_batch_total"))}'
    lint_master = "LOLOS" if lint.get("ok") else "GAGAL"
    pii_total = sum(int(v) for v in pii.values()) if pii else 0

    return f"""
<div class="cards">{card_html}</div>

<section class="panel">
  <h2>Progres HITL</h2>
  <div class="bar"><span style="width:{progress:.1f}%"></span></div>
  <p>{_n(h.get("terverifikasi"))} dari {_n(s.get("dokumen"))} dokumen <b>TERVERIFIKASI</b>
  ({h.get("progress_pct", 0)}%). Atestasi valid {_n(h.get("attestasi_valid"))}/{_n(h.get("attestasi_total"))}
  · stale {_n(h.get("attestasi_stale"))} · FLAG {_n(h.get("flag"))} · antrean {_n(h.get("antrean"))}
  · {_n(h.get("belum"))} dokumen belum diverifikasi.</p>
</section>

<div class="grid2">
  <section class="panel">
    <h2>Sebaran Artefak</h2>
    <table class="dash"><thead><tr><th>Artefak</th><th>Dok</th><th>Record</th><th>Aktif</th>
    <th>Gabung</th><th>Fragmen</th><th>Lampiran</th></tr></thead><tbody>{art_rows}</tbody></table>
  </section>
  <section class="panel">
    <h2>Target &amp; Kategori</h2>
    <table class="dash"><thead><tr><th>Target UU 23</th><th>Record</th></tr></thead>
    <tbody>{target_rows}</tbody></table>
    <table class="dash" style="margin-top:10px"><thead><tr><th>Kategori</th><th>Record</th></tr></thead>
    <tbody>{kat_rows}</tbody></table>
  </section>
</div>

<div class="grid2">
  <section class="panel">
    <h2>Kesehatan Data</h2>
    <ul class="health">
      <li><b>Lint master:</b> <span class="{ 'ok' if lint.get('ok') else 'warn' }">{lint_master}</span> — {html.escape(str(lint.get('pesan', '')))}</li>
      <li><b>Lint batch:</b> {lint_batch} LOLOS</li>
      <li><b>PII:</b> <span class="{'ok' if pii_total == 0 else 'warn'}">{_n(pii_total)} temuan</span>
          (email {_n(pii.get('email', 0))} · telepon {_n(pii.get('telepon', 0))} · NIP {_n(pii.get('nip', 0))})</li>
      <li><b>Tak terpetakan:</b> {_n(s.get('tak_terpetakan'))} · <b>nol-butir:</b> {_n(s.get('nol_butir'))}
          · <b>dikonsolidasi:</b> {_n(s.get('dikonolidasi'))}</li>
      <li><b>Atestasi invalid:</b> {_n(h.get('attestasi_stale'))} · <b>FLAG:</b> {_n(h.get('flag'))}</li>
    </ul>
  </section>
  <section class="panel">
    <h2>Akses Cepat</h2>
    <div class="links">
      <a href="/dokumen/">Dokumen ({_n(d.get('kanal', {}).get('dokumen'))})</a>
      <a href="/arsip/">Arsip ({_n(d.get('kanal', {}).get('arsip'))})</a>
      <a href="/review/">Antrean Review ({_n(d.get('kanal', {}).get('review'))})</a>
      <a href="/review/riwayat/">Riwayat ({_n(d.get('kanal', {}).get('riwayat'))})</a>
      <a href="/insight">Panel Insight</a>
      <a href="{html.escape(PUBLIC_BASE)}/" target="_blank" rel="noreferrer">Buka kanal publik</a>
    </div>
    <h3>Artifact Terbaru</h3>
    <ul class="recent">{recent}</ul>
  </section>
</div>

<p class="muted">Dashboard cache: {generated} · master <code>{sha}…</code> · sumber: manifest, master,
atestasi, dan kanal HTML. Jalankan <code>scripts/build_dashboard_status.py</code> setelah perubahan.</p>
"""
def _internal_page():
    blocks = []
    for s in _section_status():
        if s["exists"]:
            files = sorted(p.name for p in Path(s["path"]).glob("*.html") if p.name != "index.html")
            if files:
                links = "".join(
                    f'<li><a href="/{s["key"]}/{html.escape(name)}">{html.escape(name)}</a></li>'
                    for name in files[:40]
                )
                more = "" if len(files) <= 40 else f"<li><i>… {len(files) - 40} berkas lain</i></li>"
                body = f'<ul class="files">{links}{more}</ul>'
            else:
                body = '<p class="kosong">(tidak ada berkas)</p>'
        else:
            body = '<p class="kosong">(direktori belum tersedia)</p>'
        blocks.append(
            f'<section><h2><a href="/{s["key"]}/">{html.escape(s["label"])}</a> '
            f'<span class="n">{s["n_html"]} berkas</span></h2>'
            f'<p class="path"><code>{html.escape(s["path"])}</code></p>{body}</section>'
        )
    dash = _load_dashboard()
    main_content = _render_dashboard(dash) if dash else "".join(blocks)
    sidebar = SB.render("internal", [], public=False)
    return f"""<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kanal Baca — Evaluasi UU 23 2014</title>
<style>
 :root{{--bg:#f7f8fa;--panel:#fff;--ink:#1f2430;--muted:#5b6472;--line:#e3e7ee;
   --brand:#1b4965;--brand-soft:#e8f0f5;--hover:#f2f6f9}}
 *{{box-sizing:border-box}}
 body{{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;background:var(--bg);
   color:var(--ink);font-size:14px;line-height:1.55}}
 .layout{{display:flex;align-items:flex-start}}
 {SB.CSS}
 main{{flex:1;min-width:0;padding:22px 26px 80px;max-width:1100px}}
 h1{{font-size:1.5rem;color:#1b4965;margin-top:6px}}
 section{{margin:1.25rem 0;padding:1rem 1.25rem;border:1px solid var(--line);border-radius:10px;background:#fff}}
 h2{{font-size:1.05rem;margin:0 0 .25rem}}
 h2 a{{color:#1b4965;text-decoration:none}} .n{{color:#6b7280;font-size:.8rem;font-weight:400}}
 .path code{{font-size:.75rem;color:#5b6472}}
 ul.files{{margin:.5rem 0 0;padding-left:1.1rem;columns:2}}
 @media(max-width:640px){{ul.files{{columns:1}}}}
 .kosong{{color:#98a0ab;font-style:italic}}
 .cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px;margin:14px 0}}
 .card{{background:#fff;border:1px solid var(--line);border-radius:10px;padding:12px 14px}}
 .card .k{{color:var(--muted);font-size:11.5px;text-transform:uppercase;letter-spacing:.04em}}
 .card .v{{font-size:24px;font-weight:700;color:var(--brand);margin:2px 0}}
 .card .s{{color:var(--muted);font-size:12px}}
 .card.ok{{border-color:#b7e4c7;background:#f3fbf6}}
 .bar{{height:10px;background:#e8edf3;border-radius:999px;overflow:hidden;margin:8px 0}}
 .bar span{{display:block;height:100%;background:var(--brand)}}
 .grid2{{display:grid;grid-template-columns:1fr 1fr;gap:14px}}
 @media(max-width:900px){{.grid2{{grid-template-columns:1fr}}}}
 table.dash{{width:100%;border-collapse:collapse;font-size:13px}}
 table.dash th,table.dash td{{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left}}
 table.dash th{{background:#eef2f7;color:var(--brand);font-size:12px}}
 .ok{{color:#166534;font-weight:600}} .warn{{color:#92400e;font-weight:600}}
 .links{{display:flex;gap:8px;flex-wrap:wrap}}
 .links a{{display:inline-block;background:var(--brand-soft);color:var(--brand);text-decoration:none;
   padding:6px 10px;border-radius:7px;font-size:13px}}
 .recent{{margin:6px 0 0;padding-left:18px}} .recent li{{margin:3px 0}}
 .health{{margin:6px 0 0;padding-left:18px}} .health li{{margin:4px 0}}
 footer{{margin-top:2rem;color:#6b7280;font-size:.8rem}}
</style></head><body>
<div class="layout">
 {sidebar}
 <main>
  <h1>Portal Evaluasi Kebijakan — UU No. 23 Tahun 2014</h1>
  <p>Sistem Repositori Statis Dokumen Kerja dan Analisis Yuridis Evaluasi Regulasi Pemerintahan Daerah. Konten telaah dan arsip telah
  <b>disanitasi Pelindungan Data Pribadi (Bebas PII)</b>. Tanpa rujukan jaringan eksternal.</p>
  <p><a href="/" style="display:inline-block;background:#1b4965;color:#fff;text-decoration:none;
    padding:8px 14px;border-radius:7px;font-weight:600">&larr; Kembali ke Sistem Pemetaan Substansi</a></p>
  {main_content}
  <footer>Kertas Kerja Resmi — Digenerate oleh <code>serve/serve_reports.py</code> (TASK-209 / TASK-297). Data otentik tidak diubah.</footer>
 </main>
</div>
{SB.JS}
</body></html>"""


if not PUBLIC_MODE:
    app.add_api_route("/internal", _internal_page, response_class=HTMLResponse, methods=["GET"])

if not PUBLIC_MODE and REVIEW_ARSIP_DIR.is_dir():
    app.mount("/review/riwayat", StaticFiles(directory=str(REVIEW_ARSIP_DIR), html=True),
              name="review-riwayat")

for _key, _label, _path in SECTIONS:
    if PUBLIC_MODE and _key == "review":
        continue
    if _path.is_dir():
        app.mount(f"/{_key}", StaticFiles(directory=str(_path), html=True), name=_key)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=PORT, server_header=False)
