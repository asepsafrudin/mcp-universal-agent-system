#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_doc_html.py — generator halaman baca HTML per berkas klaster saran/masukan.

TASK-208 Fase 1. Read-only terhadap data: membaca klaster markdown
(`storage/processed/saran_masukan_atomik/markdown/{kl,daerah}/*.md`) lalu menulis
HTML turunan ke `storage/reports/saran_masukan_html/`.

Parser TIDAK difork: pipeline markdown (daftar ekstensi + `build_toc` +
`postprocess` + `redact_pii`) direuse dari
`workspace/evaluasi-uu23-2014/tools/upstream/render_matriks_html.py`.

Pemakaian:
    .venv/bin/python scripts/build_doc_html.py --family NARATIF_TANPA_MATRIKS
    .venv/bin/python scripts/build_doc_html.py --all
    .venv/bin/python scripts/build_doc_html.py --slug SARM_DAERAH_16_Kulon_Progo --source-tables
    .venv/bin/python scripts/build_doc_html.py --verify      # verbatim check
"""

import argparse
import hashlib
import html as htmllib
import importlib.util
import json
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import markdown

ROOT = Path("/home/aseps/MCP")
PROJECT = ROOT / "workspace/evaluasi-uu23-2014"
MANIFEST = PROJECT / "manifests/dokumen_sumber.json"
SRC_DIR = ROOT / "storage/processed/saran_masukan_atomik/markdown"
OUT_DIR = ROOT / "storage/reports/saran_masukan_html"
PUBLIK_DIR = ROOT / "storage/reports/saran_masukan_html_publik"
ARSIP_SRC = ROOT / "storage/reports/arsip_html_publik"
ARSIP_DIR = ROOT / "storage/reports/arsip_html_publik"
REVIEW_DIR = ROOT / "storage/reports/review_html_publik"
RENDERER = PROJECT / "tools/upstream/render_matriks_html.py"
SRC_BY_KATEGORI = {
    "KL": ROOT / "storage/reports/saran_masukan_kl_extracted",
    "DAERAH": ROOT / "storage/reports/saran_masukan_daerah_extracted",
}

# Daftar ekstensi WAJIB sama dengan renderer rujukan (satu parser).
MD_EXTENSIONS = ["tables", "attr_list", "sane_lists", "toc", "md_in_html"]
FAMILY_ORDER = [
    "NARATIF_TANPA_MATRIKS",
    "MATRIKS_USULAN_SAJA",
    "ADA_KOLOM_EKSISTING",
    "REDLINE_SEMULA_MENJADI",
    "TANPA_RECORD",
]


def load_renderer():
    """Muat renderer rujukan sebagai modul (impor dari path ber-hyphen)."""
    spec = importlib.util.spec_from_file_location("render_matriks_html", RENDERER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDERER_MOD = load_renderer()

SIDEBAR_PATH = PROJECT / "serve/sidebar.py"


def load_sidebar():
    spec = importlib.util.spec_from_file_location("uu23_sidebar", SIDEBAR_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SB = load_sidebar()


def sidebar_panels(all_docs, current_slug=None, include_docs=True):
    """Panel menu: Dokumen (cari)."""
    doc_items = [(f"{d['slug']}.html", d["slug"], d["family"]) for d in all_docs]
    cur = f"{current_slug}.html" if current_slug else None
    panels = []
    if include_docs:
        panels.append({"title": f"Dokumen ({len(all_docs)})",
                       "links": SB.links(doc_items, "/dokumen/", current=cur), "search": True})
    return panels


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def slug_of(md_name):
    stem = Path(md_name).stem
    return stem[:-6] if stem.endswith("_clean") else stem


def load_manifest_docs():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return data["dokumen"]


def collect_docs():
    """Petakan berkas klaster -> metadata gabungan (satu unit = satu berkas klaster)."""
    entries = load_manifest_docs()
    by_file = {}
    for d in entries:
        name = Path(d["berkas_bersih"]).name
        by_file.setdefault(name, []).append(d)

    files = sorted(p.name for p in SRC_DIR.glob("kl/*.md"))
    files += sorted(p.name for p in SRC_DIR.glob("daerah/*.md"))

    docs = []
    for name in files:
        group = by_file.get(name, [])
        family = group[0]["artefak_komparasi"] if group else "TANPA_RECORD"
        kategori = group[0]["kategori"] if group else ("KL" if name.startswith("SARM_KL") else "DAERAH")
        subdir = "kl" if name.startswith("SARM_KL") else "daerah"
        docs.append({
            "slug": slug_of(name),
            "md_name": name,
            "md_path": SRC_DIR / subdir / name,
            "family": family,
            "kategori": kategori,
            "entri": group,
            "n_record": sum(e.get("n_record", 0) for e in group),
            "source_paths": _source_paths(group),
        })
    return docs


def _source_paths(group):
    """Berkas sumber hulu (unik) untuk render tabel verbatim (TASK-214)."""
    out = []
    for e in group:
        name = Path(e.get("dokumen_sumber", "")).name
        base = SRC_BY_KATEGORI.get(e.get("kategori"))
        if name and base:
            path = base / name
            if path not in out:
                out.append(path)
    return out


def _strip_frontmatter_lines(text):
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                return lines[i + 1:]
    return lines


def extract_source_tables(path):
    """Ambil blok tabel markdown dari berkas sumber, verbatim + heading terdekat."""
    lines = _strip_frontmatter_lines(path.read_text(encoding="utf-8", errors="replace"))
    tables, cur, heading = [], [], ""
    for line in lines:
        m = re.match(r"^#{1,4}\s+(.+?)\s*$", line.strip())
        if m:
            heading = m.group(1)
        if line.strip().startswith("|"):
            cur.append(line)
        elif cur:
            tables.append((heading, cur))
            cur = []
    if cur:
        tables.append((heading, cur))
    return tables


def render_source_tables(doc):
    """Seksi tabel verbatim dari berkas sumber (bukan rekonstruksi dari record)."""
    blocks = []
    for path in doc.get("source_paths", []):
        if not path.is_file():
            continue
        for heading, block in extract_source_tables(path):
            md = markdown.Markdown(extensions=["tables"])
            table_html = md.convert("\n".join(block))
            label = heading or path.stem
            blocks.append(
                f'<div class="src-table"><h3>{htmllib.escape(label)}</h3>'
                f'<p class="srccap">Sumber: <code>{htmllib.escape(path.name)}</code></p>'
                f'<div class="tablewrap">{table_html}</div></div>'
            )
    if not blocks:
        return ""
    return ('<section id="matriks-sumber"><h2>Matriks Sumber (Verbatim)</h2>'
            '<p class="warn">Tabel dirender langsung dari tabel markdown berkas sumber — '
            'bukan rekonstruksi dari record.</p>' + "".join(blocks) + "</section>")


def _first_h1(md_text):
    for line in md_text.split("\n"):
        m = re.match(r"^#\s+(.+?)\s*$", line)
        if m:
            return m.group(1)
    return ""


def render_doc(doc, all_docs=None, redact=False):
    md_text = doc["md_path"].read_text(encoding="utf-8", errors="replace")
    md = markdown.Markdown(extensions=MD_EXTENSIONS)
    body = md.convert(md_text)
    body = RENDERER_MOD.postprocess(body)
    toc = RENDERER_MOD.build_toc(md.toc_tokens)

    instansi = ", ".join(e.get("asal_instansi") or "(kosong)" for e in doc["entri"]) or _first_h1(md_text)
    src_rows = "".join(
        f"<li><code>{htmllib.escape(e['dokumen_sumber'])}</code> "
        f"&middot; {e.get('n_record', 0)} butir"
        f"{' &middot; <i>terkonsolidasi ke ' + e['dikonolidasi_ke'] + '</i>' if e.get('dikonolidasi_ke') else ''}</li>"
        for e in doc["entri"]
    ) or "<li><i>tidak ada record di manifest</i></li>"

    n_lines = len(md_text.splitlines())
    sha = sha256_file(doc["md_path"])
    review_ref = "instrumen telaah dan verifikasi" if redact else '<a href="/review/">Harness Review HITL</a>'
    header = f"""
