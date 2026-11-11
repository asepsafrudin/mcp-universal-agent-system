#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_lokus_preview.py — preview resolusi lokus untuk record batang tubuh.

Sasaran:
  A. 29 record berstatus PERLU_KEPUTUSAN (norma kosong/ambigu).
  B. 45 record lolos gate redline tetapi tidak terpetakan ke pasal oleh extract_pasal().

Untuk tiap record, resolver mengambil lokus dari `rujukan_pasal`/`substansi_sumber`:
PASAL, BAB, PENJELASAN, LAMPIRAN, PREAMBLE, STRUKTUR, atau TANPA. Judul BAB dan
induk pasal diambil dari `uu23_2014_naskah_asli.json`.

Read-only. Output:
  storage/reports/lokus-preview.html/.csv/.json
  storage/reports/review_html_publik/lokus-preview.html (salinan yang disajikan)
"""

import csv
import html
import importlib.util
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
PROJECT = ROOT / "workspace/evaluasi-uu23-2014"
MASTER = ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
NASKAH = ROOT / "storage/reports/uu23_2014_naskah_asli.json"
PREV = PROJECT / "scripts/build_modifikasi_preview.py"
OUT_HTML = PROJECT / "storage/reports/lokus-preview.html"
OUT_CSV = PROJECT / "storage/reports/lokus-preview.csv"
OUT_JSON = PROJECT / "storage/reports/lokus-preview.json"
SERVED = ROOT / "storage/reports/review_html_publik/lokus-preview.html"

NON_REDLINE = {"TETAP_DIPERTAHANKAN", "RELOKASI", "HARMONISASI_REGULASI",
               "HARMONISASI_PUTUSAN_MK", "RESTRUKTURISASI_SUBBIDANG"}

PATTERNS = [
    ("PENJELASAN", re.compile(r"^(Penjelasan\s+Pasal\s+\d+)", re.I)),
    ("STRUKTUR", re.compile(r"^(Penambahan\s+BAB\s+Baru|BAB\s+Baru)", re.I)),
    ("PREAMBLE", re.compile(r"^(Preamble|Menimbang|Mengingat|Konsiderans)\b", re.I)),
    ("LAMPIRAN", re.compile(r"^(LAMPIRAN\b[^\n]{0,110})", re.I)),
    ("BAB", re.compile(r"^(BAB\s+[IVXLCDM]+[A-Z]?(?:\s*(?:jo\.?|juncto)\s*BAB\s+[IVXLCDM]+[A-Z]?)?)\b", re.I)),
    ("PASAL", re.compile(r"^(Pasal\s+\d+[A-Z]?(?:\s+ayat\s*\(\d+\))?(?:\s+huruf\s+[a-z])?)\b", re.I)),
]

FALLBACK = re.compile(r"\b(Pasal\s+\d+[A-Z]?(?:\s+ayat\s*\(\d+\))?(?:\s+huruf\s+[a-z])?"
                      r"|BAB\s+[IVXLCDM]+[A-Z]?)\b", re.I)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def clean_lines(text) -> str:
    text = re.sub(r"<br\s*/?>", "\n", str(text or ""), flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("**", "").replace("*", "")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    return "\n".join(line for line in lines if line)


def official_bab_map():
    data = json.loads(NASKAH.read_text(encoding="utf-8"))
    titles, pasal_parent = {}, {}
    for bab in data.get("bab_list", []):
        m = re.search(r"BAB\s+([IVXLCDM]+[A-Z]?)", bab.get("nomor") or "", re.I)
        if not m:
            continue
        num, title = m.group(1).upper(), (bab.get("judul") or "").strip()
        titles[num] = title
        for pasal in bab.get("pasal_list", []):
            if isinstance(pasal.get("nomor"), int):
                pasal_parent[pasal["nomor"]] = (num, title)
    return titles, pasal_parent


def resolve(record, bab_titles, pasal_parent):
    for source_field in ("rujukan_pasal", "substansi_sumber"):
        text = clean_lines(record.get(source_field))
        if not text:
            continue
        first = text.split("\n")[0]
        for level, pattern in PATTERNS:
            m = pattern.match(first)
            if not m:
                continue
            label = m.group(1).strip()
            rest = (first[m.end():] + "\n" + "\n".join(text.split("\n")[1:])).strip(" :–—-·\n\t")
            strength = "KUAT"
            return enrich(level, label, rest, strength, bab_titles, pasal_parent)
    # fallback: lokus disebut di tengah teks (lemah)
    text = clean_lines(record.get("rujukan_pasal")) + "\n" + clean_lines(record.get("substansi_sumber"))
    m = FALLBACK.search(text)
    if m:
        label = m.group(1)
        level = "PASAL" if label.lower().startswith("pasal") else "BAB"
        rest = text[m.end():].strip(" :–—-·\n\t")
        return enrich(level, label, rest, "LEMAH", bab_titles, pasal_parent)
    return {"level": "TANPA", "label": "—", "judul": "", "induk": "", "sisa": "", "kekuatan": "NONE"}


def enrich(level, label, rest, strength, bab_titles, pasal_parent):
    judul, induk = "", ""
    if level == "BAB":
        m = re.search(r"BAB\s+([IVXLCDM]+[A-Z]?)", label, re.I)
        if m:
            judul = bab_titles.get(m.group(1).upper(), "")
    elif level == "PASAL":
        m = re.search(r"Pasal\s+(\d+)", label, re.I)
        if m and int(m.group(1)) in pasal_parent:
            bab_num, bab_title = pasal_parent[int(m.group(1))]
            induk = f"BAB {bab_num} — {bab_title}" if bab_title else f"BAB {bab_num}"
    elif level == "PENJELASAN":
        m = re.search(r"Pasal\s+(\d+)", label, re.I)
        if m and int(m.group(1)) in pasal_parent:
            bab_num, bab_title = pasal_parent[int(m.group(1))]
            induk = f"BAB {bab_num} — {bab_title}" if bab_title else f"BAB {bab_num}"
    elif level == "LAMPIRAN":
        judul = label
    rest = re.sub(r"\s+", " ", rest).strip()
    if level == "BAB" and judul:
        rest = re.sub(rf"^\s*{re.escape(judul)}[\s:–—-]*", "", rest, flags=re.I).strip()
    return {"level": level, "label": label, "judul": judul, "induk": induk,
            "sisa": rest[:240], "kekuatan": strength}


def placement(level, tipe, group):
    harmonisasi = (tipe or "").upper().startswith("HARMONISASI")
    if group == "A":
        if level == "PASAL":
            return "K2 — Kajian per Pasal (perlu keputusan)"
        if level == "BAB":
            return "K3 — Harmonisasi per BAB" if harmonisasi else "K2 — Kajian per BAB (perlu keputusan)"
        if level == "PENJELASAN":
            return "K2 — Kajian per Penjelasan"
        if level == "LAMPIRAN":
            return "K2 Lampiran (perlu keputusan)"
        if level == "PREAMBLE":
            return "Catatan Preamble/Konsiderans"
        return "K4 — Perlu keputusan tanpa lokus"
    if level == "PASAL":
        return "Kandidat Bagian I — perbaiki ekstraksi pasal"
    if level == "BAB":
        return "K3 — Harmonisasi per BAB" if harmonisasi else "K2 — Kajian per BAB"
    if level == "LAMPIRAN":
        return "Bagian II / K2 Lampiran"
    if level == "PREAMBLE":
        return "Catatan Preamble/Konsiderans"
    if level == "STRUKTUR":
        return "K3 — Catatan Struktur"
    return "K4 — Redline belum terpetakan"


def render_html(rows, summary):
    trs = []
    for r in rows:
        cls = r["level"].lower()
        lokus = f'<b>{html.escape(r["label"])}</b>'
        if r["judul"]:
            lokus += f'<div class="mut">{html.escape(r["judul"])}</div>'
        if r["induk"]:
            lokus += f'<div class="mut">{html.escape(r["induk"])}</div>'
        trs.append(f"""
