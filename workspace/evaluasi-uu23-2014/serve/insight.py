#!/usr/bin/env python3
"""Panel insight manusia untuk audit ekstraksi paparan UU 23/2014.

Tugas yang disajikan:
1. Urutan baca — pilih mode urutan untuk halaman konflik (row/column/lain).
2. Kualitas kartu — pilih kartu A/B (buta; lama vs hasil layout-hint).
3. Preferensi kutipan tabel — sel utuh / gabung baris / bebas.

Jawaban disimpan append-only di `storage/insights/answers.jsonl`. Ringkasan
menghitung kecocokan dengan mode layout, pemenang kartu, dan preferensi kutipan.

Modul ini hanya menyajikan dan mencatat pilihan manusia; tidak mengubah data
ekstraksi, kartu L3, atau engine.
"""

from __future__ import annotations

import fcntl
import hashlib
import hmac
import html
import json
import os
import re
import time
from pathlib import Path
from urllib.parse import parse_qs

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse

MCP_ROOT = Path("/home/aseps/MCP")
PROJECT = MCP_ROOT / "workspace/evaluasi-uu23-2014"
PAPARAN = MCP_ROOT / "workspace/paparan-uu23-2026/storage"
GEOMETRY = PAPARAN / "geometry"
LAYOUT = PAPARAN / "layout"
SEMANTIC = PAPARAN / "semantic"
LAYOUT_SAMPLE = PAPARAN / "semantic-layout-sample"
DIFF = PAPARAN / "diff"
DEFAULT_ANSWERS = PROJECT / "storage/insights/answers.jsonl"

TASK_VERSION = "v1"
NOTE_LIMIT = 8000
READING_LIMIT = 10
CARD_LIMIT = 5
READING_CHOICES = {"row": "Baris demi baris (kiri→kanan per baris)",
                   "column": "Kolom kiri habis, lalu kolom kanan",
                   "other": "Lainnya / campuran",
                   "unsure": "Tidak yakin"}
CARD_CHOICES = {"a": "Kartu A lebih baik", "b": "Kartu B lebih baik",
                "tie": "Setara", "unsure": "Tidak yakin"}
QUOTE_CHOICES = {"cell_only": "Hanya satu sel utuh",
                 "row_join": "Boleh menggabungkan sel satu baris",
                 "either": "Keduanya boleh",
                 "unsure": "Tidak yakin"}
REASONS = {"inti": "Inti pesan", "kutipan": "Kutipan", "data": "Data",
           "kelengkapan": "Kelengkapan", "kesesuaian": "Kesesuaian halaman"}
router = APIRouter()
_cache: dict[str, object] = {}


def _read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _answers_path() -> Path:
    return Path(os.environ.get("UU23_INSIGHT_ANSWERS", str(DEFAULT_ANSWERS)))


def _clean(text: object, limit: int = 160) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()[:limit]


def _image_rel(slug: str, page: int) -> str:
    rel = f"{slug}/p{page:03d}.png"
    return rel if (DIFF / rel).is_file() else ""


def _expected_mode(order_mode: str) -> str:
    mode = (order_mode or "").lower()
    if "row" in mode:
        return "row"
    if "column" in mode:
        return "column"
    return "other"