<h1>{htmllib.escape(instansi)}</h1>
<table class="info">
<tr><th>Kode dokumen</th><td><code>{doc['slug']}</code></td></tr>
<tr><th>Kategori</th><td>{doc['kategori']}</td></tr>
<tr><th>Keluarga format</th><td><span class="pill">{doc['family']}</span></td></tr>
<tr><th>Dokumen sumber</th><td><ul class="src">{src_rows}</ul></td></tr>
<tr><th>Jumlah butir usulan</th><td>{doc['n_record']}</td></tr>
<tr><th>Berkas klaster</th><td><code>{htmllib.escape(doc['md_name'])}</code> &middot; {n_lines} baris</td></tr>
<tr><th>sha256 sumber</th><td><code class="h">{sha}</code></td></tr>
<tr><th>Preview Berkas Asli</th><td><div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap"><a class="btn-canvas-preview" href="/preview/canvas/{htmllib.escape(doc['slug'])}" target="_blank" rel="noopener noreferrer">📄 Buka Pratinjau Naskah Asli (Canvas)</a> <a class="btn-wa-satria" href="https://wa.me/6285217973038?text=Halo%20SATRIA,%20saya%20ingin%20preview%20PDF%20sumber%20kode:%20{htmllib.escape(doc['slug'])}" target="_blank" rel="noopener noreferrer" style="font-size:11.5px;padding:4px 9px;opacity:0.85">💬 Alternatif via WhatsApp</a></div></td></tr>
</table>
<p class="warn">Halaman statis read-only (verbatim, tanpa paraphrase). Sumber teks:
<code>storage/processed/saran_masukan_atomik/markdown/</code>.
{'<b>Redaksi PII aktif</b> (kanal publik).' if redact else 'Tanpa redaksi (salinan kerja internal).'}</p>
<p class="warn">Lampiran atomik di halaman ini adalah <b>snapshot hasil ekstraksi</b>. Status kanonik
terkini (target, bidang, label, fragmen) diverifikasi lewat {review_ref}
dan matriks arsip; nilainya dapat berbeda dari snapshot ini.</p>"""

    footer = f"""
