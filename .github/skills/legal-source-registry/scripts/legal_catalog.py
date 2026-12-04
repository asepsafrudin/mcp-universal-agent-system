#!/usr/bin/env python3
"""Katalog peraturan dari state crawler BPK (jenis/nomor/tahun/judul/PDF)."""

from __future__ import annotations

import json
import re
from pathlib import Path

UU_REF_RE = re.compile(r"Undang[- ]Undang\s+Nomor\s+(\d{1,3})\s+Tahun\s+(\d{4})", re.IGNORECASE)
SHORT_REF_RE = re.compile(r"\b(UU|PP|Perpres|Peraturan Presiden)\s+(?:No\.?|Nomor)\s*(\d{1,3})\s+Tahun\s+(\d{4})", re.IGNORECASE)


def parse_catalog(state_path: Path, pdf_dir: Path) -> list[dict]:
    state_path = Path(state_path)
    pdf_dir = Path(pdf_dir)
    if not state_path.exists():
        return []
    payload = json.loads(state_path.read_text(encoding="utf-8"))
    history = payload.get("history", [])
    url_by_id: dict[str, str] = {}
    for url in payload.get("processed_urls", []):
        match = re.search(r"/Details/(\d+)/", url)
        if match:
            url_by_id[match.group(1)] = url

    catalog: dict[str, dict] = {}
    for item in history:
        title = (item.get("title") or "").strip()
        kind = "UU"
        nomor = tahun = None
        match = SHORT_REF_RE.search(title)
        if match:
            raw_kind = match.group(1).upper()
            kind = "UU" if raw_kind.startswith("UNDANG") or raw_kind == "UU" else raw_kind
            nomor, tahun = match.group(2), match.group(3)
        else:
            match = UU_REF_RE.search(title)
            if match:
                kind, nomor, tahun = "UU", match.group(1), match.group(2)
            else:
                url = url_by_id.get(str(item.get("id")), "")
                slug_match = re.search(r"/([a-z]+)-no-(\d+)-tahun-(\d{4})", url, re.IGNORECASE)
                if slug_match:
                    slug_kind = slug_match.group(1).upper()
                    kind = {"UU": "UU", "UUD": "UUD", "PP": "PP", "PERPRES": "Perpres",
                            "PERPPU": "Perppu"}.get(slug_kind, slug_kind)
                    nomor, tahun = slug_match.group(2), slug_match.group(3)
                else:
                    year = item.get("year")
                    tahun = str(year) if year else None
        law_id = f"{kind}-{nomor}-{tahun}" if (nomor and tahun) else f"BPK-{item.get('id')}"
        if law_id in catalog:
            continue
        pdf = pdf_dir / f"{item.get('id')}.pdf"
        catalog[law_id] = {
            "law_id": law_id,
            "jenis": kind,
            "nomor": nomor,
            "tahun": tahun,
            "judul": title[:200],
            "bpk_id": str(item.get("id")),
            "pdf": str(pdf) if pdf.exists() else None,
        }
    return sorted(catalog.values(), key=lambda x: x["law_id"])
