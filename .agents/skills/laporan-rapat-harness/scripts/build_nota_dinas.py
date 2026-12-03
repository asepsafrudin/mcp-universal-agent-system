#!/usr/bin/env python3
"""Bangun Nota Dinas laporan dari spesifikasi JSON dengan mengkloning template DOCX.

Format, numbering, tabel identitas, dan blok tanda tangan dipertahankan dari template;
isi diganti dari spesifikasi. Lihat references/format-nota-dinas.md.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

DEFAULT_TEMPLATES = [
    Path("storage/templates/naskah_dinas/nota_dinas/contoh-format-laporan.docx"),
    Path("/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/Desember/kegiatan LSDP/"
         "contoh format laporan kegiatan.docx"),
]
REQUIRED_IDENTITAS = ["kepada", "dari", "tembusan", "nomor", "tanggal",
                      "sifat", "lampiran", "hal"]
DOTS = "…" * 14


class SpecError(ValueError):
    """Spesifikasi tidak lengkap atau tidak sesuai kontrak."""


def validate_spec(spec: dict) -> None:
    for key in ("identitas", "pembuka", "blok", "penutup", "penandatangan"):
        if key not in spec:
            raise SpecError(f"field wajib tidak ada: {key}")
    for key in REQUIRED_IDENTITAS:
        if key not in spec["identitas"]:
            raise SpecError(f"identitas.{key} wajib diisi")
    if not isinstance(spec["blok"], list) or not spec["blok"]:
        raise SpecError("blok harus berupa daftar tidak kosong")
    for i, b in enumerate(spec["blok"], 1):
        if b.get("tipe") not in {"butir", "huruf", "sub", "paragraf", "kosong"}:
            raise SpecError(f"blok ke-{i}: tipe tidak dikenal: {b.get('tipe')}")
        if b.get("tipe") != "kosong" and not str(b.get("teks", "")).strip():
            raise SpecError(f"blok ke-{i}: teks kosong")
    for key in ("jabatan", "nama", "pangkat", "nip"):
        if not str(spec["penandatangan"].get(key, "")).strip():
            raise SpecError(f"penandatangan.{key} wajib diisi")


def resolve_template(spec: dict, cli_template: str | None) -> Path:
    candidates = []
    if cli_template:
        candidates.append(Path(cli_template).expanduser())
    if spec.get("template"):
        candidates.append(Path(spec["template"]).expanduser())
    if os.environ.get("LAPORAN_TEMPLATE"):
        candidates.append(Path(os.environ["LAPORAN_TEMPLATE"]).expanduser())
    candidates.extend(DEFAULT_TEMPLATES)
    for path in candidates:
        if path.is_file():
            return path
    raise SpecError(
        "Template Nota Dinas tidak ditemukan. Berikan --template atau isi spec.template."
    )


def find_prototypes(doc: Document) -> dict:
    paras = list(doc.paragraphs)
    by_text = {}

    def first(pred):
        for p in paras:
            if pred(p):
                return p._p
        return None

    by_text["title"] = first(lambda p: p.text.strip() == "NOTA DINAS")
    by_text["opening"] = first(lambda p: p.text.strip().startswith("Menindaklanjuti"))
    by_text["closing"] = first(lambda p: p.text.strip().startswith("Demikian"))
    by_text["signer"] = first(lambda p: p.text.strip().startswith("Analis Hukum"))
    by_text["name"] = first(lambda p: p.text.strip().startswith("Lady Diana"))
    by_text["rank"] = first(lambda p: p.text.strip().startswith("Pembina"))
    by_text["nip"] = first(lambda p: p.text.strip().startswith("NIP"))

    def by_num(num_id):
        return first(lambda p: p._p.pPr is not None
                     and p._p.pPr.numPr is not None
                     and p._p.pPr.numPr.numId is not None
                     and p._p.pPr.numPr.numId.val == num_id)

    by_text["decimal"] = by_num(26)
    by_text["letter"] = by_num(30)
    by_text["paren"] = by_num(33)
    by_text["table"] = doc.tables[0]._tbl if doc.tables else None

    empty_el = None
    children = list(doc.element.body.iterchildren())
    for i, child in enumerate(children):
        if child is by_text["table"] and i + 1 < len(children):
            nxt = children[i + 1]
            if nxt.tag == qn("w:p"):
                empty_el = nxt
            break
    by_text["empty"] = empty_el if empty_el is not None else first(lambda p: not p.text.strip())

    missing = [k for k, v in by_text.items() if v is None]
    if missing:
        raise SpecError(
            "Template tidak memuat penanda yang dibutuhkan: " + ", ".join(missing)
            + ". Gunakan template Nota Dinas ringkas yang sesuai."
        )
    return by_text


def set_text(p_el, text: str) -> None:
    runs = p_el.findall(qn("w:r"))
    if not runs:
        raise SpecError("paragraf template tidak memiliki run teks")
    for r in runs[1:]:
        p_el.remove(r)
    first = runs[0]
    for t in first.findall(qn("w:t")):
        first.remove(t)
    t = first.makeelement(qn("w:t"), {})
    t.text = text
    t.set(qn("xml:space"), "preserve")
    first.append(t)


def set_cell(doc: Document, row: int, col: int, text: str) -> None:
    cell = doc.tables[0].cell(row, col)
    p = cell.paragraphs[0]
    if p.runs:
        p.runs[0].text = text
        for r in p.runs[1:]:
            r.text = ""
    else:
        p.add_run(text)
    for r in p.runs:
        if r.font.name is None:
            r.font.name = "Arial"


def restart_sub_numbering(doc: Document) -> None:
    numbering = doc.part.numbering_part.element
    groups, current = [], []
    for p in doc.paragraphs:
        pr = p._p.pPr
        is_sub = (pr is not None and pr.numPr is not None and pr.numPr.numId is not None
                  and pr.numPr.numId.val == 33)
        if is_sub:
            current.append(p)
        elif current:
            groups.append(current)
            current = []
    if current:
        groups.append(current)

    for idx, group in enumerate(groups):
        new_id = 40 + idx
        num = OxmlElement("w:num")
        num.set(qn("w:numId"), str(new_id))
        ab = OxmlElement("w:abstractNumId")
        ab.set(qn("w:val"), "22")
        num.append(ab)
        ov = OxmlElement("w:lvlOverride")
        ov.set(qn("w:ilvl"), "0")
        so = OxmlElement("w:startOverride")
        so.set(qn("w:val"), "1")
        ov.append(so)
        num.append(ov)
        numbering.append(num)
        for p in group:
            p._p.pPr.numPr.numId.val = new_id


def build(spec: dict, template: Path, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(template, out)
    doc = Document(out)
    proto = find_prototypes(doc)
    body = doc.element.body
    sectPr = body.find(qn("w:sectPr"))
    tbl = proto["table"]

    for child in list(body.iterchildren()):
        if child is not sectPr:
            body.remove(child)

    def add(key: str, text: str | None = None):
        el = copy.deepcopy(proto[key])
        if text is not None:
            set_text(el, text)
        sectPr.addprevious(el)
        return el

    for _ in range(5):
        add("empty")

    add("title")
    sectPr.addprevious(copy.deepcopy(tbl))

    add("empty")
    add("opening", spec["pembuka"])

    mapping = {"butir": "decimal", "huruf": "letter", "sub": "paren",
               "paragraf": "opening", "kosong": "empty"}
    for b in spec["blok"]:
        key = mapping[b["tipe"]]
        add(key, None if b["tipe"] == "kosong" else str(b["teks"]))

    for _ in range(2):
        add("empty")
    add("closing", spec["penutup"])
    for _ in range(2):
        add("empty")

    ttd = spec["penandatangan"]
    add("signer", ttd["jabatan"] + ",")
    for _ in range(3):
        add("empty")
    add("name", ttd["nama"])
    add("rank", ttd["pangkat"])
    add("nip", ttd["nip"])

    ident = spec["identitas"]
    values = [ident["kepada"], ident["dari"], ident["tembusan"], ident["nomor"],
              ident["tanggal"], ident["sifat"], ident["lampiran"], ident["hal"]]
    for row, value in enumerate(values):
        set_cell(doc, row, 2, value)

    restart_sub_numbering(doc)
    doc.core_properties.title = spec.get("judul") or ident["hal"]
    doc.save(out)


def convert_pdf(docx: Path) -> Path | None:
    try:
        subprocess.run(
            ["soffice", "--headless", "--convert-to", "pdf", str(docx),
             "--outdir", str(docx.parent)],
            capture_output=True, text=True, check=True, timeout=180,
        )
    except Exception:  # noqa: BLE001
        return None
    pdf = docx.with_suffix(".pdf")
    return pdf if pdf.is_file() else None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--template")
    ap.add_argument("--pdf", action="store_true")
    args = ap.parse_args()

    try:
        spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        validate_spec(spec)
        template = resolve_template(spec, args.template)
        out = Path(args.out).expanduser()
        build(spec, template, out)
    except (SpecError, json.JSONDecodeError) as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1

    print(f"✅ DOCX: {out}")
    print(f"   template: {template}")
    if args.pdf:
        pdf = convert_pdf(out)
        if pdf:
            print(f"📄 PDF: {pdf}")
        else:
            print("⚠️  PDF tidak dihasilkan (LibreOffice tidak tersedia/gagal)")
    print(f"   blok: {len(spec['blok'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
