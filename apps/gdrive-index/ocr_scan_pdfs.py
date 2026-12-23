#!/usr/bin/env python3
"""Batch OCR idempoten untuk PDF hasil pindai di indeks Google Drive.

Memeriksa tiap halaman PDF di ``storage/admin_data/gdrive_index/files/``:
- Jika teks digital PyMuPDF mencukupi (>= ``min_digital_chars``), pakai teks digital.
- Jika halaman berupa gambar pindai, jalankan OCR lokal (Tesseract ``ind+eng``
  atau DocTR lokal) dan simpan hasil seluruh halaman ke
  ``storage/admin_data/gdrive_index/ocr_text/<file_id>.json``.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Any

import fitz

APP_DIR = Path(__file__).resolve().parent
MCP_ROOT = next(
    (p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()),
    APP_DIR.parents[1],
)
if str(MCP_ROOT) not in sys.path:
    sys.path.insert(0, str(MCP_ROOT))

from shared import ocr_worker  # noqa: E402
STORAGE_DIR = Path(os.getenv("MCP_STORAGE_DIR", MCP_ROOT / "storage"))
GDRIVE_CACHE_DIR = STORAGE_DIR / "admin_data" / "gdrive_index"
FILES_DIR = GDRIVE_CACHE_DIR / "files"
OCR_TEXT_DIR = GDRIVE_CACHE_DIR / "ocr_text"

DEFAULT_MIN_DIGITAL_CHARS = 50
DEFAULT_DPI = 150
DEFAULT_LANG = "ind+eng"

_TRUNCATED_TENTANG_RE = re.compile(
    r"(?im)^\s*TENTANG\s*\n\s*(?:MENTERI\s+DALAM\s+NEGERI\s*,|DENGAN\s+RAHMAT|Menimbang\b|Mengingat\b)",
)


def has_truncated_tentang_header(text: str) -> bool:
    """Deteksi anomali baris judul setelah TENTANG yang terlewat oleh detektor OCR."""
    return bool(_TRUNCATED_TENTANG_RE.search(text or ""))


def compute_sha256(path: Path) -> str:
    """Hitung hash SHA-256 berkas secara streaming."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_digital_text_sufficient(text: str, min_chars: int = DEFAULT_MIN_DIGITAL_CHARS) -> bool:
    """Tentukan apakah teks digital halaman sudah memadai tanpa OCR."""
    return len((text or "").strip()) >= min_chars


def _ocr_image_tesseract(image_path: Path, lang: str = DEFAULT_LANG) -> str:
    """Jalankan Tesseract OCR pada berkas gambar tanpa shell."""
    proc = subprocess.run(
        ["tesseract", str(image_path), "stdout", "-l", lang, "--psm", "6"],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"tesseract gagal (exit={proc.returncode}): {proc.stderr.strip()}")
    return proc.stdout.strip()


def _ocr_page_pixmap(
    pdf_path: Path,
    page_index: int,
    dpi: int,
    engine: str,
    lang: str,
    doctr_predictor: Any = None,
) -> str:
    """Render satu halaman PDF menjadi gambar sementara lalu jalankan OCR."""
    with fitz.open(pdf_path) as doc:
        pix = doc[page_index].get_pixmap(dpi=dpi)
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            tmp_path = Path(tmp.name)
        try:
            pix.save(str(tmp_path))
            if engine == "oar":
                payload = ocr_worker.run_oar_worker_image(str(tmp_path), mode="text")
                return str(payload.get("text", "")).strip()
            if engine == "doctr":
                from doctr.io import DocumentFile  # noqa: PLC0415

                doc_img = DocumentFile.from_images(str(tmp_path))
                result = doctr_predictor(doc_img)
                return result.render().strip()
            return _ocr_image_tesseract(tmp_path, lang=lang)
        finally:
            tmp_path.unlink(missing_ok=True)


def extract_pdf_pages(
    pdf_path: Path,
    *,
    min_digital_chars: int = DEFAULT_MIN_DIGITAL_CHARS,
    dpi: int = DEFAULT_DPI,
    engine: str = "oar",
    lang: str = DEFAULT_LANG,
    workers: int = 1,
    doctr_predictor: Any = None,
) -> list[dict[str, Any]]:
    """Ekstrak teks seluruh halaman PDF (digital + OCR untuk halaman scan)."""
    pages: list[dict[str, Any]] = []
    scan_indices: list[int] = []

    with fitz.open(pdf_path) as doc:
        for idx, page in enumerate(doc):
            digital_text = page.get_text("text").strip()
            if is_digital_text_sufficient(digital_text, min_digital_chars):
                pages.append({"page": idx + 1, "source": "digital", "text": digital_text})
            else:
                pages.append({"page": idx + 1, "source": "ocr", "text": ""})
                scan_indices.append(idx)

    if not scan_indices:
        return pages

    def _run_one_with_engine(idx: int, active_engine: str) -> tuple[int, str]:
        text = _ocr_page_pixmap(
            pdf_path,
            idx,
            dpi=dpi,
            engine=active_engine,
            lang=lang,
            doctr_predictor=doctr_predictor,
        )
        return idx, text

    effective_engine = engine
    if effective_engine == "oar" and not ocr_worker.is_oar_worker_available():
        effective_engine = "tesseract"

    if effective_engine in ("oar", "doctr") or workers <= 1:
        for idx in scan_indices:
            _, text = _run_one_with_engine(idx, effective_engine)
            pages[idx]["text"] = text
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for idx, text in pool.map(lambda i: _run_one_with_engine(i, effective_engine), scan_indices):
                pages[idx]["text"] = text

    # Guard 363-C: bila halaman 1 via oar-ocr melewatkan baris judul TENTANG, fallback ke tesseract
    if effective_engine == "oar" and 0 in scan_indices and has_truncated_tentang_header(pages[0]["text"]):
        try:
            _, fb_text = _run_one_with_engine(0, "tesseract")
            if fb_text and not has_truncated_tentang_header(fb_text):
                pages[0]["text"] = fb_text
                pages[0]["fallback_engine"] = "tesseract"
        except Exception:
            pass

    return pages


