#!/usr/bin/env python3
"""Satu halaman HTML untuk pembacaan manusia atas 17 dokumen ternormalisasi.

Membaca storage/normalized/*.md + fidelity.json + meta, lalu merender:
ringkasan, per dokumen: meta, daftar bagian (toc), isi (normalized), dan lampiran
OCR/Vision yang bisa dilipat. Self-contained (CSS/JS inline), state di memori.
Output: storage/reports/index-reader.html
"""

from __future__ import annotations

import html
import json
import re
import sys
import time
from pathlib import Path

import common

VERDICT_BADGE = {"PASS": "pass", "WARN": "warn", "FAIL": "fail", "-": "none"}

CSS = """
:root{--bg:#f7f8fa;--card:#fff;--ink:#1c2330;--muted:#6b7686;--line:#e4e8ee;
--accent:#1a6fb5;--pass:#167a3b;--warn:#b76a00;--fail:#b3261e;--code:#eef1f5;}
*{box-sizing:border-box}
body{margin:0;font:15px/1.65 -apple-system,'Segoe UI',Roboto,sans-serif;background:var(--bg);color:var(--ink)}
header{position:sticky;top:0;z-index:5;background:#fff;border-bottom:1px solid var(--line);padding:10px 18px;display:flex;align-items:center;gap:14px;flex-wrap:wrap}
header h1{font-size:16px;margin:0}
.sum{font-size:13px;color:var(--muted)}
.badges span.pass,.badges span.warn,.badges span.fail,.badges span.none{color:#fff;font-weight:600;border-radius:9px;padding:1px 8px;margin-left:6px;font-size:12px}
.pass{background:var(--pass)}.warn{background:var(--warn)}.fail{background:var(--fail)}.none{background:#99a}
input[type=search]{padding:6px 10px;border:1px solid var(--line);border-radius:8px;width:240px;font-size:13px}
.wrap{max-width:1000px;margin:0 auto;padding:18px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;margin:14px 0 26px;overflow:hidden}
.card summary{cursor:pointer;list-style:none;padding:14px 18px}
.card summary::-webkit-details-marker{display:none}
.card[open] summary{border-bottom:1px solid var(--line)}
.title{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.title h2{font-size:17px;margin:0;flex:1 1 60%}
.toc{background:#f2f5f9;border-bottom:1px solid var(--line);padding:10px 18px;font-size:13px}
.toc a{color:var(--accent);text-decoration:none;display:inline-block;margin:2px 10px 2px 0}
.body{padding:6px 18px 12px}
table{width:100%;border-collapse:collapse;margin:8px 0;font-size:14px}
th,td{border:1px solid var(--line);padding:5px 8px;text-align:left;vertical-align:top}
th{background:#f2f5f9}
h2.sec{margin:26px 0 8px;padding-bottom:4px;border-bottom:2px solid var(--line);font-size:20px}
h3.sec{margin:20px 0 6px;font-size:17px}
.pgmark{color:var(--muted);font-size:12px;margin:14px 0 2px;border-top:1px dashed var(--line);padding-top:6px}
pre{background:var(--code);border:1px solid var(--line);border-radius:8px;padding:10px;overflow:auto;font-size:13px;white-space:pre-wrap}
code{background:var(--code);border-radius:4px;padding:0 4px;font-family:ui-monospace,Menlo,monospace;font-size:12.5px}
pre code{background:none;padding:0}
blockquote{margin:8px 0;padding:4px 12px;border-left:4px solid var(--warn);background:#fff8ec;color:#5a4a1f}
.banner{border:1px solid var(--line);border-radius:8px;padding:8px 12px;margin:10px 0;font-size:13px}
.banner.ocr{background:#fff7e0;border-color:#e6c96a;color:#6b5200}
.banner.vision{background:#eef3ff;border-color:#b9cdff;color:#1c3a7a}
.plain{color:var(--muted)}
label.col{border:1px solid var(--line);border-radius:8px;padding:2px 8px;margin:0 4px 4px 0;font-size:12px;display:inline-block}
.meta{font-size:13px;color:var(--muted);padding:2px 18px}
.note{margin-top:10px}
a.locate{color:var(--accent)}
"""


