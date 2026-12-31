#!/usr/bin/env python3
"""Ekstraksi metadata Tier-0 (PyMuPDF lokal) untuk PDF peraturan hasil scraping.

Membaca PDF di ``storage/documents/peraturan_bpk/`` dan ``storage/documents/peraturan_goid/``
untuk mengisi ``title`` (TENTANG ...), ``intisari``, ``tanggal_penetapan`` (YYYY-MM-DD),
dan ``tanggal_sumber`` ke ``storage/datasets/peraturan_scraped/metadata.json`` secara inkremental.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import fitz

REPO_ROOT = Path(__file__).resolve().parents[2]
BPK_STATE = REPO_ROOT / "storage/admin_data/peraturan_bpk_state.json"
GOID_STATE = REPO_ROOT / "storage/admin_data/peraturan_goid_state.json"
BPK_PDF_DIR = REPO_ROOT / "storage/documents/peraturan_bpk"
GOID_PDF_DIR = REPO_ROOT / "storage/documents/peraturan_goid"
OUT_META = REPO_ROOT / "storage/datasets/peraturan_scraped/metadata.json"

_BULAN_ID = {
    "januari": 1,
    "februari": 2,
    "maret": 3,
    "april": 4,
    "mei": 5,
    "juni": 6,
    "juli": 7,
    "agustus": 8,
    "agu": 8,
    "september": 9,
    "sep": 9,
    "oktober": 10,
    "okt": 10,
    "november": 11,
    "nopember": 11,
    "nov": 11,
    "desember": 12,
    "des": 12,
}
_BULAN_PATTERN = "|".join(_BULAN_ID.keys())
_RE_PENETAPAN = re.compile(
    rf"ditetapkan\s+di\s+[A-Za-z\s]+?\s+pada\s+tanggal\s+(\d{{1,2}})\s+({_BULAN_PATTERN})\s+(\d{{4}})",
    re.IGNORECASE,
)
_RE_PENGUNDANGAN = re.compile(
    rf"diundangkan\s+di\s+Jakarta\s+pada\s+tanggal\s+(\d{{1,2}})\s+({_BULAN_PATTERN})\s+(\d{{4}})",
    re.IGNORECASE,
)
_RE_JAKARTA = re.compile(
    rf"Jakarta,\s*(\d{{1,2}})\s+({_BULAN_PATTERN})\s+(\d{{4}})",
    re.IGNORECASE,
)
_RE_TENTANG = re.compile(
    r"\bTENTANG\s+(.+?)(?=\n\s*(?:DENGAN\s+RAHMAT|Menimbang|MENIMBANG|MEMUTUSKAN|Pasal\s+1)\b)",
    re.IGNORECASE | re.DOTALL,
)
_RE_MENIMBANG = re.compile(
    r"(?:Menimbang|MENIMBANG)\s*:\s*(?:bahwa\s+)?(.+?)(?=\n\s*(?:Mengingat|MENGINGAT|b\.|2\.|MEMUTUSKAN)\b)",
    re.IGNORECASE | re.DOTALL,
)


def _to_iso_date(day_s: str, month_s: str, year_s: str) -> str | None:
    try:
        day = int(day_s)
        month = _BULAN_ID.get(month_s.strip().lower())
        year = int(year_s)
        if month is None or not (1 <= day <= 31) or not (1945 <= year <= 2035):
            return None
        return f"{year:04d}-{month:02d}-{day:02d}"
    except ValueError:
        return None


def _clean_ws(text: str, max_len: int) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if len(cleaned) > max_len:
        return cleaned[: max_len - 1].rstrip() + "…"
    return cleaned


def extract_pdf_metadata(pdf_path: Path) -> dict[str, Any]:
    """Ekstrak judul (TENTANG), intisari, dan tanggal penetapan dari halaman awal & akhir PDF."""
    front_text = ""
    back_text = ""
    try:
        with fitz.open(pdf_path) as doc:
            n = len(doc)
            if n == 0:
                return {}
            front_pages = [doc[i].get_text("text") for i in range(min(2, n))]
            front_text = "\n".join(front_pages)
            back_indices = range(max(0, n - 2), n)
            back_text = "\n".join(doc[i].get_text("text") for i in back_indices)
    except Exception:
        return {}

    title = ""
    m_t = _RE_TENTANG.search(front_text)
    if m_t:
        title = _clean_ws(m_t.group(1), 280)

    intisari = ""
    m_m = _RE_MENIMBANG.search(front_text)
    if m_m:
        intisari = _clean_ws(m_m.group(1), 320)

    tanggal_penetapan: str | None = None
    tanggal_sumber = "belum_tersedia"
    search_date_text = f"{back_text}\n{front_text}"
    for regex, label in (
        (_RE_PENETAPAN, "pdf_penetapan"),
        (_RE_PENGUNDANGAN, "pdf_pengundangan"),
        (_RE_JAKARTA, "pdf_jakarta"),
    ):
        m_d = regex.search(search_date_text)
        if m_d:
            iso = _to_iso_date(m_d.group(1), m_d.group(2), m_d.group(3))
            if iso:
                tanggal_penetapan = iso
                tanggal_sumber = label
                break

    out: dict[str, Any] = {}
    if title:
        out["title"] = title
    if intisari:
        out["intisari"] = intisari
    if tanggal_penetapan:
        out["tanggal_penetapan"] = tanggal_penetapan
        out["tanggal_sumber"] = tanggal_sumber
    return out


def _collect_targets() -> list[tuple[str, str, Path]]:
    targets: list[tuple[str, str, Path]] = []
    for source, state_path, pdf_dir in (
        ("peraturan_bpk", BPK_STATE, BPK_PDF_DIR),
        ("peraturan_goid", GOID_STATE, GOID_PDF_DIR),
    ):
        if not state_path.is_file() or not pdf_dir.is_dir():
            continue
        data = json.loads(state_path.read_text(encoding="utf-8"))
        seen: set[str] = set()
        for item in data.get("history") or []:
            if not isinstance(item, dict):
                continue
            reg_id = str(item.get("id") or "").strip()
            if not reg_id or reg_id in seen:
                continue
            seen.add(reg_id)
            pdf_path = pdf_dir / f"{reg_id}.pdf"
            if pdf_path.is_file():
                targets.append((source, reg_id, pdf_path))
    return targets


def main() -> int:
    parser = argparse.ArgumentParser(description="Ekstraksi metadata Tier-0 PDF peraturan scraped.")
    parser.add_argument("--force", action="store_true", help="Ekstrak ulang semua PDF.")
    parser.add_argument("--limit", type=int, default=0, help="Batas maksimum PDF yang diproses (0=semua).")
    args = parser.parse_args()

    OUT_META.parent.mkdir(parents=True, exist_ok=True)
    existing_items: dict[str, dict[str, Any]] = {}
    if OUT_META.is_file() and not args.force:
        try:
            raw = json.loads(OUT_META.read_text(encoding="utf-8"))
            if isinstance(raw, dict) and isinstance(raw.get("items"), dict):
                existing_items = raw["items"]
        except (OSError, json.JSONDecodeError):
            existing_items = {}

    targets = _collect_targets()
    processed = 0
    enriched = 0
    for source, reg_id, pdf_path in targets:
        key = f"{source}:{reg_id}"
        if key in existing_items and not args.force:
            continue
        meta = extract_pdf_metadata(pdf_path)
        existing_items[key] = meta
        processed += 1
        if meta:
            enriched += 1
        if args.limit and processed >= args.limit:
            break

    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "total_items": len(existing_items),
        "items": existing_items,
    }
    tmp_path = OUT_META.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp_path, OUT_META)
    print(f"Selesai: diproses={processed}, terisi_metadata={enriched}, total_cache={len(existing_items)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
