#!/usr/bin/env python3
"""Pencarian teks dan fuzzy matching pada indeks hasil OCR GDrive.

Mencari kata kunci (nama, jabatan, nomor, tahun) di seluruh halaman pada
``storage/admin_data/gdrive_index/ocr_text/*.json`` serta fallback ke
``cache.json``, lalu memperkaya hasil dengan metadata judul & tautan
Google Drive dari ``README.md``.
"""
from __future__ import annotations

import argparse
from difflib import SequenceMatcher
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
STORAGE_DIR = Path(os.getenv("MCP_STORAGE_DIR", MCP_ROOT / "storage"))
GDRIVE_CACHE_DIR = STORAGE_DIR / "admin_data" / "gdrive_index"
OCR_TEXT_DIR = GDRIVE_CACHE_DIR / "ocr_text"
CACHE_FILE = GDRIVE_CACHE_DIR / "cache.json"
DEFAULT_README = (
    MCP_ROOT
    / "workspace"
    / "Gdrive-sync"
    / "dokumentasi-produk-hukum-kebijakan"
    / "README.md"
)

DRIVE_LINK_RE = re.compile(r"https://drive\.google\.com/file/d/([a-zA-Z0-9_-]+)")


def load_readme_metadata(readme_path: Path = DEFAULT_README) -> dict[str, dict[str, str]]:
    """Ekstrak pemetaan ``file_id -> {filename, title, url}`` dari README indeks."""
    metadata: dict[str, dict[str, str]] = {}
    if not readme_path.is_file():
        return metadata

    for line in readme_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not line.startswith("|"):
            continue
        match = DRIVE_LINK_RE.search(line)
        if not match:
            continue
        fid = match.group(1)
        cols = [c.strip().strip("`") for c in line.strip("|").split("|")]
        filename = cols[1] if len(cols) > 1 else ""
        title = cols[2] if len(cols) > 2 else ""
        metadata[fid] = {
            "filename": filename,
            "title": title,
            "drive_url": f"https://drive.google.com/file/d/{fid}/view",
        }
    return metadata


def _extract_snippet(text: str, query_tokens: list[str], max_len: int = 240) -> str:
    """Ambil cuplikan baris paling relevan dari teks halaman."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for line in lines:
        low = line.lower()
        if any(tok in low for tok in query_tokens):
            return line[:max_len]
    joined = " ".join(lines)
    return joined[:max_len]


def score_page_match(
    text: str,
    query: str,
    *,
    fuzzy_threshold: float = 0.80,
) -> tuple[str, float, list[str]]:
    """Hitung jenis kecocokan (exact/all_tokens/fuzzy) dan skornya (0.0..1.0)."""
    if not text or not query.strip():
        return "none", 0.0, []

    low_text = text.lower()
    low_query = " ".join(query.lower().split())
    if low_query in low_text:
        return "exact", 1.0, [low_query]

    tokens = [t for t in re.findall(r"[a-z0-9]+", low_query) if len(t) >= 2]
    if not tokens:
        return "none", 0.0, []

    if all(tok in low_text for tok in tokens):
        return "all_tokens", 0.9, tokens

    words = set(re.findall(r"[a-z0-9]+", low_text))
    matched_tokens: list[str] = []
    best_scores: list[float] = []

    for tok in tokens:
        if tok in words:
            matched_tokens.append(tok)
            best_scores.append(1.0)
            continue
        if len(tok) < 4:
            continue
        best_ratio = 0.0
        best_word = ""
        for word in words:
            if abs(len(word) - len(tok)) > 3:
                continue
            ratio = SequenceMatcher(None, tok, word).ratio()
            if ratio > best_ratio:
                best_ratio = ratio
                best_word = word
        if best_ratio >= fuzzy_threshold:
            matched_tokens.append(best_word)
            best_scores.append(best_ratio)

    if len(best_scores) == len(tokens):
        avg_score = round(sum(best_scores) / len(best_scores), 3)
        return "fuzzy", avg_score, matched_tokens

    return "none", 0.0, []


def search_documents(
    query: str,
    *,
    ocr_dir: Path = OCR_TEXT_DIR,
    cache_file: Path = CACHE_FILE,
    readme_path: Path = DEFAULT_README,
    fuzzy_threshold: float = 0.80,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Cari ``query`` di seluruh JSON OCR per halaman dan fallback cache."""
    metadata = load_readme_metadata(readme_path)
    results: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    if ocr_dir.is_dir():
        for json_path in sorted(ocr_dir.glob("*.json")):
            try:
                data = json.loads(json_path.read_text(encoding="utf-8"))
            except Exception:
                continue
            fid = data.get("file_id") or json_path.stem
            seen_ids.add(fid)
            meta = metadata.get(fid, {})

            for page_obj in data.get("pages", []):
                text = page_obj.get("text", "")
                match_type, score, matched = score_page_match(
                    text, query, fuzzy_threshold=fuzzy_threshold
                )
                if match_type == "none":
                    continue
                results.append(
                    {
                        "file_id": fid,
                        "filename": meta.get("filename", ""),
                        "title": meta.get("title", ""),
                        "drive_url": meta.get(
                            "drive_url", f"https://drive.google.com/file/d/{fid}/view"
                        ),
                        "page": page_obj.get("page", 1),
                        "source": page_obj.get("source", "unknown"),
                        "match_type": match_type,
                        "score": score,
                        "snippet": _extract_snippet(text, matched),
                    }
                )

    if cache_file.is_file():
        try:
            cache_data = json.loads(cache_file.read_text(encoding="utf-8"))
            for fid, entry in cache_data.get("entries", {}).items():
                if fid in seen_ids:
                    continue
                text = entry.get("text", "")
                match_type, score, matched = score_page_match(
                    text, query, fuzzy_threshold=fuzzy_threshold
                )
                if match_type == "none":
                    continue
                meta = metadata.get(fid, {})
                results.append(
                    {
                        "file_id": fid,
                        "filename": meta.get("filename", ""),
                        "title": meta.get("title", ""),
                        "drive_url": meta.get(
                            "drive_url", f"https://drive.google.com/file/d/{fid}/view"
                        ),
                        "page": 1,
                        "source": "cache_page1",
                        "match_type": match_type,
                        "score": score,
                        "snippet": _extract_snippet(text, matched),
                    }
                )
        except Exception:
            pass

    results.sort(key=lambda item: (-item["score"], item["file_id"], item["page"]))
    return results[:limit]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Cari teks dan kecocokan fuzzy pada indeks OCR GDrive."
    )
    parser.add_argument("query", help="Kata kunci pencarian (nama, jabatan, nomor, dll.).")
    parser.add_argument("--fuzzy-threshold", type=float, default=0.80)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--json", action="store_true", help="Keluarkan output JSON.")
    args = parser.parse_args(argv)

    hits = search_documents(
        args.query,
        fuzzy_threshold=args.fuzzy_threshold,
        limit=args.limit,
    )
    if args.json:
        print(json.dumps({"query": args.query, "total": len(hits), "results": hits}, ensure_ascii=False))
    else:
        print(f"Ditemukan {len(hits)} kecocokan untuk '{args.query}':")
        for hit in hits:
            label = hit["filename"] or hit["file_id"]
            print(
                f"- [{hit['match_type']} {hit['score']}] {label} "
                f"(hal {hit['page']}, {hit['source']}): {hit['snippet']}"
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