def _clean_note(text: object, limit: int = NOTE_LIMIT) -> str:
    value = str(text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    return value[:limit]


def _note_field(value: str, assisted: bool = False) -> str:
    checked = " checked" if assisted else ""
    return (
        f'<label class="muted">Catatan (opsional, maks {NOTE_LIMIT} karakter)</label>'
        f'<textarea class="note" name="note" maxlength="{NOTE_LIMIT}"'
        f' placeholder="Tulis analisis visual Anda; baris baru dipertahankan.">'
        f"{html.escape(value)}</textarea>"
        f'<div class="counter"><span>0</span>/{NOTE_LIMIT}</div>'
        f'<label class="opt"><input type="checkbox" name="note_assisted" value="1"{checked}>'
        "<span>Catatan ini disusun dengan bantuan model vision (bukan tulisan tangan)</span>"
        "</label>"
    )


def _user(request: Request) -> tuple[str, str]:
    data = getattr(request.state, "user", {}) or {}
    uid = str(data.get("user_id") or data.get("phone_number") or "internal")
    name = str(data.get("full_name") or data.get("name") or uid)
    return uid, name


def _csrf(uid: str) -> str:
    secret = os.environ.get("ACCESS_SHARED_SECRET", "").strip()
    if not secret:
        return ""
    return hmac.new(secret.encode(), uid.encode(), hashlib.sha256).hexdigest()[:32]


def _check_csrf(request: Request, form: dict) -> bool:
    secret = os.environ.get("ACCESS_SHARED_SECRET", "").strip()
    if not secret:
        return True
    uid, _name = _user(request)
    token = (form.get("csrf") or [""])[0]
    return hmac.compare_digest(token, _csrf(uid))


async def _form(request: Request) -> dict:
    raw = (await request.body()).decode("utf-8", "replace")
    return parse_qs(raw, keep_blank_values=True)


def reading_tasks() -> list[dict]:
    if "reading" in _cache:
        return _cache["reading"]  # type: ignore[return-value]
    candidates = []
    for geometry_path in sorted(GEOMETRY.glob("*.json")):
        payload = _read_json(geometry_path)
        slug = payload.get("slug") or geometry_path.stem
        layout_payload = _read_json(LAYOUT / f"{slug}.json")
        layout_pages = {page["page"]: page for page in layout_payload.get("pages") or []}
        for page in payload.get("pages") or []:
            number = page.get("page")
            conflict = page.get("conflict") or {}
            if not conflict.get("is_conflict") or not isinstance(number, int):
                continue
            blocks = []
            for block in page.get("blocks") or []:
                if block.get("type") != "text":
                    continue
                text = _clean(" ".join(line.get("text", "") for line in block.get("lines") or []), 120)
                if text:
                    blocks.append({"order": block.get("order"), "column": block.get("column"),
                                   "snippet": text})
            if not 4 <= len(blocks) <= 14:
                continue
            if any(block.get("type") == "table" for block in page.get("blocks") or []):
                continue
            image = DIFF / slug / f"p{number:03d}.png"
            if not image.is_file():
                continue
            layout_page = layout_pages.get(number) or {}
            archetype = layout_page.get("archetype") or "MIXED"
            candidates.append({
                "id": f"{slug}:{number}",
                "slug": slug,
                "page": number,
                "archetype": archetype,
                "order_mode": layout_page.get("order_mode") or "",
                "confidence": layout_page.get("confidence"),
                "switches": conflict.get("switches") or 0,
                "image": f"{slug}/p{number:03d}.png",
                "blocks": sorted(blocks, key=lambda block: block.get("order") or 0),
            })
    selected, seen = [], set()
    for candidate in sorted(candidates, key=lambda item: -item["switches"]):
        if candidate["archetype"] in seen:
            continue
        selected.append(candidate)
        seen.add(candidate["archetype"])
        if len(selected) >= READING_LIMIT:
            break
    if len(selected) < READING_LIMIT:
        chosen = {item["id"] for item in selected}
        for candidate in sorted(candidates, key=lambda item: -item["switches"]):
            if candidate["id"] in chosen:
                continue
            selected.append(candidate)
            chosen.add(candidate["id"])
            if len(selected) >= READING_LIMIT:
                break
    _cache["reading"] = selected
    return selected


def _card_summary(entry: dict) -> dict:
    card = entry.get("card") or {}
    findings = entry.get("findings") or []
    return {
        "status": entry.get("status_verifikasi") or ("error" if entry.get("error") else "—"),
        "judul": _clean(card.get("judul"), 180),
        "inti": _clean(card.get("inti_pesan"), 320),
        "poin": [_clean(item, 180) for item in (card.get("poin") or [])[:4]],
        "data": [{"nilai": _clean(item.get("nilai"), 80),
                  "konteks": _clean(item.get("konteks"), 140)}
                 for item in (card.get("data") or [])[:4] if isinstance(item, dict)],
        "kutipan": len(card.get("kutipan") or []),
        "findings": len(findings),
    }


def card_tasks() -> list[dict]:
    if "cards" in _cache:
        return _cache["cards"]  # type: ignore[return-value]
    tasks = []
    for sample_path in sorted(LAYOUT_SAMPLE.glob("*.json")):
        sample = _read_json(sample_path)
        slug = sample.get("slug") or sample_path.stem
        old_payload = _read_json(SEMANTIC / f"{slug}.json")
        old_cards = old_payload.get("model_cards") or {}
        for page, new_entry in (sample.get("model_cards") or {}).items():
            old_entry = old_cards.get(page) or {}
            if not (old_entry.get("card") or new_entry.get("card")):
                continue
            task_id = f"kartu:{slug}:{page}"
            a_is = "old" if hashlib.sha256(task_id.encode()).digest()[0] % 2 == 0 else "new"
            tasks.append({
                "id": task_id,
                "slug": slug,
                "page": int(page),
                "a_is": a_is,
                "image": _image_rel(slug, int(page)),
                "old": _card_summary(old_entry),
                "new": _card_summary(new_entry),
            })
            if len(tasks) >= CARD_LIMIT:
                break
        if len(tasks) >= CARD_LIMIT:
            break
    _cache["cards"] = tasks
    return tasks


QUOTE_SLUG = "pengantar-diskusi-uu-23"
QUOTE_PAGE = 4
QUOTE_MIN_COLS = 3


def _row_cells(cells: list[dict], row: object) -> list[dict]:
    return sorted((cell for cell in cells if cell.get("row") == row),
                  key=lambda cell: cell.get("col") or 0)


def _join_row(cells: list[dict], row: object) -> str:
    return " | ".join(_clean(cell.get("text"), 120) for cell in _row_cells(cells, row))


def quote_example() -> dict:
    if "quote" in _cache:
        return _cache["quote"]  # type: ignore[return-value]
    payload = _read_json(GEOMETRY / f"{QUOTE_SLUG}.json")
    page = next((item for item in payload.get("pages") or []
                 if item.get("page") == QUOTE_PAGE), {})
    best: dict = {}
    for block in page.get("blocks") or []:
        if block.get("type") != "table" or (block.get("cols") or 0) < QUOTE_MIN_COLS:
            continue
        cells = [cell for cell in block.get("cells") or [] if _clean(cell.get("text"))]
        rows = sorted({cell.get("row") for cell in cells})
        if len(rows) < 2 or len(_row_cells(cells, rows[0])) < QUOTE_MIN_COLS:
            continue
        if len(rows) > len(best.get("rows") or []):
            best = {"cells": cells, "rows": rows, "cols": block.get("cols")}
    cell_only = row_join = header = ""
    cols = 0
    if best:
        header = _join_row(best["cells"], best["rows"][0])
        data_row = _row_cells(best["cells"], best["rows"][1])
        row_join = _join_row(best["cells"], best["rows"][1])
        cell_only = _clean(data_row[-1].get("text"), 200) if data_row else ""
        cols = best["cols"]
    example = {
        "id": "kutipan:kebijakan",
        "slug": QUOTE_SLUG,
        "page": QUOTE_PAGE,
        "cols": cols,
        "image": _image_rel(QUOTE_SLUG, QUOTE_PAGE),
        "header": header,
        "cell_only": cell_only,
        "row_join": row_join,
    }
    _cache["quote"] = example
    return example


def quote_task() -> dict:
    return quote_example()


def latest_answers() -> dict[tuple[str, str, str], dict]:
    path = _answers_path()
    if not path.exists():
        return {}
    latest = {}
    try:
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            fcntl.flock(handle, fcntl.LOCK_SH)
            try:
                lines = handle.read().splitlines()
            finally:
                fcntl.flock(handle, fcntl.LOCK_UN)
    except OSError:
        return {}
    for line in lines:
        try:
            answer = json.loads(line)
        except ValueError:
            continue
        key = (str(answer.get("user")), str(answer.get("task_type")), str(answer.get("task_id")))
        latest[key] = answer
    return latest


def save_answer(answer: dict) -> None:
    path = _answers_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        handle.write(json.dumps(answer, ensure_ascii=False) + "\n")
        fcntl.flock(handle, fcntl.LOCK_UN)


def _task_map(kind: str) -> dict[str, dict]:
    if kind == "urutan":
        return {task["id"]: task for task in reading_tasks()}
    if kind == "kartu":
        return {task["id"]: task for task in card_tasks()}
    return {"kutipan:kebijakan": quote_task()}


def _answer_for(answers: dict, uid: str, kind: str, task_id: str) -> dict | None:
    return answers.get((uid, kind, task_id))


def _page(title: str, body: str, user_name: str, active: str) -> HTMLResponse:
    nav = [("ringkasan", "Ringkasan"), ("urutan", "Urutan baca"),
           ("kartu", "Kualitas kartu"), ("kutipan", "Kutipan tabel")]
    links = "".join(
        f'<a class="{"on" if key == active else ""}" href="/insight/{key}">{html.escape(label)}</a>'
        for key, label in nav
    )
    return HTMLResponse(f"""<!doctype html><html lang="id"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} · Insight UU23</title>
<style>
:root{{--bg:#f5f7f6;--ink:#17222a;--muted:#5b6b70;--line:#d6e0dc;--brand:#0d6b63;
--soft:#eef5f2;--warn:#8a5300;--warn-soft:#fbf0dc}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--ink);
font:15px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif}}
header{{background:#fff;border-bottom:1px solid var(--line);position:sticky;top:0;z-index:5}}
.wrap{{max-width:1200px;margin:0 auto;padding:0 16px}}
header .wrap{{padding-top:10px;padding-bottom:10px}}
h1{{font-size:1.25rem;margin:18px 0 4px}} h2{{font-size:1.05rem;margin:0 0 8px}}
h3{{font-size:.95rem;margin:14px 0 6px}}
.brand{{font-weight:700;color:var(--brand)}} .who{{color:var(--muted);font-size:12.5px}}
nav{{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}}
nav a{{text-decoration:none;color:var(--muted);padding:7px 10px;border-radius:7px;font-size:13px}}
nav a.on{{background:var(--soft);color:var(--brand);font-weight:600}}
main{{padding-bottom:60px}} .card{{background:#fff;border:1px solid var(--line);
border-radius:10px;padding:12px 14px;margin:10px 0}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}}
.stat b{{display:block;font-size:24px;color:var(--brand);line-height:1.2}}
.stat span{{color:var(--muted);font-size:12px}}
details{{background:#fff;border:1px solid var(--line);border-radius:10px;margin:10px 0;padding:0}}
details>summary{{cursor:pointer;padding:12px 14px;font-weight:600;list-style:none}}
details>summary::-webkit-details-marker{{display:none}}
details[open]>summary{{border-bottom:1px solid var(--line)}}
.body{{padding:12px 14px}}
img.page{{width:100%;height:auto;border:1px solid var(--line);border-radius:8px;background:#fff}}
ol.blocks{{margin:8px 0 0;padding-left:22px}} ol.blocks li{{margin:4px 0;font-size:13.5px}}
.tag{{display:inline-block;background:var(--soft);color:var(--brand);border-radius:999px;
padding:1px 8px;font-size:12px;margin-left:6px}}
.opt{{display:flex;gap:9px;align-items:flex-start;padding:9px 10px;border:1px solid var(--line);
border-radius:8px;margin:6px 0;background:#fff;min-height:44px}}
.opt input{{margin-top:3px;transform:scale(1.15)}}
.note{{width:100%;min-height:240px;padding:10px 12px;border:1px solid var(--line);
border-radius:8px;font:inherit;background:#fff;resize:vertical;line-height:1.5}}
.counter{{color:var(--muted);font-size:12px;text-align:right;margin-top:2px}}
button{{min-height:44px;padding:9px 16px;border:0;border-radius:8px;background:var(--brand);
color:#fff;font:inherit;font-weight:600;cursor:pointer}}
.muted{{color:var(--muted)}} .ok{{color:#166534;font-weight:600}}
.warn{{color:var(--warn);font-weight:600}}
table{{width:100%;border-collapse:collapse;font-size:13px;background:#fff}}
th,td{{border-bottom:1px solid var(--line);padding:7px 8px;text-align:left;vertical-align:top}}
th{{background:var(--soft);color:var(--brand);font-size:12px}}
.two{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}
@media(max-width:760px){{.two{{grid-template-columns:1fr}}}}
.kartu{{border:1px solid var(--line);border-radius:8px;padding:10px;background:#fff}}
.kartu h4{{margin:0 0 4px}} .kartu p{{margin:4px 0;font-size:13.5px}}
.kartu ul{{margin:4px 0 0;padding-left:18px;font-size:13px}}
.chip{{display:inline-block;border:1px solid var(--line);border-radius:999px;padding:1px 8px;
font-size:11.5px;color:var(--muted);margin-right:4px}}
footer{{color:var(--muted);font-size:12px;margin-top:22px}}
</style></head><body>
<header><div class="wrap"><div class="brand">Panel Insight — Audit Ekstraksi Paparan UU 23/2014</div>
<div class="who">Masuk sebagai {html.escape(user_name)} · jawaban disimpan append-only</div>
<nav>{links}<a href="/">Peta substansi</a></nav></div></header>
<main class="wrap">{body}</main>
<footer>Panel ini hanya mencatat pilihan manusia; tidak mengubah data ekstraksi.
Tugas versi {TASK_VERSION}.</footer>
<script>
document.querySelectorAll('textarea.note').forEach(function (t) {{
  var c = t.parentElement.querySelector('.counter span');
  if (!c) return;
  function upd() {{ c.textContent = t.value.length; }}
  t.addEventListener('input', upd);
  upd();
}});
</script>
</body></html>""", headers={"Cache-Control": "no-cache"})


def _reading_choice(choice: str) -> str:
    return READING_CHOICES.get(choice, choice)


def dashboard(request: Request) -> HTMLResponse:
    uid, name = _user(request)
    answers = latest_answers()
    reading = reading_tasks()
    cards = card_tasks()
    read_done = sum(1 for task in reading if _answer_for(answers, uid, "urutan", task["id"]))
    card_done = sum(1 for task in cards if _answer_for(answers, uid, "kartu", task["id"]))
    quote_done = 1 if _answer_for(answers, uid, "kutipan", "kutipan:kebijakan") else 0
    body = f"""<h1>Ringkasan kontribusi</h1>
<p class="muted">Tiga jenis tugas singkat. Jawaban Anda menjadi ground truth terukur untuk
urutan baca, kualitas kartu, dan kebijakan kutipan tabel.</p>
<div class="stats">
<div class="card stat"><b>{read_done}/{len(reading)}</b><span>Urutan baca</span></div>
<div class="card stat"><b>{card_done}/{len(cards)}</b><span>Kualitas kartu</span></div>
<div class="card stat"><b>{quote_done}/1</b><span>Kebijakan kutipan</span></div>
</div>
<div class="card"><h2>Mulai</h2>
<p><a href="/insight/urutan">Urutan baca</a> — pilih mode urutan yang benar untuk halaman konflik.</p>
<p><a href="/insight/kartu">Kualitas kartu</a> — pilih kartu A/B tanpa melihat mana yang lama/baru.</p>
<p><a href="/insight/kutipan">Kutipan tabel</a> — tentukan aturan kutipan untuk sel tabel.</p>
<p><a href="/insight/ringkasan">Lihat ringkasan terukur</a> · <a href="/insight/ekspor.json">Ekspor JSON</a></p>
</div>"""
    return _page("Ringkasan", body, name, "ringkasan")


def reading_page(request: Request, saved: bool = False) -> HTMLResponse:
    uid, name = _user(request)
    answers = latest_answers()
    csrf = _csrf(uid)
    parts = ["<h1>Urutan baca</h1>",
             "<p class='muted'><b>Baris demi baris</b>: tiap baris visual dibaca kiri→kanan, "
             "termasuk pasangan panel yang bersebelahan. <b>Kolom</b>: kolom kiri dihabiskan "
             "dulu, baru kolom kanan. <b>Lainnya</b>: tidak berpola keduanya. Buka citra "
             "sumber dulu; angka pada daftar adalah urutan ekstraksi saat ini.</p>"]
    if saved:
        parts.append("<div class='card ok'>Jawaban tersimpan.</div>")
    for task in reading_tasks():
        answer = _answer_for(answers, uid, "urutan", task["id"])
        current = f" · <span class='ok'>dijawab: {html.escape(_reading_choice(answer['choice']))}</span>" if answer else ""
        blocks = "".join(
            f"<li><b>#{block['order']}</b>"
            + (f" <span class='tag'>kolom {block['column']}</span>"
               if block.get("column") else "")
            + f" {html.escape(block['snippet'])}</li>"
            for block in task["blocks"]
        )
        options = "".join(
            f"<label class='opt'><input type='radio' name='choice' value='{key}' "
            f"{'checked' if answer and answer.get('choice') == key else ''}>"
            f"<span>{html.escape(label)}</span></label>"
            for key, label in READING_CHOICES.items()
        )
        parts.append(f"""<details id="{html.escape(task['id'])}">
<summary>Hlm {task['page']} · {html.escape(task['archetype'])} · model {html.escape(task['order_mode'])}{current}</summary>
<div class="body">
<img class="page" loading="lazy" src="/insight/aset/{html.escape(task['image'])}" alt="Halaman {task['page']}">
<ol class="blocks">{blocks}</ol>
<form method="post" action="/insight/urutan">
<input type="hidden" name="task_id" value="{html.escape(task['id'])}">
<input type="hidden" name="csrf" value="{html.escape(csrf)}">
<h3>Mode urutan yang benar</h3>
{options}
{_note_field(answer.get('note','') if answer else '', bool(answer and answer.get('note_assisted')))}
<p><button type="submit">Simpan pilihan</button></p>
</form></div></details>""")
    return _page("Urutan baca", "".join(parts), name, "urutan")


def _card_html(card: dict) -> str:
    points = "".join(f"<li>{html.escape(item)}</li>" for item in card["poin"]) or "<li class='muted'>—</li>"
    data = "".join(
        f"<li><b>{html.escape(item['nilai'])}</b> — {html.escape(item['konteks'])}</li>"
        for item in card["data"]
    ) or "<li class='muted'>—</li>"
    return (f"<div class='kartu'><h4>{html.escape(card['judul'] or '(tanpa judul)')}</h4>"
            f"<p><span class='chip'>{html.escape(card['status'])}</span>"
            f"<span class='chip'>{card['kutipan']} kutipan</span>"
            f"<span class='chip'>{card['findings']} temuan</span></p>"
            f"<p>{html.escape(card['inti'] or '—')}</p>"
            f"<h3>Poin</h3><ul>{points}</ul><h3>Data</h3><ul>{data}</ul></div>")


def cards_page(request: Request, saved: bool = False) -> HTMLResponse:
    uid, name = _user(request)
    answers = latest_answers()
    csrf = _csrf(uid)
    parts = ["<h1>Kualitas kartu L3</h1>",
             "<p class='muted'>Dua kartu untuk halaman yang sama, disamarkan sebagai A/B. "
             "Bandingkan dengan citra halaman sumber di atasnya, lalu pilih yang lebih setia "
             "pada halaman itu (judul, inti, poin, data, kutipan). Alasan boleh lebih dari satu.</p>"]
    if saved:
        parts.append("<div class='card ok'>Jawaban tersimpan.</div>")
    for task in card_tasks():
        answer = _answer_for(answers, uid, "kartu", task["id"])
        a_card = task["old"] if task["a_is"] == "old" else task["new"]
        b_card = task["new"] if task["a_is"] == "old" else task["old"]
        current = f" · <span class='ok'>dijawab: {html.escape(answer['choice'].upper())}</span>" if answer else ""
        options = "".join(
            f"<label class='opt'><input type='radio' name='choice' value='{key}' "
            f"{'checked' if answer and answer.get('choice') == key else ''}>"
            f"<span>{html.escape(label)}</span></label>"
            for key, label in CARD_CHOICES.items()
        )
        reasons = "".join(
            f"<label class='opt'><input type='checkbox' name='reasons' value='{key}' "
            f"{'checked' if answer and key in (answer.get('reasons') or []) else ''}>"
            f"<span>{html.escape(label)}</span></label>"
            for key, label in REASONS.items()
        )
        image_html = (
            '<h3>Halaman sumber</h3><img class="page" loading="lazy" '
            f'src="/insight/aset/{html.escape(task["image"])}"'
            f' alt="Halaman {task["page"]}">'
        ) if task.get("image") else (
            '<p class="warn">Citra halaman sumber tidak tersedia untuk tugas ini.</p>'
        )
        parts.append(f"""<details id="{html.escape(task['id'])}">
<summary>Hlm {task['page']} · {html.escape(task['slug'][:52])}{current}</summary>
<div class="body">
{image_html}
<h3>Kartu A vs Kartu B</h3>
<div class="two">{_card_html(a_card)}{_card_html(b_card)}</div>
<form method="post" action="/insight/kartu">
<input type="hidden" name="task_id" value="{html.escape(task['id'])}">
<input type="hidden" name="csrf" value="{html.escape(csrf)}">
<h3>Pilihan</h3>{options}
<h3>Alasan</h3>{reasons}
{_note_field(answer.get('note','') if answer else '', bool(answer and answer.get('note_assisted')))}
<p><button type="submit">Simpan pilihan</button></p>
</form></div></details>""")
    return _page("Kualitas kartu", "".join(parts), name, "kartu")


def quote_page(request: Request, saved: bool = False) -> HTMLResponse:
    uid, name = _user(request)
    answer = _answer_for(latest_answers(), uid, "kutipan", "kutipan:kebijakan")
    options = "".join(
        f"<label class='opt'><input type='radio' name='choice' value='{key}' "
        f"{'checked' if answer and answer.get('choice') == key else ''}>"
        f"<span>{html.escape(label)}</span></label>"
        for key, label in QUOTE_CHOICES.items()
    )
    example = quote_example()
    example_html = ""
    if example.get("image") and example.get("cell_only"):
        example_html = f"""<div class="card">
<h2>Contoh dari halaman sumber</h2>
<img class="page" loading="lazy" src="/insight/aset/{html.escape(example['image'])}"
 alt="Halaman {example['page']}">
<p class="muted">Tabel {example['cols']} kolom · header: {html.escape(example['header'])}</p>
<table><thead><tr><th>Aturan</th><th>Kutipan yang dihasilkan</th></tr></thead><tbody>
<tr><td>Hanya satu sel utuh<br><span class="muted">(sel isi, tanpa label baris)</span></td>
<td>{html.escape(example['cell_only'])}</td></tr>
<tr><td>Gabung sel satu baris</td><td>{html.escape(example['row_join'])}</td></tr>
</tbody></table>
<p class="muted">Halaman {example['page']} · {html.escape(example['slug'])}</p>
</div>"""
    body = f"""<h1>Kebijakan kutipan tabel</h1>
<p class="muted">Saat kartu L3 mengutip isi tabel, mana yang Anda anggap verbatim?
Perhatikan contoh nyata di bawah sebelum memilih.</p>
{example_html}
{'<div class="card ok">Jawaban tersimpan.</div>' if saved else ''}
<div class="card"><form method="post" action="/insight/kutipan">
<input type="hidden" name="task_id" value="kutipan:kebijakan">
<input type="hidden" name="csrf" value="{html.escape(_csrf(uid))}">
{options}
{_note_field(answer.get('note','') if answer else '', bool(answer and answer.get('note_assisted')))}
<p><button type="submit">Simpan pilihan</button></p>
</form></div>"""
    return _page("Kutipan tabel", body, name, "kutipan")


def _summary_counts(uid: str) -> dict:
    answers = latest_answers()
    reading = reading_tasks()
    cards = card_tasks()
    reading_rows = []
    agree = answered = 0
    for task in reading:
        entry = answers.get((uid, "urutan", task["id"]))
        if not entry:
            reading_rows.append({"task": task, "answer": None, "agree": None})
            continue
        answered += 1
        is_agree = entry.get("choice") == _expected_mode(task["order_mode"])
        agree += is_agree
        reading_rows.append({"task": task, "answer": entry, "agree": is_agree})
    card_rows = []
    votes = {"old": 0, "new": 0, "tie": 0, "unsure": 0}
    reason_counts = {key: 0 for key in REASONS}
    for task in cards:
        entry = answers.get((uid, "kartu", task["id"]))
        if not entry:
            card_rows.append({"task": task, "answer": None, "winner": None})
            continue
        choice = entry.get("choice")
        winner = None
        if choice in ("a", "b"):
            winner = task["a_is"] if choice == "a" else ("new" if task["a_is"] == "old" else "old")
        elif choice in ("tie", "unsure"):
            winner = choice
        if winner in votes:
            votes[winner] += 1
        for reason in entry.get("reasons") or []:
            if reason in reason_counts:
                reason_counts[reason] += 1
        card_rows.append({"task": task, "answer": entry, "winner": winner})
    quote = answers.get((uid, "kutipan", "kutipan:kebijakan"))
    assisted = sum(1 for (user, _kind, _task_id), entry in answers.items()
                   if user == uid and entry.get("note_assisted"))
    return {
        "reading_rows": reading_rows,
        "reading_answered": answered,
        "reading_total": len(reading),
        "reading_agree": agree,
        "card_rows": card_rows,
        "card_answered": sum(1 for row in card_rows if row["answer"]),
        "card_total": len(cards),
        "votes": votes,
        "reasons": reason_counts,
        "quote": quote,
        "assisted": assisted,
    }


def summary_page(request: Request) -> HTMLResponse:
    uid, name = _user(request)
    data = _summary_counts(uid)
    agree_pct = (data["reading_agree"] / data["reading_answered"] * 100) if data["reading_answered"] else 0
    reading_rows = "".join(
        f"<tr><td>Hlm {row['task']['page']}</td><td>{html.escape(row['task']['archetype'])}</td>"
        f"<td>{html.escape(row['task']['order_mode'])}</td>"
        f"<td>{html.escape(_reading_choice(row['answer']['choice'])) if row['answer'] else '—'}</td>"
        f"<td>{'ya' if row['agree'] else ('tidak' if row['agree'] is False else '—')}</td></tr>"
        for row in data["reading_rows"]
    )
    card_rows = "".join(
        f"<tr><td>Hlm {row['task']['page']}</td><td>{html.escape(row['task']['slug'][:44])}</td>"
        f"<td>{html.escape(row['winner'] or '—')}</td>"
        f"<td>{html.escape(', '.join(row['answer'].get('reasons') or []) if row['answer'] else '—')}</td></tr>"
        for row in data["card_rows"]
    )
    votes = data["votes"]
    body = f"""<h1>Ringkasan terukur</h1>
<div class="stats">
<div class="card stat"><b>{data['reading_answered']}/{data['reading_total']}</b><span>Urutan dijawab</span></div>
<div class="card stat"><b>{agree_pct:.0f}%</b><span>Kecocokan dengan mode layout</span></div>
<div class="card stat"><b>{data['card_answered']}/{data['card_total']}</b><span>Kartu dinilai</span></div>
<div class="card stat"><b>{votes['new']}</b><span>Suara kartu baru</span></div>
<div class="card stat"><b>{votes['old']}</b><span>Suara kartu lama</span></div>
<div class="card stat"><b>{data['assisted']}</b><span>Catatan dibantu model vision</span></div>
</div>
<div class="card"><h2>Urutan baca</h2><table><thead><tr><th>Halaman</th><th>Arketipe</th>
<th>Mode layout</th><th>Pilihan Anda</th><th>Cocok?</th></tr></thead><tbody>{reading_rows}</tbody></table></div>
<div class="card"><h2>Kualitas kartu</h2><table><thead><tr><th>Halaman</th><th>Dokumen</th>
<th>Pemenang</th><th>Alasan</th></tr></thead><tbody>{card_rows}</tbody></table>
<p class="muted">Suara: lama {votes['old']} · baru {votes['new']} · setara {votes['tie']} · tidak yakin {votes['unsure']}.
Alasan: {html.escape(', '.join(f'{key}={value}' for key, value in data['reasons'].items() if value) or '—')}.</p></div>
<div class="card"><h2>Kebijakan kutipan</h2>
<p>{html.escape(QUOTE_CHOICES.get((data['quote'] or {}).get('choice'), 'belum dijawab'))}</p>
{'<p class="muted">Catatan: ' + html.escape((data['quote'] or {}).get('note','')) + '</p>' if (data['quote'] or {}).get('note') else ''}
</div>
<p><a href="/insight/ekspor.json">Ekspor JSON</a> · <a href="/insight">Kembali</a></p>"""
    return _page("Ringkasan", body, name, "ringkasan")


def _valid_choice(kind: str, choice: str) -> bool:
    if kind == "urutan":
        return choice in READING_CHOICES
    if kind == "kartu":
        return choice in CARD_CHOICES
    return choice in QUOTE_CHOICES


async def _submit(request: Request, kind: str, redirect_to: str) -> HTMLResponse | RedirectResponse:
    uid, _name = _user(request)
    form = await _form(request)
    if not _check_csrf(request, form):
        return HTMLResponse("<p>CSRF tidak valid.</p>", status_code=403)
    task_id = (form.get("task_id") or [""])[0]
    choice = (form.get("choice") or [""])[0]
    task = _task_map(kind).get(task_id)
    if not task or not _valid_choice(kind, choice):
        return HTMLResponse("<p>Tugas atau pilihan tidak valid.</p>", status_code=400)
    answer = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "user": uid,
        "task_type": kind,
        "task_id": task_id,
        "choice": choice,
        "reasons": form.get("reasons") or [],
        "note": _clean_note((form.get("note") or [""])[0]),
        "note_assisted": bool(form.get("note_assisted")),
        "task_version": TASK_VERSION,
    }
    save_answer(answer)
    return RedirectResponse(f"{redirect_to}?saved=1", status_code=303)


