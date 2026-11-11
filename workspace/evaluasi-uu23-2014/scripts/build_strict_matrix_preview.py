#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_strict_matrix_preview.py — dry-run struktur matriks strict (I/II + K1–K4).

Mengklasifikasikan SELURUH record aktif ke satu bagian baru, menghitung diff
terhadap posisi lama (I/II/II-C/III), dan memverifikasi rekonsiliasi.

Aturan klasifikasi:
  I  REDLINE_BATANG      : BATANG, tipe redline, status BERSIH/DIBERSIHKAN, lokus PASAL.
  II REDLINE_LAMPIRAN    : LAMPIRAN, tipe redline, status BERSIH/DIBERSIHKAN.
  K1 KAJIAN_EKSPLISIT    : target KAJIAN_NARATIF.
  K2 KAJIAN_PERMASALAHAN : PERLU_KOREKSI / PERLU_KEPUTUSAN / clean tetapi tanpa pasal.
  K3 HARMONISASI_KLARIFIKASI : HARMONISASI_*, ROUTING_NON_REDLINE, STRUKTUR.
  K4 STATUS_TINDAK_LANJUT: TETAP/RELOKASI/RESTRUKTURISASI, PREAMBLE, TANPA lokus.

Read-only. Tidak menyentuh master, matriks terbit, atau kanal publik.
Output: storage/reports/strict-matrix-preview.{html,md,json,csv}
"""

import csv
import html
import importlib.util
import json
from collections import Counter
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
PROJECT = ROOT / "workspace/evaluasi-uu23-2014"
MASTER = ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
PREV = PROJECT / "scripts/build_modifikasi_preview.py"
LOKUS = PROJECT / "scripts/build_lokus_preview.py"
OUT_HTML = PROJECT / "storage/reports/strict-matrix-preview.html"
OUT_MD = PROJECT / "storage/reports/strict-matrix-preview.md"
OUT_JSON = PROJECT / "storage/reports/strict-matrix-preview.json"
OUT_CSV = PROJECT / "storage/reports/strict-matrix-preview.csv"
SERVED = ROOT / "storage/reports/review_html_publik/strict-matrix-preview.html"
PREV_STRICT = PROJECT / "storage/reports/strict-presentasi.jsonl"

SECTIONS = [
    ("I_REDLINE_BATANG", "I — Redline Batang Tubuh"),
    ("II_REDLINE_LAMPIRAN", "II — Redline Lampiran"),
    ("K1_KAJIAN_EKSPLISIT", "K1 — Kajian Eksplisit"),
    ("K2_KAJIAN_PERMASALAHAN", "K2 — Kajian Permasalahan"),
    ("K3_HARMONISASI_KLARIFIKASI", "K3 — Harmonisasi & Klarifikasi"),
    ("K4_STATUS_TINDAK_LANJUT", "K4 — Status & Tindak Lanjut"),
]
LABEL = dict(SECTIONS)
STATUS_TYPES = {"TETAP_DIPERTAHANKAN", "RELOKASI", "RESTRUKTURISASI_SUBBIDANG"}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def classify(rec, status, level):
    tipe = (rec.get("tipe_perubahan") or "").upper()
    target = (rec.get("target_uu23") or "").upper()

    if target == "KAJIAN_NARATIF":
        return "K1_KAJIAN_EKSPLISIT", "NARATIF_EKSPLISIT"
    if tipe.startswith("HARMONISASI"):
        return "K3_HARMONISASI_KLARIFIKASI", "HARMONISASI"
    if tipe in STATUS_TYPES:
        return "K4_STATUS_TINDAK_LANJUT", tipe

    if target == "BATANG_TUBUH":
        if status in ("BERSIH", "DIBERSIHKAN"):
            if level == "PASAL":
                return "I_REDLINE_BATANG", "REDLINE_PASAL"
            if level == "BAB":
                return "K2_KAJIAN_PERMASALAHAN", "BERSIH_TANPA_PASAL_BAB"
            if level == "PENJELASAN":
                return "K2_KAJIAN_PERMASALAHAN", "BERSIH_PENJELASAN"
            if level == "LAMPIRAN":
                return "K2_KAJIAN_PERMASALAHAN", "BERSIH_LAMPIRAN"
            if level == "PREAMBLE":
                return "K4_STATUS_TINDAK_LANJUT", "PREAMBLE"
            if level == "STRUKTUR":
                return "K3_HARMONISASI_KLARIFIKASI", "STRUKTUR"
            return "K4_STATUS_TINDAK_LANJUT", "TANPA_LOKUS"
        if status == "ROUTING_NON_REDLINE":
            return "K3_HARMONISASI_KLARIFIKASI", "ROUTING"
        return "K2_KAJIAN_PERMASALAHAN", status

    if target == "LAMPIRAN_URUSAN":
        if status in ("BERSIH", "DIBERSIHKAN"):
            return "II_REDLINE_LAMPIRAN", "REDLINE_LAMPIRAN"
        if status == "ROUTING_NON_REDLINE":
            return "K3_HARMONISASI_KLARIFIKASI", "ROUTING_LAMPIRAN"
        return "K2_KAJIAN_PERMASALAHAN", status + "_LAMPIRAN"

    return "K4_STATUS_TINDAK_LANJUT", "LAIN"


def old_sections(path, active_ids):
    """Posisi lama diambil dari peta strict terakhir yang terbit.

    Generator v4 tidak lagi menyediakan ``partition()``; peta strict sebelumnya
    adalah sumber otoritatif posisi lama. Record yang belum pernah masuk peta
    ditandai TIDAK_ADA.
    """
    old = {}
    if not path.exists():
        return old
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        row = json.loads(line)
        rid = row.get("id_usulan")
        if rid in active_ids:
            old[rid] = row.get("old") or "TIDAK_ADA"
    return old


def render_md(summary, rows, transitions):
    out = [
        "# Dry-Run Matriks Strict — I/II + K1–K4",
        "",
        "> Read-only. Tidak mengubah master, matriks terbit, atau kanal publik.",
        "",
        "## 1. Rekonsiliasi",
        "",
        f"- Record aktif: **{summary['total']}**",
        f"- Jumlah klasifikasi baru: **{summary['new_total']}**",
        f"- Jumlah posisi lama: **{summary['old_total']}**",
        f"- Selisih: **{summary['selisih']}**",
        f"- Duplikat/ID hilang: **{summary['missing']}**",
        "",
        "## 2. Sebaran bagian baru",
        "",
        "| Bagian | Jumlah |",
        "| :--- | ---: |",
    ]
    for key, label in SECTIONS:
        out.append(f"| {label} | {summary['new'].get(key, 0)} |")
    out.append(f"| **Total** | **{summary['new_total']}** |")
    out += ["", "## 2b. Kelengkapan kewenangan Bagian II", "",
            "| Kolom kewenangan terisi | Jumlah |", "| :--- | ---: |"]
    for n in (3, 2, 1, 0):
        out.append(f"| {n}/3 | {summary['ii_kewenangan'].get(n, 0)} |")
    out += ["", "> Bagian II masih memuat record dengan kolom kewenangan belum lengkap; "
            "perlu keputusan apakah tetap di II atau dipindah ke K2 sampai dilengkapi.", ""]
    out += ["## 3. Matriks transisi lama → baru", "",
            "| Lama \\ Baru | " + " | ".join(k for k, _ in SECTIONS) + " | Total |",
            "| :--- | " + " | ".join("---:" for _ in SECTIONS) + " | ---: |"]
    old_groups = ["I", "II", "II-C", "III"]
    for old in old_groups:
        counts = [transitions.get((old, new), 0) for new, _ in SECTIONS]
        out.append(f"| **{old}** | " + " | ".join(str(c) for c in counts) + f" | {sum(counts)} |")
    out += ["", "## 4. Contoh per bagian", ""]
    for key, label in SECTIONS:
        sample = [r for r in rows if r["section"] == key][:5]
        if not sample:
            continue
        out.append(f"### {label}")
        out.append("")
        out.append("| ID | Lokus | Alasan | Lama |")
        out.append("| :--- | :--- | :--- | :--- |")
        for r in sample:
            out.append(f"| `{r['id_usulan']}` | {r['lokus']} | {r['reason']} | {r['old']} |")
        out.append("")
    out += ["## 5. Catatan", "",
            "- Preview ini **tidak** merender ulang matriks; ia memetakan posisi tiap record.",
            "- Angka I/II adalah kandidat strict; keputusan akhir tetap lewat HITL untuk K2.",
            "- Rekonsiliasi harus 0 selisih sebelum renderer diubah.",
            "", "*Dihasilkan oleh `scripts/build_strict_matrix_preview.py`.*", ""]
    return "\n".join(out)


def render_html(summary, rows):
    label_by_key = dict(SECTIONS)
    trs = []
    for r in rows:
        trs.append(f"""
