#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""canvas_preview.py — Engine Canvas Viewer Terproteksi (Secure View-Only Canvas) (TASK-301).

Menyajikan penampil naskah PDF sumber berbasis HTML5 <canvas> per-halaman (rasterisasi PyMuPDF)
tanpa mengekspos berkas PDF mentah, menonaktifkan klik kanan, tombol unduh, dan dialog cetak,
serta membubuhkan Dynamic Watermark Overlay:
  "PREVIEW TERBATAS KEMENDAGRI — {NAMA} / {NIP} — {WAKTU}"
"""

from __future__ import annotations

import html
import os
import sys
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response

MCP_ROOT = Path("/home/aseps/MCP")

try:
    from serve.pdf_archive_concierge import (
        SATRIA_WA_NUMBER,
        _send_wa_notification,
        approve_pdf_request_by_id,
        ensure_sumber_pdf,
        issue_canvas_token,
        resolve_document_slug,
        verify_and_consume_canvas_token,
        verify_canvas_render_token,
    )
except ImportError:
    try:
        from .pdf_archive_concierge import (
            SATRIA_WA_NUMBER,
            _send_wa_notification,
            approve_pdf_request_by_id,
            ensure_sumber_pdf,
            issue_canvas_token,
            resolve_document_slug,
            verify_and_consume_canvas_token,
            verify_canvas_render_token,
        )
    except ImportError:
        SATRIA_WA_NUMBER = "6285217973038"

        async def _send_wa_notification(phone: str, text: str) -> bool:
            return False

        def approve_pdf_request_by_id(request_id: str, approver_phone: str, approve_key: str | None = None):
            return False, "concierge_module_offline", None

        def ensure_sumber_pdf(slug: str):
            return None

        def issue_canvas_token(**kwargs):
            return {"token": "dummy", "render_token": "dummy"}

        def resolve_document_slug(slug: str):
            return {"slug": slug, "instansi": slug}

        def verify_and_consume_canvas_token(**kwargs):
            return None

        def verify_canvas_render_token(**kwargs):
            return None

router = APIRouter(tags=["canvas_preview"])

_PREVIEW_BOT_AGENTS = (
    "whatsapp",
    "facebookexternalhit",
    "twitterbot",
    "telegrambot",
    "slackbot",
)


TRUST_PROXY = os.environ.get("UU23_TRUST_PROXY", "0").strip() == "1"


def _client_ip(request: Request) -> str:
    if TRUST_PROXY:
        for header in ("cf-connecting-ip", "x-forwarded-for"):
            val = request.headers.get(header)
            if val:
                return val.split(",")[-1].strip() if header == "x-forwarded-for" else val.strip()
    return request.client.host if request.client else "unknown"


def _is_link_preview_bot(request: Request) -> bool:
    if request.method.upper() == "HEAD":
        return True
    ua = (request.headers.get("user-agent") or "").lower()
    return any(bot in ua for bot in _PREVIEW_BOT_AGENTS)


def _wa_request_url(slug: str) -> str:
    wa_num = os.getenv("SATRIA_WHATSAPP_NUMBER", SATRIA_WA_NUMBER)
    text = f"Halo SATRIA, saya ingin preview PDF sumber kode: {slug}"
    return f"https://wa.me/{wa_num}?text={quote(text)}"


def _render_denied_html(slug: str, reason: str) -> str:
    esc_slug = html.escape(slug)
    esc_reason = html.escape(reason)
    wa_url = html.escape(_wa_request_url(slug))
    return f"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Akses Canvas Terproteksi — {esc_slug}</title>
<style>
  :root{{--bg:#0f172a;--card:#1e293b;--ink:#f8fafc;--muted:#94a3b8;--brand:#38bdf8;--wa:#16a34a;--line:#334155}}
  *{{box-sizing:border-box}}
  body{{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;
    padding:24px;background:var(--bg);color:var(--ink);
    font-family:system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif}}
  .card{{max-width:520px;width:100%;background:var(--card);border:1px solid var(--line);
    border-radius:14px;padding:28px 24px;box-shadow:0 20px 50px rgba(0,0,0,.4)}}
  .badge{{display:inline-block;background:rgba(239,68,68,.18);color:#fca5a5;
    padding:4px 10px;border-radius:999px;font-size:12px;font-weight:700}}
  h1{{font-size:20px;margin:12px 0 8px}}
  p{{color:var(--muted);font-size:14px;line-height:1.6;margin:8px 0}}
  .btn{{display:inline-block;margin-top:16px;padding:11px 18px;border-radius:9px;
    background:var(--wa);color:#fff;text-decoration:none;font-weight:700;font-size:14px}}
  .back{{display:inline-block;margin-top:12px;margin-left:10px;color:var(--brand);
    text-decoration:none;font-size:13.5px}}
</style>
</head>
<body>
<main class="card">
  <span class="badge">🔒 TOKEN PREVIEW TIDAK VALID / KEDALUWARSA</span>
  <h1>Pratinjau Canvas Terproteksi ({esc_slug})</h1>
  <p>{esc_reason}</p>
  <p>Tautan <i>In-App Canvas Preview</i> bersifat sekali-pakai (<i>one-time token</i>) demi kepatuhan
  UU Nomor 27 Tahun 2022 tentang Pelindungan Data Pribadi (UU PDP).</p>
  <a class="btn" href="{wa_url}" target="_blank" rel="noopener noreferrer">
    💬 Minta Tautan Preview Baru via WhatsApp SATRIA
  </a>
  <a class="back" href="/dokumen/{esc_slug}.html">&larr; Kembali ke Dokumen</a>
</main>
</body>
</html>"""


