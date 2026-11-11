#!/usr/bin/env python3
"""Point 2 — normalisasi struktur hasil ekstraksi menjadi tampilan yang mudah dibaca.

Transformasi AMAN dan ADDITIF, tidak menyentuh teks verbatim:
- Baris yang seluruhnya tebal (mis. `**I. DASAR REVISI UU NO. 23**`) diangkat jadi heading
  markdown (`## ...`) sehingga dokumen yang tanpa heading (paparan) punya navigasi.
- Tabel yang terfragmentasi TIDAK dirombak (menjaga makna), dikopi apa adanya.
- Penanda halaman `<!-- halaman N -->` dan lampiran OCR/Vision dipertahankan.

Output ditulis ke storage/normalized/: tampilan struktur *readable*. Berkas asli di
storage/extracted/ tetap podiman (canonical) yang dipakai untuk metrik/verdict.
Normalisasi divalidasi lossless: kumpulan token (kata) antara hasil asli dan ternormalisasi
harus identik.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from collections import Counter
from pathlib import Path

import common

HEADING_LEVEL = "##"
SUBHEADING_LEVEL = "###"
BOLD_LINE = r"^\*\*(?P<title>[^*].*?)\*\*\s*$"
BULLET_PREFIX = re.compile(r"^[•▪◦►●○]\s*")
CAPS_TITLE = re.compile(r"^[A-Z0-9][A-Z0-9 .,:/&()'\-]{10,}$")
NUM_MARKER = re.compile(r"(?<![\w.])(\d{1,2})\.\s+")
MIN_SEGMENT_CHARS = 5


def looks_like_title(title: str) -> bool:
    """Batasi promosi supaya hanya baris yang memang seperti judul/bagian yang diangkat."""
    title = title.strip()
    if not title or title.startswith("#"):
        return False
    if len(title) > 120:  # baris tebal gabungan beberapa slide/narasi panjang
        return False
    if len(title.split()) < 2:
        return False
    if title.isdigit():
        return False
    if "." in title and " " not in title:  # URL / alamat
        return False
    if title.lower().startswith(("http", "www")):
        return False
    return True


def split_numbered_pointers(line: str) -> list[str]:
    """Pecah paragraf yang memuat urutan pointer bernomor (1. 2. 3.) menjadi baris list."""
    matches = list(NUM_MARKER.finditer(line))
    if len(matches) < 2:
        return [line]

    numbers = [int(m.group(1)) for m in matches]
    best: list[int] = []
    for start in range(len(matches)):
        if numbers[start] != 1:
            continue
        run = [start]
        for idx in range(start + 1, len(matches)):
            if numbers[idx] == numbers[run[-1]] + 1:
                run.append(idx)
            else:
                break
        if len(run) > len(best):
            best = run
    if len(best) < 2:
        return [line]

    starts = [matches[k].start() for k in best]
    segments = []
    for idx, pos in enumerate(starts):
        end = starts[idx + 1] if idx + 1 < len(starts) else len(line)
        segment = line[pos:end].strip()
        if len(segment) < MIN_SEGMENT_CHARS:
            return [line]
        segments.append(segment)
    prefix = line[: starts[0]].strip()
    return ([prefix] if prefix else []) + segments


def transform_body(body: str) -> str:
    """Rapikan tampilan: heading/subtitle, pointer bernomor, dan glyph bullet."""
    out: list[str] = []
    in_fence = False
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            out.append(line)
            continue
        if in_fence:
            out.append(line)
            continue
        if stripped.startswith("|"):
            out.append(line)
            continue
        match = re.match(BOLD_LINE, stripped)
        if match and looks_like_title(match.group("title")):
            out.append(f"{HEADING_LEVEL} {match.group('title').strip()}")
            continue
        bullet = BULLET_PREFIX.match(stripped)
        if bullet:
            rest = stripped[bullet.end():].strip()
            if rest:
                out.append(f"- {rest}")
                continue
        if CAPS_TITLE.match(stripped) and looks_like_title(stripped) and not stripped.endswith(":"):
            out.append(f"{SUBHEADING_LEVEL} {stripped}")
            continue
        out.extend(split_numbered_pointers(stripped))
    result = "\n".join(out)
    if body.endswith("\n") and not result.endswith("\n"):
        result += "\n"
    return result


def token_counter(text: str) -> Counter:
    words = re.findall(r"[0-9a-zA-Z\u00c0-\u024f]+", text.lower())
    return Counter(words)


def normalize_document(slug: str, body: str) -> str:
    """Hasilkan dokumen ternormalisasi (frontmatter + body + lampiran dipisah dulu)."""
    frontmatter, body_only = common.strip_frontmatter(body)
    main, ocr_part, vision_part = common.split_appendices(body_only)
    normalized_main = transform_body(main)
    parts = [normalized_main.rstrip()]
    if ocr_part.strip():
        parts.append(ocr_part.strip())
    if vision_part.strip():
        parts.append(vision_part.strip())
    prefix = f"---\n{frontmatter.strip()}\n---\n\n" if frontmatter.strip() else ""
    return prefix + "\n\n".join(parts)


def is_lossless(original: str, normalized: str) -> bool:
    _, org = common.strip_frontmatter(original)
    _, norm = common.strip_frontmatter(normalized)
    org_main, _, _ = common.split_appendices(org)
    norm_main, _, _ = common.split_appendices(norm)
    return token_counter(org_main) == token_counter(norm_main)


def process(slug: str, force: bool) -> dict:
    src = common.EXTRACT_DIR / f"{slug}.md"
    dst = common.NORMALIZED_DIR / f"{slug}.md"
    if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime and not force:
        return {"slug": slug, "skipped": True}
    original = src.read_text(encoding="utf-8")
    normalized = normalize_document(slug, original)
    lossless = is_lossless(original, normalized)
    common.NORMALIZED_DIR.mkdir(parents=True, exist_ok=True)
    dst.write_text(normalized, encoding="utf-8")
    return {"slug": slug, "lossless": lossless}


def main() -> int:
    parser = argparse.ArgumentParser(description="Normalisasi struktur hasil ekstraksi")
    parser.add_argument("--only", default=None)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    metas = sorted(common.META_DIR.glob("*.meta.json"))
    if not metas:
        print("❌ Belum ada hasil ekstraksi")
        return 1

    results = []
    for meta_path in metas:
        meta = common.read_json(meta_path)
        if args.only and args.only.lower() not in meta["slug"]:
            continue
        results.append(process(meta["slug"], args.force))

    total = len(results)
    changed = [r for r in results if not r.get("skipped")]
    not_lossless = [r["slug"] for r in changed if not r.get("lossless")]
    print(f"✅ Normalisasi {total} dokumen -> storage/normalized/")
    if not_lossless:
        print(f"⚠️  TIDAK lossless (perlu perhatian): {', '.join(not_lossless)}")
        return 1
    print("   Semua transformasi lossless (token identik)")
    print("   Jalankan build_index.py untuk memakai tampilan ternormalisasi")
    return 0


if __name__ == "__main__":
    sys.exit(main())