<footer id="jejak">
  <p><b>Asal:</b> klaster atomik <code>{htmllib.escape(doc['md_name'])}</code> &middot;
  manifest <code>workspace/evaluasi-uu23-2014/manifests/dokumen_sumber.json</code> &middot;
  keluarga <span class="pill">{doc['family']}</span> &middot; {doc['n_record']} butir usulan.</p>
  <p>Digenerate {datetime.now():%Y-%m-%d %H:%M} oleh <code>scripts/build_doc_html.py</code> (TASK-208).
  Verbatim 100%; tanpa rujukan jaringan.</p>
</footer>"""

    all_docs = all_docs or collect_docs()
    sidebar = SB.render("dokumen", sidebar_panels(all_docs, doc["slug"]), toc)
    extra = render_source_tables(doc) if doc.get("with_source_tables") else ""
    page = (PAGE_TEMPLATE
            .replace("__SB_CSS__", SB.CSS)
            .replace("__SB_JS__", SB.JS)
            .replace("__SIDEBAR__", sidebar)
            .replace("__TITLE__", htmllib.escape(f"{doc['slug']} — Saran/Masukan"))
            .replace("__HEADING__", htmllib.escape(instansi))
            .replace("__META__", f"{doc['kategori']} &middot; {doc['family']} &middot; {n_lines} baris")
            .replace("__BODY____FOOTER__", body + extra + footer)
            .replace("__HEADER__", header))
    # Catatan: redaksi PII TIDAK diterapkan di sini — pemanggil yang menerapkan
    # (agar laporan redaksi dapat menghitung pola pada halaman pra-redaksi).
    return page


PII_PATTERNS = {
    "NIP/NIK/rekening (16–19 digit)": re.compile(r"\b\d{16,19}\b"),
    "NIP berspasi (18 digit)": re.compile(r"\b\d{8}[\s.]?\d{6}[\s.]?\d[\s.]?\d{3}\b"),
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "telepon seluler": re.compile(r"(?<![\d/])(?:\+62|62|0)8\d{7,12}(?!\d)"),
    "telepon kantor": re.compile(r"\(\d{3,4}\)\s*\d{3,6}(?:[-\s]?\d{3,4})?(?!\d)"),
}


def pii_counts(text):
    return {label: len(pat.findall(text)) for label, pat in PII_PATTERNS.items()}


def write_redaksi_report(rows, path):
    total = sum(sum(r["pii"].values()) for r in rows)
    lines = [
        "# Daftar Redaksi PII — Kanal Publik Saran/Masukan",
        "",
        f"**Digenerate:** {datetime.now():%Y-%m-%d %H:%M} oleh `scripts/build_doc_html.py` (TASK-208/209).",
        "**Dasar:** keputusan #21/D4 (kanal publik) — util `redact_pii` "
        "(`tools/upstream/render_matriks_html.py`).",
        "",
        "Pola yang diganti: NIP/NIK/rekening (16–19 digit) · NIP berspasi · email · "
        "telepon seluler (08/+62) · telepon kantor (kode area).",
        "Pengganti: `«NIP/NIK teredaksi»`, `«email teredaksi»`, `«telepon teredaksi»`.",
        "Klaster markdown tetap menjadi **sumber verbatim** (salinan internal tanpa redaksi).",
        "",
        f"**Total penggantian:** {total} pada {sum(1 for r in rows if sum(r['pii'].values()))} dokumen.",
        "",
        "| Dokumen | Keluarga | NIP/NIK | NIP berspasi | Email | Telp seluler | Telp kantor | Total |",
        "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in sorted(rows, key=lambda x: -sum(x["pii"].values())):
        p = r["pii"]
        t = sum(p.values())
        if t:
            lines.append(
                f"| `{r['slug']}` | {r['family']} | "
                f"{p.get('NIP/NIK/rekening (16–19 digit)', 0)} | "
                f"{p.get('NIP berspasi (18 digit)', 0)} | "
                f"{p.get('email', 0)} | {p.get('telepon seluler', 0)} | "
                f"{p.get('telepon kantor', 0)} | {t} |")
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    return total


def build_index(docs, all_docs=None):
    all_docs = all_docs or docs
    rows = []
    for d in docs:
        rows.append(
            f'<tr data-family="{d["family"]}" data-kategori="{d["kategori"]}">'
            f'<td><a href="{d["slug"]}.html"><strong>{htmllib.escape(d["slug"])}</strong></a></td>'
            f'<td>{d["kategori"]}</td>'
            f'<td><span class="pill">{d["family"]}</span></td>'
            f'<td class="num">{d["n_record"]}</td>'
            f'<td class="nm">{htmllib.escape(", ".join(e.get("asal_instansi") or "-" for e in d["entri"]) or "-")}</td>'
            f'<td><a href="/preview/canvas/{htmllib.escape(d["slug"])}" target="_blank" rel="noopener noreferrer" class="btn-canvas-sm">📄 Canvas PDF</a></td>'
            f'</tr>'
        )
    families = sorted({d["family"] for d in docs}, key=lambda f: FAMILY_ORDER.index(f) if f in FAMILY_ORDER else 99)
    opts = "".join(f'<option value="{f}">{f}</option>' for f in families)
    sidebar = SB.render("dokumen", sidebar_panels(all_docs, include_docs=False))
    return (INDEX_TEMPLATE
            .replace("__SB_CSS__", SB.CSS)
            .replace("__SB_JS__", SB.JS)
            .replace("__SIDEBAR__", sidebar)
            .replace("__ROWS__", "\n".join(rows))
            .replace("__OPTS__", opts)
            .replace("__N__", str(len(docs)))
            .replace("__WHEN__", f"{datetime.now():%Y-%m-%d %H:%M}"))


def clean_md(text):
    """Buang penanda sintaks md + tag/entitas HTML inline yang tak berpadanan di teks HTML."""
    t = re.sub(r"(?s)<[^>]+>", " ", text)
    t = re.sub(r"&[a-zA-Z]+;|&#\d+;", " ", t)
    t = re.sub(r"(?m)^\s{0,3}#{1,6}\s*", "", t)
    t = re.sub(r"(?m)^\s*>\s?", "", t)
    t = re.sub(r"(?m)^\s*[-*+]\s+", "", t)
    t = re.sub(r"(?m)^\s*\d+[.)]\s+", "", t)
    return t


def substantive_lines(md_text):
    """Baris substantif md: baris yang punya token kata (abaikan penanda sintaks)."""
    out = []
    for raw in md_text.split("\n"):
        s = clean_md(raw).strip()
        if not s or re.fullmatch(r"[-:|\s=]+", s):
            continue
        if re.search(r"\w", s):
            out.append(s)
    return out


def html_tokens(page):
    """Multiset token kata dari halaman HTML, termasuk nilai atribut (href dsb.)."""
    h = re.sub(r"(?is)<(script|style)\b[^>]*>.*?</\1>", " ", page)
    h = re.sub(r"(?is)<!--.*?-->", " ", h)
    attrs = " ".join(re.findall(r'="([^"]*)"', h))
    text = re.sub(r"(?s)<[^>]+>", " ", h)
    return Counter(re.findall(r"\w+", htmllib.unescape(text + " " + attrs)))


def verify_doc(doc):
    html_path = OUT_DIR / f"{doc['slug']}.html"
    if not html_path.exists():
        return {"slug": doc["slug"], "status": "MISSING_HTML", "n_lines": 0, "missing_lines": [], "missing_words": []}
    md_text = doc["md_path"].read_text(encoding="utf-8", errors="replace")
    lines = substantive_lines(md_text)
    html_words = html_tokens(html_path.read_text(encoding="utf-8"))
    missing_words = Counter(re.findall(r"\w+", clean_md(md_text))) - html_words
    present = set(html_words)
    missing_lines = []
    for ln in lines:
        toks = set(re.findall(r"\w+", ln))
        if toks - present:
            missing_lines.append(ln)
    ok = not missing_words and not missing_lines
    return {"slug": doc["slug"], "status": "OK" if ok else "GAGAL",
            "n_lines": len(lines), "missing_lines": missing_lines,
            "missing_words": sorted(missing_words)}


def cmd_build(args):
    all_docs = collect_docs()
    docs = all_docs
    if args.slug:
        docs = [d for d in docs if d["slug"] == args.slug]
    elif args.family:
        docs = [d for d in docs if d["family"] == args.family]
    elif not args.all:
        print("Pilih --slug, --family <nama> atau --all.", file=sys.stderr)
        return 2
    if not docs:
        print("Tidak ada dokumen yang cocok.", file=sys.stderr)
        return 2
    out_dir = Path(args.out) if args.out else OUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    print("=" * 70)
    print("BUILD DOC HTML — TASK-208")
    print("=" * 70)
    total = 0
    redaksi_rows = []
    for d in docs:
        d["with_source_tables"] = args.source_tables
        page = render_doc(d, all_docs=all_docs, redact=args.redact)
        if args.redact:
            redaksi_rows.append({"slug": d["slug"], "family": d["family"], "pii": pii_counts(page)})
            page = RENDERER_MOD.redact_pii(page)
        path = out_dir / f"{d['slug']}.html"
        path.write_text(page, encoding="utf-8")
        size = path.stat().st_size
        total += size
        print(f"  • {d['slug']:<42} {d['family']:<22} {size/1024:7.1f} KB")
    n_index = 0
    if not args.slug:
        index = build_index(docs, all_docs=all_docs)
        if args.redact:
            index = RENDERER_MOD.redact_pii(index)
        (out_dir / "index.html").write_text(index, encoding="utf-8")
        n_index = 1
    print("-" * 70)
    print(f"  {len(docs)} halaman + {n_index} index.html | total {total/1024:.1f} KB | "
          f"redaksi PII={'aktif' if args.redact else 'nonaktif'}")
    if args.redact and args.redact_report:
        n_red = write_redaksi_report(redaksi_rows, Path(args.redact_report))
        print(f"  laporan redaksi: {args.redact_report} ({n_red} penggantian)")
    shown = out_dir.resolve()
    try:
        shown = shown.relative_to(ROOT)
    except ValueError:
        pass
    print(f"  keluaran: {shown}")
    return 0


def verify_source_tables(doc):
    """Verbatim check tabel sumber: tiap sel harus muncul di HTML (TASK-214)."""
    html_path = OUT_DIR / f"{doc['slug']}.html"
    if not html_path.exists():
        return {"status": "MISSING_HTML", "n_cells": 0, "missing": []}
    present = set(html_tokens(html_path.read_text(encoding="utf-8")))
    cells = []
    for path in doc.get("source_paths", []):
        if not path.is_file():
            continue
        for _, block in extract_source_tables(path):
            for row in block:
                if re.fullmatch(r"[\s|:\-]+", row.strip()):
                    continue
                for cell in row.strip().strip("|").split("|"):
                    text = clean_md(htmllib.unescape(cell)).strip()
                    if text and re.search(r"\w", text):
                        cells.append(text)
    missing = [c for c in cells if set(re.findall(r"\w+", c)) - present]
    return {"status": "OK" if not missing else "GAGAL", "n_cells": len(cells), "missing": missing}


def cmd_verify(args):
    docs = collect_docs()
    if args.slug:
        docs = [d for d in docs if d["slug"] == args.slug]
    elif args.family:
        docs = [d for d in docs if d["family"] == args.family]
    print("=" * 70)
    print("VERBATIM CHECK — TASK-208")
    print("=" * 70)
    ok = 0
    for d in docs:
        r = verify_doc(d)
        html_path = OUT_DIR / f"{d['slug']}.html"
        has_tables = html_path.exists() and 'id="matriks-sumber"' in html_path.read_text(encoding="utf-8")
        t = verify_source_tables(d) if has_tables else None
        tables_fail = bool(t and t["status"] != "OK")
        if r["status"] == "OK" and not tables_fail:
            ok += 1
            extra = f" · tabel sumber {t['n_cells']} sel OK" if t else ""
            print(f"  • {r['slug']:<42} OK  ({r['n_lines']} baris substantif{extra})")
        else:
            print(f"  • {r['slug']:<42} {r['status']}  "
                  f"baris hilang={len(r['missing_lines'])} kata hilang={len(r['missing_words'])}")
            for ln in r["missing_lines"][:4]:
                print(f"      - {ln[:110]}")
            if r["missing_words"]:
                print(f"      kata: {', '.join(r['missing_words'][:12])}")
            if t and t["status"] != "OK":
                print(f"      tabel sumber: {t['status']} — sel hilang={len(t['missing'])}")
                for c in t["missing"][:4]:
                    print(f"        - {c[:110]}")
    print("-" * 70)
    print(f"  LULUS {ok}/{len(docs)}")
    return 0 if ok == len(docs) else 1


PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
  :root{--bg:#f7f8fa;--panel:#fff;--ink:#1f2430;--muted:#5b6472;--line:#e3e7ee;
    --brand:#1b4965;--brand-soft:#e8f0f5;--hover:#f2f6f9;--th:#eef2f7}
  *{box-sizing:border-box}
  html{scroll-behavior:smooth}
  body{margin:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;
    background:var(--bg);color:var(--ink);font-size:14px;line-height:1.6}
  header.topbar{position:sticky;top:0;z-index:30;background:var(--panel);border-bottom:1px solid var(--line);
    padding:10px 16px;display:flex;gap:14px;align-items:center;flex-wrap:wrap}
  header.topbar h1{font-size:15px;margin:0;color:var(--brand);font-weight:700}
  header.topbar .meta{color:var(--muted);font-size:12px}
  header.topbar .grow{flex:1}
  .search{display:flex;align-items:center;gap:8px;background:var(--bg);border:1px solid var(--line);
    border-radius:8px;padding:4px 10px;min-width:240px}
  .search input{border:0;background:transparent;outline:none;font-size:13px;width:100%;color:var(--ink)}
  .qcount{color:var(--muted);font-size:11.5px;white-space:nowrap}
  .layout{display:flex;align-items:flex-start}
  __SB_CSS__
  main#doc{flex:1;min-width:0;padding:22px 26px 120px;max-width:1100px}
  main#doc h1{font-size:20px;color:var(--brand);margin-top:6px}
  main#doc h2{font-size:18px;color:var(--brand);border-bottom:2px solid var(--brand-soft);padding-bottom:6px;margin-top:34px}
  main#doc h3{font-size:15.5px;color:var(--brand);margin-top:24px}
  main#doc h4{font-size:14px;margin-top:20px;background:var(--brand-soft);padding:7px 10px;border-radius:6px;color:var(--brand)}
  main#doc blockquote{margin:10px 0;padding:8px 14px;background:var(--panel);border-left:4px solid var(--brand);
    border-radius:0 6px 6px 0;color:var(--muted);font-size:13px}
  main#doc hr{border:0;border-top:1px dashed var(--line);margin:24px 0}
  main#doc a{color:var(--brand)}
  main#doc pre{background:#f7f8fa;border:1px solid var(--line);border-radius:8px;padding:10px;
    white-space:pre-wrap;overflow:auto;font-size:12.5px}
  .tablewrap{overflow-x:auto;background:var(--panel);border:1px solid var(--line);border-radius:8px;margin:12px 0}
  table{border-collapse:collapse;width:100%;font-size:12.5px}
  th,td{border:1px solid var(--line);padding:7px 9px;text-align:left;vertical-align:top}
  thead th{background:var(--th);color:var(--brand);font-size:12px}
  tbody tr:nth-child(even){background:#fbfcfe}
  code{background:#eef2f7;padding:1px 5px;border-radius:4px;font-size:12px;color:#0f3d5c}
  code.h{background:none;padding:0;font-size:11.5px;word-break:break-all;color:var(--muted)}
  em{color:var(--muted)}
  table.info{background:var(--panel);border:1px solid var(--line);margin:12px 0}
  table.info th{width:190px;background:var(--th)}
  table.info ul.src{margin:0;padding-left:18px}
  .pill{display:inline-block;background:#eef2ff;color:#3730a3;border-radius:.25rem;padding:0 .4rem;font-size:11px}
  .btn-canvas-preview{display:inline-flex;align-items:center;gap:6px;background:var(--brand,#1b4965);color:#fff !important;
    text-decoration:none;padding:6px 14px;border-radius:6px;font-weight:700;font-size:13px;box-shadow:0 1px 3px rgba(0,0,0,.15);
    transition:background .15s ease}
  .btn-canvas-preview:hover{background:#14374d}
  .btn-wa-satria{display:inline-flex;align-items:center;gap:6px;background:#166534;color:#fff !important;
    text-decoration:none;padding:5px 11px;border-radius:6px;font-weight:600;font-size:12.5px}
  .btn-wa-satria:hover{background:#14532d}
  .warn{background:#fff8e6;border:1px solid #e6cf8a;padding:9px 12px;font-size:13px}
  section#matriks-sumber{margin-top:40px;padding-top:10px;border-top:2px solid var(--brand-soft)}
  .src-table{margin-top:18px}
  .src-table h3{font-size:14px;color:var(--brand);margin-bottom:4px}
  .srccap{margin:0 0 8px;color:var(--muted);font-size:12px}
  footer#jejak{margin-top:44px;padding-top:16px;border-top:2px solid var(--line);color:var(--muted);font-size:12px}
  #totop{position:fixed;right:18px;bottom:18px;background:var(--brand);color:#fff;border:0;border-radius:50%;
    width:42px;height:42px;font-size:18px;cursor:pointer;box-shadow:0 4px 14px rgba(0,0,0,.2);display:none;z-index:40}
  #totop.show{display:block}
  .hidden{display:none !important}
  @media (max-width:900px){#sbnav{display:none}main#doc{padding:16px}}
  @media print{header.topbar,#sbnav,#totop{display:none}main#doc{padding:0;max-width:none}
    .tablewrap{border:0;overflow:visible}thead th{position:static}}
</style>
</head>
<body>
<header class="topbar">
  <h1>__HEADING__</h1>
  <span class="meta">__META__</span>
  <span class="grow"></span>
  <label class="search"><input id="q" type="search" placeholder="Cari judul / baris tabel…" aria-label="Cari judul atau baris tabel"><span id="qcount" class="qcount"></span></label>
</header>
<div class="layout">
  __SIDEBAR__
  <main id="doc">__HEADER____BODY____FOOTER__</main>
</div>
<button id="totop" title="Ke atas">↑</button>
<script>
(function(){
  var q=document.getElementById('q');
  var badge=document.getElementById('qcount');
  var toc=document.querySelector('#sbnav .sb-toc');
  var tocPanel=toc?toc.closest('details'):null;
  var rows=[].slice.call(document.querySelectorAll('main#doc table:not(.info) tbody tr'));
  var blocks=[].slice.call(document.querySelectorAll('main#doc p, main#doc li, main#doc pre, main#doc blockquote'));
  var jumped=false;
  function filter(){
    var s=(q.value||'').trim().toLowerCase();
    var nt=0, nr=0, nb=0;
    document.querySelectorAll('#sbnav .sb-toc a').forEach(function(a){
      var hit=!s||a.textContent.toLowerCase().indexOf(s)>-1;
      a.classList.toggle('hidden', !hit); if(hit) nt++;
    });
    rows.forEach(function(tr){
      var hit=!s||tr.innerText.toLowerCase().indexOf(s)>-1;
      tr.classList.toggle('hidden', !hit); if(hit) nr++;
    });
    blocks.forEach(function(el){
      var hit=!s||el.innerText.toLowerCase().indexOf(s)>-1;
      el.classList.toggle('hidden', !hit); if(hit) nb++;
    });
    if(!s){ if(badge) badge.textContent=''; jumped=false; return; }
    if(badge) badge.textContent = (nt||nr||nb) ? (nt+' judul · '+nr+' baris · '+nb+' blok') : 'tidak ada hasil';
    if(tocPanel && !jumped){ tocPanel.open=true; tocPanel.scrollIntoView({block:'nearest'}); jumped=true; }
  }
  if(q){ q.addEventListener('input', filter); }
  document.addEventListener('keydown', function(e){
    if(!q) return;
    if(e.key==='/'&&document.activeElement!==q){e.preventDefault();q.focus();}
    if(e.key==='Escape'&&document.activeElement===q){q.value='';filter();q.blur();}
  });
  var links=[].slice.call(document.querySelectorAll('#sbnav .sb-toc a'));
  var map={}; links.forEach(function(a){var id=a.getAttribute('href').slice(1); if(id) map[id]=a;});
  var io=new IntersectionObserver(function(es){
    es.forEach(function(en){ if(en.isIntersecting){ links.forEach(function(l){l.classList.remove('active');});
      var a=map[en.target.id]; if(a) a.classList.add('active'); } });
  },{rootMargin:'-50px 0px -70% 0px', threshold:0});
  document.querySelectorAll('main#doc h2, main#doc h3, main#doc h4').forEach(function(h){ if(h.id) io.observe(h); });
  var top=document.getElementById('totop');
  window.addEventListener('scroll', function(){ top.classList.toggle('show', window.scrollY>500); });
  top.addEventListener('click', function(){ window.scrollTo({top:0,behavior:'smooth'}); });
})();
</script>
__SB_JS__
</body>
</html>
"""