<tr class="row" data-sec="{r['section']}" data-old="{r['old_group']}"
    data-q="{html.escape((r['id_usulan'] + ' ' + r['lokus'] + ' ' + r['reason'] + ' ' + r['tipe']).lower())}">
  <td class="id"><code>{html.escape(r['id_usulan'])}</code>
    <div class="mut">{html.escape(r['tipe'])}</div>
    <div class="mut">{html.escape(r['asal_instansi'])}</div></td>
  <td><span class="old">{html.escape(r['old'])}</span></td>
  <td><span class="badge {r['section'].lower().replace('_', '-')}">{html.escape(label_by_key[r['section']])}</span></td>
  <td>{html.escape(r['lokus'])}</td>
  <td>{html.escape(r['reason'])}</td>
  <td>{html.escape(r['status'])}</td>
  <td>{str(r['kewenangan']) + '/3' if r['section'] == 'II_REDLINE_LAMPIRAN' else '—'}</td>
</tr>""")

    trans_rows = []
    for old in ("I", "II", "II-C", "III"):
        cells = [summary["transitions"].get(f"{old}|{new}", 0) for new, _ in SECTIONS]
        trans_rows.append(f"<tr><th>{old}</th>" + "".join(f"<td>{c}</td>" for c in cells)
                          + f"<td><b>{sum(cells)}</b></td></tr>")

    return f"""<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Dry-Run Matriks Strict — I/II + K1–K4</title>
