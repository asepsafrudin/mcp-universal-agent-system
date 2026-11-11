#!/usr/bin/env python3
"""Utilitas bersama untuk harness ekstraksi dan pemeriksaan fidelity."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import unicodedata
from pathlib import Path
from typing import Iterable

ROOT = Path("/home/aseps/MCP")
PROJECT = ROOT / "workspace" / "paparan-uu23-2026"
ENGINE_DIR = ROOT / ".agents" / "skills" / "universal-document-extractor" / "scripts"

DEFAULT_SOURCE = ROOT / "workspace" / "bahan-paparan-uu23"
EXTRACT_DIR = PROJECT / "storage" / "extracted"
META_DIR = EXTRACT_DIR / "_meta"
INDEX_DIR = PROJECT / "storage" / "indexes"
REPORT_DIR = PROJECT / "storage" / "reports"
OCR_DIR = PROJECT / "storage" / "ocr"
VISION_DIR = PROJECT / "storage" / "vision"
NORMALIZED_DIR = PROJECT / "storage" / "normalized"
STRUCTURED_DIR = PROJECT / "storage" / "structured"
STRUCTURED_PLAIN_DIR = PROJECT / "storage" / "structured-plain"
CONTEXT_DIR = PROJECT / "storage" / "context"
GEOMETRY_DIR = PROJECT / "storage" / "geometry"
LAYOUT_DIR = PROJECT / "storage" / "layout"
ELEMENTS_DIR = PROJECT / "storage" / "elements"
PAGEMODEL_DIR = PROJECT / "storage" / "pagemodel-v2"
MANIFEST = PROJECT / "manifests" / "sumber.json"

CONTEXT_SOURCE_ENV = "PAPARAN_CONTEXT_SOURCE"


def context_source() -> str:
    """Sumber teks untuk L3: auto|structured|structured-plain|normalized|extracted.

    Default `normalized` sampai kualitas kartu L3 dari `structured` terbukti
    tidak menurunkan kepadatan kutipan; `structured` dipakai eksplisit untuk
    eksperimen (`PAPARAN_CONTEXT_SOURCE=structured`).
    """
    return (os.environ.get(CONTEXT_SOURCE_ENV) or "normalized").strip().lower() or "normalized"


def context_path(slug: str, source: str | None = None) -> Path:
    """Path markdown konteks. `auto` memilih structured bila tersedia."""
    chosen = (source or context_source()).lower()
    folders = {
        "structured": STRUCTURED_DIR,
        "structured-plain": STRUCTURED_PLAIN_DIR,
        "normalized": NORMALIZED_DIR,
        "extracted": EXTRACT_DIR,
    }
    if chosen in folders:
        return folders[chosen] / f"{slug}.md"
    for folder in (STRUCTURED_DIR, STRUCTURED_PLAIN_DIR, NORMALIZED_DIR, EXTRACT_DIR):
        candidate = folder / f"{slug}.md"
        if candidate.exists():
            return candidate
    return NORMALIZED_DIR / f"{slug}.md"


SUPPORTED = {".pdf", ".pptx", ".docx", ".xlsx"}

REQUIRED_FRONTMATTER = (
    "standar_ekstraksi",
    "arketipe_dokumen",
    "kode_arketipe",
    "asal_instansi",
    "nomor_dokumen",
    "tanggal_dokumen",
    "perihal",
    "format_sumber",
    "total_halaman",
    "jumlah_tabel",
    "quality_gate_status",
    "quality_score",
)

STOPWORDS = {
    "yang", "untuk", "dengan", "dalam", "dari", "pada", "dan", "atau", "akan", "juga",
    "tidak", "serta", "agar", "oleh", "ini", "itu", "sebagai", "dapat", "lebih", "telah",
    "adalah", "bahwa", "kepada", "antara", "secara", "sesuai", "terhadap", "melalui",
    "harus", "masih", "sangat", "setiap", "kedua", "ketiga", "para", "suatu", "satu",
    "them", "that", "this", "with", "from", "have", "which", "their", "will", "shall",
}


def real_source_dir() -> Path:
    try:
        project = json.loads((PROJECT / "project.json").read_text(encoding="utf-8"))
        return Path(project["sumber"]["real_path"])
    except (OSError, KeyError, ValueError):
        return DEFAULT_SOURCE


def source_dir() -> Path:
    """Direktori sumber aktif: symlink workspace bila ada, jika tidak path asli."""
    return DEFAULT_SOURCE if DEFAULT_SOURCE.exists() else real_source_dir()


def source_path(meta: dict) -> Path:
    """Path berkas sumber dari sidecar meta, dengan fallback ke real_path."""
    recorded = Path(meta["source"]["path"])
    if recorded.exists():
        return recorded
    real = meta["source"].get("real_path")
    return Path(real) if real else recorded


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def slugify(name: str, maxlen: int = 70) -> str:
    stem = Path(name).stem.lower()
    slug = re.sub(r"[^a-z0-9]+", "-", stem).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    if len(slug) > maxlen:
        slug = slug[:maxlen].rstrip("-")
    return slug or "dokumen"


def discover_sources(source_dir: Path) -> list[Path]:
    """Berkas sumber pipeline (.pptx/.pdf/.docx/.xlsx).

    PDF yang nama batangnya sama dengan PPTX di folder yang sama dianggap
    salinan tampilan (mis. hasil ekspor PowerPoint) dan tidak diproses sebagai
    dokumen ke-18. Sumber resmi tetap PPTX; PDF pasangannya dipakai alat review.
    """
    files = [p for p in source_dir.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED]
    stems = {p.stem.casefold() for p in files if p.suffix.lower() == ".pptx"}
    files = [p for p in files
             if not (p.suffix.lower() == ".pdf" and p.stem.casefold() in stems)]
    return sorted(files, key=lambda p: p.name.lower())


def paired_pdf(meta: dict) -> Path | None:
    """PDF pasangan PPTX di folder sumber (bila ada), untuk tampilan review."""
    stem = Path(meta["file"]).stem
    candidate = source_dir() / f"{stem}.pdf"
    return candidate if candidate.exists() else None


def spatial_source(meta: dict) -> Path:
    """Berkas yang koordinatnya menjadi acuan geometri dan citra review.

    Harus berkas yang sama dengan sumber ekstraksi (sha256 identik): PDF konversi
    untuk PPTX, PDF asli untuk sumber PDF. PDF pasangan hanya dipakai bila tidak
    ada PDF konversi maupun PDF asli, supaya kotak geometri tidak digambar di
    atas dokumen yang berbeda.
    """
    converted = (meta.get("converted") or {}).get("pdf")
    if converted:
        candidate = Path(converted)
        if candidate.exists():
            return candidate
    source = source_path(meta)
    if source.suffix.lower() == ".pdf":
        return source
    return paired_pdf(meta) or source


def unique_slugs(files: Iterable[Path]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    used: dict[str, int] = {}
    for path in files:
        base = slugify(path.name)
        count = used.get(base, 0) + 1
        used[base] = count
        mapping[path.name] = base if count == 1 else f"{base}-{count}"
    return mapping


APPENDIX_OCR_MARKER = "\n## Lampiran OCR"
APPENDIX_VISION_MARKER = "\n## Lampiran Vision"
OCR_VERIFIED_IMAGE_TEXT = "[ocr verified image text]"
HUMAN_VERIFIED_IMAGE_TEXT = "[human verified image text]"
OCR_REGIONS_DIR = PROJECT / "storage" / "ocr" / "regions"
OCR_CACHE_DIR = PROJECT / "storage" / "ocr" / "cache"


def split_appendices(body: str) -> tuple[str, str, str]:
    """Pisahkan badan ekstraksi dari lampiran OCR dan lampiran Vision."""
    main, sep, tail = body.partition(APPENDIX_OCR_MARKER)
    if not sep:
        main, sep2, tail2 = body.partition(APPENDIX_VISION_MARKER)
        return main, "", (APPENDIX_VISION_MARKER + tail2) if sep2 else ""
    ocr_tail, sep2, vision_tail = tail.partition(APPENDIX_VISION_MARKER)
    ocr_part = APPENDIX_OCR_MARKER + ocr_tail
    vision_part = (APPENDIX_VISION_MARKER + vision_tail) if sep2 else ""
    return main, ocr_part, vision_part


def split_ocr_appendix(body: str) -> tuple[str, str]:
    """Pisahkan badan ekstraksi dari lampiran OCR (kompatibilitas)."""
    main, ocr_part, _ = split_appendices(body)
    return main, ocr_part


def rebuild_document(md_path: Path, ocr_part: str | None = None, vision_part: str | None = None) -> None:
    """Tulis ulang berkas hasil: frontmatter + badan + lampiran OCR/Vision yang diminta."""
    text = md_path.read_text(encoding="utf-8")
    frontmatter, body = strip_frontmatter(text)
    main, old_ocr, old_vision = split_appendices(body)
    ocr = old_ocr if ocr_part is None else ocr_part
    vision = old_vision if vision_part is None else vision_part
    parts = [main.rstrip()]
    if ocr.strip():
        parts.append(ocr.strip())
    if vision.strip():
        parts.append(vision.strip())
    prefix = f"---\n{frontmatter.strip()}\n---\n\n" if frontmatter.strip() else ""
    md_path.write_text(prefix + "\n\n".join(parts) + "\n", encoding="utf-8")


def load_runpod_env() -> None:
    """Muat kredensial RunPod dari config/env tanpa menimpa environment yang sudah ada."""
    for name in ("config/env/.env.workspace", "config/env/.env.cloud"):
        path = ROOT / name
        if not path.exists():
            continue
        for line in path.read_text(errors="replace").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def strip_frontmatter(text: str) -> tuple[str, str]:
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n?", text, re.DOTALL)
    if not match:
        return "", text
    return match.group(1), text[match.end():]


def nonspace_len(text: str) -> int:
    return len(re.sub(r"\s+", "", text or ""))


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text or "")).strip().lower()


def tokens(text: str, minlen: int = 4) -> set[str]:
    raw = re.findall(r"[0-9a-zA-Z\u00c0-\u024f]+", normalize_text(text))
    return {t for t in raw if len(t) >= minlen and t not in STOPWORDS and not t.isdigit()}


def pdftotext_pages(path: Path) -> list[str]:
    try:
        proc = subprocess.run(
            ["pdftotext", "-enc", "UTF-8", str(path), "-"],
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout:
            return []
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return []
    pages = proc.stdout.split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    return pages


def pptx_slide_profile(path: Path) -> tuple[list[str], list[int]]:
    """Teks per slide + jumlah gambar per slide."""
    try:
        import pptx
        from pptx.enum.shapes import MSO_SHAPE_TYPE
    except ImportError:
        return [], []

    texts: list[str] = []
    image_counts: list[int] = []
    presentation = pptx.Presentation(str(path))
    for slide in presentation.slides:
        parts: list[str] = []
        images = 0
        for shape in slide.shapes:
            if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                images += 1
            if getattr(shape, "has_table", False) and shape.has_table:
                for row in shape.table.rows:
                    parts.extend(cell.text for cell in row.cells if cell.text)
            elif getattr(shape, "has_text_frame", False) and shape.has_text_frame:
                if shape.text_frame.text.strip():
                    parts.append(shape.text_frame.text)
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                parts.append(notes)
        texts.append("\n".join(parts))
        image_counts.append(images)
    return texts, image_counts


def pptx_slides(path: Path) -> list[str]:
    texts, image_counts = pptx_slide_profile(path)
    pptx_slides.last_image_count = sum(image_counts)  # type: ignore[attr-defined]
    return texts


def pdf_page_profile(path: Path) -> tuple[list[str], list[int]]:
    """Teks layer per halaman + jumlah gambar per halaman."""
    try:
        import fitz
    except ImportError:
        return [], []

    texts: list[str] = []
    image_counts: list[int] = []
    with fitz.open(str(path)) as doc:
        for page in doc:
            texts.append(page.get_text("text").strip())
            image_counts.append(len(page.get_images(full=True)))
    return texts, image_counts


def image_only_indices(page_texts: list[str], page_image_counts: list[int]) -> list[int]:
    """Indeks 1-based halaman yang tidak punya layer teks tetapi memuat gambar."""
    return [
        index
        for index, (text, images) in enumerate(zip(page_texts, page_image_counts), start=1)
        if not text.strip() and images > 0
    ]


def thin_slide_indices(slide_texts: list[str], slide_image_counts: list[int], min_chars: int = 40) -> list[int]:
    """Indeks 1-based slide yang bergambar tetapi teksnya terlalu tipis."""
    return [
        index
        for index, (text, images) in enumerate(zip(slide_texts, slide_image_counts), start=1)
        if images > 0 and len(text.strip()) < min_chars
    ]


def image_bearing_pages(path: Path) -> dict:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        texts, images = pdf_page_profile(path)
        return {"image_only_pages": image_only_indices(texts, images), "thin_slides": []}
    if suffix == ".pptx":
        texts, images = pptx_slide_profile(path)
        return {"image_only_pages": [], "thin_slides": thin_slide_indices(texts, images)}
    return {"image_only_pages": [], "thin_slides": []}


def baseline_pages(path: Path) -> list[str]:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return pdftotext_pages(path)
    if suffix == ".pptx":
        return pptx_slides(path)
    return []


def pdf_page_count(path: Path) -> int:
    try:
        import fitz

        with fitz.open(str(path)) as doc:
            return doc.page_count
    except Exception:
        return len(pdftotext_pages(path))


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


PAGE_MARKER_RE = re.compile(r"^<!--\s*halaman\s+(\d+)\s*-->$")


def page_segments(main: str) -> dict[int, str]:
    """Potong badan dokumen menjadi teks per halaman berdasarkan penanda `<!-- halaman N -->`."""
    pages: dict[int, list[str]] = {}
    current: int | None = None
    for line in main.splitlines():
        match = PAGE_MARKER_RE.match(line.strip())
        if match:
            current = int(match.group(1))
            pages.setdefault(current, [])
            continue
        if current is not None:
            pages[current].append(line)
    return {page: "\n".join(lines) for page, lines in pages.items()}


def count_headings(body: str) -> list[tuple[int, str, str]]:
    """Kembalikan (level, teks, anchor) untuk setiap heading markdown."""
    found: list[tuple[int, str, str]] = []
    for line in body.splitlines():
        match = re.match(r"^(#{1,6})\s+(.*\S)\s*$", line)
        if match:
            level = len(match.group(1))
            text = re.sub(r"[*`]", "", match.group(2)).strip()
            anchor = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
            found.append((level, text, anchor))
    return found