INDEX_TEMPLATE = """<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Indeks Dokumen Saran/Masukan — Revisi UU 23/2014</title>
<style>
  :root{--bg:#f7f8fa;--panel:#fff;--ink:#1f2430;--muted:#5b6472;--line:#e3e7ee;--brand:#1b4965;--brand-soft:#e8f0f5;--hover:#f2f6f9}
  *{box-sizing:border-box}
  body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;background:var(--bg);
    color:var(--ink);font-size:14px;line-height:1.55}
  .layout{display:flex;align-items:flex-start}
  __SB_CSS__
  main{flex:1;min-width:0;padding:22px 26px 80px;max-width:1100px}
  h1{font-size:1.4rem;color:#1b4965;margin-top:6px}
  .bar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:1rem 0}
  .bar input,.bar select{padding:7px 10px;border:1px solid #d6d9de;border-radius:6px;font-size:13px}
  .bar input{min-width:280px}
  .count{margin-left:auto;color:#6b7280;font-size:12.5px}
  table{border-collapse:collapse;width:100%;margin-top:.5rem;background:#fff}
  th,td{text-align:left;padding:.5rem .6rem;border-bottom:1px solid #e5e7eb;vertical-align:top}
  th{background:#f9fafb;position:sticky;top:0}
  td.num{text-align:right;white-space:nowrap}
  td.nm{color:#5b6472;font-size:12.5px}
  a{color:#1b4965}
  .pill{display:inline-block;background:#eef2ff;color:#3730a3;border-radius:.25rem;padding:0 .4rem;font-size:11px}
  .btn-canvas-sm{display:inline-flex;align-items:center;gap:4px;background:var(--brand,#1b4965);color:#fff !important;
    text-decoration:none;padding:3px 8px;border-radius:4px;font-size:12px;font-weight:600;white-space:nowrap;
    box-shadow:0 1px 2px rgba(0,0,0,.1);transition:background .15s ease}
  .btn-canvas-sm:hover{background:#14374d}
  .hidden{display:none !important}
  footer{margin-top:2rem;color:#6b7280;font-size:.8rem}
  @media print{.bar,#sbnav{display:none}th{position:static}}
</style>
</head>
<body>
<div class="layout">
  __SIDEBAR__
  <main>
  <h1>Indeks Dokumen Saran/Masukan — Revisi UU 23/2014</h1>
  <p>__N__ berkas klaster (halaman baca read-only, verbatim). Dihasilkan <code>scripts/build_doc_html.py</code> · __WHEN__.</p>
  <div class="bar">
    <input id="q" type="search" placeholder="Cari kode / instansi…">
    <select id="fam"><option value="">Semua keluarga</option>__OPTS__</select>
    <span class="count" id="count"></span>
  </div>
  <table>
    <thead><tr><th>Kode</th><th>Kategori</th><th>Keluarga format</th><th>Butir</th><th>Instansi</th><th>Naskah Asli</th></tr></thead>
    <tbody id="tb">
__ROWS__
    </tbody>
  </table>
  <footer>Halaman statis tanpa rujukan jaringan. Sumber verbatim: klaster markdown atomik.</footer>
  </main>
</div>
<script>
(function(){
  var q=document.getElementById('q'), fam=document.getElementById('fam');
  var rows=[].slice.call(document.querySelectorAll('#tb tr'));
  var count=document.getElementById('count');
  function apply(){
    var s=(q.value||'').trim().toLowerCase(), f=fam.value;
    var n=0;
    rows.forEach(function(tr){
      var hit=(!s || tr.innerText.toLowerCase().indexOf(s)>-1) && (!f || tr.getAttribute('data-family')===f);
      tr.classList.toggle('hidden', !hit); if(hit) n++;
    });
    count.textContent=n+' / '+rows.length+' dokumen';
  }
  q.addEventListener('input', apply); fam.addEventListener('change', apply); apply();
})();
</script>
__SB_JS__
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser(description="Generator halaman baca HTML per berkas klaster saran/masukan (TASK-208).")
    ap.add_argument("--slug", help="Bangun hanya satu berkas klaster (mis. SARM_KL_13_Kemenko_Perekonomian).")
    ap.add_argument("--family", help="Bangun hanya satu keluarga format (mis. NARATIF_TANPA_MATRIKS).")
    ap.add_argument("--all", action="store_true", help="Bangun seluruh berkas klaster.")
    ap.add_argument("--out", help="Direktori keluaran (default storage/reports/saran_masukan_html).")
    ap.add_argument("--redact", action="store_true", help="Aktifkan redaksi PII (untuk kanal publik).")
    ap.add_argument("--redact-report", help="Tulis laporan redaksi (Markdown) ke path ini (butuh --redact).")
    ap.add_argument("--source-tables", action="store_true",
                    help="Render tabel markdown verbatim dari berkas sumber (TASK-214).")
    ap.add_argument("--verify", action="store_true", help="Jalankan verbatim check pada HTML yang sudah ada.")
    args = ap.parse_args()
    if args.verify:
        return cmd_verify(args)
    return cmd_build(args)


if __name__ == "__main__":
    sys.exit(main())
