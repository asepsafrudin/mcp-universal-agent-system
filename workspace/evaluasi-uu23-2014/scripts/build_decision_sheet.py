#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_decision_sheet.py — lembar keputusan manual untuk 7 kasus legal prioritas.

Setiap kartu memuat: teks kanonik, kutipan sumber, rujukan halaman/PDF, opsi keputusan,
rekomendasi sistem (bukan keputusan), serta kolom dasar/verifikator/validator.

Keluaran:
  storage/reports/decision-sheet.html
  storage/reports/decision-sheet.md
  salinan disajikan: storage/reports/review_html_publik/decision-sheet.html
"""

import hashlib
import html
import importlib.util
import json
import re
import shutil
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
PROJECT = ROOT / "workspace/evaluasi-uu23-2014"
MASTER = ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
MANIFEST = PROJECT / "manifests/dokumen_sumber.json"
PRESENTASI = PROJECT / "storage/reports/strict-presentasi.jsonl"
REVIEW_PAGE = PROJECT / "review/build_review_page.py"
OUT_HTML = PROJECT / "storage/reports/decision-sheet.html"
OUT_MD = PROJECT / "storage/reports/decision-sheet.md"
SERVED = ROOT / "storage/reports/review_html_publik/decision-sheet.html"
SERVED_PDF_DIR = ROOT / "storage/reports/review_html_publik/sumber"

CASES = [
    {
        "id": "SARM-KL-24-006",
        "judul": "Level lokus: Pasal 27 ayat (5) vs Penjelasan Pasal 27",
        "pertanyaan": "Usulan ini mengubah norma Pasal 27 ayat (5), atau mengubah Penjelasan Pasal 27?",
        "opsi": [
            ("PENJELASAN", "Penjelasan Pasal 27 — usulan mengubah memorandum penjelas"),
            ("PASAL", "Pasal 27 ayat (5) — usulan mengubah norma"),
            ("TANPA_LOKUS", "Tanpa lokus / catatan"),
        ],
        "rekomendasi": "PENJELASAN",
        "alasan_sistem": "Teks sumber menyebut eksplisit: “Usulan perubahan dalam penjelasan RUU”.",
        "extra": [("pasal_terkait", "Pasal/ayat terkait (opsional)")],
    },
    {
        "id": "SARM-KL-17-006",
        "judul": "Usulan payung 13 pasal: sidecar atau split",
        "pertanyaan": "Bagaimana memperlakukan satu record yang merujuk 13 pasal dan beberapa proposisi?",
        "opsi": [
            ("SIDECAR_MULTI_PASAL", "Satu record + sidecar 13 pasal/proposisi"),
            ("SPLIT_PER_PASAL", "Split menjadi beberapa record per pasal"),
            ("K2_CATATAN", "Tetap K2 sebagai catatan kebijakan"),
        ],
        "rekomendasi": "SIDECAR_MULTI_PASAL",
        "alasan_sistem": "Teks memuat beberapa proposisi (LPPD, NSPK, dll.) dan 13 rujukan pasal; split penuh berisiko duplikasi.",
        "extra": [("pasal_utama", "Pasal utama (opsional)")],
    },
    {
        "id": "SARM-DAERAH-16-007",
        "judul": "Empat poin: usulan norma atau rekomendasi kebijakan",
        "pertanyaan": "Empat poin (subsidiaritas, kewenangan strategis, urusan umum, mekanisme revisi) itu usulan norma atau rekomendasi?",
        "opsi": [
            ("K2_REKOMENDASI", "Rekomendasi kebijakan — tetap K2"),
            ("SPLIT_NORMA", "Usulan norma — split per pasal/BAB"),
            ("K1_KAJIAN", "Kajian naratif — pindah ke K1"),
        ],
        "rekomendasi": "K2_REKOMENDASI",
        "alasan_sistem": "Tidak ada draft norma; teks berupa masalah/dampak dan arah kebijakan.",
        "extra": [("pasal_target", "Pasal/BAB target jika SPLIT_NORMA (opsional)")],
    },
    {
        "id": "SARM-DAERAH-06-122",
        "judul": "Target: Batang Tubuh atau Lampiran Kehutanan",
        "pertanyaan": "Isi berupa daftar kewenangan Pusat/Provinsi. Apakah ini Lampiran atau Batang Tubuh?",
        "opsi": [
            ("LAMPIRAN", "Lampiran Urusan — bidang Kehutanan"),
            ("BATANG", "Batang Tubuh — pasal terkait"),
            ("K2_CATATAN", "K2 — catatan, bukan redline"),
        ],
        "rekomendasi": "LAMPIRAN",
        "alasan_sistem": "Struktur teks “Pusat/Provinsi” adalah pola matriks kewenangan, bukan pasal.",
        "extra": [("pasal_target", "Pasal/bidang target (opsional)")],
    },
    {
        "id": "SARM-DAERAH-08-004",
        "judul": "Cakupan penghapusan “pendelegasian urusan absolut”",
        "pertanyaan": "Apa yang dihapus: ayat, frasa, atau seluruh pengaturan pendelegasian?",
        "opsi": [
            ("HAPUS_AYAT", "Hapus ayat tertentu"),
            ("HAPUS_FRASA", "Hapus frasa tertentu"),
            ("K2_REKOMENDASI", "Rekomendasi kebijakan — bukan penghapusan"),
        ],
        "rekomendasi": "HAPUS_AYAT",
        "alasan_sistem": "Tipe resmi PENGHAPUSAN, tetapi teks belum menyebut ayat/frasa sasaran.",
        "extra": [("target_hapus", "Ayat/frasa yang dihapus (wajib bila HAPUS_*)")],
    },
    {
        "id": "SARM-DAERAH-04-008",
        "judul": "Fasilitasi Perda: usulan norma baru atau rekomendasi",
        "pertanyaan": "“Agar diatur materi Fasilitasi Perda/Perkada…” — perlu norma baru atau cukup rekomendasi?",
        "opsi": [
            ("K2_REKOMENDASI", "Rekomendasi — tetap K2"),
            ("I_NORMA", "Usulan norma — perlu draft pasal/ayat"),
            ("K3_HARMONISASI", "Catatan harmonisasi — pindah K3"),
        ],
        "rekomendasi": "K2_REKOMENDASI",
        "alasan_sistem": "Belum ada draft norma; teks hanya meminta pengaturan materi.",
        "extra": [("pasal_target", "Pasal/ayat target bila I_NORMA (opsional)")],
    },
    {
        "id": "SARM-DAERAH-17-001",
        "judul": "Harmonisasi istilah: norma atau catatan",
        "pertanyaan": "“Perlu harmonisasi istilah dan definisi dengan UU sektoral…” — usulan norma atau catatan harmonisasi?",
        "opsi": [
            ("K3_HARMONISASI", "Catatan harmonisasi — pindah K3"),
            ("K2_REKOMENDASI", "Rekomendasi — tetap K2"),
            ("I_NORMA", "Usulan norma — perlu draft definisi"),
        ],
        "rekomendasi": "K3_HARMONISASI",
        "alasan_sistem": "Fokus pada harmonisasi istilah, bukan rumusan norma baru.",
        "extra": [("istilah", "Istilah/definisi yang diharmonisasi (opsional)")],
    },
]


def clean_text(value) -> str:
    """Normalisasi <br> dan tag HTML sebelum di-escape agar tidak bocor sebagai kode."""
    text = str(value) if value not in (None, "") else "—"
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    return html.escape(text)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    rp = load("review_page", REVIEW_PAGE)
    master = {r["id_usulan"]: r for r in json.loads(MASTER.read_text(encoding="utf-8"))}
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    by_doc = {d["dokumen_sumber"]: d for d in manifest["dokumen"]}
    pres = {}
    if PRESENTASI.exists():
        for line in PRESENTASI.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                pres[row["id_usulan"]] = row
    pdf_map = rp.load_pdf_map()
    master_hash = hashlib.sha256(MASTER.read_bytes()).hexdigest()

    cards, md_rows = [], []
    for case in CASES:
        rid = case["id"]
        rec = master[rid]
        state = pres.get(rid, {})
        doc = rec.get("dokumen_sumber")
        entry = by_doc.get(doc, {})
        clean = PROJECT / entry["berkas_bersih"] if entry.get("berkas_bersih") else None
        source_hash = hashlib.sha256(clean.read_bytes()).hexdigest() if clean and clean.exists() else ""
        blocks = rp.source_blocks(clean.read_text(encoding="utf-8", errors="replace")) if clean and clean.exists() else {}
        block = blocks.get(rid, {}).get("text", "")
        page = rp.page_in("\n".join(block.split("\n")[:15]))
        slug = Path(entry.get("berkas_bersih", "")).stem if entry.get("berkas_bersih") else ""
        pdf = pdf_map.get(doc, {})
        pdf_href = ""
        if pdf.get("local") and slug:
            SERVED_PDF_DIR.mkdir(parents=True, exist_ok=True)
            target = SERVED_PDF_DIR / f"{slug}.pdf"
            if not target.exists():
                shutil.copy2(pdf["local"], target)
            pdf_href = f"sumber/{slug}.pdf" + (f"#page={page}" if page else "")
        elif pdf.get("drive"):
            pdf_href = pdf["drive"] + (f"#page={page}" if page else "")

        options = "".join(
            f'<label class="opt"><input type="radio" name="case:{rid}" value="{html.escape(v)}"'
            f'{" checked" if v == case["rekomendasi"] else ""}> <b>{html.escape(v)}</b> — {html.escape(label)}</label>'
            for v, label in case["opsi"])
        extras = "".join(
            f'<label class="extra">{html.escape(label)}<input class="x-{html.escape(key)}" data-key="{html.escape(key)}"></label>'
            for key, label in case.get("extra", []))
        pdf_html = f'<a href="{html.escape(pdf_href)}" target="_blank" rel="noopener">Buka PDF' + (f' hlm. {page}' if page else '') + '</a>' if pdf_href else '<span class="mut">PDF tidak tersedia</span>'

        cards.append(f"""
  <article class="case" data-id="{html.escape(rid)}" data-doc="{html.escape(doc or '')}" data-sumber-hash="{html.escape(source_hash)}">
    <header>
      <h2>{html.escape(rid)}</h2>
      <div class="mut">{html.escape(case['judul'])} · tipe {html.escape(str(rec.get('tipe_perubahan')))} · sekarang {html.escape(state.get('presentasi','—'))} / {html.escape(state.get('alasan','—'))}</div>
    </header>
    <p class="q">{html.escape(case['pertanyaan'])}</p>
    <div class="evidence">
      <div><div class="lbl">Lokus</div><div class="cell">{clean_text(state.get('lokus'))}</div></div>
      <div><div class="lbl">Rujukan pasal</div><div class="cell">{clean_text(rec.get('rujukan_pasal'))}</div></div>
      <div><div class="lbl">Sumber</div><div class="mut">{clean_text(doc)}</div></div>
      <div><div class="lbl">PDF</div><div>{pdf_html}</div></div>
    </div>
    <details class="text"><summary>Teks kanonik</summary>
      <div class="block"><b>pokok_masalah</b><pre>{clean_text(rec.get('pokok_masalah'))}</pre></div>
      <div class="block"><b>bunyi_rekomendasi_saran</b><pre>{clean_text(rec.get('bunyi_rekomendasi_saran'))}</pre></div>
      <div class="block"><b>usulan_norma_baru</b><pre>{clean_text(rec.get('usulan_norma_baru'))}</pre></div>
      <div class="block"><b>kewenangan</b><pre>Pusat: {clean_text(rec.get('kewenangan_pusat'))}
