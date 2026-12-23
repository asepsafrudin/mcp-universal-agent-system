#!/usr/bin/env python3
"""Ekspor korpus OCR GDrive ke Markdown terstruktur & Matriks Tim/Jabatan Bangda.

Mengubah JSON hasil ``ocr_scan_pdfs.py`` (``storage/admin_data/gdrive_index/ocr_text/*.json``)
menjadi berkas Markdown siap-indeks di ``storage/datasets/produk_hukum_bangda/`` serta
menyusun laporan ``storage/reports/matriks_tim_jabatan_bangda.md`` yang memetakan
keterlibatan unit/jabatan Ditjen Bina Pembangunan Daerah di seluruh dokumen.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import sys
from typing import Any

APP_DIR = Path(__file__).resolve().parent
MCP_ROOT = next(
    (p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()),
    APP_DIR.parents[1],
)
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from search_index_text import DEFAULT_README, load_readme_metadata  # noqa: E402

STORAGE_DIR = Path(os.getenv("MCP_STORAGE_DIR", MCP_ROOT / "storage"))
OCR_TEXT_DIR = STORAGE_DIR / "admin_data" / "gdrive_index" / "ocr_text"
VERIFIED_DIR = STORAGE_DIR / "admin_data" / "gdrive_index" / "verified"
CORPUS_DIR = STORAGE_DIR / "datasets" / "produk_hukum_bangda"
MATRIX_REPORT_PATH = STORAGE_DIR / "reports" / "matriks_tim_jabatan_bangda.md"

BANGDA_ROLE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Dirjen Bina Pembangunan Daerah", re.compile(r"direktur\s+jenderal\s+bina\s+pembangunan\s+daerah", re.I)),
    ("Sesditjen Bina Pembangunan Daerah", re.compile(r"sekretaris\s+direktorat\s+jenderal\s+bina\s+pembangunan\s+daerah", re.I)),
    ("Direktur SUPD I", re.compile(r"direktur\s+sinkronisasi\s+urusan\s+pemerintahan\s+daerah\s+i\b", re.I)),
    ("Direktur SUPD II", re.compile(r"direktur\s+sinkronisasi\s+urusan\s+pemerintahan\s+daerah\s+ii\b", re.I)),
    ("Direktur SUPD III", re.compile(r"direktur\s+sinkronisasi\s+urusan\s+pemerintahan\s+daerah\s+iii\b", re.I)),
    ("Direktur SUPD IV", re.compile(r"direktur\s+sinkronisasi\s+urusan\s+pemerintahan\s+daerah\s+iv\b", re.I)),
    ("Direktur PEIPD", re.compile(r"direktur\s+perencanaan,\s+evaluasi\s+dan\s+informasi\s+pembangunan\s+daerah", re.I)),
    ("Ditjen Bina Bangda (umum)", re.compile(r"(?:ditjen|direktorat\s+jenderal)\s+bina\s+pembangunan\s+daerah", re.I)),
    ("Drs. Maddaremmeng, M.Si", re.compile(r"maddaremmeng", re.I)),
]

DOC_HEADER_RE = re.compile(
    r"(KEPUTUSAN\s+MENTERI[^\n]*|PERATURAN\s+MENTERI[^\n]*|SURAT\s+EDARAN[^\n]*|"
    r"INSTRUKSI\s+MENTERI[^\n]*|KEPUTUSAN\s+KUASA\s+PENGGUNA\s+ANGGARAN[^\n]*)",
    re.I,
)
NOMOR_RE = re.compile(r"NOMOR\s+([A-Z0-9./-]+(?:\s+TAHUN\s+\d{4})?)", re.I)


def _infer_doc_label(pages: list[dict[str, Any]], meta: dict[str, str], fid: str) -> str:
    if meta.get("title"):
        return meta["title"]
    if pages:
        first_text = pages[0].get("text", "")
        lines = [ln.strip() for ln in first_text.splitlines() if ln.strip()]
        if lines:
            return " ".join(lines[:4])[:140]
    return meta.get("filename") or fid


def _infer_doc_number(pages: list[dict[str, Any]]) -> str:
    if not pages:
        return "-"
    first_text = pages[0].get("text", "")
    match = NOMOR_RE.search(first_text)
    return match.group(1).strip() if match else "-"


def _detect_bangda_roles(pages: list[dict[str, Any]]) -> list[tuple[str, list[int]]]:
    found: list[tuple[str, list[int]]] = []
    for role_label, pattern in BANGDA_ROLE_PATTERNS:
        matched_pages = [
            p.get("page", 1)
            for p in pages
            if pattern.search(p.get("text", ""))
        ]
        if matched_pages:
            found.append((role_label, matched_pages))
    return found


def _load_verified_overrides(
    verified_dir: Path,
    fid: str,
    sha256: str,
) -> tuple[str, dict[str, str]]:
    """Muat teks terverifikasi dari verified/<file_id>.json dengan deteksi stale SHA-256."""
    vpath = verified_dir / f"{fid}.json"
    if not vpath.is_file():
        return "unverified", {}
    try:
        vdata = json.loads(vpath.read_text(encoding="utf-8"))
    except Exception:
        return "unverified", {}

    recorded_sha = str(vdata.get("source_sha256") or "")
    if sha256 and recorded_sha and recorded_sha != sha256:
        return "stale", {}

    overrides: dict[str, str] = {}
    for pg_key, entry in (vdata.get("pages") or {}).items():
        if isinstance(entry, dict) and "verified_text" in entry:
            overrides[str(pg_key)] = str(entry["verified_text"])

    status = str(vdata.get("status") or ("in_progress" if overrides else "unverified"))
    return status, overrides


def export_corpus(
    ocr_dir: Path = OCR_TEXT_DIR,
    corpus_dir: Path = CORPUS_DIR,
    matrix_path: Path = MATRIX_REPORT_PATH,
    readme_path: Path = DEFAULT_README,
    verified_dir: Path = VERIFIED_DIR,
) -> dict[str, Any]:
    """Ekspor seluruh JSON OCR menjadi Markdown dan buat Matriks Tim/Jabatan."""
    if not ocr_dir.is_dir():
        return {"success": False, "error": f"OCR dir tidak ditemukan: {ocr_dir}"}

    corpus_dir.mkdir(parents=True, exist_ok=True)
    matrix_path.parent.mkdir(parents=True, exist_ok=True)
    metadata = load_readme_metadata(readme_path)

    exported = 0
    verified_docs = 0
    stale_docs = 0
    matrix_rows: list[dict[str, Any]] = []

    for json_path in sorted(ocr_dir.glob("*.json")):
        data = json.loads(json_path.read_text(encoding="utf-8"))
        fid = data.get("file_id") or json_path.stem
        raw_pages = data.get("pages", [])
        sha256 = str(data.get("sha256") or "")
        verif_status, overrides = _load_verified_overrides(verified_dir, fid, sha256)
        if verif_status == "verified":
            verified_docs += 1
        elif verif_status == "stale":
            stale_docs += 1

        pages: list[dict[str, Any]] = []
        for page_obj in raw_pages:
            pg_num = page_obj.get("page", 1)
            src = str(page_obj.get("source", "unknown"))
            pg_key = str(pg_num)
            if pg_key in overrides:
                pages.append({
                    "page": pg_num,
                    "source": f"{src}-verified",
                    "text": overrides[pg_key],
                })
            else:
                pages.append(page_obj)

        meta = metadata.get(fid, {})
        filename = meta.get("filename") or f"{fid}.pdf"
        title = _infer_doc_label(pages, meta, fid)
        number = _infer_doc_number(pages)
        drive_url = meta.get("drive_url") or f"https://drive.google.com/file/d/{fid}/view"

        md_lines = [
            f"# {title}",
            "",
            f"- **File ID:** `{fid}`",
            f"- **Nama Berkas:** `{filename}`",
            f"- **Nomor (terdeteksi):** `{number}`",
            f"- **Status Verifikasi:** `{verif_status}`",
            f"- **Jumlah Halaman:** {len(pages)} ({data.get('ocr_page_count', 0)} OCR, engine `{data.get('engine', 'unknown')}`)",
            f"- **Tautan Google Drive:** {drive_url}",
            "",
        ]
        for page_obj in pages:
            pg = page_obj.get("page", 1)
            src = page_obj.get("source", "unknown")
            text = (page_obj.get("text") or "").strip()
            md_lines.extend([f"## Halaman {pg} ({src})", "", text, ""])

        out_md = corpus_dir / f"{fid}.md"
        out_md.write_text("\n".join(md_lines), encoding="utf-8")
        exported += 1

        roles = _detect_bangda_roles(pages)
        if roles:
            matrix_rows.append(
                {
                    "file_id": fid,
                    "filename": filename,
                    "number": number,
                    "title": title,
                    "drive_url": drive_url,
                    "verif_status": verif_status,
                    "roles": roles,
                }
            )

    now_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    matrix_lines = [
        "# Matriks Keterlibatan Unit & Jabatan Ditjen Bina Pembangunan Daerah",
        "",
        f"- **Dibuat:** {now_iso}",
        f"- **Sumber:** {exported} dokumen di `storage/admin_data/gdrive_index/ocr_text/`",
        f"- **Dokumen memuat peran/unit Bina Bangda:** {len(matrix_rows)}",
        "",
        "| No | Berkas / Judul | Nomor | Verifikasi | Peran / Jabatan Terdeteksi (Halaman) | Tautan |",
        "|---:|---|---|---|---|---|",
    ]
    for idx, row in enumerate(matrix_rows, start=1):
        role_str = "; ".join(
            f"**{label}** (hal {','.join(str(p) for p in pgs[:8])}{'...' if len(pgs) > 8 else ''})"
            for label, pgs in row["roles"]
        )
        safe_title = row["title"].replace("|", "/")[:110]
        safe_fn = row["filename"].replace("|", "/")
        matrix_lines.append(
            f"| {idx} | `{safe_fn}` — {safe_title} | `{row['number']}` | `{row['verif_status']}` | {role_str} | [Drive]({row['drive_url']}) |"
        )

    matrix_content = "\n".join(matrix_lines) + "\n"
    matrix_path.write_text(matrix_content, encoding="utf-8")
    (corpus_dir / "00_MATRIKS_TIM_JABATAN_BANGDA.md").write_text(matrix_content, encoding="utf-8")

    return {
        "success": True,
        "exported_docs": exported,
        "verified_docs": verified_docs,
        "stale_docs": stale_docs,
        "matrix_docs": len(matrix_rows),
        "corpus_dir": str(corpus_dir),
        "matrix_path": str(matrix_path),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Ekspor korpus OCR GDrive ke Markdown & Matriks Tim/Jabatan Bangda."
    )
    parser.add_argument("--json", action="store_true", help="Keluarkan ringkasan JSON.")
    args = parser.parse_args(argv)

    summary = export_corpus()
    if args.json:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        print(
            f"[export] docs={summary.get('exported_docs')} "
            f"matrix_docs={summary.get('matrix_docs')} "
            f"corpus={summary.get('corpus_dir')}",
            flush=True,
        )
    return 0 if summary.get("success") else 1


if __name__ == "__main__":
    sys.exit(main())
