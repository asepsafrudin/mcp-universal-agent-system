#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""redact_html_dir.py — salin direktori HTML sambil menerapkan redaksi PII.

TASK-209: dipakai untuk menyiapkan seksi `/review/` (halaman harness HITL) agar
aman dilayani lewat jaringan. Reuse util `redact_pii` dari
`workspace/evaluasi-uu23-2014/tools/upstream/render_matriks_html.py`.

Pemakaian:
    .venv/bin/python scripts/redact_html_dir.py --src <dir-src> --dst <dir-dst>
"""

import argparse
import importlib.util
import re
import sys
from pathlib import Path

RENDERER = Path("/home/aseps/MCP/workspace/evaluasi-uu23-2014/tools/upstream/render_matriks_html.py")
SIDEBAR_PATH = Path("/home/aseps/MCP/workspace/evaluasi-uu23-2014/serve/sidebar.py")


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_redact():
    return _load(RENDERER, "render_matriks_html").redact_pii


SB = _load(SIDEBAR_PATH, "uu23_sidebar")

PII_PATTERNS = {
    "NIP/NIK/rekening (16–19 digit)": re.compile(r"\b\d{16,19}\b"),
    "NIP berspasi (18 digit)": re.compile(r"\b\d{8}[\s.]?\d{6}[\s.]?\d[\s.]?\d{3}\b"),
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "telepon seluler": re.compile(r"(?<![\d/])(?:\+62|62|0)8\d{7,12}(?!\d)"),
    "telepon kantor": re.compile(r"\(\d{3,4}\)\s*\d{3,6}(?:[-\s]?\d{3,4})?(?!\d)"),
}


def pii_counts(text):
    return {label: len(pat.findall(text)) for label, pat in PII_PATTERNS.items()}


def build_index(files, empty_note="", title="Indeks halaman (teredaksi PII)"):
    if files:
        body = "<ul>" + "".join(f'<li><a href="{f.name}">{f.name}</a></li>' for f in files) + "</ul>"
    else:
        body = f"<p>{empty_note or 'Tidak ada berkas.'}</p>"
    target = files[0].name if len(files) == 1 else ""
    redirect_head = (
        f'<meta http-equiv="refresh" content="0; url={target}">'
        f'<script>window.location.replace("{target}");</script>'
    ) if target else ""
    return (
        "<!DOCTYPE html><html lang=\"id\"><head><meta charset=\"utf-8\">"
        f"{redirect_head}"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        f"<title>{title}</title>"
        "<style>body{font-family:system-ui,Arial,sans-serif;margin:2rem auto;padding:0 1rem;"
        "color:#1f2937}li{margin:.25rem 0}a{color:#1b4965}</style></head>"
        f"<body><h1>{title}</h1>{body}"
        "<footer><small>Dihasilkan <code>scripts/redact_html_dir.py</code>.</small></footer>"
        "</body></html>"
    )


def build_panels(doc_dir, arsip_dir, review_dir, current=None):
    """Panel menu lengkap (Dokumen · Arsip · Review) dari direktori sumber."""
    panels = []
    for title, key, d, search in [
        ("Dokumen Usulan", "dokumen", doc_dir, True),
        ("Arsip Komparasi & Laporan", "arsip", arsip_dir, False),
        ("Instrumen Telaah", "review", review_dir, False),
    ]:
        if key == current:
            continue
        links = SB.scan(d, f"/{key}/")
        if not links:
            continue
        n = len([p for p in Path(d).glob("*.html") if p.name != "index.html"])
        panels.append({"title": f"{title} ({n})", "links": links, "search": search})
    return panels


def main():
    ap = argparse.ArgumentParser(description="Redaksi PII + suntik sidebar ke seluruh .html satu direktori.")
    ap.add_argument("--src", required=True, help="Direktori sumber (mis. review/out atau public/assets).")
    ap.add_argument("--dst", required=True, help="Direktori tujuan (hasil teredaksi + ber-sidebar).")
    ap.add_argument("--section", default="review", help="Seksi sidebar aktif (default: review).")
    ap.add_argument("--title", help="Judul index (default per section).")
    ap.add_argument("--doc-dir", default="/home/aseps/MCP/storage/reports/saran_masukan_html_publik")
    ap.add_argument("--arsip-dir", default="/home/aseps/MCP/public/assets")
    ap.add_argument("--review-dir", default="/home/aseps/MCP/storage/reports/review_html_publik")
    args = ap.parse_args()

    src, dst = Path(args.src), Path(args.dst)
    if not src.is_dir():
        print(f"src bukan direktori: {src}", file=sys.stderr)
        return 2
    redact_pii = load_redact()
    dst.mkdir(parents=True, exist_ok=True)
    panels = build_panels(args.doc_dir, args.arsip_dir, args.review_dir, current=args.section)

    files = sorted(src.glob("*.html"))
    grand = 0
    print("=" * 70)
    print("PUBLISH HTML DIREKTORI (redaksi + sidebar)")
    print("=" * 70)
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        counts = pii_counts(text)
        total = sum(counts.values())
        grand += total
        page = SB.inject(redact_pii(text), args.section, panels)
        (dst / f.name).write_text(page, encoding="utf-8")
        print(f"  • {f.name:<46} {total:>4} penggantian")
    note = ('Tidak ada antrean review. Halaman terverifikasi dipindahkan ke '
            '<a href="/review/riwayat/">arsip review</a>.') if args.section == "review" else ""
    if args.section == "review":
        title = args.title or "Antrean Review HITL (teredaksi PII)"
    elif args.section == "arsip":
        title = args.title or "Arsip UU 23 (teredaksi PII)"
    else:
        title = args.title or "Indeks halaman (teredaksi PII)"
    (dst / "index.html").write_text(
        SB.inject(build_index(files, note, title), args.section, panels), encoding="utf-8")
    print("-" * 70)
    print(f"  {len(files)} berkas -> {dst} | total {grand} penggantian | sidebar: {args.section} | panel: {len(panels)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
