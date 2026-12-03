#!/usr/bin/env python3
"""Ekstrak bahan rapat (PDF/DOCX/PPTX/TXT) menjadi teks yang dapat diaudit.

PDF dengan teks native minim otomatis di-OCR. Semua keluaran ditulis ke folder
--out, disertai manifest.json berisi metode ekstraksi per berkas.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

SUPPORTED = {".pdf", ".docx", ".pptx", ".txt", ".md"}
NATIVE_MIN_CHARS = 100


def ocr_page(page, dpi: int, workdir: Path, idx: int) -> str:
    png = workdir / f"_ocr_{idx}.png"
    page.get_pixmap(dpi=dpi).save(png)
    try:
        return subprocess.run(
            ["tesseract", str(png), "stdout", "-l", "ind", "--psm", "3"],
            capture_output=True, text=True, check=False,
        ).stdout.strip()
    finally:
        png.unlink(missing_ok=True)


def extract_pdf(path: Path, out_dir: Path, dpi: int, no_ocr: bool) -> dict:
    import fitz

    doc = fitz.open(path)
    parts, methods = [], []
    for i, page in enumerate(doc, 1):
        native = page.get_text().strip()
        method = "native"
        text = native
        if len(native) < NATIVE_MIN_CHARS and not no_ocr:
            ocr = ocr_page(page, dpi, out_dir, i)
            if len(ocr) > len(native):
                text, method = ocr, "ocr"
        methods.append(method)
        parts.append(f"===== HAL {i} ({method}) =====\n{text}")
    out = out_dir / f"{path.stem}.txt"
    out.write_text("\n\n".join(parts), encoding="utf-8")
    return {"pages": doc.page_count, "method": sorted(set(methods)), "output": out.name}


def extract_docx(path: Path, out_dir: Path) -> dict:
    from docx import Document

    doc = Document(path)
    lines = [p.text for p in doc.paragraphs if p.text.strip()]
    for t_idx, table in enumerate(doc.tables, 1):
        lines.append(f"\n[TABLE {t_idx}]")
        for row in table.rows:
            lines.append(" | ".join(c.text.strip().replace("\n", " ") for c in row.cells))
    out = out_dir / f"{path.stem}.txt"
    out.write_text("\n".join(lines), encoding="utf-8")
    return {"paragraphs": len(doc.paragraphs), "tables": len(doc.tables), "output": out.name}


def extract_pptx(path: Path, out_dir: Path) -> dict:
    from pptx import Presentation

    prs = Presentation(path)
    parts = []
    for i, slide in enumerate(prs.slides, 1):
        lines = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    line = "".join(r.text for r in para.runs).strip()
                    if line:
                        lines.append(line)
            if shape.has_table:
                for row in shape.table.rows:
                    lines.append(" | ".join(c.text.strip().replace("\n", " ") for c in row.cells))
        parts.append(f"===== SLIDE {i} =====\n" + "\n".join(lines))
    out = out_dir / f"{path.stem}.txt"
    out.write_text("\n\n".join(parts), encoding="utf-8")
    return {"slides": len(prs.slides), "output": out.name}


def extract_text(path: Path, out_dir: Path) -> dict:
    out = out_dir / f"{path.stem}.txt"
    shutil.copyfile(path, out)
    return {"output": out.name}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", help="Folder bahan rapat")
    ap.add_argument("--out", required=True, help="Folder keluaran teks")
    ap.add_argument("--dpi", type=int, default=300, help="DPI OCR (default 300)")
    ap.add_argument("--no-ocr", action="store_true", help="Jangan OCR PDF")
    args = ap.parse_args()

    src = Path(args.folder).expanduser()
    if not src.is_dir():
        print(f"❌ Folder tidak ditemukan: {src}", file=sys.stderr)
        return 1
    out_dir = Path(args.out).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)

    entries = []
    for path in sorted(src.iterdir()):
        if not path.is_file() or path.suffix.lower() not in SUPPORTED:
            continue
        try:
            if path.suffix.lower() == ".pdf":
                meta = extract_pdf(path, out_dir, args.dpi, args.no_ocr)
            elif path.suffix.lower() == ".docx":
                meta = extract_docx(path, out_dir)
            elif path.suffix.lower() == ".pptx":
                meta = extract_pptx(path, out_dir)
            else:
                meta = extract_text(path, out_dir)
            entries.append({"file": path.name, "type": path.suffix.lower().lstrip("."), **meta})
            print(f"✅ {path.name} → {meta['output']}")
        except Exception as exc:  # noqa: BLE001
            entries.append({"file": path.name, "error": str(exc)})
            print(f"❌ {path.name}: {exc}", file=sys.stderr)

    manifest = out_dir / "manifest.json"
    manifest.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nManifest: {manifest} | berkas: {len(entries)}")
    return 0 if all("error" not in e for e in entries) else 1


if __name__ == "__main__":
    raise SystemExit(main())
