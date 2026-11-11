#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_modifikasi_preview.py — preview before/after kolom Rumusan Usulan Perubahan.

Sasaran: record aktif `BATANG_TUBUH` dengan `tipe_perubahan=MODIFIKASI` (Bagian I matriks).
"Before" memakai fungsi `usulan_cell()` yang sama dengan generator matriks, sehingga identik
dengan kolom yang terbit. "After" menerapkan usulan kebijakan render:

  1. hanya `usulan_norma_baru` (tanpa fallback kewenangan/keterangan, tanpa `*Rekomendasi:*`);
  2. label lokus di awal sel (`Pasal ...:`) dibuang karena lokus sudah punya kolom sendiri;
  3. kategori atomik dipakai untuk menandai record yang tidak cocok tampil sebagai redline
     (`HARMONISASI_REGULASI`, `KLARIFIKASI_PENEGASAN`).

Read-only. Menulis:
  storage/reports/modifikasi-preview.html
  storage/reports/modifikasi-preview.csv
  storage/reports/modifikasi-preview.json
  storage/reports/review_html_publik/modifikasi-preview.html   (salinan yang disajikan)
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
GEN = ROOT / "workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py"
OUT_HTML = PROJECT / "storage/reports/modifikasi-preview.html"
OUT_CSV = PROJECT / "storage/reports/modifikasi-preview.csv"
OUT_JSON = PROJECT / "storage/reports/modifikasi-preview.json"
SERVED_HTML = ROOT / "storage/reports/review_html_publik/modifikasi-preview.html"

CATEGORIES = [
    ("GANTI_ISTILAH", r"diubah menjadi|diganti|berubah menjadi|perubahan .{0,40}menjadi|disesuaikan menjadi"),
    ("PENAMBAHAN_KLAUSA", r"ditambah|ditambahkan|penambahan|disisip|menambahkan|perlu tambahan"),
    ("PEMBATASAN_PENGURANGAN", r"dibatasi|membatasi|dikurangi|mengurangi|disederhanakan|tidak perlu|dihapus"),
    ("KLARIFIKASI_PENEGASAN", r"diperjelas|kejelasan|klarifikasi|ditegaskan|ketegasan|mempertegas|penegasan"),
    ("ANGKA_AMBANG_WAKTU", r"\b\d+\s*(bulan|tahun|hari|gt|kva|mw|persen|%)|paling lama|paling sedikit|paling rendah|paling tinggi"),
    ("KELEMBAGAAN_NOMENKLATUR", r"nomenklatur|kelembagaan|dinas|badan|opd|urusan .{0,30}menjadi"),
    ("HARMONISASI_REGULASI", r"\bpp\b|perpres|permen|uu\s*(no|nomor|\d)|cipta kerja|hkpd|putusan mk"),
    ("PEMBAGIAN_KEWENANGAN", r"kewenangan|pusat|provinsi|kabupaten|kota"),
]

RECOMMENDATION_RE = re.compile(
    r"\b(sebaiknya|disarankan|diharapkan|kami usulkan|supaya|agar)\b"
    r"|perlu\s+(ditambah|ditambahkan|diatur|dibuat|ada|disesuaikan|diperjelas|ditegaskan)", re.I)
PROBLEM_RE = re.compile(
    r"\b(masalah|permasalahan|kendala|karena|sehingga|akibatnya)\b"
    r"|belum\s+(ada|diatur|jelas|optimal|tertangani)|tidak\s+ada", re.I)
LABEL_RE = re.compile(r"^\s*(?:Pasal|Ayat|Huruf|Angka)\b[^:]{0,160}:\s*", re.I)
NON_REDLINE = {"HARMONISASI_REGULASI", "KLARIFIKASI_PENEGASAN"}


def load_gen():
    spec = importlib.util.spec_from_file_location("gen_matriks", GEN)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def classify(rec) -> str:
    text = " ".join(str(rec.get(k) or "") for k in
                    ("pokok_masalah", "bunyi_rekomendasi_saran", "usulan_norma_baru", "keterangan")).lower()
    for name, pattern in CATEGORIES:
        if re.search(pattern, text):
            return name
    return "LAINNYA"


def usulan_cell(gen, rec) -> str:
    """Format kolom usulan versi terbit lama (fallback rekomendasi/kewenangan).

    Generator v4 tidak lagi mengekspor ``usulan_cell()``; fungsi ini memulihkan
    perilaku lamanya agar preview tetap membandingkan terhadap bentuk yang terbit.
    """
    parts = []
    norma = gen.meaningful(rec.get("usulan_norma_baru"))
    saran = gen.meaningful(rec.get("bunyi_rekomendasi_saran"))
    if norma:
        parts.append(norma)
    if saran and saran != norma:
        parts.append(f"*Rekomendasi:* {saran}")
    if not parts:
        for field, label in (("kewenangan_pusat", "Pusat"),
                             ("kewenangan_provinsi", "Provinsi"),
                             ("kewenangan_kab_kota", "Kab/Kota")):
            val = gen.meaningful(rec.get(field))
            if val:
                parts.append(f"**{label}:** {val}")
    if not parts:
        ket = gen.meaningful(rec.get("keterangan"))
        if ket:
            parts.append(ket)
    return "<br><br>".join(parts) if parts else "—"