<style>
 :root{{--bd:#d6d9de;--mut:#5b6472;--acc:#1f5fa8;--ok:#2e7d32;--warn:#b4470f;--bad:#b3261e}}
 *{{box-sizing:border-box}} body{{margin:0;padding:20px;background:#f6f7f9;color:#1b1f24;
   font:14px/1.5 ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,sans-serif}}
 h1{{font-size:20px;margin:0 0 4px;color:#1b4965}} h2{{font-size:15px;margin:18px 0 6px}}
 .mut{{color:var(--mut);font-size:11.5px}}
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
 td.id{{min-width:210px}} .old{{background:#eef1f4;border-radius:3px;padding:1px 5px;font-size:11.5px}}
 .badge{{display:inline-block;border-radius:10px;padding:1px 8px;font-size:11px;font-weight:700}}
 .badge.i-redline-batang{{background:#e6f4ea;color:var(--ok)}}
 .badge.ii-redline-lampiran{{background:#e8f0f5;color:var(--acc)}}
 .badge.k1-kajian-eksplisit{{background:#f3e8ff;color:#6b21a8}}
 .badge.k2-kajian-permasalahan{{background:#fff7e6;color:#92400e}}
 .badge.k3-harmonisasi-klarifikasi{{background:#e0f2fe;color:#075985}}
 .badge.k4-status-tindak-lanjut{{background:#f0f2f5;color:var(--mut)}}
 tr.hidden{{display:none}}
 .matrix th{{position:static}} .matrix td{{text-align:right}}
</style></head><body>
<h1>Dry-Run Matriks Strict — I/II + K1–K4</h1>
<div class="mut">Read-only. Klasifikasi seluruh {summary['total']} record aktif; diff posisi lama → baru.</div>
<div class="note"><b>Rekonsiliasi:</b> baru {summary['new_total']} · lama {summary['old_total']} ·
selisih <b>{summary['selisih']}</b> · ID hilang/duplikat <b>{summary['missing']}</b>.
Angka I/II adalah kandidat strict; K2 masih antrean HITL.</div>
<div class="stats">{''.join(f'<div class="stat"><b>{LABEL[k]}</b> {summary["new"].get(k,0)}</div>' for k,_ in SECTIONS)}
<div class="stat"><b>Total</b> {summary['new_total']}</div></div>
<h2>Matriks transisi</h2>
<table class="matrix"><thead><tr><th>Lama \\ Baru</th>
{''.join(f'<th>{k}</th>' for k,_ in SECTIONS)}<th>Total</th></tr></thead>
<tbody>{''.join(trans_rows)}</tbody></table>
<div class="bar">
  <input type="search" id="q" placeholder="Cari ID / lokus / alasan…">
  <select id="sec"><option value="">Semua bagian baru</option>
    {''.join(f'<option value="{k}">{LABEL[k]}</option>' for k,_ in SECTIONS)}</select>
  <select id="old"><option value="">Semua posisi lama</option>
    {''.join(f'<option value="{o}">{o}</option>' for o in ("I","II","II-C","III"))}</select>
  <span class="count" id="count"></span>
</div>
<table><thead><tr><th>Record</th><th>Lama</th><th>Bagian baru</th><th>Lokus</th><th>Alasan</th><th>Status</th><th>Kew.</th></tr></thead>
<tbody id="tb">{''.join(trs)}</tbody></table>
<script>
const rows=[...document.querySelectorAll('#tb tr')];
let sec='', old='', q='';
function apply(){{
  let n=0;
  rows.forEach(tr=>{{
    const ok=(!sec||tr.dataset.sec===sec)&&(!old||tr.dataset.old===old)&&(!q||tr.dataset.q.includes(q));
    tr.classList.toggle('hidden',!ok); if(ok)n++;
  }});
  document.getElementById('count').textContent=n+' / '+rows.length+' record';
}}
document.getElementById('q').addEventListener('input',e=>{{q=e.target.value.toLowerCase();apply();}});
document.getElementById('sec').addEventListener('change',e=>{{sec=e.target.value;apply();}});
document.getElementById('old').addEventListener('change',e=>{{old=e.target.value;apply();}});
apply();
</script></body></html>"""


def main():
    prev = load("prev_modif", PREV)
    lok = load("lokus_prev", LOKUS)
    gen = prev.load_gen()
    bab_titles, pasal_parent = lok.official_bab_map()
    master = json.loads(MASTER.read_text(encoding="utf-8"))
    active = [r for r in master if (r.get("status_record") or "AKTIF") == "AKTIF"]
    old = old_sections(PREV_STRICT, {r["id_usulan"] for r in active})

    rows = []
    for rec in active:
        status = prev.preview_row(gen, rec)["status"]
        loc = lok.resolve(rec, bab_titles, pasal_parent)
        section, reason = classify(rec, status, loc["level"])
        kewenangan = sum(1 for k in ("kewenangan_pusat", "kewenangan_provinsi", "kewenangan_kab_kota")
                         if (rec.get(k) or "").strip())
        lokus = loc["label"]
        if loc["judul"]:
            lokus += f" — {loc['judul']}"
        if loc["induk"] and loc["level"] in ("PASAL", "PENJELASAN"):
            lokus += f" ({loc['induk']})"
        if (rec.get("target_uu23") or "").upper() == "LAMPIRAN_URUSAN" and loc["level"] == "TANPA":
            bidang = rec.get("bidang_urusan") or ""
            sub = rec.get("sub_bidang_urusan") or ""
            lokus = " / ".join(x for x in (bidang, sub) if x) or "—"
        old_value = old.get(rec["id_usulan"], "TIDAK_ADA")
        rows.append({
            "id_usulan": rec["id_usulan"],
            "asal_instansi": rec.get("asal_instansi") or "",
            "tipe": rec.get("tipe_perubahan") or "",
            "status": status,
            "section": section,
            "reason": reason,
            "lokus": lokus or "—",
            "level": loc["level"],
            "old": old_value,
            "old_group": old_value.split(" ")[0],
            "kewenangan": kewenangan,
        })
    rows.sort(key=lambda r: (SECTIONS.index(next(s for s in SECTIONS if s[0] == r["section"])),
                             r["id_usulan"]))

    new_counts = Counter(r["section"] for r in rows)
    transitions = Counter((r["old_group"], r["section"]) for r in rows)
    ids = Counter(r["id_usulan"] for r in rows)
    missing = [rid for rid, n in ids.items() if n != 1] + [rid for rid in old if rid not in ids]
    summary = {
        "total": len(active),
        "new_total": sum(new_counts.values()),
        "old_total": sum(1 for r in rows if r["old"] != "TIDAK_ADA"),
        "selisih": sum(new_counts.values()) - len(active),
        "missing": len(missing),
        "new": {k: new_counts.get(k, 0) for k, _ in SECTIONS},
        "transitions": {f"{o}|{n}": c for (o, n), c in transitions.items()},
        "ii_kewenangan": dict(Counter(r["kewenangan"] for r in rows
                                      if r["section"] == "II_REDLINE_LAMPIRAN")),
    }

    OUT_HTML.write_text(render_html(summary, rows), encoding="utf-8")
    OUT_MD.write_text(render_md(summary, rows, transitions), encoding="utf-8")
    OUT_JSON.write_text(json.dumps({"ringkasan": summary, "butir": rows},
                                   ensure_ascii=False, indent=2), encoding="utf-8")
    with open(OUT_CSV, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id_usulan", "asal_instansi", "tipe", "status", "section", "reason",
                         "level", "lokus", "old", "kewenangan_terisi"])
        for r in rows:
            writer.writerow([r["id_usulan"], r["asal_instansi"], r["tipe"], r["status"],
                             r["section"], r["reason"], r["level"], r["lokus"], r["old"],
                             r["kewenangan"]])

    SERVED.parent.mkdir(parents=True, exist_ok=True)
    SERVED.write_text(OUT_HTML.read_text(encoding="utf-8"), encoding="utf-8")

    print(f"✅ {OUT_HTML}\n✅ {OUT_MD}\n✅ {OUT_JSON}\n✅ {OUT_CSV}\n✅ {SERVED}")
    print(json.dumps({k: v for k, v in summary.items() if k != "transitions"},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