def inline(text: str) -> str:
    """Escaping + penegasan ringan pada rentang satu baris."""
    text = html.escape(text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", text)
    return text


def cell_html(value: str) -> str:
    """Sel tabel: teks di-escape, sel kosong memakai &nbsp; MENTAH (jangan di-escape)."""
    raw = (value or "").strip()
    return inline(raw) if raw else "&nbsp;"


def render_markdownish(md: str, slug: str) -> tuple[str, list[tuple[int, str, str]]]:
    """Renderer ringan untuk sintaks proyek; mengembalikan (html, toc)."""
    out: list[str] = []
    toc: list[tuple[int, str, str]] = []
    in_fence = False
    fence: list[str] = []
    table: list[str] = []
    list_type: str | None = None
    heading_no = 0

    def flush_table():
        if not table:
            return
        rows = [r.strip() for r in table]
        head = [c.strip() for c in rows[0].strip("|").split("|")]
        body = rows[2:]
        out.append("<table>")
        out.append("<thead><tr>" + "".join(f"<th>{cell_html(h)}</th>" for h in head) + "</tr></thead>")
        out.append("<tbody>")
        for r in body:
            cells = [c.strip() for c in r.strip("|").split("|")]
            out.append("<tr>" + "".join(f"<td>{cell_html(c)}</td>" for c in cells) + "</tr>")
        out.append("</tbody></table>")
        table.clear()

    def flush_list():
        nonlocal list_type
        if list_type is None:
            return
        out.append(f"<{list_type}>" if list_type else "")
        out.append(f"</{list_type}>")
        list_type = None

    for line in md.splitlines():
        if not line.strip():
            flush_table(); flush_list(); out.append("") if out and out[-1] != "" else None
            continue
        if line.strip().startswith("```"):
            if not in_fence:
                flush_table(); flush_list()
                fence = [line]
            else:
                fence.append(line)
                out.append("<pre><code>" + "\n".join(html.escape(x) for x in fence[1:]) + "</code></pre>")
                fence = []
            in_fence = not in_fence
            continue
        if in_fence:
            fence.append(line)
            continue
        stripped = line.strip()
        pm = re.match(r"^<!--\s*halaman\s+(\d+)\s*-->$", stripped)
        if pm:
            flush_table(); flush_list()
            out.append(f'<div class="pgmark">— Halaman {int(pm.group(1))}</div>')
            continue
        h = re.match(r"^(#{1,6})\s+(.*\S)\s*$", line)
        if h:
            flush_table(); flush_list()
            heading_no += 1
            level = len(h.group(1))
            text = h.group(2)
            anchor = f"{slug}-h{heading_no}"
            toc.append((level, text, anchor))
            out.append(f'<h{min(level + 1, 11)} id="{anchor}" class="sec">' + inline(text) + f"</h{min(level + 1, 11)}>")
            continue
        if stripped.startswith("|") :
            flush_list()
            table.append(line)
            continue
        if stripped.startswith("> "):
            flush_table(); flush_list()
            out.append("<blockquote>" + inline(stripped[2:].lstrip("> ")) + "</blockquote>")
            continue
        if len(table) >= 2 and not stripped.startswith("|"):
            flush_table()
        m = re.match(r"^([-*+])\s+(.*)$", stripped)
        if m and not stripped.startswith("**"):
            flush_table()
            if list_type != "ul":
                flush_list()
                list_type = "ul"
            out.append("<li>" + inline(m.group(2)) + "</li>")
            continue
        mo = re.match(r"^(\d+)[.)]\s+(.*)$", stripped)
        if mo:
            flush_table()
            if list_type != "ol":
                flush_list()
                list_type = "ol"
            out.append("<li>" + inline(mo.group(2)) + "</li>")
            continue
        if table:
            flush_table()
        flush_list()
        out.append("<p>" + inline(stripped) + "</p>")

    flush_table(); flush_list()
    if in_fence and fence:
        out.append("<pre><code>" + "\n".join(html.escape(x) for x in fence[1:]) + "</code></pre>")
    body = "\n".join(out)
    body = re.sub(r"\n{3,}", "\n\n", body)
    return body, toc


def toc_html(toc: list[tuple[int, str, str]], slug: str) -> str:
    if not toc:
        return ""
    lines = ['<div class="toc"><b>Daftar isi:</b> ']
    for _level, text, anchor in toc:
        lines.append(f'<a class="locate" href="#{anchor}">{html.escape(text)}</a>')
    lines.append("</div>")
    return "\n".join(lines)


def main() -> int:
    fidelity_path = common.REPORT_DIR / "fidelity.json"
    fidelity = {i["slug"]: i for i in common.read_json(fidelity_path)["documents"]} if fidelity_path.exists() else {}

    metas = sorted(common.META_DIR.glob("*.meta.json"))
    docs: list[dict] = []
    for meta_path in metas:
        meta = common.read_json(meta_path)
        slug = meta["slug"]
        norm = common.NORMALIZED_DIR / f"{slug}.md"
        canonical = common.EXTRACT_DIR / f"{slug}.md"
        if not norm.exists() and not canonical.exists():
            continue
        path = norm if norm.exists() else canonical
        text = path.read_text(encoding="utf-8")
        frontmatter, body = common.strip_frontmatter(text)
        main, ocr_part, vision_part = common.split_appendices(body)
        body_html, toc = render_markdownish(main, slug)
        item = fidelity.get(slug, {})
        docs.append(
            {
                "slug": slug,
                "file": meta["file"],
                "path": path.relative_to(common.PROJECT),
                "frontmatter": frontmatter,
                "body_html": body_html,
                "toc": toc,
                "ocr": ocr_part,
                "vision": vision_part,
                "item": item,
                "format": item.get("format") or meta.get("engine", {}).get("format", ""),
                "pages": item.get("pages") or meta.get("engine", {}).get("total_pages", ""),
                "verdict": item.get("verdict", "-"),
            }
        )

    verdict_counts = {"PASS": 0, "WARN": 0, "FAIL": 0, "-": 0}
    for d in docs:
        verdict_counts[d["verdict"]] += 1

    cards = []
    for d in sorted(docs, key=lambda x: x["file"].lower()):
        fm = d["frontmatter"]
        item = d["item"]
        src = html.escape(str(d["path"]))
        badges = "".join(f'<span class="badge">{html.escape(k)}</span>' for k, v in [(k, v) for k, v in item.items() if k in ("ocr_pages", "vision_pages", "weak_pages")] if v)
        meta_lines = [
            f"Format {html.escape(d['format'])} · Hlm/Slide {d['pages']} · "
            + " · ".join(
                f"{k}={len(v)}" for k, v in item.items() if k in ("ocr_pages", "vision_pages", "weak_pages", "image_only_pages") and v
            )
        ]
        if fm.strip():
            meta_lines.insert(0, "<pre>" + html.escape(fm.strip()) + "</pre>")
        appendix_blocks = []
        if d["ocr"]:
            ocr_html, _ = render_markdownish(d["ocr"], d["slug"])
            appendix_blocks.append(
                f'<div class="banner ocr">⚠️ Lampiran OCR (RunPod) — teks <b>belum diverifikasi manusia</b>, '
                f'bukan transkripsi verbatim.</div>{ocr_html}'
            )
        if d["vision"]:
            vis_html, _ = render_markdownish(d["vision"], d["slug"])
            appendix_blocks.append(
                f'<div class="banner vision">🖼️ Lampiran Vision (Qwen2.5-VL) — <b>deskripsi model</b>, '
                f'bukan verbatim, belum diverifikasi.</div>{vis_html}'
            )

        cards.append(
            f"""<details class="card" id="card-{d['slug']}">
<summary><span class="title"><h2>{html.escape(d['file'])}</h2>
<span class="badges"><span class="{VERDICT_BADGE.get(d['verdict'],'none')}">{d['verdict']}</span></span>
<span class="plain">{html.escape(d['format'])} · {d['pages']}</span></span></summary>
<div class="meta">{'\n'.join(meta_lines)}</div>
{toc_html(d['toc'], d['slug'])}
<div class="body">
{d['body_html']}
</div>
{''.join(appendix_blocks)}
</details>"""
        )

    doc_links = "".join(
        f'<label class="col"><a class="locate" href="#card-{d["slug"]}">{html.escape(d["file"][:40])}</a></label>'
        for d in docs
    )

    page = f"""<!doctype html>
<html lang="id">
<head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>INDEX — Bahan Paparan UU 23/2014</title>
<style>{CSS}</style>
</head>
<body>
<header>
<h1>Bahan Paparan UU No. 23 Tahun 2014 — Pembaca Terstruktur</h1>
<div class="sum">Dibangun {time.strftime('%Y-%m-%dT%H:%M:%S')} · <span class="badges">
PASS<span class="pass">{verdict_counts['PASS']}</span> WARN<span class="warn">{verdict_counts['WARN']}</span>
FAIL<span class="fail">{verdict_counts['FAIL']}</span></span>
· {len(docs)} dokumen</div>
<input type="search" id="q" placeholder="Cari dokumen/isi…" oninput="filterDocs(this.value)">
<div class="copilot"><button onclick="toggle(true)">Buka semua</button> <button onclick="toggle(false)">Tutup semua</button></div>
</header>
<div class="wrap">
<div id="nav"><label>Lompat dokumen: </label>{doc_links}</div>
<div id="list">
{''.join(cards)}
</div>
<div class="note">Sumber: <code>storage/normalized/*.md</code> (tampilan ternormalisasi);
canonical verbatim di <code>storage/extracted/*.md</code>. Metrik &amp; verdict:
<code>storage/reports/fidelity.json</code>.</div>
</div>
<script>
function toggle(open){{document.querySelectorAll('details.card').forEach(function(d){{d.open=open;}});}}
function filterDocs(q){{
  q=q.toLowerCase();
  document.querySelectorAll('details.card').forEach(function(d){{
    d.style.display=(d.textContent.toLowerCase().includes(q)||!q)?'':'none';
  }});
}}
</script>
</body></html>"""

    out = common.REPORT_DIR / "index-reader.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print(f"✅ {len(docs)} dokumen -> {out.relative_to(common.PROJECT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())