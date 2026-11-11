#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_review_page.py — generator halaman review HTML statis (HITL).

Membuat satu berkas HTML mandiri (tanpa dependensi jaringan) untuk memverifikasi
field-field dataset satu dokumen sumber. Halaman menampilkan teks mesin + kutipan
blok sumber, meminta verdict per field, dan mengekspor atestasi JSONL di sisi klien.

Keputusan ditulis ke `storage/attestations/<slug>.jsonl` oleh pengguna (unduh), lalu
divalidasi `validate_attestations.py` dan diterapkan oleh `apply_attestations.py`.

Read-only terhadap `inputs/`; hanya menulis HTML ke `review/out/`.

Pemakaian:
    .venv/bin/python review/build_review_page.py --doc SARM_DAERAH_07_Kaltara
    .venv/bin/python review/build_review_page.py --list
"""

import argparse
import hashlib
import html
import json
import re
import shutil
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
ROOT = PROJECT.parents[1]
MASTER = PROJECT / "inputs/master/sarmak_master_atomik.json"
MANIFEST = PROJECT / "manifests/dokumen_sumber.json"
PRESENTASI = PROJECT / "storage/reports/strict-presentasi.jsonl"
OUT_DIR = PROJECT / "review/out"
DAERAH_MANIFEST = ROOT / "storage/reports/saran_masukan_daerah_extracted/manifest_ekstraksi.json"
KL_MANIFEST = ROOT / "storage/reports/saran_masukan_kl_extracted/manifest_ekstraksi.json"
DAERAH_PDF_BASE = ROOT / "storage/reports/gdrive_materi_uu23/Sarmak Pemerintah Daerah"

REVIEW_FIELDS = (
    "pokok_masalah",
    "bunyi_rekomendasi_saran",
    "usulan_norma_baru",
    "rujukan_pasal",
    "substansi_sumber",
    "kewenangan_pusat",
    "kewenangan_provinsi",
    "kewenangan_kab_kota",
    "keterangan",
)

VERDICTS = ("SETUJU", "KOREKSI", "KOSONGKAN", "FLAG")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_docs():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))["dokumen"]


def load_presentasi():
    if not PRESENTASI.exists():
        return {}
    out = {}
    for line in PRESENTASI.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            out[row["id_usulan"]] = row
    return out


def slug_of(md_rel: str) -> str:
    return Path(md_rel).stem


def source_blocks(md_text: str):
    """Petakan id_usulan -> {text, start} berdasarkan heading record di berkas sumber."""
    blocks, cur_id, buf, start, offset = {}, None, [], 0, 0
    for line in md_text.split("\n"):
        m = re.match(r"^#{2,4}\s*(?:📌\s*)?\[(SARM-[A-Z]+-\d{2}-\d{3})\]", line)
        if m:
            if cur_id:
                blocks[cur_id] = {"text": "\n".join(buf).strip(), "start": start}
            cur_id, buf, start = m.group(1), [line], offset
        elif cur_id is not None:
            buf.append(line)
        offset += len(line) + 1
    if cur_id:
        blocks[cur_id] = {"text": "\n".join(buf).strip(), "start": start}
    return blocks


def page_in(text):
    """Nomor halaman dari teks ('Halaman 9', 'Halaman Fisik 27', 'Hal. 2-3')."""
    for pattern in (r"Halaman(?:\s+Fisik)?\s*(\d+)", r"Hal\.?\s*(\d+)"):
        matches = re.findall(pattern, text or "", flags=re.I)
        if matches:
            return int(matches[-1])
    return None


def load_pdf_map():
    """Peta dokumen_sumber -> {local, drive, name} untuk bukti PDF asli."""
    out = {}
    if DAERAH_MANIFEST.exists():
        data = json.loads(DAERAH_MANIFEST.read_text(encoding="utf-8"))
        for x in data.get("dokumen", []):
            path = DAERAH_PDF_BASE / (x.get("gdrive_folder") or "") / (x.get("gdrive_filename") or "")
            out[x.get("filename_md")] = {
                "local": path if path.exists() else None,
                "drive": (f"https://drive.google.com/file/d/{x['gdrive_file_id']}/view"
                          if x.get("gdrive_file_id") else None),
                "name": x.get("gdrive_filename"),
            }
    if KL_MANIFEST.exists():
        for x in json.loads(KL_MANIFEST.read_text(encoding="utf-8")):
            out[x.get("file_markdown")] = {
                "local": None,
                "drive": x.get("link_gdrive"),
                "name": Path(x.get("nama_file_asli") or "").name or None,
            }
    return out


def _flat(text) -> str:
    return _flat_map(text)[0]


def _flat_map(text):
    """Ratakan teks (buang tag + spasi ganda) sambil menyimpan peta ke indeks asli."""
    text = re.sub(r"<br\s*/?>", " ", str(text or ""), flags=re.I)
    out, pos, in_tag = [], [], False
    for i, ch in enumerate(text):
        if ch == "<":
            in_tag = True
            continue
        if in_tag:
            if ch == ">":
                in_tag = False
            continue
        if ch.isspace():
            if out and out[-1] != " ":
                out.append(" ")
                pos.append(i)
        else:
            out.append(ch)
            pos.append(i)
    return "".join(out), pos


def md_to_html(text: str) -> str:
    try:
        import markdown
    except ImportError:
        return "<pre>" + html.escape(text) + "</pre>"
    return markdown.markdown(text, extensions=["extra", "sane_lists"])


def _fence_bounds(lines, lo, hi):
    """Perluas rentang agar blok kode berpagar tidak terpotong."""
    for i in range(lo, -1, -1):
        if lines[i].lstrip().startswith("```"):
            fences = sum(1 for j in range(i, lo + 1) if lines[j].lstrip().startswith("```"))
            if fences % 2 == 1:
                for j in range(max(hi, i + 1), len(lines)):
                    if lines[j].lstrip().startswith("```"):
                        return i, j + 1
            break
    return lo, hi


def excerpt_html(src: str, value, width: int = 260):
    """Kutipan sumber ber-markdown di sekitar nilai field. Kembalikan (html, ditemukan)."""
    flat_src, pos = _flat_map(src)
    flat_val = _flat(value)
    if not flat_src or not flat_val:
        return "", False
    probe, idx = flat_val, flat_src.find(flat_val)
    if idx < 0:
        for n in (200, 160, 120, 90, 60):
            if len(flat_val) >= n:
                probe = flat_val[:n]
                idx = flat_src.find(probe)
                if idx >= 0:
                    break
    if idx < 0:
        head = "\n".join(src.split("\n")[:8])
        return md_to_html(head), False

    raw_start, raw_end = pos[idx], pos[min(idx + len(probe), len(pos) - 1)] + 1
    lines = src.split("\n")
    start_line = src.count("\n", 0, raw_start)
    end_line = src.count("\n", 0, raw_end)
    lo, hi = max(0, start_line - 2), min(len(lines), end_line + 3)
    lo, hi = _fence_bounds(lines, lo, hi)

    frag = "\n".join(lines[lo:hi])
    offset = sum(len(line) + 1 for line in lines[:lo])
    rs, re_ = raw_start - offset, raw_end - offset
    frag = frag[:rs] + "@@HL@@" + frag[rs:re_] + "@@/HL@@" + frag[re_:]
    rendered = md_to_html(frag).replace("@@HL@@", "<mark>").replace("@@/HL@@", "</mark>")
    return rendered, True


def render_text(raw) -> str:
    if raw is None:
        return '<span class="kosong">(null)</span>'
    t = str(raw)
    if not t.strip():
        return '<span class="kosong">(kosong)</span>'
    t = re.sub(r"<br\s*/?>", "\n", t, flags=re.I)
    out = md_to_html(t)
    m = re.fullmatch(r"<p>(.*)</p>\s*", out, re.S)
    return m.group(1) if m and out.count("<p>") == 1 else out


LEVELS = ("PASAL", "AYAT", "HURUF", "BAB", "PENJELASAN", "LAMPIRAN", "TANPA_LOKUS")


def render_locus_panel(rid, record, pres) -> str:
    ref = (record.get("rujukan_pasal") or "").strip()
    low = ref.lower()
    if low.startswith("pasal"):
        level = "PASAL"
    elif ref.upper().startswith("BAB"):
        level = "BAB"
    elif low.startswith("penjelasan"):
        level = "PENJELASAN"
    elif "lampiran" in low:
        level = "LAMPIRAN"
    else:
        level = "TANPA_LOKUS"
    label = ref if len(ref) <= 160 else ref[:160]
    status = pres.get("lokus_status")
    page = page_in(record.get("halaman_sumber") or "")
    opened = " open" if (status == "LOKUS_INFERENSI" or not ref) else ""
    status_html = f'<span class="lk-status">{html.escape(status)}</span>' if status else ""
    options = "".join(
        f'<option value="{level_}"{" selected" if level_ == level else ""}>{level_}</option>'
        for level_ in LEVELS)
    return f"""
    <details class="lokus" data-id="{html.escape(rid)}"{opened}>
      <summary>Usulkan / perbaiki lokus {status_html}</summary>
      <label class="lk-check"><input type="checkbox" class="lk-aktif"> sertakan usulan lokus ini</label>
      <div class="lrow">
        <label>Level<select class="lk-level">{options}</select></label>
        <label>Label<input class="lk-label" value="{html.escape(label)}" placeholder="mis. Pasal 350 ayat (1) / BAB XIII"></label>
        <label>Judul<input class="lk-judul" value="" placeholder="judul BAB/Pasal (opsional)"></label>
        <label>Halaman PDF<input class="lk-halaman" type="number" min="1" value="{page or ''}"></label>
      </div>
      <label>Bukti kutipan<textarea class="lk-kutipan" rows="2" placeholder="Kutipan verbatim dari sumber sebagai dasar lokus"></textarea></label>
      <div class="lrow">
        <label>Catatan<input class="lk-catatan" placeholder="Catatan verifikator (opsional)"></label>
      </div>
    </details>"""


def build(doc_entry: dict, records: list, out_path: Path) -> dict:
    md_path = PROJECT / doc_entry["berkas_bersih"]
    md_hash = sha256_file(md_path)
    master_hash = sha256_file(MASTER)
    md_text = md_path.read_text(encoding="utf-8", errors="replace")
    blocks = source_blocks(md_text)

    pdf_slug = Path(doc_entry["berkas_bersih"]).stem
    pdf = load_pdf_map().get(doc_entry["dokumen_sumber"]) or {}
    if pdf.get("local"):
        dst = OUT_DIR / "sumber" / f"{pdf_slug}.pdf"
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(pdf["local"], dst)

    fields_present = [f for f in REVIEW_FIELDS
                      if any(r.get(f) not in (None, "") for r in records)]
    presentasi = load_presentasi()

    cards = []
    for r in records:
        rid = r.get("id_usulan")
        info = blocks.get(rid) or {"text": "", "start": 0}
        src = info["text"]
        lokus_panel = render_locus_panel(rid, r, presentasi.get(rid, {}))
        head = "\n".join(info["text"].split("\n")[:15])
        page_num = (page_in(head)
                    or page_in(md_text[max(0, info["start"] - 4000):info["start"]])
                    or page_in(r.get("halaman_sumber") or ""))
        page_label = f"Halaman {page_num}" if page_num else (r.get("halaman_sumber") or "")
        rows = []
        for f in fields_present:
            val = r.get(f)
            if val in (None, ""):
                continue
            opts = "\n".join(
                f'<label><input type="radio" name="v|{rid}|{f}" value="{v}"> {v}</label>'
                for v in VERDICTS
            )
            excerpt, found = excerpt_html(src, val)
            badge = ('<span class="ok">cocok</span>' if found
                     else '<span class="no">tidak ditemukan</span>')
            page_html = f" &middot; {html.escape(page_label)}" if page_label else ""
            pdflink = ""
            if page_num:
                if pdf.get("local"):
                    href = f"sumber/{pdf_slug}.pdf#page={page_num}"
                elif pdf.get("drive"):
                    href = f"{pdf['drive']}#page={page_num}"
                else:
                    href = ""
                if href:
                    pdflink = (f' <a class="pdflink" href="{html.escape(href)}" target="_blank"'
                               f' rel="noopener">PDF hlm. {page_num}</a>')
            src_html = excerpt or "<em>Tidak ada kutipan sumber untuk field ini.</em>"
            rows.append(f"""
      <div class="field" data-id="{html.escape(rid)}" data-field="{f}">
        <div class="fhead"><code>{f}</code> <span class="badge">terisi</span></div>
        <div class="cmp">
          <div class="pane"><div class="ph">Teks mesin</div>
            <div class="mesin">{render_text(val)}</div></div>
          <div class="pane"><div class="ph">Sumber{page_html} &middot; {badge}{pdflink}</div>
            <div class="srcfield">{src_html}</div></div>
        </div>
        <div class="verdicts">{opts}</div>
        <textarea class="koreksi" rows="3" placeholder="Nilai koreksi (wajib bila KOREKSI; salin verbatim dari sumber)"></textarea>
        <input class="catatan" type="text" placeholder="Catatan (opsional)">
      </div>""")
        cards.append(f"""
  <article class="card" data-id="{html.escape(rid)}">
    <header>
      <h3>{html.escape(str(rid))} <span class="cardprog" data-id="{html.escape(rid)}">0/{len(rows)}</span></h3>
      <div class="meta">target: <code>{html.escape(str(r.get('target_uu23')))}</code>
        &middot; tipe: <code>{html.escape(str(r.get('tipe_perubahan')))}</code>
        &middot; bidang: {html.escape(str(r.get('bidang_urusan') or '-'))}</div>
    </header>
    <details class="sumber"><summary>Blok sumber lengkap record ini</summary>
      <div class="srcfull">{md_to_html(src) if src else '— blok tidak ditemukan di berkas bersih —'}</div>
    </details>
    {lokus_panel}
    {''.join(rows)}
  </article>""")

    links = []
    if pdf.get("local"):
        links.append(f'<a href="sumber/{pdf_slug}.pdf" target="_blank" rel="noopener">Buka PDF lokal</a>')
    if pdf.get("drive"):
        links.append(f'<a href="{html.escape(pdf["drive"])}" target="_blank" rel="noopener">'
                     f'Buka PDF (Google Drive)</a>')
    pdf_html = " · ".join(links) if links else '<span class="kosong">tidak tersedia</span>'
    if pdf.get("name"):
        pdf_html += (f'<br><span class="mut">{html.escape(str(pdf["name"]))}</span>'
                     f' <span class="mut">(mentah, internal)</span>')

    n_field = sum(1 for r in records for f in fields_present if r.get(f) not in (None, ""))
    cfg = {
        "doc": doc_entry["dokumen_sumber"],
        "slug": out_path.stem,
        "sha256_master": master_hash,
        "sha256_sumber": md_hash,
        "n_record": len(records),
        "n_field": n_field,
        "fields": fields_present,
        "pdf_html": pdf_html,
    }
    page = HTML_TEMPLATE.replace("__CFG__", json.dumps(cfg, ensure_ascii=False)) \
                        .replace("__TITLE__", html.escape(out_path.stem)) \
                        .replace("__HEADER__", render_header(doc_entry, cfg)) \
                        .replace("__CARDS__", "".join(cards))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(page, encoding="utf-8")
    return {"slug": out_path.stem, "n_record": len(records),
            "n_field": n_field,
            "out": str(out_path.relative_to(PROJECT))}


def render_header(doc_entry, cfg) -> str:
    return f"""
