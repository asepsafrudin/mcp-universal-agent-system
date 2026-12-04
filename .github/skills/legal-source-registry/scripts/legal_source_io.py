#!/usr/bin/env python3
"""I/O sumber hukum: unduh, ekstrak layer teks, tulis markdown berpenanda halaman."""

from __future__ import annotations

import time
import urllib.request
from pathlib import Path

from legal_core import sha256_file

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) MCP-Monitor/1.0"
MIN_PDF_BYTES = 10_000


def download(url: str, target: Path, timeout: int = 180) -> None:
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(target.suffix + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        temp.write_bytes(response.read())
    if temp.stat().st_size < MIN_PDF_BYTES:
        temp.unlink(missing_ok=True)
        raise RuntimeError(f"unduhan terlalu kecil, dicurigai bukan PDF: {url}")
    temp.replace(target)


def extract_pages(pdf_path: Path) -> list[str]:
    import fitz

    with fitz.open(str(pdf_path)) as doc:
        return [(page.get_text() or "") for page in doc]


def build_markdown(spec: dict, pdf_path: Path, pages: list[str], project_root: Path | None = None) -> str:
    pdf_path = Path(pdf_path)
    title = spec.get("title") or spec.get("judul") or spec["law_id"]
    variant = spec.get("variant") or (spec.get("source") or {}).get("variant") or ""
    if project_root is not None:
        try:
            source_path = str(pdf_path.resolve().relative_to(Path(project_root).resolve()))
        except ValueError:
            source_path = str(pdf_path)
    else:
        source_path = str(pdf_path)
    header = [
        "---",
        f"law_id: {spec['law_id']}",
        f"judul: {title}",
        f"varian: {variant}",
        f"sumber_pdf: {source_path}",
        f"sha256_pdf: {sha256_file(pdf_path)}",
        f"halaman: {len(pages)}",
        f"diekspor: {time.strftime('%Y-%m-%dT%H:%M:%S')}",
        "---",
        "",
    ]
    parts = ["\n".join(header).rstrip()]
    for number, text in enumerate(pages, start=1):
        parts.append(f"<!-- halaman {number} -->")
        parts.append(text.strip())
    return "\n\n".join(parts) + "\n"