def preview_row(gen, rec) -> dict:
    before = usulan_cell(gen, rec)
    before_plain = before.replace("<br><br>", "\n\n").replace("<br>", "\n").strip()
    norma = gen.meaningful(rec.get("usulan_norma_baru"))
    after, stripped = norma, False
    if after:
        cleaned = LABEL_RE.sub("", after, count=1)
        stripped = cleaned != after
        after = cleaned
    after = re.sub(r"\s+", " ", after).strip()

    category = classify(rec)
    flags = []
    if not after:
        flags.append("NORMA_KOSONG")
    if after and RECOMMENDATION_RE.search(after):
        flags.append("REKOMENDASI")
    if after and PROBLEM_RE.search(after):
        flags.append("MASALAH")
    if len(after) > 1200:
        flags.append("PANJANG")
    if after and LABEL_RE.match(after):
        flags.append("LABEL_TERSISA")
    if category in NON_REDLINE:
        flags.append("NON_REDLINE")

    if not after:
        status = "PERLU_KEPUTUSAN"
    elif "NON_REDLINE" in flags:
        status = "ROUTING_NON_REDLINE"
    elif flags:
        status = "PERLU_KOREKSI"
    elif stripped or before_plain != after:
        status = "DIBERSIHKAN"
    else:
        status = "BERSIH"

    return {
        "id_usulan": rec.get("id_usulan"),
        "rujukan_pasal": rec.get("rujukan_pasal") or "",
        "asal_instansi": rec.get("asal_instansi") or "",
        "kategori": category,
        "status": status,
        "flags": flags,
        "label_dibuang": stripped,
        "sebelum": before_plain,
        "sesudah": after,
        "panjang_sebelum": len(before_plain),
        "panjang_sesudah": len(after),
    }


STATUS_ORDER = ["DIBERSIHKAN", "PERLU_KOREKSI", "PERLU_KEPUTUSAN", "ROUTING_NON_REDLINE", "BERSIH"]
STATUS_LABEL = {
    "DIBERSIHKAN": "Dibersihkan",
    "PERLU_KOREKSI": "Perlu koreksi",
    "PERLU_KEPUTUSAN": "Perlu keputusan",
    "ROUTING_NON_REDLINE": "Routing non-redline",
    "BERSIH": "Bersih",
}