<h1>Review HITL — {html.escape(cfg['slug'])}</h1>
<table class="info">
<tr><th>Dokumen sumber</th><td><code>{html.escape(str(doc_entry['dokumen_sumber']))}</code></td></tr>
<tr><th>Kategori / instansi</th><td>{html.escape(doc_entry['kategori'])} &middot; {html.escape(doc_entry['asal_instansi'] or '(kosong)')}</td></tr>
<tr><th>Artefak komparasi</th><td><code>{html.escape(doc_entry['artefak_komparasi'])}</code>
  &middot; redline per-sel mungkin: <b>{'YA' if doc_entry['redline_per_sel_mungkin'] else 'tidak'}</b></td></tr>
<tr><th>Record / field diperiksa</th><td>{cfg['n_record']} record &middot; {cfg['n_field']} keputusan</td></tr>
<tr><th>Berkas asli (PDF)</th><td>{cfg['pdf_html']}</td></tr>
<tr><th>sha256 master</th><td><code class="h">{cfg['sha256_master']}</code></td></tr>
<tr><th>sha256 sumber</th><td><code class="h">{cfg['sha256_sumber']}</code></td></tr>
</table>
<p class="warn">Halaman statis. Verdict disimpan di browser-mu dan diekspor sebagai JSONL.
Atestasi <b>ditolak</b> bila hash di atas tidak lagi cocok dengan snapshot bahan.</p>"""


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__ — Review HITL</title>
<style>
 :root { --bd:#d6d9de; --mut:#5b6472; --acc:#1f5fa8; --flag:#b4470f; --ok:#2e7d32; --bad:#b3261e; }
 * { box-sizing:border-box; }
 body { margin:0; padding:24px; font:15px/1.55 ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,sans-serif; color:#1b1f24; background:#f6f7f9; }
 h1 { font-size:21px; margin:0 0 6px; } h3 { font-size:15px; margin:0 0 4px; font-family:ui-monospace,monospace; }
 .wrap { max-width:1180px; margin:0 auto; }
 table.info { width:100%; border-collapse:collapse; background:#fff; border:1px solid var(--bd); margin:12px 0; }
 table.info th { text-align:left; width:210px; padding:7px 10px; background:#f0f2f5; border-bottom:1px solid var(--bd); font-weight:600; font-size:13px; }
 table.info td { padding:7px 10px; border-bottom:1px solid var(--bd); }
 code { font-family:ui-monospace,monospace; font-size:12.5px; background:#eef1f4; padding:1px 4px; border-radius:3px; }
 code.h { background:none; padding:0; font-size:11.5px; word-break:break-all; color:var(--mut); }
 .warn { background:#fff8e6; border:1px solid #e6cf8a; padding:9px 12px; font-size:13.5px; }
 .legend { display:grid; grid-template-columns:repeat(4, minmax(0,1fr)); gap:8px; margin:12px 0; }
 .legend div { background:#fff; border:1px solid var(--bd); padding:8px 10px; font-size:12.5px; }
 .legend b { display:block; margin-bottom:2px; }
 details.guide { background:#fff; border:1px solid var(--bd); padding:8px 12px; margin:12px 0; font-size:13px; }
 details.guide summary { cursor:pointer; font-weight:600; color:var(--acc); }
 details.guide ol { margin:8px 0 4px 20px; padding:0; }
 .bar { position:sticky; top:0; z-index:5; background:#fff; border:1px solid var(--bd); padding:10px 12px;
        display:flex; gap:10px; align-items:center; flex-wrap:wrap; margin:14px 0; }
 .bar input[type=text] { padding:6px 8px; border:1px solid var(--bd); border-radius:4px; }
 .bar .chk { display:flex; gap:5px; align-items:center; font-size:13px; }
 button { padding:7px 12px; border:1px solid var(--bd); background:#fff; border-radius:5px; cursor:pointer; font-size:13.5px; }
 button.primary { background:var(--acc); color:#fff; border-color:var(--acc); }
 .progress { margin-left:auto; font-size:13px; color:var(--mut); font-weight:600; }
 .card { background:#fff; border:1px solid var(--bd); padding:14px 16px; margin:14px 0; }
 .card.done { border-color:#b7d7b9; }
 .card header { border-bottom:1px solid var(--bd); padding-bottom:8px; margin-bottom:10px; }
 .cardprog { font-size:11px; background:#eef1f4; border-radius:10px; padding:1px 7px; margin-left:8px; color:var(--mut); font-weight:400; }
 .meta { font-size:12.5px; color:var(--mut); }
 details.sumber { margin-bottom:10px; } details.sumber summary { cursor:pointer; font-size:13px; color:var(--acc); }
 details.sumber pre { background:#f7f8fa; border:1px solid var(--bd); padding:9px; white-space:pre-wrap; font-size:12.5px; max-height:300px; overflow:auto; }
 details.lokus { margin-bottom:10px; border:1px dashed #cfdbe8; background:#fbfcfe; padding:8px 10px; border-radius:6px; }
 details.lokus summary { cursor:pointer; font-size:13px; color:var(--acc); font-weight:600; }
 .lrow { display:flex; gap:10px; flex-wrap:wrap; margin:6px 0; }
 .lrow label { font-size:11.5px; color:var(--mut); display:flex; flex-direction:column; gap:3px; }
 .lrow label input, .lrow label select { font:12.5px/1.4 inherit; padding:5px 7px; border:1px solid var(--bd); border-radius:4px; min-width:130px; }
 details.lokus > label { font-size:11.5px; color:var(--mut); display:block; margin-top:6px; }
 .lk-kutipan { width:100%; font:12.5px/1.45 inherit; padding:6px 8px; border:1px solid var(--bd); border-radius:4px; margin-top:3px; }
 .lk-status { background:#fdecea; color:var(--bad); border-radius:8px; padding:1px 7px; font-size:10.5px; margin-left:6px; }
 .lk-check { display:flex; gap:6px; align-items:center; font-size:12.5px; margin:6px 0; color:var(--ink); }
 .field { border-left:3px solid #e3e6ea; padding:6px 0 6px 10px; margin:10px 0; }
 .fhead { font-size:12.5px; margin-bottom:4px; }
 .badge { font-size:11px; color:var(--mut); }
 .cmp { display:grid; grid-template-columns:1fr 1fr; gap:10px; margin:6px 0 8px; }
 .pane { min-width:0; }
 .ph { font-size:11.5px; color:var(--mut); margin-bottom:3px; }
 .ph .ok { color:var(--ok); font-weight:600; }
 .ph .no { color:var(--bad); font-weight:600; }
 .mut { color:var(--mut); font-size:12px; }
 .pdflink { font-size:11.5px; margin-left:6px; }
 .mesin, .srcfield, .srcfull { font-size:13px; max-height:300px; overflow:auto; }
 .mesin { background:#fbfcfd; border:1px dashed var(--bd); padding:7px 9px; }
 .srcfield { background:#f2f7fc; border:1px solid #cfdbe8; padding:7px 9px; }
 .srcfull { background:#f7f8fa; border:1px solid var(--bd); padding:9px 12px; }
 .mesin p, .srcfield p, .srcfull p { margin:4px 0; }
 .mesin ul, .mesin ol, .srcfield ul, .srcfield ol, .srcfull ul, .srcfull ol { margin:4px 0 4px 18px; padding:0; }
 .mesin h1, .mesin h2, .mesin h3, .mesin h4,
 .srcfield h1, .srcfield h2, .srcfield h3, .srcfield h4,
 .srcfull h1, .srcfull h2, .srcfull h3, .srcfull h4 { font-size:13.5px; margin:8px 0 4px; }
 .mesin table, .srcfield table, .srcfull table { border-collapse:collapse; width:100%; font-size:12px; margin:6px 0; }
 .mesin th, .mesin td, .srcfield th, .srcfield td,
 .srcfull th, .srcfull td { border:1px solid var(--bd); padding:3px 5px; vertical-align:top; }
 .mesin pre, .srcfield pre, .srcfull pre { white-space:pre-wrap; background:#eef1f4; padding:6px 8px; border-radius:4px; margin:4px 0; }
 mark { background:#fff2a8; padding:0 1px; }
 .kosong { color:#98a0ab; font-style:italic; }
 .verdicts { display:flex; gap:12px; flex-wrap:wrap; font-size:13px; margin-bottom:6px; }
 .verdicts label { cursor:pointer; }
 .field textarea, .field input.catatan { width:100%; font:13.5px/1.5 inherit; padding:6px 8px; border:1px solid var(--bd); border-radius:4px; margin-top:5px; }
 .field.selesai { border-left-color:var(--ok); }
 .field.flag { border-left-color:var(--flag); background:#fff6f1; }
 .field.koreksi { border-left-color:var(--acc); }
 .hiddenrow, .hiddencard { display:none !important; }
 @media (max-width:900px) { body{padding:12px} .cmp{grid-template-columns:1fr} .legend{grid-template-columns:1fr 1fr} }
</style></head><body><div class="wrap">
__HEADER__
<div class="legend">
  <div><b>SETUJU</b>Teks mesin sesuai sumber.</div>
  <div><b>KOREKSI</b>Ganti dengan kutipan verbatim; wajib diisi.</div>
  <div><b>KOSONGKAN</b>Field tidak ada di sumber.</div>
  <div><b>FLAG</b>Ragu atau perlu eskalasi.</div>
</div>
<details class="guide"><summary>Cara review (2 menit)</summary>
<ol>
<li>Bandingkan panel <b>Teks mesin</b> (kiri) dengan <b>Sumber</b> (kanan). Frasa yang cocok disorot kuning.</li>
<li>Pilih satu verdict per field. Bila <b>KOREKSI</b>, salin teks verbatim dari panel sumber.</li>
<li>Bila ragu, pilih <b>FLAG</b> dan tulis catatan; jangan menebak.</li>
<li>Kemajuan tersimpan otomatis di browser ini. Ekspor bila semua field sudah diputuskan.</li>
</ol></details>
<div class="bar">
  <label>Reviewer <input type="text" id="reviewer" placeholder="nama" size="14"></label>
  <label class="chk"><input type="checkbox" id="onlyopen"> hanya belum diputuskan</label>
  <button id="bulkflag">Tandai sisa sebagai FLAG</button>
  <button class="primary" id="export">Ekspor atestasi JSONL</button>
  <button id="export-lokus">Ekspor usulan lokus JSONL</button>
  <button id="copy">Salin ke papan klip</button>
  <button id="reset">Reset</button>
  <span class="progress" id="prog"></span>
</div>
__CARDS__
<pre id="out" hidden></pre>
<script>
const CFG = __CFG__;
const KEY = 'hitl:' + CFG.slug;
function fields(){ return Array.from(document.querySelectorAll('.field')); }
function keyOf(el){ return el.dataset.id + '|' + el.dataset.field; }
function verdictOf(el){
  const r = document.querySelector('input[name="v|' + el.dataset.id + '|' + el.dataset.field + '"]:checked');
  return r ? r.value : null;
}
function setVerdict(el, v){
  const r = document.querySelector('input[name="v|' + el.dataset.id + '|' + el.dataset.field + '"][value="' + v + '"]');
  if (r) r.checked = true;
}
function save(){
  const st = { reviewer: document.getElementById('reviewer').value, values: {}, saved: new Date().toISOString() };
  fields().forEach(el => {
    const v = verdictOf(el), k = el.querySelector('.koreksi').value, c = el.querySelector('.catatan').value;
    if (v || k.trim() || c.trim()) st.values[keyOf(el)] = { v: v, k: k, c: c };
  });
  try { localStorage.setItem(KEY, JSON.stringify(st)); } catch(e) {}
}
function restore(){
  let st = {};
  try { st = JSON.parse(localStorage.getItem(KEY) || '{}'); } catch(e) {}
  if (st.reviewer) document.getElementById('reviewer').value = st.reviewer;
  const vals = st.values || {};
  fields().forEach(el => {
    const x = vals[keyOf(el)];
    if (!x) return;
    if (x.v) setVerdict(el, x.v);
    const k = el.querySelector('.koreksi'), c = el.querySelector('.catatan');
    if (k && x.k) k.value = x.k;
    if (c && x.c) c.value = x.c;
  });
}
function refresh(){
  let done = 0; const per = {};
  fields().forEach(el => {
    const id = el.dataset.id;
    per[id] = per[id] || [0, 0]; per[id][1]++;
    const v = verdictOf(el);
    el.classList.remove('selesai', 'flag', 'koreksi');
    if (v) {
      done++; per[id][0]++;
      el.classList.add(v === 'FLAG' ? 'flag' : v === 'KOREKSI' ? 'koreksi' : 'selesai');
    }
  });
  document.getElementById('prog').textContent = done + ' / ' + fields().length + ' keputusan';
  document.querySelectorAll('.cardprog').forEach(s => {
    const p = per[s.dataset.id]; if (p) s.textContent = p[0] + '/' + p[1];
  });
  const onlyOpen = document.getElementById('onlyopen').checked;
  fields().forEach(el => el.classList.toggle('hiddenrow', onlyOpen && !!verdictOf(el)));
  document.querySelectorAll('article.card').forEach(c => {
    const p = per[c.dataset.id] || [0, 0];
    c.classList.toggle('done', p[1] > 0 && p[0] === p[1]);
    if (onlyOpen) {
      const any = Array.from(c.querySelectorAll('.field')).some(f => !f.classList.contains('hiddenrow'));
      c.classList.toggle('hiddencard', !any);
    } else {
      c.classList.remove('hiddencard');
    }
  });
}
document.addEventListener('change', () => { refresh(); save(); saveLokus(); });
document.addEventListener('input', () => { save(); saveLokus(); });
document.getElementById('onlyopen').addEventListener('change', refresh);
document.getElementById('bulkflag').onclick = () => {
  if (!confirm('Tandai semua field yang BELUM diputuskan sebagai FLAG?')) return;
  fields().forEach(el => { if (!verdictOf(el)) setVerdict(el, 'FLAG'); });
  refresh(); save();
};
document.getElementById('reset').onclick = () => {
  if (!confirm('Hapus semua verdict dan catatan yang tersimpan di browser ini?')) return;
  try { localStorage.removeItem(KEY); } catch(e) {}
  location.reload();
};
function buildRows(){
  const reviewer = document.getElementById('reviewer').value.trim();
  const rows = [], errs = [];
  const ts = new Date().toISOString().slice(0,19);
  fields().forEach(el => {
    const id = el.dataset.id, f = el.dataset.field, v = verdictOf(el);
    const kor = el.querySelector('.koreksi').value;
    const cat = el.querySelector('.catatan').value;
    if (!v) { errs.push(id + ' / ' + f + ': verdict belum dipilih'); return; }
    if (v === 'KOREKSI' && kor.trim().length < 3) { errs.push(id + ' / ' + f + ': KOREKSI wajib nilai_koreksi'); return; }
    if (reviewer.length < 2) { errs.push('reviewer wajib diisi (min 2 huruf)'); return; }
    rows.push({ id_usulan:id, field:f, verdict:v,
      nilai_koreksi: v === 'KOREKSI' ? kor : null,
      catatan: cat || "", reviewer: reviewer, ts: ts,
      sha256_master: CFG.sha256_master, sha256_sumber: CFG.sha256_sumber });
  });
  return { rows: rows, errs: errs };
}
document.getElementById('export').onclick = () => {
  const res = buildRows();
  if (res.errs.length) { alert('Belum selesai:\\n- ' + Array.from(new Set(res.errs)).slice(0,10).join('\\n- ')); return; }
  const text = res.rows.map(r => JSON.stringify(r)).join('\\n') + '\\n';
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], {type:'application/x-ndjson'}));
  a.download = CFG.slug + '.jsonl'; a.click();
  document.getElementById('out').hidden = false;
  document.getElementById('out').textContent = text;
  const c = {}; res.rows.forEach(r => { c[r.verdict] = (c[r.verdict] || 0) + 1; });
  alert('Atestasi diunduh: ' + res.rows.length + ' baris (' +
        Object.keys(c).map(k => k + ' ' + c[k]).join(' · ') + ').');
  save();
};
document.getElementById('copy').onclick = async () => {
  const res = buildRows();
  if (res.errs.length) { alert('Belum selesai:\\n- ' + Array.from(new Set(res.errs)).slice(0,10).join('\\n- ')); return; }
  await navigator.clipboard.writeText(res.rows.map(r => JSON.stringify(r)).join('\\n') + '\\n');
  alert('Atestasi disalin (' + res.rows.length + ' baris).');
};
function locusValue(el, sel){ const n = el.querySelector(sel); return n ? String(n.value || '').trim() : ''; }
function saveLokus(){
  const vals = {};
  document.querySelectorAll('details.lokus').forEach(el => {
    vals[el.dataset.id] = {
      aktif: el.querySelector('.lk-aktif').checked,
      level: locusValue(el, '.lk-level'), label: locusValue(el, '.lk-label'),
      judul: locusValue(el, '.lk-judul'), kutipan: locusValue(el, '.lk-kutipan'),
      halaman: locusValue(el, '.lk-halaman'), catatan: locusValue(el, '.lk-catatan')
    };
  });
  try { localStorage.setItem(KEY + ':lokus', JSON.stringify(vals)); } catch(e) {}
}
function restoreLokus(){
  let vals = {};
  try { vals = JSON.parse(localStorage.getItem(KEY + ':lokus') || '{}'); } catch(e) {}
  document.querySelectorAll('details.lokus').forEach(el => {
    const x = vals[el.dataset.id]; if (!x) return;
    const set = (sel, v) => { const n = el.querySelector(sel); if (n && v != null) n.value = v; };
    el.querySelector('.lk-aktif').checked = !!x.aktif;
    set('.lk-level', x.level); set('.lk-label', x.label); set('.lk-judul', x.judul);
    set('.lk-kutipan', x.kutipan); set('.lk-halaman', x.halaman); set('.lk-catatan', x.catatan);
  });
}
document.getElementById('export-lokus').onclick = () => {
  const reviewer = document.getElementById('reviewer').value.trim();
  if (reviewer.length < 2) { alert('Reviewer wajib diisi (min 2 huruf).'); return; }
  const rows = [], errs = [];
  const ts = new Date().toISOString().slice(0,19);
  document.querySelectorAll('details.lokus').forEach(el => {
    if (!el.querySelector('.lk-aktif').checked) return;
    const id = el.dataset.id;
    const level = locusValue(el, '.lk-level');
    const label = locusValue(el, '.lk-label') || (level === 'TANPA_LOKUS' ? '—' : '');
    const judul = locusValue(el, '.lk-judul');
    const kutipan = locusValue(el, '.lk-kutipan');
    const halaman = locusValue(el, '.lk-halaman');
    const catatan = locusValue(el, '.lk-catatan');
    if (!label) { errs.push(id + ': label lokus wajib diisi'); return; }
    if (kutipan.length < 3) { errs.push(id + ': bukti kutipan wajib diisi (min 3 huruf)'); return; }
    rows.push({
      id_usulan: id,
      lokus_usulan: { level: level, label: label, judul: judul || null },
      bukti: { kutipan: kutipan, halaman_pdf: halaman ? Number(halaman) : null,
               dokumen_sumber: CFG.doc },
      status: 'MENUNGGU',
      reviewer: reviewer,
      ts: ts,
      catatan: catatan || null,
      sha256_master: CFG.sha256_master,
      sha256_sumber: CFG.sha256_sumber
    });
  });
  if (errs.length) {
    alert('Belum lengkap:\\n- ' + Array.from(new Set(errs)).slice(0,10).join('\\n- ')); return;
  }
  if (!rows.length) { alert('Tidak ada usulan lokus yang dicentang.'); return; }
  const text = rows.map(r => JSON.stringify(r)).join('\\n') + '\\n';
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], {type:'application/x-ndjson'}));
  a.download = CFG.slug + '.lokus.jsonl'; a.click();
  alert('Usulan lokus diunduh: ' + rows.length + ' baris.');
  saveLokus();
};
restore(); restoreLokus(); refresh();
</script></div></body></html>
"""


