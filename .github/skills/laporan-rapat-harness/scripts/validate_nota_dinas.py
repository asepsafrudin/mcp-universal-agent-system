#!/usr/bin/env python3
"""Validasi Nota Dinas laporan terhadap format acuan.

Memeriksa ukuran halaman, tabel identitas, font, teks tebal, placeholder,
dan blok tanda tangan. Bila PDF diberikan, memeriksa halaman terakhir tidak kosong.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from docx import Document
from docx.shared import Emu

A4_W, A4_H = 7560310, 10692130
TOLERANCE = 30000
LABELS = ["Kepada", "Dari", "Tembusan", "Nomor", "Tanggal", "Sifat", "Lampiran", "Hal"]
PLACEHOLDERS = ["TODO", "TBD", "XXX", "Lorem ipsum"]
DOTS_ASCII = "..."
ALLOWED_COURIER = {(3, 2), (4, 2)}


def effective_font(run, paragraph) -> str | None:
    if run.font.name:
        return run.font.name
    try:
        return paragraph.style.font.name
    except Exception:  # noqa: BLE001
        return None


def validate_docx(path: Path, pdf: Path | None = None) -> tuple[list[str], list[str], dict]:
    errors: list[str] = []
    warnings: list[str] = []
    info: dict = {}

    doc = Document(path)
    section = doc.sections[0]
    w, h = Emu(int(section.page_width)).emu, Emu(int(section.page_height)).emu
    info["page_emu"] = [w, h]
    if abs(w - A4_W) > TOLERANCE or abs(h - A4_H) > TOLERANCE:
        errors.append(f"HALAMAN: ukuran {w}×{h} bukan A4")

    if len(doc.tables) != 1:
        errors.append(f"TABEL_JUMLAH: {len(doc.tables)} tabel (harus 1)")
    else:
        table = doc.tables[0]
        if len(table.rows) != 8 or len(table.columns) != 3:
            errors.append(f"TABEL_BARIS: {len(table.rows)}×{len(table.columns)} (harus 8×3)")
        for i, label in enumerate(LABELS):
            got = table.cell(i, 0).text.strip()
            if got != label:
                errors.append(f"TABEL_LABEL: baris {i + 1} = {got!r} (harus {label!r})")

    bold = bad_fonts = 0
    for p in doc.paragraphs:
        for r in p.runs:
            if r.bold:
                bold += 1
            if effective_font(r, p) not in {"Arial", "Courier New"}:
                bad_fonts += 1
    if bold:
        errors.append(f"FONT_BOLD: {bold} run tebal")
    if bad_fonts:
        errors.append(f"FONT: {bad_fonts} run bukan Arial")

    texts = [p.text for p in doc.paragraphs]
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                texts.append(cell.text)
    full = "\n".join(texts)

    for token in PLACEHOLDERS:
        if token in full:
            errors.append(f"PLACEHOLDER: {token}")
    if DOTS_ASCII in full:
        errors.append("ELIPSIS: ditemukan '...' ASCII; gunakan '…' (U+2026)")

    if not any("NIP" in t for t in texts):
        errors.append("TTD: baris NIP tidak ditemukan")
    if not any(t.strip().endswith(",") and ("Ahli" in t or "Analis" in t) for t in texts):
        warnings.append("TTD: baris jabatan penanda tangan tidak terdeteksi")

    if pdf is not None:
        if not pdf.is_file():
            errors.append(f"PDF: tidak ditemukan {pdf}")
        else:
            try:
                import fitz
                d = fitz.open(pdf)
                last = d[-1].get_text().strip()
                info["pdf_pages"] = d.page_count
                info["last_page_chars"] = len(last)
                if not last:
                    errors.append("PDF: halaman terakhir kosong")
            except Exception as exc:  # noqa: BLE001
                errors.append(f"PDF: gagal dibaca ({exc})")
    return errors, warnings, info


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--docx", required=True)
    ap.add_argument("--pdf")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    path = Path(args.docx)
    if not path.is_file():
        print(f"❌ DOCX tidak ditemukan: {path}", file=sys.stderr)
        return 1

    errors, warnings, info = validate_docx(path, Path(args.pdf) if args.pdf else None)
    if args.json:
        print(json.dumps({"docx": str(path), **info, "errors": errors,
                          "warnings": warnings}, ensure_ascii=False, indent=2))
    else:
        if info.get("pdf_pages"):
            print(f"ℹ️  PDF: {info['pdf_pages']} halaman, karakter akhir "
                  f"{info.get('last_page_chars')}")
        for e in errors:
            print(f"❌ {e}")
        for wmsg in warnings:
            print(f"⚠️  {wmsg}")
        if not errors:
            print("✅ Valid: tidak ada temuan.")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
