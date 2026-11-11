#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_strict_final.py — terapkan rekomendasi salvage ke peta presentasi (bukan master).

Input:
  strict-matrix-preview.json  (778 record, klasifikasi awal)
  salvage-preview.json        (114 record perlu koreksi + usulan pemisahan)

Keputusan yang diterapkan:
  - 65 false positive diselamatkan: 20 normatif → I, 1 normatif BAB → K2,
    1 normatif tanpa lokus → K4, 30 struktur lengkap → II, 13 struktur parsial → K2.
  - 5 auto-clean: teks bersih disimpan di sidecar (`teks_bersih`), bukan menimpa master.
  - 44 HITL (31 telaah + 10 koreksi manual + 3 rekomendasi) tetap di K2.

Read-only terhadap master/matriks. Output:
  storage/reports/strict-presentasi.jsonl
  storage/reports/strict-final-preview.{md,csv,json,html}
  storage/reports/review_html_publik/strict-final-preview.html
"""

import csv
import html
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
PROJECT = ROOT / "workspace/evaluasi-uu23-2014"
STRICT = PROJECT / "storage/reports/strict-matrix-preview.json"
SALVAGE = PROJECT / "storage/reports/salvage-preview.json"
OVERLAY = PROJECT / "storage/reports/keputusan-overlay.json"
MASTER = ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
OUT_JSONL = PROJECT / "storage/reports/strict-presentasi.jsonl"
OUT_JSON = PROJECT / "storage/reports/strict-final-preview.json"
OUT_CSV = PROJECT / "storage/reports/strict-final-preview.csv"
OUT_MD = PROJECT / "storage/reports/strict-final-preview.md"
OUT_HTML = PROJECT / "storage/reports/strict-final-preview.html"
SERVED = ROOT / "storage/reports/review_html_publik/strict-final-preview.html"

SECTIONS = [
    ("I_REDLINE_BATANG", "I — Redline Batang Tubuh"),
    ("II_REDLINE_LAMPIRAN", "II — Redline Lampiran"),
    ("K1_KAJIAN_EKSPLISIT", "K1 — Kajian Eksplisit"),
    ("K2_KAJIAN_PERMASALAHAN", "K2 — Kajian Permasalahan"),
    ("K3_HARMONISASI_KLARIFIKASI", "K3 — Harmonisasi & Klarifikasi"),
    ("K4_STATUS_TINDAK_LANJUT", "K4 — Status & Tindak Lanjut"),
]
LABEL = dict(SECTIONS)

# Keputusan spesifik hasil HITL per record:
# (section, reason, badge, status_lokus)
SPECIAL_OVERRIDES = {
    "SARM-DAERAH-02-089": (
        "K3_HARMONISASI_KLARIFIKASI",
        "CATATAN_TRANSISI",
        "Catatan transisi/harmonisasi — bukan penghapusan",
        None,
    ),
    "SARM-DAERAH-04-011": (
        "K2_KAJIAN_PERMASALAHAN",
        "CATATAN_PERMASALAHAN",
        "Catatan permasalahan — tanpa usulan norma",
        "LOKUS_INFERENSI",
    ),
    "SARM-DAERAH-06-088": (
        "K2_KAJIAN_PERMASALAHAN",
        "DUPLIKAT",
        "Duplikat dari SARM-DAERAH-06-017",
        None,
    ),
    "SARM-DAERAH-08-124": (
        "K4_STATUS_TINDAK_LANJUT",
        "BUKAN_USULAN",
        "Judul bagian — bukan usulan",
        None,
    ),
    "SARM-DAERAH-08-066": (
        "K4_STATUS_TINDAK_LANJUT",
        "BUKAN_USULAN",
        "BAB tanpa usulan — tidak ada perubahan",
        None,
    ),
}

ADD_RE = re.compile(
    r"^\s*[-−•*]?\s*(agar ditambahkan|agar ditambah|perlu ditambahkan|perlu ditambah|"
    r"penambahan ayat yang mengatur)", re.I)
DRAFT_RE = re.compile(
    r"sehingga menjadi|sehingga dibaca|berbunyi|ditambahkan ayat\s*\d|ayat\s*\(\d+\)\s*[:：]", re.I)


def flat_text(text) -> str:
    text = re.sub(r"<br\s*/?>", " ", str(text or ""), flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("**", "").replace("*", "")
    return re.sub(r"\s+", " ", text).strip()


def is_no_draft(record) -> bool:
    """Usulan penambahan yang hanya berisi rekomendasi, tanpa draft ayat/pasal."""
    text = flat_text(record.get("usulan_norma_baru"))
    if not ADD_RE.match(text) or DRAFT_RE.search(text):
        return False
    return bool(re.search(r"\b(ayat|pasal)\b", text[:140], re.I))


def final_decision(salvage_row, strict_row):
    category = salvage_row["category"]
    level = strict_row.get("level")
    kew = strict_row.get("kewenangan", 0)

    if category == "FALSE_POSITIVE_NORMATIF":
        if level == "PASAL":
            return "I_REDLINE_BATANG", "SALVAGE_NORMATIF"
        if level == "BAB":
            return "K2_KAJIAN_PERMASALAHAN", "SALVAGE_NORMATIF_BAB"
        return "K4_STATUS_TINDAK_LANJUT", "SALVAGE_TANPA_LOKUS"
    if category == "FALSE_POSITIVE_STRUKTUR":
        if kew == 3:
            return "II_REDLINE_LAMPIRAN", "SALVAGE_STRUKTUR"
        return "K2_KAJIAN_PERMASALAHAN", "KEWENANGAN_PARSIAL"
    if category == "SALVAGE_AUTO":
        if level == "PASAL":
            return "I_REDLINE_BATANG", "SALVAGE_AUTO"
        if level == "BAB":
            return "K2_KAJIAN_PERMASALAHAN", "SALVAGE_AUTO_BAB"
        return "K4_STATUS_TINDAK_LANJUT", "SALVAGE_AUTO_TANPA_LOKUS"
    if category == "PINDAH_KE_REKOMENDASI":
        return "K2_KAJIAN_PERMASALAHAN", "REKOMENDASI"
    if category == "SALVAGE_HITL":
        return "K2_KAJIAN_PERMASALAHAN", "HITL"
    if category == "PERLU_TELAAH":
        return "K2_KAJIAN_PERMASALAHAN", "TELAAH"
    return strict_row["section"], strict_row["reason"]


def render_md(summary, rows):
    out = [
        "# Peta Presentasi Final (Rekomendasi Non-HITL Diterapkan)",
        "",
        "> Read-only. Master, matriks terbit, dan kanal publik tidak diubah.",
        "",
        "## 1. Rekonsiliasi",
        "",
        f"- Record aktif: **{summary['total']}**",
        f"- Baris peta presentasi: **{summary['final_total']}**",
        f"- Selisih: **{summary['selisih']}**",
        "",
        "## 2. Sebaran final",
        "",
        "| Bagian | Sebelum | Sesudah |",
        "| :--- | ---: | ---: |",
    ]
    for key, label in SECTIONS:
        out.append(f"| {label} | {summary['before'].get(key, 0)} | {summary['after'].get(key, 0)} |")
    out.append(f"| **Total** | **{sum(summary['before'].values())}** | **{sum(summary['after'].values())}** |")

    out += ["", "## 3. Keputusan yang diterapkan", "",
            "| Alasan final | Jumlah |", "| :--- | ---: |"]
    for reason, count in sorted(summary["reasons"].items(), key=lambda x: -x[1]):
        out.append(f"| `{reason}` | {count} |")

    out += ["", "## 4. Sisa HITL (tetap di K2)", "",
            "| Kelompok | Jumlah |", "| :--- | ---: |",
            f"| Perlu telaah | {summary['hitl']['TELAAH']} |",
            f"| Koreksi manual | {summary['hitl']['HITL']} |",
            f"| Pindah ke rekomendasi | {summary['hitl']['REKOMENDASI']} |",
            f"| **Total** | **{sum(summary['hitl'].values())}** |",
            "",
            "## 5. Lampiran berkewenangan parsial (dipindah ke K2)", "",
            "| ID | Kewenangan |", "| :--- | :---: |"]
    for item in summary["partial"]:
        out.append(f"| `{item['id_usulan']}` | {item['kewenangan']}/3 |")

    out += ["", "## 6. Auto-clean (teks bersih disimpan di sidecar)", "",
            "| ID | Tujuan | Panjang sebelum → sesudah |", "| :--- | :--- | :---: |"]
    for item in summary["auto_clean"]:
        out.append(f"| `{item['id_usulan']}` | {LABEL[item['section']]} | "
                   f"{item['before_len']} → {item['after_len']} |")

    out += ["", "## 7. Usulan penambahan tanpa draft (badge, tetap di K2)", "",
            "| ID | Lokus |", "| :--- | :--- |"]
    for item in summary["no_draft"]:
        out.append(f"| `{item['id_usulan']}` | {item['lokus']} |")

    out += ["", "## 8. Catatan transisi/harmonisasi (pindah ke K3)", "",
            "| ID | Lokus |", "| :--- | :--- |"]
    for item in summary["catatan_transisi"]:
        out.append(f"| `{item['id_usulan']}` | {item['lokus']} |")

    out += ["", "## 9. Catatan permasalahan (tetap di K2; lokus dapat diusulkan)", "",
            "| ID | Lokus | Status lokus |", "| :--- | :--- | :--- |"]
    for item in summary["catatan_permasalahan"]:
        out.append(f"| `{item['id_usulan']}` | {item['lokus']} | {item.get('lokus_status') or '—'} |")

    out += ["", "## 10. Data quality (dedup/karantina)", "",
            "| ID | Alasan | Badge |", "| :--- | :--- | :--- |"]
    for item in summary["data_quality"]:
        out.append(f"| `{item['id_usulan']}` | `{item['reason']}` | {item['badge']} |")

    out += ["", "## 11. Keputusan manual diterapkan", "",
            "| ID | Keputusan | Bagian | Alasan |", "| :--- | :--- | :--- | :--- |"]
    for item in summary["manual_overlay"]:
        out.append(f"| `{item['id_usulan']}` | `{item.get('keputusan') or '—'}` | "
                   f"{LABEL.get(item.get('section'), item.get('section') or '—')} | "
                   f"`{item.get('reason') or '—'}` |")

    out += ["", "## 12. Catatan", "",
            "- Teks auto-clean disimpan di `strict-presentasi.jsonl` sebagai `teks_bersih`; "
            "field kanonik tidak ditimpa.",
            "- 13 lampiran parsial menunggu kelengkapan kolom kewenangan.",
            "- 44 record HITL tetap di K2 dan belum diubah.",
            "", "*Dihasilkan oleh `scripts/build_strict_final.py`.*", ""]
    return "\n".join(out)


def render_html(summary, rows):
    trs = []
    for r in rows:
        clean = r.get("teks_bersih")
        clean_html = (f'<div class="cell clean">{html.escape(clean)}</div>'
                      if clean else '<span class="mut">—</span>')
        trs.append(f"""