def main():
    ap = argparse.ArgumentParser(description="Bangun halaman review HTML statis.")
    ap.add_argument("--doc", help="Nama berkas bersih tanpa .md (mis. SARM_DAERAH_07_Kaltara).")
    ap.add_argument("--ids", help="Daftar ID dipisah koma; hanya record ini yang dirender.")
    ap.add_argument("--suffix", default="", help="Sufiks nama berkas keluaran (default __hitl bila --ids).")
    ap.add_argument("--list", action="store_true", help="Daftar dokumen yang dapat direview.")
    args = ap.parse_args()

    docs = load_docs()
    if args.list:
        print(f"{'slug':<40}{'artefak':<26}{'rec':>4}{'lamp':>6}")
        for d in docs:
            print(f"{slug_of(d['berkas_bersih']):<40}{d['artefak_komparasi']:<26}"
                  f"{d['n_record']:>4}{d['n_lampiran']:>6}")
        return

    if not args.doc:
        ap.error("--doc wajib (atau pakai --list)")

    entry = next((d for d in docs
                  if slug_of(d["berkas_bersih"]) in (args.doc, args.doc + "_clean")), None)
    if entry is None:
        ap.error(f"dokumen '{args.doc}' tidak ada di manifest (pakai --list)")

    all_recs = json.loads(MASTER.read_text(encoding="utf-8"))
    same_file = [d for d in docs if d["berkas_bersih"] == entry["berkas_bersih"]]
    doc_names = {d["dokumen_sumber"] for d in same_file}
    records = [r for r in all_recs if r.get("dokumen_sumber") in doc_names]
    if not records:
        ap.error(f"tidak ada record untuk dokumen '{entry['dokumen_sumber']}'")
    if args.ids:
        wanted = {x.strip() for x in args.ids.split(",") if x.strip()}
        records = [r for r in records if r["id_usulan"] in wanted]
        if not records:
            ap.error("tidak ada record yang cocok dengan --ids")
        if not args.suffix:
            args.suffix = "__hitl"

    info = build(entry, records, OUT_DIR / f"{args.doc}{args.suffix}.html")
    print("=" * 74)
    print("BUILD REVIEW PAGE")
    print("=" * 74)
    print(f"  • Dokumen    : {entry['dokumen_sumber']}")
    print(f"  • Artefak    : {entry['artefak_komparasi']}"
          f" (redline per-sel: {'YA' if entry['redline_per_sel_mungkin'] else 'tidak'})")
    print(f"  • Record     : {info['n_record']} | keputusan diminta: {info['n_field']}")
    print(f"  • GATE       : LULUS -> {info['out']}")
    return info


if __name__ == "__main__":
    main()
