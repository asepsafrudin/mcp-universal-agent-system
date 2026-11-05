#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sidebar.py — menu navigasi lengkap (seksi + panel item) untuk kanal baca UU23.

Satu sumber markup+CSS+JS sidebar; dipakai oleh:
  - scripts/build_doc_html.py   (43 halaman dokumen + indeks)
  - serve/serve_reports.py      (landing)
  - scripts/redact_html_dir.py  (halaman review & arsip yang disuntik)

Menu = menu seksi tetap (Landing · Dokumen · Arsip · Review) + panel yang dapat
diisi: daftar dokumen (dengan pencarian), daftar arsip, daftar review, dan TOC.
"""

import html as _h
import os
from pathlib import Path

SECTIONS = [
    ("landing", "Sistem Informasi Pemetaan", "/"),
    ("internal", "Dashboard Eksekutif Internal", "/internal"),
    ("dokumen", "Daftar Aspirasi K/L & Pemda", "/dokumen/"),
    ("arsip", "Naskah Komparasi & Laporan Yuridis", "/arsip/matriks-komparasi-perubahan-uu23-redline.html"),
    ("review", "Instrumen Verifikasi & Telaah", "/review/"),
]

# Seksi publik: kanal publik tidak mengekspos dashboard internal & instrumen review
PUBLIC_SECTIONS = [
    ("landing", "Sistem Informasi Pemetaan", "/"),
    ("dokumen", "Daftar Aspirasi K/L & Pemda", "/dokumen/"),
    ("arsip", "Naskah Komparasi & Laporan Yuridis", "/arsip/matriks-komparasi-perubahan-uu23-redline.html"),
]

CSS = """
#sbnav{background:var(--panel,#fff);border-right:1px solid var(--line,#e3e7ee);width:300px;min-width:300px;
  height:100vh;overflow:auto;padding:14px 12px 40px;font-size:13px;line-height:1.45;box-sizing:border-box;
  transition:transform .2s ease}