def render_html(rows, summary) -> str:
    counts = summary["status"]
    cards = []
    for r in rows:
        flags = " · ".join(r["flags"]) or "—"
        cls = r["status"].lower().replace("_", "-")
        cards.append(f"""
<tr class="row {cls}" data-status="{r['status']}" data-kategori="{r['kategori']}"
    data-q="{html.escape((r['id_usulan'] + ' ' + r['rujukan_pasal'] + ' ' + r['sebelum'] + ' ' + r['sesudah']).lower())}">
  <td class="id"><code>{html.escape(r['id_usulan'])}</code>
    <div class="mut">{html.escape(r['rujukan_pasal'] or '—')}</div>
    <div class="mut">{html.escape(r['asal_instansi'])}</div></td>
  <td><span class="cat">{r['kategori']}</span></td>
  <td><span class="badge {cls}">{STATUS_LABEL[r['status']]}</span>
    <div class="mut">{html.escape(flags)}</div></td>
  <td><div class="cell before">{html.escape(r['sebelum'])}</div>
    <div class="mut">{r['panjang_sebelum']} char</div></td>
  <td><div class="cell after">{html.escape(r['sesudah'] or '—')}</div>
    <div class="mut">{r['panjang_sesudah']} char</div></td>
</tr>""")

    return f"""<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Preview MODIFIKASI — Sebelum/Sesudah</title>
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
 td.id{{min-width:190px}} .cat{{background:#eef1f4;border-radius:3px;padding:1px 5px;font-size:11.5px}}
 .badge{{display:inline-block;border-radius:10px;padding:1px 8px;font-size:11.5px;font-weight:600}}
 .badge.dibersihkan{{background:#e6f4ea;color:var(--ok)}} .badge.perlu-koreksi{{background:#fff0e8;color:var(--warn)}}
 .badge.perlu-keputusan{{background:#fdecea;color:var(--bad)}} .badge.routing-non-redline{{background:#e8f0f5;color:var(--acc)}}
 .badge.bersih{{background:#f0f2f5;color:var(--mut)}}
 .cell{{max-height:220px;overflow:auto;white-space:pre-wrap;font-size:12.5px;line-height:1.45}}
 .before{{background:#fbfcfd;border:1px dashed var(--bd);padding:6px 8px}}
 .after{{background:#f2f7fc;border:1px solid #cfdbe8;padding:6px 8px}}
 tr.hidden{{display:none}} @media(max-width:1000px){{td.id{{min-width:120px}}}}
</style></head><body>
<h1>Preview — Kolom “Rumusan Usulan Perubahan (Sanding Redline)”</h1>
<div class="mut">Record aktif <code>BATANG_TUBUH</code> dengan <code>tipe_perubahan=MODIFIKASI</code>.
“Sebelum” = keluaran <code>usulan_cell()</code> yang sekarang terbit. “Sesudah” = usulan kebijakan render.</div>
<div class="note"><b>Read-only.</b> Preview ini tidak mengubah master, matriks, atau renderer.
Status: <b>Dibersihkan</b> = teks berubah tanpa sisa masalah; <b>Perlu koreksi</b> = masih memuat
rekomendasi/masalah/label; <b>Perlu keputusan</b> = norma kosong; <b>Routing non-redline</b> =
kategori harmonisasi/klarifikasi sebaiknya tidak tampil sebagai redline; <b>Bersih</b> = tidak berubah.</div>
<div class="stats">{''.join(f'<div class="stat"><b>{STATUS_LABEL[k]}</b> {v}</div>' for k, v in counts.items())}
<div class="stat"><b>Total</b> {summary['total']}</div></div>
<div class="bar">
  <input type="search" id="q" placeholder="Cari ID / pasal / teks…">
  <select id="kat"><option value="">Semua kategori</option>
    {''.join(f'<option value="{c}">{c}</option>' for c in summary['kategori'])}</select>
  <button class="on" data-status="">Semua</button>
  {''.join(f'<button data-status="{s}">{STATUS_LABEL[s]}</button>' for s in STATUS_ORDER)}
  <span class="count" id="count"></span>
</div>
<table><thead><tr><th>Record</th><th>Kategori atomik</th><th>Status</th><th>Sebelum</th><th>Sesudah</th></tr></thead>
<tbody id="tb">{''.join(cards)}</tbody></table>
<script>
const rows=[...document.querySelectorAll('#tb tr')];
let status='', kat='', q='';
function apply(){{
  let n=0;
  rows.forEach(tr=>{{
    const ok=(!status||tr.dataset.status===status)&&(!kat||tr.dataset.kategori===kat)&&(!q||tr.dataset.q.includes(q));
    tr.classList.toggle('hidden',!ok); if(ok)n++;
  }});
  document.getElementById('count').textContent=n+' / '+rows.length+' record';
}}
document.getElementById('q').addEventListener('input',e=>{{q=e.target.value.toLowerCase();apply();}});
document.getElementById('kat').addEventListener('change',e=>{{kat=e.target.value;apply();}});
document.querySelectorAll('.bar button').forEach(b=>b.addEventListener('click',()=>{{
  status=b.dataset.status;
  document.querySelectorAll('.bar button').forEach(x=>x.classList.toggle('on',x===b));
  apply();
}}));
apply();
</script></body></html>"""


def main():
    gen = load_gen()
    master = json.loads(MASTER.read_text(encoding="utf-8"))
    records = [r for r in master
               if (r.get("status_record") or "AKTIF") == "AKTIF"
               and (r.get("target_uu23") or "").upper() == "BATANG_TUBUH"
               and r.get("tipe_perubahan") == "MODIFIKASI"]
    rows = [preview_row(gen, r) for r in records]
    rows.sort(key=lambda r: r["id_usulan"])

    summary = {
        "total": len(rows),
        "status": {s: sum(1 for r in rows if r["status"] == s) for s in STATUS_ORDER},
        "kategori": dict(Counter(r["kategori"] for r in rows).most_common()),
        "berubah": sum(1 for r in rows if r["sebelum"] != r["sesudah"]),
    }
    OUT_HTML.write_text(render_html(rows, summary), encoding="utf-8")
    OUT_JSON.write_text(json.dumps({"ringkasan": summary, "butir": rows},
                                   ensure_ascii=False, indent=2), encoding="utf-8")
    with open(OUT_CSV, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id_usulan", "rujukan_pasal", "asal_instansi", "kategori", "status",
                         "flags", "label_dibuang", "panjang_sebelum", "panjang_sesudah",
                         "sebelum", "sesudah"])
        for r in rows:
            writer.writerow([r["id_usulan"], r["rujukan_pasal"], r["asal_instansi"], r["kategori"],
                             r["status"], "|".join(r["flags"]), r["label_dibuang"],
                             r["panjang_sebelum"], r["panjang_sesudah"], r["sebelum"], r["sesudah"]])

    SERVED_HTML.parent.mkdir(parents=True, exist_ok=True)
    SERVED_HTML.write_text(OUT_HTML.read_text(encoding="utf-8"), encoding="utf-8")

    print(f"✅ {OUT_HTML}")
    print(f"✅ {OUT_CSV}")
    print(f"✅ {OUT_JSON}")
    print(f"✅ {SERVED_HTML} (disajikan di /review/modifikasi-preview.html)")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
