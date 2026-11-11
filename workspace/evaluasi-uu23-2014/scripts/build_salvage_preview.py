#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_salvage_preview.py — preview penyelamatan 114 record PERLU_KOREKSI.

Membaca hasil dry-run strict (K2 dengan alasan PERLU_KOREKSI/PERLU_KOREKSI_LAMPIRAN),
lalu menilai apakah kontaminasi bisa dipisahkan:

  FALSE_POSITIVE_NORMATIF : penanda masalah/rekomendasi hanya kata normative
                            ("sehingga menjadi", "disisipkan", dll.).
  FALSE_POSITIVE_STRUKTUR : lampiran panjang tetapi terstruktur (Pusat/Provinsi/Kab-Kota).
  SALVAGE_AUTO            : baris rekomendasi/masalah bisa dipisah, sisa tetap substantif.
  PERLU_TELAAH            : tidak ada penanda kuat, tetapi juga bukan pola normative jelas.
  SALVAGE_HITL            : masih ada penanda setelah pemisahan; perlu edit manual.
  PINDAH_KE_REKOMENDASI   : tidak ada sisa normative; pindah ke K2.

Read-only. Output:
  storage/reports/salvage-preview.{html,csv,json}
  storage/reports/review_html_publik/salvage-preview.html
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
STRICT = PROJECT / "storage/reports/strict-matrix-preview.json"
PREV = PROJECT / "scripts/build_modifikasi_preview.py"
OUT_HTML = PROJECT / "storage/reports/salvage-preview.html"
OUT_CSV = PROJECT / "storage/reports/salvage-preview.csv"
OUT_JSON = PROJECT / "storage/reports/salvage-preview.json"
SERVED = ROOT / "storage/reports/review_html_publik/salvage-preview.html"

RECO_RE = re.compile(
    r"^(sebaiknya|disarankan|diharapkan|kami usulkan|"
    r"perlu\s+(ditambah|ditambahkan|diatur|dibuat|ada|disesuaikan|diperjelas|ditegaskan))\b", re.I)
PROBLEM_RE = re.compile(
    r"^(permasalahan|masalah|kendala)\s*[:：]|belum\s+(ada|diatur|jelas|optimal|tertangani)|"
    r"tidak\s+ada|dikarenakan|akibatnya|menimbulkan", re.I)
NORM_RE = re.compile(
    r"\b(disisipkan|diubah|dibaca|berbunyi|ditambahkan|ditetapkan|wajib|berwenang|dihapus|menjadi)\b", re.I)
STRUCT_RE = re.compile(r"\b(pusat|provinsi|kabupaten|kota)\s*:", re.I)
LABEL_RE = re.compile(r"^\s*(?:Pasal|Ayat|Huruf|Angka)\b[^:]{0,160}:\s*", re.I)