@router.get("/insight", response_class=HTMLResponse)
@router.get("/insight/", response_class=HTMLResponse)
def index(request: Request):
    return dashboard(request)


@router.get("/insight/urutan", response_class=HTMLResponse)
def urutan_page(request: Request, saved: int = 0):
    return reading_page(request, bool(saved))


@router.post("/insight/urutan")
async def urutan_submit(request: Request):
    return await _submit(request, "urutan", "/insight/urutan")


@router.get("/insight/kartu", response_class=HTMLResponse)
def kartu_page(request: Request, saved: int = 0):
    return cards_page(request, bool(saved))


@router.post("/insight/kartu")
async def kartu_submit(request: Request):
    return await _submit(request, "kartu", "/insight/kartu")


@router.get("/insight/kutipan", response_class=HTMLResponse)
def kutipan_page(request: Request, saved: int = 0):
    return quote_page(request, bool(saved))


@router.post("/insight/kutipan")
async def kutipan_submit(request: Request):
    return await _submit(request, "kutipan", "/insight/kutipan")


@router.get("/insight/ringkasan", response_class=HTMLResponse)
def ringkasan_page(request: Request):
    return summary_page(request)


@router.get("/insight/ekspor.json")
def ekspor(request: Request):
    _uid, _name = _user(request)
    return JSONResponse({
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "task_version": TASK_VERSION,
        "reading_tasks": reading_tasks(),
        "card_tasks": card_tasks(),
        "quote_task": quote_example(),
        "quote_choices": QUOTE_CHOICES,
        "answers": list(latest_answers().values()),
    }, headers={"Cache-Control": "no-store"})


def _asset_slugs() -> set[str]:
    slugs = {task["slug"] for task in reading_tasks()}
    slugs.update(task["slug"] for task in card_tasks())
    example = quote_example()
    if example.get("slug"):
        slugs.add(example["slug"])
    return slugs


@router.get("/insight/aset/{slug}/{filename}")
def aset(slug: str, filename: str):
    if slug not in _asset_slugs() or not re.fullmatch(r"p\d{3}\.png", filename):
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    path = DIFF / slug / filename
    if not path.is_file():
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    return FileResponse(path, media_type="image/png",
                        headers={"Cache-Control": "private, max-age=3600"})