<tr class="row" data-sec="{r['section']}" data-reason="{html.escape(r['reason'])}"
    data-q="{html.escape((r['id_usulan'] + ' ' + r['lokus'] + ' ' + r['reason']).lower())}">
  <td class="id"><code>{html.escape(r['id_usulan'])}</code>
    <div class="mut">{html.escape(r['tipe'])}</div>
    <div class="mut">{html.escape(r['old'])}</div></td>
  <td><span class="badge {r['section'].lower().replace('_','-')}">{html.escape(LABEL[r['section']])}</span></td>
  <td>{html.escape(r['reason'])}{('<span class="tag">' + html.escape(r['badge']) + '</span>') if r.get('badge') else ''}{('<span class="tag lokus">' + html.escape(r['lokus_status']) + '</span>') if r.get('lokus_status') else ''}</td>
  <td>{html.escape(r['lokus'])}</td>
  <td>{str(r['kewenangan']) + '/3' if r['section'] == 'II_REDLINE_LAMPIRAN' else '—'}</td>
  <td>{clean_html}</td>
</tr>""")

    return f"""<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Peta Presentasi Final</title>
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
 td.id{{min-width:190px}}
 .badge{{display:inline-block;border-radius:10px;padding:1px 8px;font-size:11px;font-weight:700}}
 .badge.i-redline-batang{{background:#e6f4ea;color:var(--ok)}}
 .badge.ii-redline-lampiran{{background:#e8f0f5;color:var(--acc)}}
 .badge.k1-kajian-eksplisit{{background:#f3e8ff;color:#6b21a8}}
 .badge.k2-kajian-permasalahan{{background:#fff7e6;color:#92400e}}
 .badge.k3-harmonisasi-klarifikasi{{background:#e0f2fe;color:#075985}}
 .badge.k4-status-tindak-lanjut{{background:#f0f2f5;color:var(--mut)}}
 .cell{{max-height:120px;overflow:auto;white-space:pre-wrap}}
 .clean{{background:#f2f7fc;border:1px solid #cfdbe8;padding:5px 7px}}
 .tag{{display:inline-block;margin-top:3px;background:#f3e8ff;color:#6b21a8;border-radius:8px;
   padding:1px 7px;font-size:10.5px;font-weight:600}}
 .tag.lokus{{background:#fdecea;color:var(--bad)}}
 tr.hidden{{display:none}} @media(max-width:1000px){{td.id{{min-width:120px}}}}
</style></head><body>
<h1>Peta Presentasi Final — Rekomendasi Non-HITL Diterapkan</h1>
<div class="mut">Read-only. Master, matriks terbit, dan kanal publik tidak diubah.</div>
<div class="note"><b>Rekonsiliasi:</b> {summary['total']} record · peta {summary['final_total']} ·
selisih <b>{summary['selisih']}</b>. <b>{sum(summary['hitl'].values())} HITL</b> tetap di K2;
<b>{len(summary['partial'])} lampiran parsial</b> menunggu kelengkapan kewenangan;
<b>{len(summary['auto_clean'])} auto-clean</b> teks bersihnya disimpan di sidecar;
<b>{len(summary['no_draft'])} usulan tanpa draft</b> diberi badge.</div>
<div class="stats">{''.join(f'<div class="stat"><b>{LABEL[k]}</b> {summary["after"].get(k,0)}</div>' for k,_ in SECTIONS)}
<div class="stat"><b>Usulan tanpa draft</b> {len(summary['no_draft'])}</div>
<div class="stat"><b>Total</b> {summary['final_total']}</div></div>
<div class="bar">
  <input type="search" id="q" placeholder="Cari ID / lokus / alasan…">
  <select id="sec"><option value="">Semua bagian</option>
    {''.join(f'<option value="{k}">{LABEL[k]}</option>' for k,_ in SECTIONS)}</select>
  <select id="reason"><option value="">Semua alasan</option>
    {''.join(f'<option value="{html.escape(k)}">{html.escape(k)}</option>' for k in summary['reasons'])}</select>
  <span class="count" id="count"></span>
</div>
<table><thead><tr><th>Record</th><th>Bagian final</th><th>Alasan</th><th>Lokus</th><th>Kew.</th><th>Teks bersih (auto)</th></tr></thead>
<tbody id="tb">{''.join(trs)}</tbody></table>
<script>
const rows=[...document.querySelectorAll('#tb tr')];
let sec='', reason='', q='';
function apply(){{
  let n=0;
  rows.forEach(tr=>{{
    const ok=(!sec||tr.dataset.sec===sec)&&(!reason||tr.dataset.reason===reason)&&
             (!q||tr.dataset.q.includes(q));
    tr.classList.toggle('hidden',!ok); if(ok)n++;
  }});
  document.getElementById('count').textContent=n+' / '+rows.length+' record';
}}
document.getElementById('q').addEventListener('input',e=>{{q=e.target.value.toLowerCase();apply();}});
document.getElementById('sec').addEventListener('change',e=>{{sec=e.target.value;apply();}});
document.getElementById('reason').addEventListener('change',e=>{{reason=e.target.value;apply();}});
apply();
</script></body></html>"""


def main():
    strict = json.loads(STRICT.read_text(encoding="utf-8"))
    salvage = json.loads(SALVAGE.read_text(encoding="utf-8"))
    master = {r["id_usulan"]: r for r in json.loads(MASTER.read_text(encoding="utf-8"))}
    overlay = json.loads(OVERLAY.read_text(encoding="utf-8")) if OVERLAY.exists() else {}
    strict_by = {r["id_usulan"]: r for r in strict["butir"]}
    salvage_by = {r["id_usulan"]: r for r in salvage["butir"]}

    final_rows = []
    for rid, row in strict_by.items():
        sal = salvage_by.get(rid)
        if sal:
            section, reason = final_decision(sal, row)
            teks_bersih = sal["kept"] if sal["category"] == "SALVAGE_AUTO" else None
            teks_dipisah = {"rekomendasi": sal["removed_reco"], "masalah": sal["removed_problem"]}
        else:
            section, reason = row["section"], row["reason"]
            teks_bersih, teks_dipisah = None, {}
        no_draft = bool(master.get(rid) and is_no_draft(master[rid]))
        special = SPECIAL_OVERRIDES.get(rid)
        lokus_status = None
        if special:
            section, reason, badge, lokus_status = special
        elif no_draft:
            section, reason = "K2_KAJIAN_PERMASALAHAN", "USULAN_TANPA_DRAFT"
            teks_bersih = None
            badge = "Usulan penambahan tanpa draft"
        else:
            badge = None
        manual = overlay.get(rid)
        if manual:
            section = manual.get("section", section)
            reason = manual.get("reason", reason)
            badge = manual.get("badge")
            lokus_status = manual.get("lokus_status")
        lokus_value = row["lokus"]
        if manual and manual.get("lokus"):
            lokus_value = manual["lokus"]
        final_rows.append({
            "id_usulan": rid,
            "presentasi": section,
            "alasan": reason,
            "old": row["old"],
            "section": section,
            "reason": reason,
            "badge": badge,
            "lokus_status": lokus_status,
            "keputusan_manual": manual or None,
            "tipe": row["tipe"],
            "lokus": lokus_value,
            "level": row["level"],
            "kewenangan": row.get("kewenangan", 0),
            "teks_bersih": teks_bersih,
            "teks_dipisah": teks_dipisah,
        })
    final_rows.sort(key=lambda r: (SECTIONS.index(next(s for s in SECTIONS if s[0] == r["section"])),
                                   r["id_usulan"]))

    after = Counter(r["section"] for r in final_rows)
    before = Counter(r["section"] for r in strict["butir"])
    reasons = Counter(r["reason"] for r in final_rows)
    hitl = Counter(r["reason"] for r in final_rows if r["reason"] in ("TELAAH", "HITL", "REKOMENDASI"))
    partial = [{"id_usulan": r["id_usulan"], "kewenangan": r["kewenangan"]}
               for r in final_rows if r["reason"] == "KEWENANGAN_PARSIAL"]
    auto_clean = [{"id_usulan": r["id_usulan"], "section": r["section"],
                   "before_len": len(salvage_by[r["id_usulan"]]["original"]),
                   "after_len": len(r["teks_bersih"] or "")}
                  for r in final_rows if r["reason"].startswith("SALVAGE_AUTO")]

    summary = {
        "total": len(strict["butir"]),
        "final_total": len(final_rows),
        "selisih": len(final_rows) - len(strict["butir"]),
        "before": {k: before.get(k, 0) for k, _ in SECTIONS},
        "after": {k: after.get(k, 0) for k, _ in SECTIONS},
        "reasons": dict(reasons.most_common()),
        "hitl": {k: hitl.get(k, 0) for k in ("TELAAH", "HITL", "REKOMENDASI")},
        "partial": partial,
        "auto_clean": auto_clean,
        "no_draft": [{"id_usulan": r["id_usulan"], "lokus": r["lokus"]}
                     for r in final_rows if r["reason"] == "USULAN_TANPA_DRAFT"],
        "catatan_transisi": [{"id_usulan": r["id_usulan"], "lokus": r["lokus"]}
                             for r in final_rows if r["reason"] == "CATATAN_TRANSISI"],
        "catatan_permasalahan": [{"id_usulan": r["id_usulan"], "lokus": r["lokus"],
                                  "lokus_status": r.get("lokus_status")}
                                 for r in final_rows if r["reason"] == "CATATAN_PERMASALAHAN"],
        "data_quality": [{"id_usulan": r["id_usulan"], "reason": r["reason"], "badge": r.get("badge")}
                         for r in final_rows
                         if r["reason"] in ("DUPLIKAT", "BUKAN_USULAN", "OCR_RUSAK")],
        "manual_overlay": [{"id_usulan": rid, "keputusan": ov.get("keputusan"),
                            "section": ov.get("section"), "reason": ov.get("reason")}
                           for rid, ov in sorted(overlay.items())],
    }

    OUT_JSONL.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in final_rows) + "\n",
                         encoding="utf-8")
    OUT_JSON.write_text(json.dumps({"ringkasan": summary, "butir": final_rows},
                                   ensure_ascii=False, indent=2), encoding="utf-8")
    OUT_MD.write_text(render_md(summary, final_rows), encoding="utf-8")
    OUT_HTML.write_text(render_html(summary, final_rows), encoding="utf-8")
    with open(OUT_CSV, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id_usulan", "presentasi", "alasan", "badge", "old", "tipe", "lokus",
                         "level", "kewenangan", "teks_bersih"])
        for r in final_rows:
            writer.writerow([r["id_usulan"], r["section"], r["reason"], r["badge"] or "",
                             r["old"], r["tipe"], r["lokus"], r["level"],
                             r["kewenangan"], r["teks_bersih"] or ""])

    SERVED.parent.mkdir(parents=True, exist_ok=True)
    SERVED.write_text(OUT_HTML.read_text(encoding="utf-8"), encoding="utf-8")

    print(f"✅ {OUT_JSONL}\n✅ {OUT_JSON}\n✅ {OUT_CSV}\n✅ {OUT_MD}\n✅ {OUT_HTML}\n✅ {SERVED}")
    print(json.dumps({k: v for k, v in summary.items()
                      if k not in ("reasons", "partial", "auto_clean")},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