Provinsi: {clean_text(rec.get('kewenangan_provinsi'))}
Kab/Kota: {clean_text(rec.get('kewenangan_kab_kota'))}</pre></div>
    </details>
    <details class="text"><summary>Kutipan sumber verbatim</summary>
      <div class="srcfull">{rp.md_to_html(block) if block else '— blok sumber tidak ditemukan —'}</div>
    </details>
    <div class="rec"><b>Rekomendasi sistem (bukan keputusan):</b> {html.escape(case['rekomendasi'])}.
      <span class="mut">{html.escape(case['alasan_sistem'])}</span></div>
    <div class="options">{options}</div>
    {f'<div class="extras">{extras}</div>' if extras else ''}
    <label class="dasar">Dasar/alasan keputusan (wajib)<textarea rows="2"></textarea></label>
  </article>""")

        md_rows.append(
            f"### {rid} — {case['judul']}\n\n"
            f"- **Pertanyaan:** {case['pertanyaan']}\n"
            f"- **Rekomendasi sistem:** `{case['rekomendasi']}`\n"
            f"- **Alasan:** {case['alasan_sistem']}\n"
            f"- **Opsi:** " + " · ".join(f"`{v}` — {label}" for v, label in case["opsi"]) + "\n"
            f"- **Lokus:** {state.get('lokus') or '—'} · **Sumber:** `{doc}`\n")

    OUT_HTML.write_text(render_html(cards, master_hash), encoding="utf-8")
    OUT_MD.write_text("# Lembar Keputusan Manual — 7 Kasus Prioritas\n\n"
                      "> Read-only. Keputusan diekspor sebagai ledger; master tidak diubah.\n\n"
                      + "\n".join(md_rows), encoding="utf-8")
    SERVED.parent.mkdir(parents=True, exist_ok=True)
    SERVED.write_text(OUT_HTML.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"✅ {OUT_HTML}\n✅ {OUT_MD}\n✅ {SERVED} ({len(CASES)} kasus)")


def render_html(cards, master_hash):
    return f"""<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Lembar Keputusan Manual — 7 Kasus Prioritas</title>