<tr class="row" data-set="{r['group']}" data-level="{r['level']}" data-place="{html.escape(r['penempatan'])}"
    data-q="{html.escape((r['id_usulan'] + ' ' + r['label'] + ' ' + r['judul'] + ' ' + r['sisa']).lower())}">
  <td class="id"><code>{html.escape(r['id_usulan'])}</code>
    <div class="mut">{html.escape(r['tipe'])} · {html.escape(r['group_label'])}</div>
    <div class="mut">{html.escape(r['asal_instansi'])}</div></td>
  <td><span class="badge {cls}">{r['level']}</span>
    <div class="mut">{r['kekuatan']}</div></td>
  <td>{lokus}</td>
  <td><div class="cell">{html.escape(r['sisa'] or '—')}</div></td>
  <td>{html.escape(r['penempatan'])}</td>
</tr>""")

    return f"""<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Preview Resolusi Lokus</title>
<style>
 :root{{--bd:#d6d9de;--mut:#5b6472;--acc:#1f5fa8;--ok:#2e7d32;--warn:#b4470f;--bad:#b3261e}}
 *{{box-sizing:border-box}} body{{margin:0;padding:20px;background:#f6f7f9;color:#1b1f24;
   font:14px/1.5 ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,sans-serif}}
 h1{{font-size:20px;margin:0 0 4px;color:#1b4965}} .mut{{color:var(--mut);font-size:11.5px}}
 .note{{background:#fff8e6;border:1px solid #e6cf8a;padding:8px 11px;font-size:12.5px;margin:10px 0}}
 .stats{{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0}}
 .stat{{background:#fff;border:1px solid var(--bd);padding:6px 10px;font-size:12.5px}}
 .bar{{position:sticky;top:0;z-index:5;background:#fff;border:1px solid var(--bd);padding:9px 11px;
   display:flex;gap:9px;align-items:center;flex-wrap:wrap;margin:10px 0}}
 .bar input[type=search]{{padding:6px 8px;border:1px solid var(--bd);border-radius:4px;min-width:260px}}
 .bar select{{padding:6px 8px;border:1px solid var(--bd);border-radius:4px}}
 button{{padding:6px 10px;border:1px solid var(--bd);background:#fff;border-radius:4px;cursor:pointer;font-size:12.5px}}
 button.on{{background:var(--acc);color:#fff;border-color:var(--acc)}}
 .count{{margin-left:auto;color:var(--mut);font-size:12.5px;font-weight:600}}
 table{{width:100%;border-collapse:collapse;background:#fff;border:1px solid var(--bd)}}
 th{{position:sticky;top:52px;background:#eef2f7;text-align:left;font-size:12px;padding:7px 8px;
   border-bottom:1px solid var(--bd);z-index:4}}
 td{{border-bottom:1px solid var(--bd);padding:7px 8px;vertical-align:top}}
 td.id{{min-width:210px}}
 .badge{{display:inline-block;border-radius:10px;padding:1px 8px;font-size:11px;font-weight:700}}
 .badge.pasal{{background:#e6f4ea;color:var(--ok)}} .badge.bab{{background:#e8f0f5;color:var(--acc)}}
 .badge.penjelasan{{background:#f3e8ff;color:#6b21a8}} .badge.lampiran{{background:#fff7e6;color:#92400e}}
 .badge.preamble{{background:#f0f2f5;color:var(--mut)}} .badge.struktur{{background:#fff0e8;color:var(--warn)}}
 .badge.tanpa{{background:#fdecea;color:var(--bad)}}
 .cell{{max-height:120px;overflow:auto;white-space:pre-wrap;font-size:12.5px}}
 tr.hidden{{display:none}} @media(max-width:1000px){{td.id{{min-width:130px}}}}
</style></head><body>
<h1>Preview Resolusi Lokus — 29 Perlu Keputusan + 45 Redline Belum Terpetakan</h1>
<div class="mut">A = norma kosong/ambigu. B = lolos gate redline tetapi <code>extract_pasal()</code> tidak menemukan pasal.
Lokus diambil dari awal <code>rujukan_pasal</code>/<code>substansi_sumber</code>; judul BAB dan induk pasal dari naskah asli.</div>
<div class="note"><b>Read-only.</b> Tidak mengubah master maupun renderer. <b>KUAT</b> = lokus di awal teks;
<b>LEMAH</b> = lokus ditemukan di tengah teks; <b>NONE</b> = tidak ada lokus.</div>
<div class="stats">{''.join(f'<div class="stat"><b>{k}</b> {v}</div>' for k, v in summary['level'].items())}
<div class="stat"><b>Total</b> {summary['total']}</div></div>
<div class="bar">
  <input type="search" id="q" placeholder="Cari ID / pasal / teks…">
  <select id="level"><option value="">Semua level</option>
    {''.join(f'<option value="{k}">{k}</option>' for k in summary['level'])}</select>
  <select id="place"><option value="">Semua penempatan</option>
    {''.join(f'<option value="{html.escape(k)}">{html.escape(k)}</option>' for k in summary['penempatan'])}</select>
  <button class="on" data-set="">Semua</button>
  <button data-set="A">A — Perlu keputusan</button>
  <button data-set="B">B — Redline unmapped</button>
  <span class="count" id="count"></span>
</div>
<table><thead><tr><th>Record</th><th>Level</th><th>Lokus</th><th>Sisa teks (pindah ke pokok_masalah)</th><th>Usulan penempatan</th></tr></thead>
<tbody id="tb">{''.join(trs)}</tbody></table>
<script>
const rows=[...document.querySelectorAll('#tb tr')];
let set='', level='', place='', q='';
function apply(){{
  let n=0;
  rows.forEach(tr=>{{
    const ok=(!set||tr.dataset.set===set)&&(!level||tr.dataset.level===level)&&
             (!place||tr.dataset.place===place)&&(!q||tr.dataset.q.includes(q));
    tr.classList.toggle('hidden',!ok); if(ok)n++;
  }});
  document.getElementById('count').textContent=n+' / '+rows.length+' record';
}}
document.getElementById('q').addEventListener('input',e=>{{q=e.target.value.toLowerCase();apply();}});
document.getElementById('level').addEventListener('change',e=>{{level=e.target.value;apply();}});
document.getElementById('place').addEventListener('change',e=>{{place=e.target.value;apply();}});
document.querySelectorAll('.bar button').forEach(b=>b.addEventListener('click',()=>{{
  set=b.dataset.set;
  document.querySelectorAll('.bar button').forEach(x=>x.classList.toggle('on',x===b));
  apply();
}}));
apply();
</script></body></html>"""


def main():
    prev = load("prev_modif", PREV)
    gen = prev.load_gen()
    bab_titles, pasal_parent = official_bab_map()
    master = json.loads(MASTER.read_text(encoding="utf-8"))
    active = [r for r in master if (r.get("status_record") or "AKTIF") == "AKTIF"]
    batang = [r for r in active if (r.get("target_uu23") or "").upper() == "BATANG_TUBUH"]

    group_a = [r for r in batang if prev.preview_row(gen, r)["status"] == "PERLU_KEPUTUSAN"]
    group_b = [r for r in batang
               if prev.preview_row(gen, r)["status"] in ("BERSIH", "DIBERSIHKAN")
               and (r.get("tipe_perubahan") or "").upper() not in NON_REDLINE
               and not gen.extract_pasal(r.get("rujukan_pasal"))[0]]

    rows = []
    for group, records, label in (("A", group_a, "Perlu keputusan"),
                                  ("B", group_b, "Redline unmapped")):
        for rec in records:
            loc = resolve(rec, bab_titles, pasal_parent)
            rows.append({
                "id_usulan": rec.get("id_usulan"),
                "asal_instansi": rec.get("asal_instansi") or "",
                "tipe": rec.get("tipe_perubahan") or "",
                "group": group,
                "group_label": label,
                "level": loc["level"],
                "label": loc["label"],
                "judul": loc["judul"],
                "induk": loc["induk"],
                "sisa": loc["sisa"],
                "kekuatan": loc["kekuatan"],
                "penempatan": placement(loc["level"], rec.get("tipe_perubahan"), group),
            })
    rows.sort(key=lambda r: (r["group"], r["level"], r["id_usulan"]))

    summary = {
        "total": len(rows),
        "level": dict(Counter(r["level"] for r in rows).most_common()),
        "kekuatan": dict(Counter(r["kekuatan"] for r in rows)),
        "penempatan": dict(Counter(r["penempatan"] for r in rows).most_common()),
        "per_group": {g: dict(Counter(r["level"] for r in rows if r["group"] == g))
                      for g in ("A", "B")},
    }
    OUT_HTML.write_text(render_html(rows, summary), encoding="utf-8")
    OUT_JSON.write_text(json.dumps({"ringkasan": summary, "butir": rows},
                                   ensure_ascii=False, indent=2), encoding="utf-8")
    with open(OUT_CSV, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id_usulan", "grup", "tipe", "asal_instansi", "level", "label",
                         "judul", "induk", "kekuatan", "sisa_teks", "penempatan"])
        for r in rows:
            writer.writerow([r["id_usulan"], r["group"], r["tipe"], r["asal_instansi"],
                             r["level"], r["label"], r["judul"], r["induk"], r["kekuatan"],
                             r["sisa"], r["penempatan"]])

    SERVED.parent.mkdir(parents=True, exist_ok=True)
    SERVED.write_text(OUT_HTML.read_text(encoding="utf-8"), encoding="utf-8")

    print(f"✅ {OUT_HTML}\n✅ {OUT_CSV}\n✅ {OUT_JSON}\n✅ {SERVED}")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