def _load_existing_sha256(out_path: Path) -> str | None:
    if not out_path.is_file():
        return None
    try:
        data = json.loads(out_path.read_text(encoding="utf-8"))
        return data.get("sha256")
    except Exception:
        return None


def _write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp_path, path)


def process_directory(
    files_dir: Path = FILES_DIR,
    output_dir: Path = OCR_TEXT_DIR,
    *,
    file_id: str | None = None,
    force: bool = False,
    limit: int | None = None,
    min_digital_chars: int = DEFAULT_MIN_DIGITAL_CHARS,
    dpi: int = DEFAULT_DPI,
    engine: str = "oar",
    lang: str = DEFAULT_LANG,
    workers: int = 1,
) -> dict[str, Any]:
    """Proses seluruh PDF di ``files_dir`` menjadi JSON teks per halaman."""
    if not files_dir.is_dir():
        return {
            "success": False,
            "error": f"Direktori PDF tidak ditemukan: {files_dir}",
            "processed": 0,
            "skipped": 0,
            "failed": 0,
        }

    if file_id:
        candidates = [files_dir / f"{file_id}.pdf"]
        candidates = [p for p in candidates if p.is_file()]
    else:
        candidates = sorted(files_dir.glob("*.pdf"))

    if limit is not None and limit > 0:
        candidates = candidates[:limit]

    doctr_predictor = None
    if engine == "doctr" and candidates:
        from doctr.models import ocr_predictor  # noqa: PLC0415

        doctr_predictor = ocr_predictor(pretrained=True)

    processed = 0
    skipped = 0
    failed = 0
    ocr_pages_total = 0
    errors: list[dict[str, str]] = []

    for pdf_path in candidates:
        fid = pdf_path.stem
        out_path = output_dir / f"{fid}.json"
        sha256 = compute_sha256(pdf_path)

        if not force and _load_existing_sha256(out_path) == sha256:
            skipped += 1
            continue

        try:
            pages = extract_pdf_pages(
                pdf_path,
                min_digital_chars=min_digital_chars,
                dpi=dpi,
                engine=engine,
                lang=lang,
                workers=workers,
                doctr_predictor=doctr_predictor,
            )
            ocr_count = sum(1 for p in pages if p["source"] == "ocr")
            ocr_pages_total += ocr_count
            record = {
                "schema_version": 1,
                "file_id": fid,
                "sha256": sha256,
                "page_count": len(pages),
                "ocr_page_count": ocr_count,
                "engine": engine,
                "updated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
                "pages": pages,
            }
            _write_json_atomic(out_path, record)
            processed += 1
            print(f"[ok] {fid}: {len(pages)} hal ({ocr_count} OCR)", flush=True)
        except Exception as exc:  # noqa: BLE001
            failed += 1
            errors.append({"file_id": fid, "error": str(exc)})
            print(f"[err] {fid}: {exc}", file=sys.stderr, flush=True)

    return {
        "success": failed == 0,
        "total_candidates": len(candidates),
        "processed": processed,
        "skipped": skipped,
        "failed": failed,
        "ocr_pages_total": ocr_pages_total,
        "output_dir": str(output_dir),
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Batch OCR idempoten untuk PDF scan di cache GDrive."
    )
    parser.add_argument("--file-id", default=None, help="Proses satu file_id tertentu.")
    parser.add_argument("--force", action="store_true", help="Paksa OCR ulang meski hash sama.")
    parser.add_argument("--limit", type=int, default=None, help="Batasi jumlah PDF.")
    parser.add_argument("--dpi", type=int, default=DEFAULT_DPI)
    parser.add_argument("--engine", choices=("oar", "tesseract", "doctr"), default="oar")
    parser.add_argument("--lang", default=DEFAULT_LANG)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--min-digital-chars", type=int, default=DEFAULT_MIN_DIGITAL_CHARS)
    parser.add_argument("--json", action="store_true", help="Cetak ringkasan JSON.")
    args = parser.parse_args(argv)

    summary = process_directory(
        file_id=args.file_id,
        force=args.force,
        limit=args.limit,
        min_digital_chars=args.min_digital_chars,
        dpi=args.dpi,
        engine=args.engine,
        lang=args.lang,
        workers=args.workers,
    )
    if args.json:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        print(
            f"[summary] total={summary['total_candidates']} "
            f"processed={summary['processed']} skipped={summary['skipped']} "
            f"failed={summary['failed']} ocr_pages={summary['ocr_pages_total']}",
            flush=True,
        )
    return 0 if summary["success"] else 1


if __name__ == "__main__":
    sys.exit(main())