@router.get("/preview/canvas/{slug}", response_class=HTMLResponse)
async def canvas_viewer_page(
    slug: str,
    request: Request,
    auth: str = Query(default=""),
):
    doc_info = resolve_document_slug(slug)
    canonical_slug = doc_info["slug"] if doc_info else slug
    instansi = doc_info["instansi"] if doc_info else canonical_slug

    # Jangan habiskan one-time token jika request berasal dari bot preview link WhatsApp
    if _is_link_preview_bot(request):
        return HTMLResponse(
            f"<!DOCTYPE html><html><head><title>Preview Canvas {html.escape(canonical_slug)}</title></head>"
            f"<body>Pratinjau Naskah Terproteksi Kemendagri — {html.escape(canonical_slug)}</body></html>"
        )

    if not auth:
        user = getattr(request.state, "user", None)
        mode = os.environ.get("UU23_SERVE_MODE", "internal").strip().lower()
        if not user and mode != "public":
            user = {
                "user_id": "internal",
                "name": os.environ.get("UU23_INTERNAL_USER_NAME", "Analis Internal Kemendagri"),
                "phone": os.environ.get("UU23_INTERNAL_USER_PHONE", "081200000000"),
                "nip": os.environ.get("UU23_INTERNAL_USER_NIP", "198500000000000000"),
                "role": os.environ.get("UU23_INTERNAL_USER_ROLE", "analyst"),
            }

        if user:
            # Pengguna telah terotentikasi (login web portal / internal)
            user_name = user.get("name") or user.get("full_name") or "Pengguna Terverifikasi"
            user_phone = user.get("phone") or user.get("phone_number") or user.get("user_id") or "internal"
            user_nip = user.get("nip") or "ASN Terverifikasi"
            user_role = user.get("role") or "analyst"
            is_admin = str(user_role).lower() in ("admin", "superadmin", "super_admin")

            token_obj = issue_canvas_token(
                slug=canonical_slug,
                phone=user_phone,
                user_id=user.get("user_id") or user_phone,
                full_name=user_name,
                nip=user_nip,
                role=user_role,
                is_admin=is_admin,
            )
            auth = token_obj["token"]
        else:
            return HTMLResponse(
                _render_denied_html(
                    canonical_slug,
                    "Anda belum terotentikasi. Silakan masuk (login) ke portal Evaluasi UU 23/2014 atau ajukan permohonan akses melalui SATRIA WhatsApp Concierge.",
                ),
                status_code=403,
            )

    token_data = verify_and_consume_canvas_token(
        slug=canonical_slug,
        raw_token=auth,
        client_ip=_client_ip(request),
        consume=True,
    )
    if not token_data:
        return HTMLResponse(
            _render_denied_html(
                canonical_slug,
                "Token akses sekali-pakai ini sudah pernah digunakan, tidak cocok dengan kode dokumen, atau telah melewati masa berlaku.",
            ),
            status_code=403,
        )

    pdf_path = ensure_sumber_pdf(canonical_slug)
    if not pdf_path or not pdf_path.is_file():
        return HTMLResponse(
            _render_denied_html(canonical_slug, "Berkas PDF sumber belum tersedia pada repositori lokal."),
            status_code=404,
        )

    import fitz

    pdf_doc = fitz.open(str(pdf_path))
    total_pages = len(pdf_doc)
    pdf_doc.close()

    watermark_text = token_data["watermark_text"]
    render_token = token_data["render_token"]
    full_name = token_data["full_name"]
    nip = token_data["nip"]
    role = token_data["role"]
    opened_at = token_data["opened_at_wib"]

    esc_slug = html.escape(canonical_slug)
    esc_instansi = html.escape(instansi)
    esc_watermark = html.escape(watermark_text)
    esc_name = html.escape(full_name)
    esc_nip = html.escape(nip)
    esc_role = html.escape(role)
    esc_time = html.escape(opened_at)
    esc_rt = html.escape(render_token)

    # Susun slot canvas per halaman beserta lapisan Dynamic Watermark Overlay
    repeated_wm = "".join(
        f'<span class="wm-item">{esc_watermark}</span>' for _ in range(18)
    )
    pages_html = "\n".join(
        f"""
        <section class="canvas-page-card" data-page="{p}">
          <div class="page-head">Halaman {p} dari {total_pages} &middot; <code>{esc_slug}</code></div>
          <div class="canvas-stage">
            <canvas id="pdf-canvas-{p}" class="pdf-page-canvas" data-page="{p}"></canvas>
            <div class="watermark-overlay" aria-hidden="true">{repeated_wm}</div>
          </div>
        </section>
        """
        for p in range(1, total_pages + 1)
    )

    page_html = f"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Canvas Preview Terbatas — {esc_slug}</title>
