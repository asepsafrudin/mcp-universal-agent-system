#!/usr/bin/env python3
"""Harness diff dua DOCX → laporan, matriks penyandingan, merge, dan redline.

Alur:
1. Membaca dua DOCX dan menjalankan diff paragraf (teks utuh + properti format).
2. Menulis ``docx_diff_full.json`` dan ``laporan_diff.md``.
3. Menyusun ``matriks_penyandingan.md/.docx`` (format matriks penyandingan
   rancangan peraturan: A4 portrait, garis horizontal saja, teks tambahan bold).
4. Menyalin Versi B sebagai ``merged_clean.docx`` (kanon terbaru) dan membuat
   ``redline_tracked_changes.docx`` berbasis Versi A dengan w:ins/w:del.
5. Memverifikasi redline: simulasi "accept all changes" harus sama dengan Versi B.

Pemakaian:
    .venv/bin/python scripts/ops/docx_diff_harness.py path/a.docx path/b.docx \
        --out storage/reports/docx_diff_harness/<slug> --judul "MATRIKS ..."
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import shutil
import sys
import zipfile
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any

import docx
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from servers.office.tools.docx_audit import MEDAN_BANDING, detail_paragraf  # noqa: E402

AUTHOR = "docx_diff_harness"
REV_DATE = "2026-01-01T00:00:00Z"
TOKEN_RE = re.compile(r"\s+|[^\s]+")


# ------------------------------------------------------------------ utilitas
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _core_props(doc: docx.Document) -> dict[str, Any]:
    cp = doc.core_properties
    return {
        "author": cp.author,
        "last_modified_by": cp.last_modified_by,
        "created": str(cp.created),
        "modified": str(cp.modified),
        "revision": cp.revision,
        "title": cp.title,
    }


def _tracked_counts(path: Path) -> dict[str, int]:
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml")
    return {"w:ins": xml.count(b"<w:ins"), "w:del": xml.count(b"<w:del")}


def _part_diffs(path_a: Path, path_b: Path) -> list[dict[str, Any]]:
    def parts(p: Path) -> dict[str, tuple[int, str]]:
        with zipfile.ZipFile(p) as z:
            return {
                i.filename: (i.file_size, hashlib.sha256(z.read(i.filename)).hexdigest()[:12])
                for i in z.infolist()
            }

    pa, pb = parts(path_a), parts(path_b)
    return [
        {"part": name, "a": pa.get(name), "b": pb.get(name)}
        for name in sorted(set(pa) | set(pb))
        if pa.get(name) != pb.get(name)
    ]


def _nearest_context(texts: list[str], idx: int) -> tuple[str | None, str | None]:
    bab = pasal = None
    for t in texts[: idx + 1]:
        s = t.strip()
        if re.match(r"^BAB\s+", s):
            bab = s
        if re.match(r"^Pasal\s+\d+$", s):
            pasal = s
    return bab, pasal


def _word_changes(old: str, new: str) -> list[dict[str, str]]:
    toks_a = TOKEN_RE.findall(old)
    toks_b = TOKEN_RE.findall(new)
    sm = difflib.SequenceMatcher(None, toks_a, toks_b, autojunk=False)
    out: list[dict[str, str]] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        out.append({
            "jenis": tag,
            "dari": "".join(toks_a[i1:i2]).strip(),
            "menjadi": "".join(toks_b[j1:j2]).strip(),
        })
    return out


def _konteks_label(bab: str | None, pasal: str | None) -> str:
    parts = [p for p in (bab, pasal) if p]
    return " / ".join(parts) if parts else "-"


def _parse_docx(path: Path, label: str) -> docx.Document:
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"berkas {label} tidak ditemukan: {path}")
    if path.suffix.lower() != ".docx":
        raise ValueError(f"berkas {label} harus berformat .docx: {path}")
    try:
        return docx.Document(str(path))
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"gagal membuka DOCX {label}: {exc}") from exc


# ---------------------------------------------------------------------- diff
def susun_items(
    ta: list[str], tb: list[str], det_a: list[dict], det_b: list[dict]
) -> list[dict[str, Any]]:
    """Susun daftar item selisih (teks utuh) dari dua daftar paragraf ter-strip."""
    items: list[dict[str, Any]] = []
    sm = difflib.SequenceMatcher(None, ta, tb, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                ia, ib = i1 + k, j1 + k
                pa, pb = det_a[ia], det_b[ib]
                fmt = [
                    {"medan": f, "nilai_a": pa[f], "nilai_b": pb[f]}
                    for f in MEDAN_BANDING
                    if pa[f] != pb[f]
                ]
                if fmt:
                    bab, pasal = _nearest_context(tb, ib)
                    items.append({
                        "jenis": "Perubahan format",
                        "lokasi": f"Format paragraf A[{ia}] ↔ B[{ib}]",
                        "bab_pasal": _konteks_label(bab, pasal),
                        "a_idx": ia,
                        "b_idx": ib,
                        "teks_a": ta[ia],
                        "teks_b": tb[ib],
                        "perubahan_kata": [],
                        "selisih_format": fmt,
                    })
            continue

        pairs = min(i2 - i1, j2 - j1) if tag == "replace" else 0
        for k in range(pairs):
            ia, ib = i1 + k, j1 + k
            pa, pb = det_a[ia], det_b[ib]
            fmt = [
                {"medan": f, "nilai_a": pa[f], "nilai_b": pb[f]}
                for f in MEDAN_BANDING
                if pa[f] != pb[f]
            ]
            if ta[ia] == tb[ib] and not fmt:
                continue
            bab, pasal = _nearest_context(tb, ib)
            if not ta[ia] and tb[ib]:
                jenis = "Paragraf baru"
                lokasi = f"Paragraf A[{ia}] kosong → B[{ib}] terisi"
            elif ta[ia] and not tb[ib]:
                jenis = "Paragraf dikosongkan"
                lokasi = f"Paragraf A[{ia}] → B[{ib}] kosong"
            elif ta[ia] == tb[ib]:
                jenis = "Perubahan format"
                lokasi = f"Format paragraf A[{ia}] ↔ B[{ib}]"
            else:
                jenis = "Perubahan teks"
                lokasi = f"Paragraf A[{ia}] ↔ B[{ib}]"
            items.append({
                "jenis": jenis,
                "lokasi": lokasi,
                "bab_pasal": _konteks_label(bab, pasal),
                "a_idx": ia,
                "b_idx": ib,
                "teks_a": ta[ia],
                "teks_b": tb[ib],
                "perubahan_kata": _word_changes(ta[ia], tb[ib]),
                "selisih_format": fmt,
            })
        for ia in range(i1 + pairs, i2):
            bab, pasal = _nearest_context(ta, ia)
            items.append({
                "jenis": "Paragraf kosong dihapus" if not ta[ia] else "Paragraf dihapus",
                "lokasi": f"Paragraf A[{ia}] dihapus",
                "bab_pasal": _konteks_label(bab, pasal),
                "a_idx": ia,
                "b_idx": None,
                "teks_a": ta[ia],
                "teks_b": None,
                "perubahan_kata": [],
                "selisih_format": [],
            })
        for ib in range(j1 + pairs, j2):
            bab, pasal = _nearest_context(tb, ib)
            items.append({
                "jenis": "Paragraf baru",
                "lokasi": f"Paragraf B[{ib}] ditambah",
                "bab_pasal": _konteks_label(bab, pasal),
                "a_idx": None,
                "b_idx": ib,
                "teks_a": None,
                "teks_b": tb[ib],
                "perubahan_kata": [],
                "selisih_format": [],
            })
    return items


def _gabung_penghapusan_kosong(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: list[dict[str, Any]] = []
    for it in items:
        prev = grouped[-1] if grouped else None
        if (
            prev
            and it["jenis"] == "Paragraf kosong dihapus"
            and prev["jenis"] == "Paragraf kosong dihapus"
            and it["a_idx"] == (prev.get("a_idx_list") or [prev["a_idx"]])[-1] + 1
        ):
            prev["a_idx_list"] = (prev.get("a_idx_list") or [prev["a_idx"]]) + [it["a_idx"]]
            prev["lokasi"] = "Paragraf kosong dihapus: " + ", ".join(
                f"A[{i}]" for i in prev["a_idx_list"]
            )
            continue
        grouped.append(it)
    for no, it in enumerate(grouped, 1):
        it["no"] = no
    return grouped


# -------------------------------------------------------------------- laporan
def _fmt_teks(teks: str | None) -> str:
    if teks is None:
        return "—"
    return teks if teks else "*(paragraf kosong)*"


def _ringkas_teks_items(items: list[dict[str, Any]]) -> list[str]:
    lines = []
    for it in items:
        a_idx = it.get("a_idx_list") or it.get("a_idx")
        ident = (
            f"A{it['a_idx']} → B{it['b_idx']}"
            if it.get("b_idx") is not None
            else f"A{a_idx} → dihapus"
        )
        lines.append(f"| {it['no']} | {it['jenis']} | {it['lokasi']} | {it['bab_pasal']} | {ident} |")
    return lines


def _tulis_laporan_md(
    out_dir: Path,
    meta: dict[str, Any],
    items: list[dict[str, Any]],
    ringkasan: dict[str, Any],
    part_diffs: list[dict[str, Any]],
) -> Path:
    md: list[str] = []
    md.append("# Laporan Perbandingan Dua Versi Dokumen DOCX")
    md.append("")
    md.append(f"- **Tanggal laporan:** {ringkasan['dibuat']}")
    md.append(f"- **Versi A (Ketentuan Semula):** `{meta['a']['name']}`")
    md.append(f"- **Versi B (Ketentuan Menjadi):** `{meta['b']['name']}`")
    md.append("")
    md.append("## 1. Identitas Dokumen")
    md.append("")
    md.append("| Aspek | Versi A | Versi B |")
    md.append("|---|---|---|")
    md.append(f"| Nama berkas | `{meta['a']['name']}` | `{meta['b']['name']}` |")
    md.append(f"| Ukuran | {meta['a']['size']:,} bytes | {meta['b']['size']:,} bytes |")
    md.append(f"| SHA-256 | `{meta['a']['sha256']}` | `{meta['b']['sha256']}` |")
    md.append(
        f"| Paragraf / Tabel / Section | {meta['a']['paragraphs']} / {meta['a']['tables']} / "
        f"{meta['a']['sections']} | {meta['b']['paragraphs']} / {meta['b']['tables']} / "
        f"{meta['b']['sections']} |"
    )
    md.append(f"| Author | {meta['a']['core']['author']} | {meta['b']['core']['author']} |")
    md.append(
        f"| Last modified by | {meta['a']['core']['last_modified_by']} | "
        f"{meta['b']['core']['last_modified_by']} |"
    )
    md.append(f"| Dibuat | {meta['a']['core']['created']} | {meta['b']['core']['created']} |")
    md.append(
        f"| Terakhir diubah | {meta['a']['core']['modified']} | {meta['b']['core']['modified']} |"
    )
    md.append(f"| Revisi Word | {meta['a']['core']['revision']} | {meta['b']['core']['revision']} |")
    md.append("")
    md.append("## 2. Ringkasan Eksekutif")
    md.append("")
    md.append(
        f"- Paragraf: **{ringkasan['paragraf_a']} → {ringkasan['paragraf_b']}** "
        f"({ringkasan['paragraf_b'] - ringkasan['paragraf_a']:+d}); tabel: "
        f"**{meta['a']['tables']} → {meta['b']['tables']}**."
    )
    md.append(f"- Total item selisih: **{ringkasan['jumlah_item']}** (teks utuh, tanpa pemotongan).")
    md.append(
        "- Rincian jenis: " + ", ".join(f"{k}: {v}" for k, v in ringkasan["per_jenis"].items())
    )
    md.append("")
    md.append("## 3. Daftar Selisih")
    md.append("")
    md.append("| No | Jenis | Lokasi | BAB / Pasal | A → B |")
    md.append("|---|---|---|---|---|")
    md.extend(_ringkas_teks_items(items))
    md.append("")
    for it in items:
        md.append(f"### 3.{it['no']} {it['jenis']} — {it['lokasi']}")
        md.append("")
        md.append(f"- **BAB / Pasal:** {it['bab_pasal']}")
        if it.get("a_idx") is not None or it.get("a_idx_list"):
            a_idx = it.get("a_idx_list") or it.get("a_idx")
            md.append(f"- **Indeks A:** {a_idx}")
        if it.get("b_idx") is not None:
            md.append(f"- **Indeks B:** {it['b_idx']}")
        md.append(f"- **Versi A:** {_fmt_teks(it.get('teks_a'))}")
        md.append(f"- **Versi B:** {_fmt_teks(it.get('teks_b'))}")
        if it.get("perubahan_kata"):
            md.append(f"- **Perubahan kata:** {json.dumps(it['perubahan_kata'], ensure_ascii=False)}")
        if it.get("selisih_format"):
            fmt = "; ".join(
                f"{f['medan']}: {f['nilai_a']!r} → {f['nilai_b']!r}" for f in it["selisih_format"]
            )
            md.append(f"- **Selisih format:** {fmt}")
        md.append("")
    md.append("## 4. Perubahan Non-Paragraf (Part XML)")
    md.append("")
    if part_diffs:
        md.append("| Part | Ukuran/Hash A | Ukuran/Hash B |")
        md.append("|---|---|---|")
        for d in part_diffs:
            md.append(f"| `{d['part']}` | {d['a']} | {d['b']} |")
    else:
        md.append("- Tidak ada part ZIP yang berubah.")
    md.append("")
    md.append("## 5. Hasil Merge Dokumen")
    md.append("")
    md.append("- `merged_clean.docx` = salinan byte-identik Versi B (kanon terbaru).")
    md.append("- `redline_tracked_changes.docx` berbasis Versi A dengan tracked changes A→B.")
    md.append("- Verifikasi: simulasi accept-all pada redline harus menghasilkan teks = Versi B.")
    md.append("")
    dest = out_dir / "laporan_diff.md"
    dest.write_text("\n".join(md) + "\n", encoding="utf-8")
    return dest


# ------------------------------------------------------------------- matriks
def _segmen(line: str, bold_terms: list[str], all_bold: bool, heading_bold: bool) -> list[tuple[str, bool, bool]]:
    mb = [False] * len(line)
    mi = [False] * len(line)
    stripped = line.lstrip()
    if heading_bold and (stripped.startswith("Pasal ") or re.match(r"^BAB\s+", stripped)):
        for k in range(len(line)):
            mb[k] = True
    if all_bold and stripped and not mb[0]:
        for k in range(len(line)):
            mb[k] = True
    for term in bold_terms:
        if not term:
            continue
        start = 0
        while True:
            idx = line.find(term, start)
            if idx < 0:
                break
            for k in range(idx, idx + len(term)):
                mb[k] = True
            start = idx + len(term)
    start = 0
    while True:
        idx = line.find("Tetap.", start)
        if idx < 0:
            break
        for k in range(idx, idx + len("Tetap.")):
            mi[k] = True
        start = idx + len("Tetap.")
    segs: list[tuple[str, bool, bool]] = []
    cur, cb, ci = "", False, False
    for ch, b, i in zip(line, mb, mi):
        if cur and (b != cb or i != ci):
            segs.append((cur, cb, ci))
            cur = ""
        cb, ci = b, i
        cur += ch
    if cur:
        segs.append((cur, cb, ci))
    return segs


def _set_cell_borders(cell, bottom_sz: int | None) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = tcPr.find(qn("w:tcBorders"))
    if tcBorders is None:
        tcBorders = OxmlElement("w:tcBorders")
        tcPr.append(tcBorders)
    for edge in ("top", "left", "bottom", "right"):
        el = tcBorders.find(qn(f"w:{edge}"))
        if el is None:
            el = OxmlElement(f"w:{edge}")
            tcBorders.append(el)
        if edge == "bottom" and bottom_sz:
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), str(bottom_sz))
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), "808080" if bottom_sz >= 8 else "BFBFBF")
        else:
            el.set(qn("w:val"), "nil")


def _fill_cell(cell, lines: list[str], bold_terms: list[str] | None = None, all_bold: bool = False) -> None:
    bold_terms = bold_terms or []
    cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
    cell.text = ""
    first = True
    for line in lines:
        p = cell.paragraphs[0] if first else cell.add_paragraph()
        first = False
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.line_spacing = 1.08
        for text, b, i in _segmen(line, bold_terms, all_bold, heading_bold=True):
            r = p.add_run(text)
            r.font.name = "Arial"
            r.font.size = Pt(9)
            r.bold = b
            r.italic = i


def _matrix_rows(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for it in items:
        heading = it["bab_pasal"] if it["bab_pasal"] != "-" else ""
        semula = ([heading] if heading else []) + [it["teks_a"] if it["teks_a"] else "(Belum diatur)"]
        menjadi = ([heading] if heading else []) + [
            it["teks_b"] if it["teks_b"] is not None else "(Dihapus)"
        ]
        ket = [f"• {it['jenis']} ({it['lokasi']})."]
        for f in it.get("selisih_format", []):
            ket.append(f"• Format {f['medan']}: {f['nilai_a']} → {f['nilai_b']}.")
        if not it.get("perubahan_kata") and not it.get("selisih_format"):
            ket.append("• Perubahan teks penuh (lihat kolom Ketentuan Semula/Menjadi).")
        bold_terms = [
            c["menjadi"]
            for c in it.get("perubahan_kata", [])
            if c["jenis"] in ("insert", "replace") and c["menjadi"]
        ]
        rows.append({
            "no": f"{it['no']}.",
            "semula": semula,
            "menjadi": menjadi,
            "ket": ket,
            "menjadi_bold": bold_terms,
            "menjadi_all_bold": it["jenis"] == "Paragraf baru",
        })
    return rows


def _tulis_matriks(
    out_dir: Path, judul: str, label_a: str, label_b: str, rows: list[dict[str, Any]]
) -> tuple[Path, Path]:
    def br(lines: list[str]) -> str:
        return "<br>".join(s.replace("|", "\\|") for s in lines)

    md = [f"# {judul}", ""]
    md.append("| No. | Ketentuan Semula | Ketentuan Menjadi | Keterangan / Alasan Perubahan |")
    md.append("|:---:|:---|:---|:---|")
    for r in rows:
        md.append(f"| {r['no']} | {br(r['semula'])} | {br(r['menjadi'])} | {br(r['ket'])} |")
    md.append("")
    md.append(f"> Ketentuan Semula: {label_a} | Ketentuan Menjadi: {label_b}.")
    md_path = out_dir / "matriks_penyandingan.md"
    md_path.write_text("\n".join(md) + "\n", encoding="utf-8")

    doc = docx.Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.0)
    sec.top_margin = sec.bottom_margin = Cm(1.8)
    st = doc.styles["Normal"]
    st.font.name = "Arial"
    st.font.size = Pt(9.5)
    st.paragraph_format.space_after = Pt(2)

    t = doc.add_paragraph()
    r = t.add_run(judul)
    r.bold = True
    r.font.name = "Arial"
    r.font.size = Pt(12.5)
    t.paragraph_format.space_after = Pt(8)

    table = doc.add_table(rows=1, cols=4)
    table.autofit = False
    widths = [Cm(1.0), Cm(5.5), Cm(5.5), Cm(5.0)]
    headers = ["No.", "Ketentuan Semula", "Ketentuan Menjadi", "Keterangan / Alasan Perubahan"]
    for i, h in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = ""
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(4)
        run = p.add_run(h)
        run.bold = True
        run.font.name = "Arial"
        run.font.size = Pt(9.5)
        _set_cell_borders(cell, 10)
    for row in rows:
        cells = table.add_row().cells
        _fill_cell(cells[0], [row["no"]])
        cells[0].paragraphs[0].runs[0].bold = True
        _fill_cell(cells[1], row["semula"])
        _fill_cell(
            cells[2],
            row["menjadi"],
            bold_terms=row["menjadi_bold"],
            all_bold=row["menjadi_all_bold"],
        )
        _fill_cell(cells[3], row["ket"])
        for c in cells:
            _set_cell_borders(c, 4)
    for row in table.rows:
        for idx, w in enumerate(widths):
            row.cells[idx].width = w
    trPr = table.rows[0]._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))
    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "nil")
        borders.append(e)
    tblPr.append(borders)

    p = doc.add_paragraph()
    r = p.add_run(f"Ketentuan Semula: {label_a} | Ketentuan Menjadi: {label_b}.")
    r.font.name = "Arial"
    r.font.size = Pt(8)
    r.italic = True

    docx_path = out_dir / "matriks_penyandingan.docx"
    doc.save(str(docx_path))
    return md_path, docx_path


# -------------------------------------------------------------------- redline
_id_counter = 9000


def _next_id() -> str:
    global _id_counter
    _id_counter += 1
    return str(_id_counter)


def _el(tag: str, **attrs):
    e = OxmlElement(tag)
    for k, v in attrs.items():
        e.set(qn(k), v)
    return e


def _make_run(text: str, rPr, *, deleted: bool = False):
    r = OxmlElement("w:r")
    if rPr is not None:
        r.append(deepcopy(rPr))
    tag = "w:delText" if deleted else "w:t"

    def flush(buf: str) -> None:
        if buf:
            t = OxmlElement(tag)
            t.set(qn("xml:space"), "preserve")
            t.text = buf
            r.append(t)

    buf = ""
    for ch in text:
        if ch == "\t":
            flush(buf)
            buf = ""
            r.append(OxmlElement("w:tab"))
        elif ch == "\n":
            flush(buf)
            buf = ""
            r.append(OxmlElement("w:br"))
        else:
            buf += ch
    flush(buf)
    return r


def _first_rpr_para(p):
    for run in p.runs:
        if run._r.rPr is not None:
            return run._r.rPr
    return None


def _tracked_replace(p, old_text: str, new_text: str) -> None:
    rPr = _first_rpr_para(p)
    pPr = p._p.pPr
    for child in list(p._p):
        if child is not pPr:
            p._p.remove(child)
    toks_a = TOKEN_RE.findall(old_text)
    toks_b = TOKEN_RE.findall(new_text)
    sm = difflib.SequenceMatcher(None, toks_a, toks_b, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for tok in toks_a[i1:i2]:
                p._p.append(_make_run(tok, rPr))
        elif tag == "delete":
            d = _el("w:del", **{"w:id": _next_id(), "w:author": AUTHOR, "w:date": REV_DATE})
            for tok in toks_a[i1:i2]:
                d.append(_make_run(tok, rPr, deleted=True))
            p._p.append(d)
        elif tag == "insert":
            ins = _el("w:ins", **{"w:id": _next_id(), "w:author": AUTHOR, "w:date": REV_DATE})
            for tok in toks_b[j1:j2]:
                ins.append(_make_run(tok, rPr))
            p._p.append(ins)
        else:
            d = _el("w:del", **{"w:id": _next_id(), "w:author": AUTHOR, "w:date": REV_DATE})
            for tok in toks_a[i1:i2]:
                d.append(_make_run(tok, rPr, deleted=True))
            p._p.append(d)
            ins = _el("w:ins", **{"w:id": _next_id(), "w:author": AUTHOR, "w:date": REV_DATE})
            for tok in toks_b[j1:j2]:
                ins.append(_make_run(tok, rPr))
            p._p.append(ins)


def _para_el(p):
    return p._p if hasattr(p, "_p") else p


def _mark_para(p, tag: str) -> None:
    el = _para_el(p)
    pPr = el.pPr
    if pPr is None:
        pPr = OxmlElement("w:pPr")
        el.insert(0, pPr)
    rPr = pPr.find(qn("w:rPr"))
    if rPr is None:
        rPr = OxmlElement("w:rPr")
        pPr.append(rPr)
    rPr.insert(0, _el(tag, **{"w:id": _next_id(), "w:author": AUTHOR, "w:date": REV_DATE}))


def _new_inserted_para(src_para, text: str):
    new_el = deepcopy(src_para._p)
    for child in list(new_el):
        if child.tag != qn("w:pPr"):
            new_el.remove(child)
    rPr = _first_rpr_para(src_para)
    ins = _el("w:ins", **{"w:id": _next_id(), "w:author": AUTHOR, "w:date": REV_DATE})
    ins.append(_make_run(text, deepcopy(rPr) if rPr is not None else None))
    new_el.append(ins)
    _mark_para(new_el, "w:ins")
    return new_el


def buat_redline(path_a: Path, path_b: Path, dest: Path) -> dict[str, Any]:
    doc_a = _parse_docx(path_a, "A")
    doc_b = _parse_docx(path_b, "B")
    ta = [p.text.strip() for p in doc_a.paragraphs]
    tb = [p.text.strip() for p in doc_b.paragraphs]
    paras_a = list(doc_a.paragraphs)
    paras_b = list(doc_b.paragraphs)

    sm = difflib.SequenceMatcher(None, ta, tb, autojunk=False)
    ops = sm.get_opcodes()
    insert_cursor: dict[int, Any] = {}

    def insert_after(anchor: int, new_el) -> None:
        if anchor < 0:
            if paras_a:
                paras_a[0]._p.addprevious(new_el)
            else:
                doc_a.element.body.append(new_el)
            insert_cursor[anchor] = new_el
            return
        base = insert_cursor.get(anchor, paras_a[anchor]._p)
        base.addnext(new_el)
        insert_cursor[anchor] = new_el

    for tag, i1, i2, j1, j2 in ops:
        if tag == "equal":
            continue
        pairs = min(i2 - i1, j2 - j1) if tag == "replace" else 0
        for k in range(pairs):
            ia, ib = i1 + k, j1 + k
            old, new = ta[ia], tb[ib]
            if old == new:
                continue
            if not old and new:
                new_el = _new_inserted_para(paras_b[ib], new)
                insert_after(ia, new_el)
                _mark_para(paras_a[ia], "w:del")
            else:
                _tracked_replace(paras_a[ia], old, new)
        for ia in range(i1 + pairs, i2):
            if ta[ia]:
                _tracked_replace(paras_a[ia], ta[ia], "")
            _mark_para(paras_a[ia], "w:del")
        anchor = i1 + pairs - 1 if (i1 + pairs - 1) >= 0 else -1
        if i2 > i1 and pairs:
            anchor = i2 - 1
        for ib in range(j1 + pairs, j2):
            new_el = _new_inserted_para(paras_b[ib], tb[ib])
            insert_after(anchor, new_el)

    doc_a.save(str(dest))

    # verifikasi accept all
    sim = docx.Document(str(dest))
    body = sim.element.body
    for d in list(body.iter(qn("w:del"))):
        parent = d.getparent()
        if parent is not None and parent.tag == qn("w:rPr"):
            p = parent
            while p is not None and p.tag != qn("w:p"):
                p = p.getparent()
            if p is not None and p.getparent() is not None:
                p.getparent().remove(p)
        elif parent is not None:
            parent.remove(d)
    for ins in list(body.iter(qn("w:ins"))):
        parent = ins.getparent()
        if parent is not None and parent.tag == qn("w:rPr"):
            parent.remove(ins)
        elif parent is not None:
            idx = list(parent).index(ins)
            for child in list(ins):
                parent.insert(idx, child)
                idx += 1
            parent.remove(ins)
    accepted = [p.text.strip() for p in sim.paragraphs]
    return {
        "tracked": _tracked_counts(dest),
        "accept_semua_sama_dengan_b": accepted == tb,
        "jumlah_paragraf_accept": len(accepted),
        "target_paragraf_b": len(tb),
    }


# ---------------------------------------------------------------------- main
def jalankan(
    path_a: Path,
    path_b: Path,
    out_dir: Path,
    *,
    judul: str = "MATRIKS PENYANDINGAN RANCANGAN PERATURAN",
    label_a: str = "Versi A",
    label_b: str = "Versi B",
    max_items: int = 10000,
) -> dict[str, Any]:
    path_a, path_b, out_dir = Path(path_a), Path(path_b), Path(out_dir)
    da = _parse_docx(path_a, "A")
    db = _parse_docx(path_b, "B")
    out_dir.mkdir(parents=True, exist_ok=True)

    det_a = detail_paragraf(da, teks_maks=None)
    det_b = detail_paragraf(db, teks_maks=None)
    ta = [p["teks"] for p in det_a]
    tb = [p["teks"] for p in det_b]
    items = _gabung_penghapusan_kosong(susun_items(ta, tb, det_a, det_b))
    if len(items) > max_items:
        items_lap = items[:max_items]
    else:
        items_lap = items

    meta = {
        "a": {
            "path": str(path_a),
            "name": path_a.name,
            "size": path_a.stat().st_size,
            "sha256": sha256_file(path_a),
            "paragraphs": len(ta),
            "tables": len(da.tables),
            "sections": len(da.sections),
            "core": _core_props(da),
            "tracked": _tracked_counts(path_a),
        },
        "b": {
            "path": str(path_b),
            "name": path_b.name,
            "size": path_b.stat().st_size,
            "sha256": sha256_file(path_b),
            "paragraphs": len(tb),
            "tables": len(db.tables),
            "sections": len(db.sections),
            "core": _core_props(db),
            "tracked": _tracked_counts(path_b),
        },
    }
    per_jenis: dict[str, int] = {}
    for it in items_lap:
        per_jenis[it["jenis"]] = per_jenis.get(it["jenis"], 0) + 1
    ringkasan = {
        "dibuat": datetime.now().isoformat(timespec="seconds"),
        "paragraf_a": len(ta),
        "paragraf_b": len(tb),
        "jumlah_item": len(items),
        "per_jenis": per_jenis,
    }
    part_diffs = _part_diffs(path_a, path_b)
    full_json = {
        "dibuat": ringkasan["dibuat"],
        "judul": judul,
        "label_a": label_a,
        "label_b": label_b,
        "meta": meta,
        "ringkasan": ringkasan,
        "part_diffs": part_diffs,
        "items": items,
    }
    json_path = out_dir / "docx_diff_full.json"
    json_path.write_text(json.dumps(full_json, ensure_ascii=False, indent=2), encoding="utf-8")
    laporan_md = _tulis_laporan_md(out_dir, meta, items_lap, ringkasan, part_diffs)
    rows = _matrix_rows(items_lap)
    matriks_md, matriks_docx = _tulis_matriks(out_dir, judul, label_a, label_b, rows)

    merged = out_dir / "merged_clean.docx"
    shutil.copyfile(path_b, merged)

    redline = out_dir / "redline_tracked_changes.docx"
    redline_info = buat_redline(path_a, path_b, redline)

    verifikasi = {
        "merged_sha256": sha256_file(merged),
        "merged_sama_dengan_b": sha256_file(merged) == meta["b"]["sha256"],
        "redline": redline_info,
        "zip_test_redline": zipfile.ZipFile(redline).testzip() is None,
        "zip_test_matriks": zipfile.ZipFile(matriks_docx).testzip() is None,
    }
    verifikasi_path = out_dir / "verifikasi.json"
    verifikasi_path.write_text(
        json.dumps(verifikasi, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return {
        "out_dir": str(out_dir),
        "jumlah_item": len(items),
        "per_jenis": per_jenis,
        "files": {
            "json": str(json_path),
            "laporan_md": str(laporan_md),
            "matriks_md": str(matriks_md),
            "matriks_docx": str(matriks_docx),
            "merged_clean": str(merged),
            "redline": str(redline),
            "verifikasi": str(verifikasi_path),
        },
        "verifikasi": verifikasi,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path_a", help="Berkas DOCX acuan (Ketentuan Semula)")
    parser.add_argument("path_b", help="Berkas DOCX pembanding (Ketentuan Menjadi)")
    parser.add_argument(
        "--out",
        default=None,
        help="Direktori keluaran (default: storage/reports/docx_diff_harness/<slug>)",
    )
    parser.add_argument("--judul", default="MATRIKS PENYANDINGAN RANCANGAN PERATURAN")
    parser.add_argument("--label-a", default="Versi A")
    parser.add_argument("--label-b", default="Versi B")
    parser.add_argument("--max-items", type=int, default=10000)
    args = parser.parse_args(argv)

    path_a, path_b = Path(args.path_a), Path(args.path_b)
    if args.out:
        out_dir = Path(args.out)
    else:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        slug = f"{path_a.stem[:30]}__{path_b.stem[:30]}".replace(" ", "_")
        out_dir = REPO_ROOT / "storage" / "reports" / "docx_diff_harness" / f"{slug}-{stamp}"
    hasil = jalankan(
        path_a,
        path_b,
        out_dir,
        judul=args.judul,
        label_a=args.label_a,
        label_b=args.label_b,
        max_items=args.max_items,
    )
    print(json.dumps(hasil, ensure_ascii=False, indent=2))
    ok = hasil["verifikasi"]["merged_sama_dengan_b"] and hasil["verifikasi"]["redline"][
        "accept_semua_sama_dengan_b"
    ]
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