<style>
 :root{{--bd:#d6d9de;--mut:#5b6472;--acc:#1f5fa8;--ok:#2e7d32;--warn:#b4470f;--bad:#b3261e}}
 *{{box-sizing:border-box}} body{{margin:0;padding:20px;background:#f6f7f9;color:#1b1f24;
   font:14px/1.55 ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,sans-serif}}
 h1{{font-size:20px;margin:0 0 4px;color:#1b4965}} h2{{font-size:15px;margin:0;font-family:ui-monospace,monospace}}
 .wrap{{max-width:1100px;margin:0 auto}} .mut{{color:var(--mut);font-size:11.5px}}
 .note{{background:#fff8e6;border:1px solid #e6cf8a;padding:9px 12px;font-size:12.5px;margin:10px 0}}
 .bar{{position:sticky;top:0;z-index:5;background:#fff;border:1px solid var(--bd);padding:10px 12px;
   display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:12px 0}}
 .bar input{{padding:6px 8px;border:1px solid var(--bd);border-radius:4px}}
 button{{padding:7px 12px;border:1px solid var(--bd);background:#fff;border-radius:5px;cursor:pointer;font-size:13.5px}}
 button.primary{{background:var(--acc);color:#fff;border-color:var(--acc)}}
 .prog{{margin-left:auto;font-weight:600;color:var(--mut);font-size:13px}}
 .case{{background:#fff;border:1px solid var(--bd);padding:14px 16px;margin:14px 0}}
 .case header{{border-bottom:1px solid var(--bd);padding-bottom:8px;margin-bottom:10px}}
 .q{{font-weight:600;margin:8px 0}}
 .evidence{{display:grid;grid-template-columns:1.3fr 1fr 1.5fr 0.8fr;gap:8px;background:#fbfcfe;border:1px solid var(--bd);padding:8px 10px;margin:8px 0}}
 .evidence > div{{min-width:0;overflow-wrap:anywhere}}
 .evidence .cell{{max-height:90px;overflow:auto;white-space:pre-wrap}}
 .lbl{{font-size:11px;color:var(--mut);text-transform:uppercase;letter-spacing:.03em}}
 details.text{{margin:8px 0}} details.text summary{{cursor:pointer;color:var(--acc);font-size:13px}}
 .block pre,.srcfull{{white-space:pre-wrap;background:#f7f8fa;border:1px solid var(--bd);padding:7px 9px;font-size:12.5px;max-height:260px;overflow:auto}}
 .block b{{font-size:12px;color:var(--mut)}}
 .rec{{background:#eef7ee;border:1px solid #b7d7b9;padding:8px 10px;font-size:12.5px;margin:8px 0}}
 .options{{display:flex;flex-direction:column;gap:6px;margin:8px 0}}
 .opt{{background:#fbfcfd;border:1px solid var(--bd);padding:7px 9px;font-size:13px;cursor:pointer}}
 .opt input{{margin-right:6px}}
 .extras{{display:flex;gap:10px;flex-wrap:wrap;margin:8px 0}}
 .extra{{font-size:11.5px;color:var(--mut);display:flex;flex-direction:column;gap:3px}}
 .extra input{{padding:5px 7px;border:1px solid var(--bd);border-radius:4px;min-width:220px}}
 .dasar{{display:block;font-size:12px;color:var(--mut);margin-top:8px}}
 .dasar textarea{{width:100%;font:13px/1.45 inherit;padding:7px 9px;border:1px solid var(--bd);border-radius:4px;margin-top:4px}}
</style></head><body><div class="wrap">
<h1>Lembar Keputusan Manual — 7 Kasus Prioritas</h1>
<div class="mut">Legalitas keputusan: teks sumber + dasar + verifikator + validator. Read-only; master tidak diubah.</div>
<div class="note">Pilih satu opsi per kasus, isi dasar/alasan, lalu isi nama verifikator dan validator legal.
Ekspor menghasilkan <code>keputusan-manual.jsonl</code> yang mengikat ke hash master/sumber.</div>
<div class="bar">
  <label>Verifikator <input id="verifikator" placeholder="nama" size="16"></label>
  <label>Validator legal <input id="validator" placeholder="nama" size="16"></label>
  <button class="primary" id="export">Ekspor keputusan JSONL</button>
  <button id="reset">Reset</button>
  <span class="prog" id="prog"></span>
</div>
{''.join(cards)}
<script>
const CFG = {json.dumps({"sha256_master": master_hash})};
const KEY = 'decision-sheet:v1';
function cases(){{ return [...document.querySelectorAll('article.case')]; }}
function decisionOf(el){{ const r = el.querySelector('input[type=radio]:checked'); return r ? r.value : null; }}
function refresh(){{
  const done = cases().filter(el => decisionOf(el) && el.querySelector('.dasar textarea').value.trim().length >= 10).length;
  document.getElementById('prog').textContent = done + ' / ' + cases().length + ' siap';
}}
function save(){{
  const st = {{verifikator: document.getElementById('verifikator').value,
    validator: document.getElementById('validator').value, cases: {{}}, saved: new Date().toISOString()}};
  cases().forEach(el => {{
    const extras = {{}};
    el.querySelectorAll('.extra input').forEach(i => extras[i.dataset.key] = i.value);
    st.cases[el.dataset.id] = {{decision: decisionOf(el), dasar: el.querySelector('.dasar textarea').value, extras}};
  }});
  try {{ localStorage.setItem(KEY, JSON.stringify(st)); }} catch(e) {{}}
}}
function restore(){{
  let st = {{}}; try {{ st = JSON.parse(localStorage.getItem(KEY) || '{{}}'); }} catch(e) {{}}
  if (st.verifikator) document.getElementById('verifikator').value = st.verifikator;
  if (st.validator) document.getElementById('validator').value = st.validator;
  cases().forEach(el => {{
    const x = (st.cases || {{}})[el.dataset.id]; if (!x) return;
    if (x.decision) {{ const r = el.querySelector('input[value="' + x.decision + '"]'); if (r) r.checked = true; }}
    el.querySelector('.dasar textarea').value = x.dasar || '';
    el.querySelectorAll('.extra input').forEach(i => {{ if (x.extras && x.extras[i.dataset.key]) i.value = x.extras[i.dataset.key]; }});
  }});
}}
document.addEventListener('change', () => {{ save(); refresh(); }});
document.addEventListener('input', () => {{ save(); refresh(); }});
document.getElementById('reset').onclick = () => {{
  if (!confirm('Hapus semua keputusan yang tersimpan di browser ini?')) return;
  try {{ localStorage.removeItem(KEY); }} catch(e) {{}}
  location.reload();
}};
document.getElementById('export').onclick = () => {{
  const ver = document.getElementById('verifikator').value.trim();
  const val = document.getElementById('validator').value.trim();
  if (ver.length < 2) {{ alert('Nama verifikator wajib diisi.'); return; }}
  if (val.length < 2) {{ alert('Nama validator legal wajib diisi.'); return; }}
  const rows = [], errs = [];
  cases().forEach(el => {{
    const id = el.dataset.id, dec = decisionOf(el);
    const dasar = el.querySelector('.dasar textarea').value.trim();
    if (!dec) {{ errs.push(id + ': opsi belum dipilih'); return; }}
    if (dasar.length < 10) {{ errs.push(id + ': dasar/alasan wajib (min 10 huruf)'); return; }}
    const extras = {{}};
    el.querySelectorAll('.extra input').forEach(i => {{ if (i.value.trim()) extras[i.dataset.key] = i.value.trim(); }});
    rows.push({{ id_usulan: id, keputusan: dec, dasar: dasar, extra: extras,
      verifikator: ver, validator: val, ts: new Date().toISOString().slice(0,19),
      status: 'DIPUTUSKAN', dokumen_sumber: el.dataset.doc,
      sha256_master: CFG.sha256_master, sha256_sumber: el.dataset.sumberHash }});
  }});
  if (errs.length) {{ alert('Belum lengkap:\\n- ' + Array.from(new Set(errs)).slice(0,10).join('\\n- ')); return; }}
  const text = rows.map(r => JSON.stringify(r)).join('\\n') + '\\n';
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], {{type:'application/x-ndjson'}}));
  a.download = 'keputusan-manual.jsonl'; a.click();
  alert('Keputusan diunduh: ' + rows.length + ' baris.');
  save();
}};
restore(); refresh();
</script></div></body></html>"""


if __name__ == "__main__":
    main()