<style>
  :root{{--bg:#0b1120;--panel:#1e293b;--ink:#f1f5f9;--muted:#94a3b8;--brand:#38bdf8;
    --line:#334155;--warn-bg:#1e293b;--warn-line:#0284c7}}
  *{{box-sizing:border-box;-webkit-user-select:none;user-select:none;-webkit-touch-callout:none}}
  body{{margin:0;background:var(--bg);color:var(--ink);
    font-family:system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;font-size:14px}}
  header.sec-bar{{position:sticky;top:0;z-index:50;background:rgba(15,23,42,.95);
    backdrop-filter:blur(8px);border-bottom:1px solid var(--line);
    padding:10px 18px;display:flex;align-items:center;gap:14px;flex-wrap:wrap}}
  .title-wrap h1{{font-size:15px;margin:0;color:#fff;font-weight:700}}
  .title-wrap .sub{{font-size:12px;color:var(--muted)}}
  .grow{{flex:1}}
  .badge-sec{{background:rgba(16,185,129,.16);color:#6ee7b7;border:1px solid rgba(16,185,129,.35);
    padding:4px 10px;border-radius:999px;font-size:11.5px;font-weight:700}}
  .badge-role{{background:rgba(56,189,248,.16);color:#7dd3fc;border:1px solid rgba(56,189,248,.35);
    padding:4px 10px;border-radius:999px;font-size:11.5px;font-weight:700}}
  .zoom-controls{{display:flex;align-items:center;gap:6px}}
  .zoom-controls button{{background:#334155;color:#fff;border:1px solid #475569;
    border-radius:6px;padding:5px 10px;font-size:13px;font-weight:700;cursor:pointer}}
  .zoom-controls span{{min-width:48px;text-align:center;font-size:12px;color:var(--muted)}}
  .pdp-banner{{max-width:980px;margin:16px auto 8px;padding:12px 16px;background:var(--panel);
    border:1px solid var(--warn-line);border-left:4px solid var(--brand);border-radius:8px;
    font-size:12.5px;color:#e2e8f0;line-height:1.55}}
  .viewer-wrap{{max-width:980px;margin:12px auto 80px;padding:0 14px;display:flex;
    flex-direction:column;gap:22px;align-items:center}}
  .canvas-page-card{{background:#111827;border:1px solid var(--line);border-radius:10px;
    padding:12px;box-shadow:0 12px 32px rgba(0,0,0,.45);max-width:100%;overflow:auto}}
  .page-head{{font-size:12px;color:var(--muted);margin-bottom:8px;display:flex;
    justify-content:space-between;align-items:center}}
  .canvas-stage{{position:relative;display:inline-block;background:#fff;border-radius:4px;overflow:hidden}}
  canvas.pdf-page-canvas{{display:block;max-width:100%;height:auto;pointer-events:none}}
  .watermark-overlay{{position:absolute;inset:0;pointer-events:none;z-index:20;
    display:grid;grid-template-columns:repeat(2,1fr);gap:36px 24px;padding:28px;
    overflow:hidden;align-content:space-around;justify-items:center}}
  .wm-item{{transform:rotate(-26deg);font-size:12px;font-weight:700;letter-spacing:.04em;
    color:rgba(185,28,28,.17);text-align:center;white-space:nowrap;
    text-shadow:0 0 1px rgba(255,255,255,.3);user-select:none}}
  @media print{{
    body,html{{display:none !important;visibility:hidden !important}}
  }}
</style>
</head>
<body oncontextmenu="return false;" ondragstart="return false;" onselectstart="return false;">
<header class="sec-bar">
  <div class="title-wrap">
    <h1>📄 {esc_instansi} (<code>{esc_slug}</code>)</h1>
    <div class="sub">Pemohon: <b>{esc_name}</b> ({esc_nip}) &middot; Waktu: {esc_time}</div>
  </div>
  <span class="grow"></span>
  <span class="badge-role">{esc_role}</span>
  <span class="badge-sec">🔒 View-Only Canvas &middot; Tanpa Unduh &middot; Print-Disabled</span>
  <div class="zoom-controls" aria-label="Pengatur Zoom">
    <button type="button" id="z-out" title="Perkecil">−</button>
    <span id="z-val">100%</span>
    <button type="button" id="z-in" title="Perbesar">+</button>
  </div>
  <a href="/dokumen/{esc_slug}.html" style="color:#7dd3fc;text-decoration:none;font-size:12.5px;font-weight:600">
    &larr; Kembali ke Teks Teredaksi
  </a>
</header>

<aside class="pdp-banner">
  <b>Pemberitahuan Keamanan &amp; Kepatuhan UU PDP No. 27 Tahun 2022:</b><br>
  Dokumen fisik asli ini disajikan dalam mode <b>Secure View-Only Canvas</b> (tanpa opsi unduh publik dan cetak).
  Seluruh halaman dibubuhi tanda air dinamis (<code>{esc_watermark}</code>) dan pembukaan sesi ini telah tercatat
  secara permanen pada basis data audit keamanan <code>satria_access.db</code>.
</aside>

<main class="viewer-wrap" id="canvas-container"
      data-slug="{esc_slug}"
      data-rt="{esc_rt}"
      data-watermark="{esc_watermark}"
      data-pages="{total_pages}">
  {pages_html}
</main>

<script>
(function() {{
  "use strict";
  const container = document.getElementById("canvas-container");
  const slug = container.getAttribute("data-slug");
  const rt = container.getAttribute("data-rt");
  const watermark = container.getAttribute("data-watermark");
  const totalPages = parseInt(container.getAttribute("data-pages") || "1", 10);

  // Proteksi interaksi: blokir klik kanan, drag, copy, print, dan pintasan simpan/cetak
  document.addEventListener("contextmenu", function(e) {{ e.preventDefault(); return false; }}, true);
  document.addEventListener("dragstart", function(e) {{ e.preventDefault(); return false; }}, true);
  document.addEventListener("copy", function(e) {{ e.preventDefault(); return false; }}, true);
  window.print = function() {{
    alert("Pencetakan dinonaktifkan pada Mode Preview Terbatas Kemendagri (UU PDP No. 27/2022).");
  }};
  window.addEventListener("keydown", function(e) {{
    const key = (e.key || "").toLowerCase();
    if ((e.ctrlKey || e.metaKey) && (key === "p" || key === "s" || key === "u")) {{
      e.preventDefault();
      e.stopPropagation();
      return false;
    }}
  }}, true);

  function drawCanvasWatermark(ctx, width, height) {{
    ctx.save();
    ctx.font = "bold 15px sans-serif";
    ctx.fillStyle = "rgba(185, 28, 28, 0.14)";
    ctx.textAlign = "center";
    ctx.rotate(-26 * Math.PI / 180);
    for (let y = -height; y < height * 1.5; y += 170) {{
      for (let x = -width; x < width * 1.5; x += 560) {{
        ctx.fillText(watermark, x, y);
      }}
    }}
    ctx.restore();
  }}

  function renderPage(pageNum) {{
    const canvas = document.getElementById("pdf-canvas-" + pageNum);
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const img = new Image();
    img.onload = function() {{
      canvas.width = img.naturalWidth || 900;
      canvas.height = img.naturalHeight || 1200;
      ctx.drawImage(img, 0, 0);
      drawCanvasWatermark(ctx, canvas.width, canvas.height);
    }};
    img.src = "/preview/canvas/" + encodeURIComponent(slug) + "/page/" + pageNum + "?rt=" + encodeURIComponent(rt);
  }}

  for (let p = 1; p <= totalPages; p++) {{
    renderPage(p);
  }}

  let zoom = 100;
  const zVal = document.getElementById("z-val");
  function applyZoom() {{
    zVal.textContent = zoom + "%";
    document.querySelectorAll("canvas.pdf-page-canvas").forEach(function(c) {{
      c.style.width = zoom + "%";
    }});
  }}
  document.getElementById("z-in").addEventListener("click", function() {{
    if (zoom < 180) {{ zoom += 15; applyZoom(); }}
  }});
  document.getElementById("z-out").addEventListener("click", function() {{
    if (zoom > 55) {{ zoom -= 15; applyZoom(); }}
  }});
}})();
</script>
</body>
</html>"""
    return HTMLResponse(
        page_html,
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate",
            "Pragma": "no-cache",
            "X-Robots-Tag": "noindex, nofollow, noarchive",
        },
    )


@router.get("/preview/canvas/{slug}/page/{page_num}")
async def canvas_page_bitmap(
    slug: str,
    page_num: int,
    rt: str = Query(default=""),
):
    token_data = verify_canvas_render_token(slug=slug, raw_render_token=rt)
    if not token_data:
        return JSONResponse({"detail": "unauthorized_canvas_session"}, status_code=403)

    pdf_path = ensure_sumber_pdf(token_data["slug"])
    if not pdf_path or not pdf_path.is_file():
        return JSONResponse({"detail": "pdf_not_found"}, status_code=404)

    import fitz

    pdf_doc = fitz.open(str(pdf_path))
    try:
        if page_num < 1 or page_num > len(pdf_doc):
            return JSONResponse({"detail": "page_out_of_range"}, status_code=404)
        page = pdf_doc[page_num - 1]
        pix = page.get_pixmap(dpi=144, alpha=False)
        png_bytes = pix.tobytes("png")
    finally:
        pdf_doc.close()

    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate",
            "Content-Disposition": "inline",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/preview/approve/{request_id}", response_class=HTMLResponse)
async def one_click_approve_endpoint(
    request_id: str,
    request: Request,
    key: str = Query(default=""),
    confirm: str = Query(default=""),
):
    """Endpoint One-Click Approval bagi Administrator dengan proteksi link unfurler."""
    if _is_link_preview_bot(request):
        return HTMLResponse(
            "<!DOCTYPE html><html><head><title>Persetujuan Dokumen</title></head>"
            "<body>Pratinjau persetujuan dokumen SATRIA</body></html>"
        )

    clean_req_id = html.escape(request_id)
    clean_key = html.escape(key)

    if not key:
        return HTMLResponse(
            f"<!DOCTYPE html><html lang='id'><head><meta charset='utf-8'>"
            f"<title>Persetujuan Gagal</title></head>"
            f"<body style='font-family:sans-serif;padding:32px;background:#0f172a;color:#f8fafc'>"
            f"<h2>⚠️ Kunci Persetujuan Tidak Disediakan</h2>"
            f"<p>Permohonan <code>{clean_req_id}</code> memerlukan kunci validasi (key).</p></body></html>",
            status_code=400,
        )

    # Proteksi konfirmasi manual untuk mencegah auto-trigger oleh bot/crawler preview
    if confirm != "1":
        return HTMLResponse(
            f"""<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Konfirmasi Persetujuan — {clean_req_id}</title>
<style>
  body{{font-family:system-ui,sans-serif;background:#0f172a;color:#f8fafc;display:flex;
    align-items:center;justify-content:center;min-height:100vh;margin:0;padding:24px}}
  .card{{max-width:540px;width:100%;background:#1e293b;border:1px solid #334155;
    border-radius:14px;padding:26px}}
  .badge{{color:#38bdf8;font-weight:700;font-size:12px;background:#0f172a;padding:4px 8px;border-radius:4px}}
  .btn{{display:inline-block;margin-top:16px;padding:12px 20px;border-radius:8px;
    background:#16a34a;color:#fff;text-decoration:none;font-weight:700;font-size:14px}}
</style></head><body>
<main class="card">
  <span class="badge">KONFIRMASI ADMINISTRATOR</span>
  <h2>Persetujuan Akses Dokumen: <code>{clean_req_id}</code></h2>
  <p>Anda akan menyetujui permohonan pratinjau dokumen sumber PDF dan menerbitkan token one-time canvas view-only bagi pemohon.</p>
  <a class="btn" href="/preview/approve/{clean_req_id}?key={clean_key}&confirm=1">
    ✅ Konfirmasi &amp; Setujui Sekarang
  </a>
</main></body></html>"""
        )

    approver_phone = os.environ.get("UU23_ADMIN_PHONE", "ADMIN_PORTAL")
    ok, msg, req_data = approve_pdf_request_by_id(
        request_id=request_id,
        approver_phone=approver_phone,
        approve_key=key,
    )
    if not ok or not req_data:
        return HTMLResponse(
            f"<!DOCTYPE html><html lang='id'><head><meta charset='utf-8'>"
            f"<title>Persetujuan Gagal</title></head>"
            f"<body style='font-family:sans-serif;padding:32px;background:#0f172a;color:#f8fafc'>"
            f"<h2>⚠️ Persetujuan Tidak Dapat Diproses</h2><p>{html.escape(msg)}</p></body></html>",
            status_code=400,
        )

    token_info = req_data["token_info"]
    user_notif = (
        "✅ *PERMOHONAN PREVIEW PDF DISETUJUI ADMINISTRATOR*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"Yth. Bapak/Ibu *{req_data.get('full_name')}* (`{req_data.get('nip')}`),\n\n"
        f"Permohonan akses preview naskah sumber kode *`{req_data['slug']}`* "
        f"telah disetujui oleh Administrator Sistem.\n\n"
        f"🔗 *Tautan Sekali-Pakai (Secure View-Only Canvas):*\n"
        f"{token_info['url']}\n"
        f"_(Path internal: `{token_info['relative_url']}`)_\n\n"
        "🛡️ *Ketentuan Keamanan Canvas:*\n"
        "• Beroperasi dalam mode *View-Only / Print-Disabled* (tanpa tombol unduh).\n"
        "• Dilengkapi *Dynamic Watermark Overlay* beridentitas NIP & waktu akses."
    )
    await _send_wa_notification(req_data["phone"], user_notif)

    return HTMLResponse(
        f"""<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>One-Click Approval Berhasil — {html.escape(req_data['request_id'])}</title>
<style>
  body{{font-family:system-ui,sans-serif;background:#0f172a;color:#f8fafc;display:flex;
    align-items:center;justify-content:center;min-height:100vh;margin:0;padding:24px}}
  .card{{max-width:560px;width:100%;background:#1e293b;border:1px solid #334155;
    border-radius:14px;padding:26px}}
  .ok{{color:#4ade80;font-weight:700;font-size:13px}}
  code{{background:#0f172a;padding:2px 6px;border-radius:4px;color:#7dd3fc}}
  a{{color:#38bdf8;word-break:break-all}}
</style></head><body>
<main class="card">
  <div class="ok">✅ ONE-CLICK APPROVAL BERHASIL</div>
  <h2>Permohonan {html.escape(req_data['request_id'])} Disetujui</h2>
  <p><b>Pemohon:</b> {html.escape(req_data.get('full_name') or '-')} (NIP: <code>{html.escape(req_data.get('nip') or '-')}</code>)</p>
  <p><b>Email Dinas:</b> <code>{html.escape(req_data.get('email_goid') or '-')}</code></p>
  <p><b>Dokumen:</b> <code>{html.escape(req_data['slug'])}</code></p>
  <p><b>Tautan One-Time Canvas:</b><br><a href="{html.escape(token_info['relative_url'])}">{html.escape(token_info['url'])}</a></p>
</main></body></html>"""
    )