.layout #sbnav{position:sticky;top:49px;height:calc(100vh - 49px)}
.sb-host-wrap #sbnav{position:fixed;left:0;top:0;z-index:50}
.sb-host{padding-left:300px;transition:padding-left .2s ease}
body.sb-collapsed .sb-host-wrap #sbnav{transform:translateX(-100%)}
body.sb-collapsed.sb-host{padding-left:0}
body.sb-collapsed header.topbar{padding-left:140px}
.sb-brand{font-weight:700;color:var(--brand,#1b4965);font-size:14px;margin:2px 4px 10px}
.sb-brand a{text-decoration:none;color:inherit}
.sb-brand .sb-sub{display:block;color:var(--muted,#5b6472);font-size:11px;font-weight:400}
.sb-brand-row{display:flex;align-items:center;justify-content:space-between}
.sb-toggle-btn{background:none;border:1px solid var(--line,#e3e7ee);border-radius:4px;
  cursor:pointer;color:var(--muted,#5b6472);padding:2px 6px;font-size:11px;line-height:1;transition:all .15s ease}
.sb-toggle-btn:hover{background:var(--hover,#f2f6f9);color:var(--ink,#1f2430);border-color:var(--brand,#1b4965)}
.sb-open-float{position:fixed;left:10px;top:8px;z-index:99;background:var(--panel,#fff);
  border:1px solid var(--line,#e3e7ee);border-radius:6px;box-shadow:0 2px 8px rgba(0,0,0,.12);
  padding:5px 10px;font-size:12px;font-weight:600;color:var(--brand,#1b4965);cursor:pointer;
  display:none;align-items:center;gap:6px;transition:all .15s ease}
.sb-open-float:hover{background:var(--brand-soft,#e8f0f5);border-color:var(--brand,#1b4965)}
body.sb-collapsed .sb-open-float{display:inline-flex}
.sb-sec{display:flex;flex-direction:column;gap:2px;margin-bottom:10px}
.sb-link{display:block;text-decoration:none;color:var(--muted,#5b6472);padding:6px 8px;border-radius:6px;
  border-left:3px solid transparent}
.sb-link:hover{background:var(--hover,#f2f6f9);color:var(--ink,#1f2430)}
.sb-link.active{background:var(--brand-soft,#e8f0f5);color:var(--brand,#1b4965);border-left-color:var(--brand,#1b4965);
  font-weight:600}
.sb-panel{margin:8px 0;border-top:1px solid var(--line,#e3e7ee);padding-top:8px}
.sb-panel>summary{cursor:pointer;font-weight:600;color:var(--ink,#1f2430);font-size:12.5px;margin-bottom:6px}
.sb-search{width:100%;padding:6px 8px;border:1px solid var(--line,#e3e7ee);border-radius:6px;font-size:12.5px;
  margin-bottom:6px}
.sb-docs,.sb-toc{display:flex;flex-direction:column}
.sb-docs a{display:block;text-decoration:none;color:var(--muted,#5b6472);padding:3px 8px;border-radius:5px;font-size:12px}
.sb-docs a:hover{background:var(--hover,#f2f6f9);color:var(--ink,#1f2430)}
.sb-docs a.current{background:#fff8e6;color:#8a5a00;font-weight:600}
.sb-fam{color:#98a0ab;font-size:10.5px}
.sb-toc a{display:block;text-decoration:none;color:var(--muted,#5b6472);padding:3px 8px;border-radius:5px;
  font-size:12px;border-left:2px solid transparent}
.sb-toc a:hover{background:var(--hover,#f2f6f9);color:var(--ink,#1f2430)}
.sb-toc a.lvl2{font-weight:700;color:var(--ink,#1f2430);margin-top:6px}
.sb-toc a.lvl3{padding-left:20px}
.sb-toc a.lvl4{padding-left:32px;font-size:11.5px}
.sb-toc a.active{background:var(--brand-soft,#e8f0f5);color:var(--brand,#1b4965);border-left-color:var(--brand,#1b4965)}
.hidden{display:none !important}
@media (max-width:900px){#sbnav{display:none}.sb-host{padding-left:0}}
@media print{#sbnav{display:none}.sb-host{padding-left:0}}
"""

JS = """<script>
function sbFilter(inp){
  var s=(inp.value||'').trim().toLowerCase();
  var box=inp.parentElement.querySelector('.sb-docs');
  if(!box) return;
  box.querySelectorAll('a').forEach(function(a){
    a.classList.toggle('hidden', !!s && a.textContent.toLowerCase().indexOf(s)<0);
  });
}
function sbToggle(){
  var c = document.body.classList.toggle('sb-collapsed');
  try { localStorage.setItem('sbnav_collapsed', c ? '1' : '0'); } catch(e){}
}
(function(){
  try {
    if(localStorage.getItem('sbnav_collapsed') === '1'){
      document.body.classList.add('sb-collapsed');
    }
  } catch(e){}
})();
</script>"""


def links(items, prefix, current=None):
    """items: (hrefname, label[, tag]) atau hrefname (str). prefix WAJIB diakhiri '/'."""
    out = []
    for it in items:
        if isinstance(it, (tuple, list)):
            href, label = it[0], (it[1] if len(it) > 1 else it[0])
            tag = it[2] if len(it) > 2 else ""
        else:
            href = label = it
            tag = ""
        tag_html = f' <span class="sb-fam">{_h.escape(tag)}</span>' if tag else ""
        cur = " current" if href == current else ""
        out.append(f'<a class="sb-doc{cur}" href="{prefix}{_h.escape(href)}">'
                   f'{_h.escape(label)}{tag_html}</a>')
    return "\n".join(out)


def scan(directory, prefix, labels=None):
    """Buat tautan dari *.html di direktori (kecuali index.html)."""
    d = Path(directory)
    if not d.is_dir():
        return ""
    items = []
    for p in sorted(d.glob("*.html")):
        if p.name == "index.html":
            continue
        label = (labels or {}).get(p.name, p.stem)
        items.append((p.name, label))
    return links(items, prefix)


def render(current, panels=None, toc_html="", toc_title="Isi halaman ini", public=None):
    if public is None:
        mode = os.environ.get("UU23_SERVE_MODE", "").strip().lower()
        is_public = (mode != "internal")
    else:
        is_public = bool(public)

    active_sections = PUBLIC_SECTIONS if is_public else SECTIONS
    seclinks = "\n".join(
        f'<a class="sb-link{" active" if key == current else ""}" href="{href}">{_h.escape(label)}</a>'
        for key, label, href in active_sections
    )
    brand_html = (
        '<div class="sb-brand">'
        '<div class="sb-brand-row">'
        '<a href="/">Evaluasi UU No. 23/2014</a>'
        '<button type="button" class="sb-toggle-btn" onclick="sbToggle()" title="Ciutkan menu portal">◀</button>'
        '</div>'
        '<span class="sb-sub">Pusat Inventarisasi Regulasi</span>'
        '</div>'
    )
    body = ""
    for p in (panels or []):
        if is_public:
            title_l = p.get("title", "").lower()
            links_content = p.get("links", "")
            if "review" in title_l or "instrumen telaah" in title_l or "/review/" in links_content:
                continue
            # Redundan dengan seksi utama "Naskah Komparasi & Laporan Yuridis"
            if title_l.startswith("arsip"):
                continue
        search = ('<input class="sb-search" type="search" placeholder="Cari dokumen…" oninput="sbFilter(this)">'
                  if p.get("search") else "")
        # Pada seksi arsip (naskah komparasi), tutup panel default agar tidak membingungkan pembaca
        is_open = p.get("open", False) if current == "arsip" else p.get("open", True)
        open_attr = " open" if is_open else ""
        body += (f'<details class="sb-panel"{open_attr}><summary>{_h.escape(p["title"])}</summary>'
                 f'{search}<div class="sb-docs">{p.get("links", "")}</div></details>')
    if toc_html:
        body += (f'<details class="sb-panel" open><summary>{_h.escape(toc_title)}</summary>'
                 f'<div class="sb-toc">{toc_html}</div></details>')
    return (
        '<button type="button" class="sb-open-float" onclick="sbToggle()" title="Buka menu portal">'
        '<span>☰</span> <span>Menu Portal</span></button>'
        f'<nav id="sbnav" aria-label="Menu">{brand_html}<div class="sb-sec">{seclinks}</div>{body}</nav>'
    )


def inject(page, current, panels=None, toc_html="", public=None):
    """Suntikkan sidebar (mode fixed) ke halaman HTML asing (mis. review / arsip)."""
    import re

    if 'id="sbnav"' in page:
        return page
    page = page.replace("</head>", f"<style>{CSS}</style></head>", 1)
    page = re.sub(r"<body([^>]*)>", r'<body\1 class="sb-host">', page, count=1)
    nav = f'<div class="sb-host-wrap">{render(current, panels, toc_html, public=public)}</div>'
    page = re.sub(r"(<body[^>]*>)", r"\1" + nav, page, count=1)
    return page.replace("</body>", JS + "</body>", 1)