CATEGORY_LABEL = {
    "FALSE_POSITIVE_NORMATIF": "False positive — normatif",
    "FALSE_POSITIVE_STRUKTUR": "False positive — struktur",
    "SALVAGE_AUTO": "Bisa dibersihkan otomatis",
    "PERLU_TELAAH": "Perlu telaah",
    "SALVAGE_HITL": "Perlu koreksi manual",
    "PINDAH_KE_REKOMENDASI": "Pindah ke rekomendasi",
}
CATEGORY_ORDER = list(CATEGORY_LABEL)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def clean(text) -> str:
    text = re.sub(r"<br\s*/?>", "\n", str(text or ""), flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("**", "").replace("*", "")
    return "\n".join(re.sub(r"[ \t]+", " ", line).strip()
                     for line in text.split("\n") if line.strip())


def analyze(record):
    original = clean(record.get("usulan_norma_baru"))
    stripped = LABEL_RE.sub("", original, count=1)
    keep, reco, problem = [], [], []
    for line in stripped.split("\n"):
        if RECO_RE.match(line):
            reco.append(line)
        elif PROBLEM_RE.match(line):
            problem.append(line)
        else:
            keep.append(line)
    kept = "\n".join(keep).strip()
    target = (record.get("target_uu23") or "").upper()

    if len(kept) >= 80 and not PROBLEM_RE.search(kept) and not RECO_RE.search(kept):
        if target == "LAMPIRAN_URUSAN" and STRUCT_RE.search(kept):
            category = "FALSE_POSITIVE_STRUKTUR"
        elif target == "BATANG_TUBUH" and NORM_RE.search(kept):
            category = "FALSE_POSITIVE_NORMATIF"
        elif reco or problem:
            category = "SALVAGE_AUTO"
        else:
            category = "PERLU_TELAAH"
    elif len(kept) >= 80:
        category = "SALVAGE_HITL"
    elif reco:
        category = "PINDAH_KE_REKOMENDASI"
    else:
        category = "SALVAGE_HITL"

    return {
        "category": category,
        "original": original,
        "kept": kept,
        "removed_reco": reco,
        "removed_problem": problem,
        "label_dibuang": stripped != original,
    }


def placement(category, level, kewenangan, target):
    if category in ("FALSE_POSITIVE_NORMATIF", "SALVAGE_AUTO"):
        if level == "PASAL":
            return "I — Redline Batang Tubuh"
        if level == "BAB":
            return "K2 — per BAB"
        return "K4 — belum terpetakan"
    if category == "FALSE_POSITIVE_STRUKTUR":
        if kewenangan == 3:
            return "II — Redline Lampiran"
        return f"II (kewenangan {kewenangan}/3) atau K2 sampai lengkap"
    if category == "PINDAH_KE_REKOMENDASI":
        return "K2 — rekomendasi"
    return "K2 — telaah/HITL"


def render_html(rows, summary):
    trs = []
    for r in rows:
        removed = ""
        if r["removed_reco"]:
            removed += ('<div class="mut">rekomendasi dipisah:</div><div class="rem">'
                        + html.escape(" · ".join(r["removed_reco"])[:300]) + "</div>")
        if r["removed_problem"]:
            removed += ('<div class="mut">masalah dipisah:</div><div class="rem">'
                        + html.escape(" · ".join(r["removed_problem"])[:300]) + "</div>")
        trs.append(f"""
<tr class="row" data-cat="{r['category']}" data-target="{r['target']}"
    data-q="{html.escape((r['id_usulan'] + ' ' + r['original'] + ' ' + r['kept']).lower())}">
  <td class="id"><code>{html.escape(r['id_usulan'])}</code>
    <div class="mut">{html.escape(r['target'])} · {html.escape(r['tipe'])}</div>
    <div class="mut">lokus: {html.escape(r['lokus'])}</div>
    <div class="mut">kewenangan: {str(r['kewenangan']) + '/3' if r['target'] == 'LAMPIRAN_URUSAN' else '—'}</div></td>
  <td><span class="badge {r['category'].lower().replace('_','-')}">{CATEGORY_LABEL[r['category']]}</span>
    <div class="mut">{html.escape(', '.join(r['flags'])) or '—'}</div></td>
  <td><div class="cell orig">{html.escape(r['original'])}</div></td>
  <td><div class="cell kept">{html.escape(r['kept'] or '—')}</div>{removed}</td>
  <td>{html.escape(r['penempatan'])}</td>
</tr>""")

    return f"""<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Preview Salvage — 114 Perlu Koreksi</title>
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
 .count{{margin-left:auto;color:var(--mut);font-size:12.5px;font-weight:600}}
 table{{width:100%;border-collapse:collapse;background:#fff;border:1px solid var(--bd)}}
 th{{position:sticky;top:52px;background:#eef2f7;text-align:left;font-size:12px;padding:7px 8px;
   border-bottom:1px solid var(--bd);z-index:4}}
 td{{border-bottom:1px solid var(--bd);padding:7px 8px;vertical-align:top;font-size:12.5px}}
 td.id{{min-width:200px}}
 .badge{{display:inline-block;border-radius:10px;padding:1px 8px;font-size:11px;font-weight:700}}
 .badge.false-positive-normatif{{background:#e6f4ea;color:var(--ok)}}
 .badge.false-positive-struktur{{background:#e8f0f5;color:var(--acc)}}
 .badge.salvage-auto{{background:#dcfce7;color:#166534}}
 .badge.perlu-telaah{{background:#fff7e6;color:#92400e}}
 .badge.salvage-hitl{{background:#fff0e8;color:var(--warn)}}
 .badge.pindah-ke-rekomendasi{{background:#fdecea;color:var(--bad)}}
 .cell{{max-height:180px;overflow:auto;white-space:pre-wrap}}
 .orig{{background:#fbfcfd;border:1px dashed var(--bd);padding:6px 8px}}
 .kept{{background:#f2f7fc;border:1px solid #cfdbe8;padding:6px 8px}}
 .rem{{background:#fff8e6;border:1px solid #e6cf8a;padding:3px 6px;margin-top:4px;font-size:11.5px}}
 tr.hidden{{display:none}} @media(max-width:1000px){{td.id{{min-width:130px}}}}
</style></head><body>
<h1>Preview Salvage — 114 Record “Perlu Koreksi”</h1>
<div class="mut">Kiri: teks saat ini. Kanan: usulan teks setelah baris rekomendasi/masalah dipisah.
Read-only; tidak mengubah master.</div>
<div class="note"><b>Sebagian besar flag lama adalah false positive:</b> “sehingga menjadi” dan
teks lampiran panjang bukan kontaminasi. Kategori di bawah memisahkan yang bisa diselamatkan
otomatis, yang perlu telaah, dan yang memang harus pindah ke rekomendasi.</div>
<div class="stats">{''.join(f'<div class="stat"><b>{CATEGORY_LABEL[k]}</b> {summary["category"].get(k,0)}</div>' for k in CATEGORY_ORDER)}
<div class="stat"><b>Total</b> {summary['total']}</div></div>
<div class="bar">
  <input type="search" id="q" placeholder="Cari ID / teks…">
  <select id="cat"><option value="">Semua kategori</option>
    {''.join(f'<option value="{k}">{CATEGORY_LABEL[k]}</option>' for k in CATEGORY_ORDER)}</select>
  <select id="target"><option value="">Semua target</option>
    <option value="BATANG_TUBUH">Batang Tubuh</option>
    <option value="LAMPIRAN_URUSAN">Lampiran</option></select>
  <span class="count" id="count"></span>
</div>
<table><thead><tr><th>Record</th><th>Kategori salvage</th><th>Teks saat ini</th><th>Usulan setelah dipisah</th><th>Penempatan</th></tr></thead>
<tbody id="tb">{''.join(trs)}</tbody></table>
<script>
const rows=[...document.querySelectorAll('#tb tr')];
let cat='', target='', q='';
function apply(){{
  let n=0;
  rows.forEach(tr=>{{
    const ok=(!cat||tr.dataset.cat===cat)&&(!target||tr.dataset.target===target)&&(!q||tr.dataset.q.includes(q));
    tr.classList.toggle('hidden',!ok); if(ok)n++;
  }});
  document.getElementById('count').textContent=n+' / '+rows.length+' record';
}}
document.getElementById('q').addEventListener('input',e=>{{q=e.target.value.toLowerCase();apply();}});
document.getElementById('cat').addEventListener('change',e=>{{cat=e.target.value;apply();}});
document.getElementById('target').addEventListener('change',e=>{{target=e.target.value;apply();}});
apply();
</script></body></html>"""


def main():
    prev = load("prev_modif", PREV)
    gen = prev.load_gen()
    strict = json.loads(STRICT.read_text(encoding="utf-8"))
    meta = {r["id_usulan"]: r for r in strict["butir"]}
    ids = {rid for rid, r in meta.items() if r["section"] == "K2_KAJIAN_PERMASALAHAN"
           and r["reason"] in ("PERLU_KOREKSI", "PERLU_KOREKSI_LAMPIRAN")}
    master = json.loads(MASTER.read_text(encoding="utf-8"))

    rows = []
    for rec in master:
        if rec.get("id_usulan") not in ids:
            continue
        analysis = analyze(rec)
        info = meta[rec["id_usulan"]]
        flags = prev.preview_row(gen, rec)["flags"]
        target = (rec.get("target_uu23") or "").upper()
        rows.append({
            "id_usulan": rec["id_usulan"],
            "target": target,
            "tipe": rec.get("tipe_perubahan") or "",
            "lokus": info.get("lokus") or "—",
            "kewenangan": info.get("kewenangan", 0),
            "flags": flags,
            "category": analysis["category"],
            "original": analysis["original"],
            "kept": analysis["kept"],
            "removed_reco": analysis["removed_reco"],
            "removed_problem": analysis["removed_problem"],
            "penempatan": placement(analysis["category"], info.get("level"), info.get("kewenangan", 0), target),
        })
    rows.sort(key=lambda r: (CATEGORY_ORDER.index(r["category"]), r["id_usulan"]))

    summary = {
        "total": len(rows),
        "category": dict(Counter(r["category"] for r in rows)),
        "per_target": {t: dict(Counter(r["category"] for r in rows if r["target"] == t))
                       for t in ("BATANG_TUBUH", "LAMPIRAN_URUSAN")},
    }
    OUT_HTML.write_text(render_html(rows, summary), encoding="utf-8")
    OUT_JSON.write_text(json.dumps({"ringkasan": summary, "butir": rows},
                                   ensure_ascii=False, indent=2), encoding="utf-8")
    with open(OUT_CSV, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id_usulan", "target", "tipe", "lokus", "kewenangan", "flags",
                         "kategori_salvage", "penempatan", "teks_saat_ini", "usulan_setelah_dipisah",
                         "rekomendasi_dipisah", "masalah_dipisah"])
        for r in rows:
            writer.writerow([r["id_usulan"], r["target"], r["tipe"], r["lokus"], r["kewenangan"],
                             "|".join(r["flags"]), r["category"], r["penempatan"],
                             r["original"], r["kept"], "|".join(r["removed_reco"]),
                             "|".join(r["removed_problem"])])

    SERVED.parent.mkdir(parents=True, exist_ok=True)
    SERVED.write_text(OUT_HTML.read_text(encoding="utf-8"), encoding="utf-8")

    print(f"✅ {OUT_HTML}\n✅ {OUT_CSV}\n✅ {OUT_JSON}\n✅ {SERVED}")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
