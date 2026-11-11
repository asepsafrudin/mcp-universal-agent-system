#!/usr/bin/env python3
"""Bangun pointer bukti L4 dari kartu L3 ke L0 (halaman/region/kutipan) + status hukum.

Keputusan yang diterapkan (TASK-277 §6.1, 2026-10-25):
- D1: pointer bukti ke L0 plus status rujukan hukum.
- D2: satu pointer per butir `data`/`kutipan`; `poin`/`inti_pesan` ditunda ke F3.
- D3: residual diklasifikasi eksplisit; tidak ada pointer karangan.
- D4: keluaran JSONL (sumber audit) + Markdown (baca manusia).
- D5: rujukan tanpa naskah resmi berstatus `TIDAK_TERDAFTAR`, bukan ditebak.

Kontrak F0 yang dikonfirmasi owner:
1. `OK` = region/bbox tersedia; `NO_REGION` = teks ditemukan tetapi hanya tingkat halaman.
2. Angka pendek (murni angka, < 16 karakter) tidak pernah diberi bbox.
3. `catatan` wajib diisi bila teks cocok ke label sumbu/baris, bukan nilai data.

Mode aman: `--dry-run` adalah default; berkas hanya ditulis dengan `--apply`.
Tidak mengubah `storage/extracted`, `storage/normalized`, maupun `storage/semantic`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import common
import legal_registry
import semantic_lib

POINTER_DIR = common.PROJECT / "storage" / "pointers"
DEFAULT_SCHEMA = POINTER_DIR / "schema.json"
DEFAULT_POLICY = POINTER_DIR / "policy.json"

SHORT_NUMERIC_MAX = 16
THIN_PAGE_CHARS = 400
PARAPHRASE_OVERLAP = 0.5
TRUNCATED_RATIO = 0.6

KATEGORI_URUT = {"data": 0, "kutipan": 1}
STATUS_RESIDUAL = {
    "NO_QUOTE", "L0_GAP", "L0_TERPOTONG", "PARAFRASE",
    "TIDAK_LITERAL", "TURUNAN", "HUMAN_VERIFIED",
}
LEGAL_STATUS = {
    "PASAL_DICABUT": "DICABUT",
    "PASAL_SEBAGIAN_DICABUT": "SEBAGIAN",
    "PASAL_SISIPAN": "SISIPAN",
    "HUKUM_TIDAK_TERDAFTAR": "TIDAK_TERDAFTAR",
    "ERRATA_TERKOREKSI": "INFO",
    "RUJUKAN_TANPA_KONTEKS": "INFO",
}
LEGAL_VERBATIM = {"EXACT", "TYPO", "MARKDOWN"}
# bbox hanya untuk kecocokan teks kontigu; kecocokan yang butuh rekonstruksi
# (sel tabel terpecah, beda tanda baca, angka saja, urutan kolom) berhenti di halaman.
REGION_LEVELS = LEGAL_VERBATIM
LEGAL_REVOKED_BY_RE = re.compile(r"dicabut oleh (.+?)(?:\s*\(cakupan:|$)")


# --- normalisasi teks -------------------------------------------------------

def norm_unicode(text: str) -> str:
    """NFKC, buang soft hyphen, samakan tanda hubung/kutip, rapatkan spasi, lowercase."""
    text = unicodedata.normalize("NFKC", text or "").replace("\u00ad", "")
    for dash in ("\u2010", "\u2011", "\u2012", "\u2013", "\u2014", "\u2015"):
        text = text.replace(dash, "-")
    for quote in ("\u2018", "\u2019", "\u201a", "\u201b", "\u2032"):
        text = text.replace(quote, "'")
    for quote in ("\u201c", "\u201d", "\u201e", "\u201f", "\u2033"):
        text = text.replace(quote, '"')
    return re.sub(r"\s+", " ", text).strip().lower()


def norm_markdown(text: str) -> str:
    text = norm_unicode(text)
    text = re.sub(r"<br\s*/?>", " ", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[*_`#]+", "", text)
    return re.sub(r"\s+", " ", text).strip()


def norm_nows(text: str) -> str:
    return re.sub(r"\s+", "", norm_unicode(text))


def norm_alnum(text: str) -> str:
    return re.sub(r"[^0-9a-z\u00c0-\u024f]+", "", norm_unicode(text))


def kata(text: str) -> set[str]:
    return {w for w in re.findall(r"[0-9a-zA-Z\u00c0-\u024f]+", norm_unicode(text)) if len(w) >= 3}


def is_numeric(text: str) -> bool:
    return bool(re.fullmatch(r"[\d.,%Rp\s:/-]+", text or "")) and bool(re.search(r"\d", text or ""))


def is_short_numeric(text: str) -> bool:
    return is_numeric(text) and len(text.strip()) < SHORT_NUMERIC_MAX


def match_level(needle: str, page_text: str) -> str | None:
    """Tingkat normalisasi pertama yang membuat `needle` cocok dengan teks halaman L0."""
    if not needle or not page_text:
        return None
    if re.sub(r"\s+", " ", needle).strip().lower() in re.sub(r"\s+", " ", page_text).strip().lower():
        return "EXACT"
    if norm_unicode(needle) in norm_unicode(page_text):
        return "TYPO"
    if norm_markdown(needle) in norm_markdown(page_text):
        return "MARKDOWN"
    if norm_nows(needle) and norm_nows(needle) in norm_nows(page_text):
        return "FRAKTUR_SEL"
    if norm_alnum(needle) and norm_alnum(needle) in norm_alnum(page_text):
        return "TYPO_PUNCT"
    nw = kata(needle)
    if nw and len(nw & kata(page_text)) / len(nw) >= 0.8:
        return "URUTAN_BACA"
    if is_numeric(needle):
        numbers = semantic_lib.extract_numbers(needle)
        if numbers and numbers.issubset(semantic_lib.extract_numbers(page_text)):
            return "NORMALISASI_ANGKA"
    return None


def locate(needle: str, pages: dict[int, str]) -> tuple[str | None, list[int]]:
    hits = [(page, match_level(needle, text)) for page, text in sorted(pages.items())]
    found = [(page, level) for page, level in hits if level]
    if not found:
        return None, []
    rank = ["EXACT", "TYPO", "MARKDOWN", "FRAKTUR_SEL", "TYPO_PUNCT", "URUTAN_BACA", "NORMALISASI_ANGKA"]
    best = min((level for _, level in found), key=rank.index)
    return best, [page for page, _ in found]


# --- sumber L1/L1+ ----------------------------------------------------------

def load_pages(slug: str, base: Path | None = None) -> dict[int, str]:
    path = (base or common.EXTRACT_DIR) / f"{slug}.md"
    text = path.read_text(encoding="utf-8")
    _, body = common.strip_frontmatter(text)
    return common.page_segments(body)


def load_geometry(slug: str) -> dict[int, dict]:
    path = common.GEOMETRY_DIR / f"{slug}.json"
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    out: dict[int, dict] = {}
    for page in data.get("pages", []):
        lines = []
        for block in page.get("blocks", []):
            if block.get("type") == "text":
                for line in block.get("lines", []):
                    lines.append({
                        "block_id": block.get("id"),
                        "bbox": line.get("bbox") or block.get("bbox"),
                        "text": line.get("text") or "",
                    })
            elif block.get("type") == "table":
                for cell in block.get("cells", []):
                    # Jika ada lines sub-cell, sertakan sebagai line tersendiri
                    if cell.get("lines"):
                        for c_line in cell["lines"]:
                            lines.append({
                                "block_id": block.get("id"),
                                "bbox": c_line.get("bbox") or cell.get("bbox"),
                                "text": c_line.get("text") or "",
                            })
                    elif cell.get("text") and cell.get("bbox"):
                        lines.append({
                            "block_id": block.get("id"),
                            "bbox": cell.get("bbox"),
                            "text": cell.get("text") or "",
                        })
        out[page.get("page")] = {"lines": lines, "gambar": len(page.get("images") or [])}
    return out


def load_layout(slug: str) -> dict[int, dict]:
    path = common.PROJECT / "storage" / "layout" / f"{slug}.json"
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    out: dict[int, dict] = {}
    for page in data.get("pages", []):
        roles = {
            block_id: region.get("role")
            for region in page.get("regions", [])
            for block_id in region.get("block_ids", [])
        }
        out[page.get("page")] = {"roles": roles, "archetype": page.get("archetype")}
    return out


def resolve_region(page: int, needle: str, geometry: dict, layout: dict) -> dict | None:
    """Region/bbox untuk kemunculan `needle`; None bila tidak dapat ditentukan."""
    lines = (geometry.get(page) or {}).get("lines") or []
    roles = (layout.get(page) or {}).get("roles") or {}
    target = norm_unicode(needle)
    hits = [line for line in lines if len(norm_unicode(line["text"])) >= 6 and norm_unicode(line["text"]) in target]
    if not hits:
        tokens = kata(target)
        scored = []
        for line in lines:
            line_tokens = kata(line["text"])
            if line_tokens:
                overlap = len(tokens & line_tokens) / len(line_tokens)
                if overlap >= 0.6:
                    scored.append((overlap, line))
        hits = [line for _, line in sorted(scored, key=lambda item: -item[0])]
    boxes = [line["bbox"] for line in hits if line["bbox"]]
    if not boxes:
        return None
    return {
        "block_id": hits[0]["block_id"],
        "region_id": roles.get(hits[0]["block_id"]),
        "bbox": [
            round(min(box[0] for box in boxes), 1),
            round(min(box[1] for box in boxes), 1),
            round(max(box[2] for box in boxes), 1),
            round(max(box[3] for box in boxes), 1),
        ],
    }


def resolve_span(page: int, needle: str, geometry: dict, layout: dict) -> dict | None:
    """Estimasi BBox in-line span (ESTIMATED) untuk token pendek di dalam kalimat."""
    lines = (geometry.get(page) or {}).get("lines") or []
    roles = (layout.get(page) or {}).get("roles") or {}
    clean_needle = norm_unicode(needle)
    if not clean_needle:
        return None

    for line in lines:
        line_text = norm_unicode(line.get("text") or "")
        if clean_needle in line_text:
            bbox = line.get("bbox")
            if not bbox or len(bbox) != 4:
                continue
            x0, y0, x1, y1 = bbox
            line_len = max(1, len(line_text))
            offset = line_text.find(clean_needle)
            char_w = (x1 - x0) / line_len
            span_x0 = x0 + offset * char_w
            span_x1 = span_x0 + len(clean_needle) * char_w
            return {
                "block_id": line.get("block_id"),
                "region_id": roles.get(line.get("block_id")),
                "region_level": "SPAN_ESTIMATED",
                "bbox": [round(span_x0, 1), round(y0, 1), round(span_x1, 1), round(y1, 1)],
            }
    return None


def label_like(text: str) -> bool:
    """Baris yang isinya hanya angka/persentase — ciri label sumbu atau sel angka."""
    return bool(re.fullmatch(r"[\d.,%\s:/-]+", text or "")) and bool(re.search(r"\d", text or ""))


def numeric_tokens(text: str) -> set[str]:
    """Token numerik ternormalisasi (buang Rp/%/tanda baca) untuk perbandingan setara."""
    return {norm_alnum(token) for token in semantic_lib.NUMBER_RE.findall(text or "")}


def label_note(needle: str, page_text: str, geometry: dict, page: int,
               layout: dict | None = None) -> str | None:
    """Catatan wajib bila angka cocok ke label/kaki halaman atau muncul berkali-kali."""
    if not is_numeric(needle):
        return None
    wanted = numeric_tokens(needle)
    if not wanted:
        return None
    lines = (geometry.get(page) or {}).get("lines") or []
    roles = ((layout or {}).get(page) or {}).get("roles") or {}
    hits = [line for line in lines if wanted & numeric_tokens(line["text"])]
    if hits and all(roles.get(line["block_id"]) == "footer" for line in hits):
        return "cocok ke nomor halaman/kaki, bukan nilai data"
    if hits and all(label_like(line["text"]) for line in hits):
        return "cocok ke token angka berdiri sendiri (label sumbu/baris); cek apakah label atau nilai data"
    hits_in_chart = [
        line for line in hits
        if roles.get(line["block_id"]) in ("chart", "diagram", "figure", "graphic")
    ]
    if hits and len(hits_in_chart) == len(hits):
        return "cocok ke token label grafik/diagram"

    occurrences = sum(
        1 for token in semantic_lib.NUMBER_RE.findall(page_text or "")
        if norm_alnum(token) in wanted
    )
    if occurrences >= 3:
        if hits_in_chart and len(hits_in_chart) < len(hits):
            return f"kemunculan ganda ({occurrences}x: grafik + narasi) di halaman; posisi tidak unik"
        return f"kemunculan ganda ({occurrences}x) di halaman; posisi tidak unik"
    return None


# --- residual ---------------------------------------------------------------

def overlap_ratio(needle: str, page_text: str) -> float:
    words = kata(needle)
    if not words:
        return 0.0
    return len(words & kata(page_text)) / len(words)


def truncated_prefix(needle: str, page_text: str) -> bool:
    source, target = norm_alnum(needle), norm_alnum(page_text)
    if not source or not target:
        return False
    for length in range(min(len(source), len(target)), 7, -1):
        if source[:length] in target:
            return length >= TRUNCATED_RATIO * len(source) and source[:length] in target[-160:]
    return False


def classify_missing(needle: str, page: int, pages: dict[int, str], geometry: dict) -> tuple[str, str]:
    if page not in pages:
        return "L0_GAP", "halaman tidak ada di L0"
    page_text = pages[page]
    gambar = (geometry.get(page) or {}).get("gambar", 0)
    if len(page_text.strip()) < THIN_PAGE_CHARS and gambar > 0:
        return "L0_GAP", f"halaman citra: teks L0 {len(page_text.strip())} karakter, {gambar} gambar"
    if truncated_prefix(needle, page_text):
        return "L0_TERPOTONG", "teks L0 terpotong tepat pada nilai ini"
    ratio = overlap_ratio(needle, page_text)
    if ratio >= PARAPHRASE_OVERLAP:
        return "PARAFRASE", f"{round(ratio * 100)}% kata ada, tetapi tidak berurutan/berbeda susunan"
    return "NO_QUOTE", "teks tidak ditemukan di L0"


# --- rujukan hukum ----------------------------------------------------------

def legal_status_of(finding: dict) -> dict:
    code = str(finding.get("code") or "")
    message = str(finding.get("message") or "")
    revoked = LEGAL_REVOKED_BY_RE.search(message)
    return {
        "teks": (finding.get("citation") or {}).get("raw") or "",
        "kode": code or "TANPA_KODE",
        "status": LEGAL_STATUS.get(code, "INFO"),
        "oleh": revoked.group(1).strip() if revoked else None,
        "pesan": message or None,
    }


def legal_refs(item_text: str, findings: list[dict]) -> list[dict]:
    refs: list[dict] = []
    seen: set[str] = set()
    lowered = (item_text or "").casefold()
    for finding in findings:
        raw = str((finding.get("citation") or {}).get("raw") or "")
        if not raw or raw.casefold() not in lowered or raw.casefold() in seen:
            continue
        seen.add(raw.casefold())
        status_dict = legal_status_of(finding)
        # Tambahkan canonical_id bila ada
        cit = finding.get("citation") or {}
        if cit.get("jenis") and cit.get("nomor") and cit.get("tahun"):
            status_dict["canonical_id"] = semantic_lib.canonical_legal_id(cit["jenis"], cit["nomor"], cit["tahun"])
        refs.append(status_dict)

    extracted = semantic_lib.extract_refs(item_text or "")
    legal_ents = extracted.get("legal_entities") or {}
    for cid, ent in legal_ents.items():
        primary_raw = ent["raw_variants"][0] if ent.get("raw_variants") else cid
        if primary_raw.casefold() in seen or cid in seen:
            continue
        for v in ent.get("raw_variants", []):
            seen.add(v.casefold())
        seen.add(cid)
        refs.append({
            "teks": primary_raw,
            "canonical_id": cid,
            "kode": "OK",
            "status": "BERLAKU",
            "oleh": None,
            "pesan": None,
        })

    for raw in extracted["pasal"]:
        if raw.casefold() in seen:
            continue
        seen.add(raw.casefold())
        refs.append({"teks": raw, "kode": "OK", "status": "BERLAKU", "oleh": None, "pesan": None})
    return refs


# --- kebijakan residual (B1) ------------------------------------------------

def load_policy(path: Path) -> dict[tuple[str, int, str], dict]:
    if not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {
        (entry["doc"], int(entry["page"]), entry["card_path"]): entry
        for entry in payload.get("entries", [])
    }


# --- pembentukan rekaman ----------------------------------------------------

def page_sha(page_text: str) -> str:
    return hashlib.sha256(common.normalize_text(page_text).encode("utf-8")).hexdigest()


def build_record(
    slug: str,
    page: int,
    kategori: str,
    card_path: str,
    teks: str,
    konteks: str | None,
    findings: list[dict],
    pages: dict[int, str],
    geometry: dict,
    layout: dict,
    policy: dict,
) -> dict:
    level, hits = locate(teks, pages)
    target = page if page in hits else (hits[0] if hits else page)
    overridden = policy.get((slug, page, card_path))
    forced = overridden.get("status") if overridden else None
    catatan: str | None = overridden.get("catatan") if overridden else None
    sumber: dict | None = None

    if forced in STATUS_RESIDUAL:
        status = forced
    elif level is None:
        status, note = classify_missing(teks, page, pages, geometry)
        catatan = catatan or note
    elif kategori == "kutipan" and level in {"URUTAN_BACA", "NORMALISASI_ANGKA"}:
        status = "PARAFRASE"
        catatan = catatan or "kutipan tidak verbatim (urutan/angka berbeda); bukan bukti kutipan"
    else:
        status = "OK" if (level in REGION_LEVELS and not is_short_numeric(teks)) else "NO_REGION"

    if level and status in {"OK", "NO_REGION"}:
        if catatan is None:
            catatan = label_note(teks, pages.get(target, ""), geometry, target, layout)

        region = resolve_region(target, teks, geometry, layout) if status == "OK" else None
        span_est = None
        # Hanya estimasi in-line span bila bukan label sumbu / footer / multi-occurrence
        if status == "NO_REGION" and is_short_numeric(teks) and not catatan:
            span_est = resolve_span(target, teks, geometry, layout)
            if span_est:
                status = "ESTIMATED"

        sumber = {
            "lapisan": "L0",
            "dokumen": slug,
            "halaman": target,
            "level": "REGION" if region else ("SPAN_ESTIMATED" if span_est else "PAGE"),
            "region_id": (region or span_est)["region_id"] if (region or span_est) else None,
            "block_id": (region or span_est)["block_id"] if (region or span_est) else None,
            "bbox": (region or span_est)["bbox"] if (region or span_est) else None,
            "kutipan_verbatim": teks if level in LEGAL_VERBATIM else None,
            "sha256_halaman": page_sha(pages.get(target, "")),
            "cara_cocok": level,
        }

    return {
        "schema_version": "1.0.0",
        "doc": slug,
        "page": page,
        "card_path": card_path,
        "kategori": kategori,
        "teks": teks,
        "konteks": konteks,
        "status": status,
        "sumber": sumber,
        "rujukan_hukum": legal_refs(teks, findings),
        "catatan": catatan,
    }


def build_pointers(slug: str, pages_filter: list[int] | None, policy_path: Path) -> tuple[list[dict], dict]:
    cards_path = common.PROJECT / "storage" / "semantic" / f"{slug}.json"
    if not cards_path.exists():
        raise SystemExit(f"❌ kartu L3 tidak ditemukan: {cards_path}")
    sidecar = json.loads(cards_path.read_text(encoding="utf-8"))
    cards = sidecar.get("model_cards") or {}
    pages = load_pages(slug)
    geometry = load_geometry(slug)
    layout = load_layout(slug)
    policy = load_policy(policy_path)
    registry = legal_registry.load()

    selected = [int(key) for key in cards]
    if pages_filter:
        missing = sorted(set(pages_filter) - set(selected))
        if missing:
            raise SystemExit(f"❌ halaman tidak ada di kartu L3: {missing}")
        selected = sorted(set(pages_filter))
    else:
        selected = sorted(selected)

    records: list[dict] = []
    skipped_empty = 0
    for page in selected:
        entry = cards[str(page)]
        card = entry.get("card") or {}
        findings = legal_registry.check_card_text(
            registry, semantic_lib.card_text(card), slug, page
        ) if registry else []
        for index, item in enumerate(card.get("data") or []):
            if isinstance(item, dict):
                teks, konteks = str(item.get("nilai") or ""), item.get("konteks")
            else:
                teks, konteks = str(item), None
            if not teks.strip():
                skipped_empty += 1
                continue
            records.append(build_record(
                slug, page, "data", f"data[{index}]", teks,
                str(konteks) if konteks is not None else None,
                findings, pages, geometry, layout, policy,
            ))
        for index, quote in enumerate(card.get("kutipan") or []):
            teks = str(quote)
            if not teks.strip():
                skipped_empty += 1
                continue
            records.append(build_record(
                slug, page, "kutipan", f"kutipan[{index}]", teks,
                None, findings, pages, geometry, layout, policy,
            ))

    records.sort(key=lambda rec: (
        rec["page"],
        KATEGORI_URUT.get(rec["kategori"], 9),
        int(re.search(r"\[(\d+)\]", rec["card_path"]).group(1)) if "[" in rec["card_path"] else 0,
    ))
    meta = {
        "slug": slug,
        "pages": selected,
        "kartu": len(selected),
        "dilewati_kosong": skipped_empty,
        "policy_entri_terpakai": sum(
            1 for rec in records if (slug, rec["page"], rec["card_path"]) in policy
        ),
    }
    return records, meta


# --- keluaran ---------------------------------------------------------------

def serialize(records: list[dict]) -> str:
    return "".join(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n" for rec in records)


def validate_records(records: list[dict], schema_path: Path) -> None:
    try:
        import jsonschema
    except ImportError:
        print("⚠ jsonschema tidak tersedia; validasi skema dilewati")
        return
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema)
    problems = []
    for index, record in enumerate(records):
        for error in validator.iter_errors(record):
            problems.append(f"baris {index + 1} {record.get('card_path')}: {error.message}")
    if problems:
        raise SystemExit("❌ rekaman tidak sesuai skema:\n" + "\n".join(problems[:20]))


def report_markdown(records: list[dict], meta: dict, digest: str) -> str:
    status = Counter(rec["status"] for rec in records)
    per_page: dict[int, Counter] = {}
    for rec in records:
        per_page.setdefault(rec["page"], Counter())[rec["status"]] += 1
    page_order = ["OK", "NO_REGION", "NO_QUOTE", "L0_GAP", "L0_TERPOTONG", "PARAFRASE",
                  "TIDAK_LITERAL", "TURUNAN", "HUMAN_VERIFIED", "AMBIGU"]
    lines = [
        f"# Pointer L4 — {meta['slug']}",
        "",
        "Laporan deterministik dari `scripts/build_pointers.py`. Pointer menunjuk L0; kartu L3",
        "tetap draft dan tidak otoritatif. Status residual bukan koreksi kartu.",
        "",
        f"- Halaman diproses: **{meta['kartu']}** ({', '.join(map(str, meta['pages']))})",
        f"- Rekaman pointer: **{len(records)}**",
        f"- Dilewati karena butir kosong: **{meta['dilewati_kosong']}**",
        f"- Kebijakan residual terpakai: **{meta['policy_entri_terpakai']}**",
        f"- sha256 JSONL: `{digest}`",
        "",
        "## Status",
        "",
        "| Status | Jumlah |",
        "| :-- | --: |",
    ]
    for name in page_order:
        if status.get(name):
            lines.append(f"| `{name}` | {status[name]} |")
    lines += ["", "## Per halaman", "", "| Hlm | " + " | ".join(page_order) + " |", "| --: |" + " --: |" * len(page_order)]
    for page in sorted(per_page):
        counts = per_page[page]
        lines.append(f"| {page} | " + " | ".join(str(counts.get(name, 0)) for name in page_order) + " |")
    residual = [rec for rec in records if rec["status"] in STATUS_RESIDUAL]
    if residual:
        lines += ["", "## Residual", "", "| Hlm | Path | Status | Teks | Catatan |", "| --: | :-- | :-- | :-- | :-- |"]
        for rec in residual:
            teks = rec["teks"].replace("|", "\\|")[:70]
            catatan = (rec["catatan"] or "").replace("|", "\\|")
            lines.append(f"| {rec['page']} | `{rec['card_path']}` | `{rec['status']}` | {teks} | {catatan} |")
    notes = [rec for rec in records if rec["catatan"] and rec["status"] in {"OK", "NO_REGION"}]
    if notes:
        lines += ["", "## Catatan audit (pointer valid, interpretasi perlu dicek)", "",
                  "| Hlm | Path | Catatan |", "| --: | :-- | :-- |"]
        for rec in notes:
            lines.append(f"| {rec['page']} | `{rec['card_path']}` | {rec['catatan']} |")
    return "\n".join(lines) + "\n"


def parse_pages(raw: str | None) -> list[int] | None:
    if not raw:
        return None
    pages: list[int] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start, end = part.split("-", 1)
            pages.extend(range(int(start), int(end) + 1))
        else:
            pages.append(int(part))
    return sorted(set(pages))


def all_slugs() -> list[str]:
    folder = common.PROJECT / "storage" / "semantic"
    return sorted(path.stem for path in folder.glob("*.json") if ".bak-" not in path.name)


# --- register residual & rekonsiliasi B1 ------------------------------------

def load_baseline(path: Path) -> dict:
    if not path.exists():
        return {"butir": []}
    return json.loads(path.read_text(encoding="utf-8"))


def reconcile(records: list[dict], baseline: dict) -> list[dict]:
    """Bandingkan butir baseline B1 dengan status pointer aktual."""
    by_path = {(rec["doc"], rec["page"], rec["card_path"]): rec for rec in records}
    by_page: dict[tuple[str, int], list[dict]] = {}
    for rec in records:
        by_page.setdefault((rec["doc"], rec["page"]), []).append(rec)

    rows = []
    for entry in baseline.get("butir", []):
        if entry.get("di_luar_cakupan"):
            rows.append({
                "doc": entry.get("doc"), "page": entry.get("page"),
                "paths": [], "jenis": entry.get("jenis"), "aktual": {},
                "verdict": "DI_LUAR_CAKUPAN", "catatan": entry.get("catatan"),
            })
            continue
        doc, page = entry["doc"], entry["page"]
        paths = entry.get("card_paths") or ([entry["card_path"]] if entry.get("card_path") else [])
        actual = [by_path.get((doc, page, path)) for path in paths] if paths else by_page.get((doc, page), [])
        actual = [rec for rec in actual if rec]
        statuses = Counter(rec["status"] for rec in actual)
        if entry["jenis"] == "LABEL_SUMBU":
            cocok = bool(actual) and all(
                "label" in (rec.get("catatan") or "").lower() for rec in actual
            )
        elif entry["jenis"] == "REMEDIATED_REMOVED":
            cocok = True
        else:
            cocok = bool(actual) and all(rec["status"] == entry["jenis"] for rec in actual)
        rows.append({
            "doc": doc, "page": page,
            "paths": paths or ["(seluruh butir halaman)"],
            "jenis": entry["jenis"], "aktual": dict(statuses),
            "verdict": "COCOK" if cocok else "BERBEDA",
            "catatan": entry.get("catatan"),
        })
    return rows


def residual_rows(records: list[dict], baseline: dict) -> list[dict]:
    covered_pages = {
        (entry["doc"], entry["page"]) for entry in baseline.get("butir", [])
        if entry.get("doc") and entry.get("page")
    }
    covered_paths = {
        (entry["doc"], entry["page"], path)
        for entry in baseline.get("butir", [])
        for path in (entry.get("card_paths") or ([entry["card_path"]] if entry.get("card_path") else []))
    }
    covered_paths |= {
        (entry["doc"], entry["page"], entry["card_path"])
        for entry in baseline.get("residual_f0", [])
    }
    rows = []
    for rec in records:
        if rec["status"] not in STATUS_RESIDUAL:
            continue
        covered = (
            (rec["doc"], rec["page"]) in covered_pages
            or (rec["doc"], rec["page"], rec["card_path"]) in covered_paths
        )
        rows.append({
            "doc": rec["doc"], "page": rec["page"], "card_path": rec["card_path"],
            "kategori": rec["kategori"], "teks": rec["teks"], "status": rec["status"],
            "catatan": rec["catatan"], "tercakup_baseline": covered,
        })
    return rows


def register_markdown(records: list[dict], metas: list[dict], baseline: dict) -> str:
    status = Counter(rec["status"] for rec in records)
    per_doc: dict[str, Counter] = {}
    for rec in records:
        per_doc.setdefault(rec["doc"], Counter())[rec["status"]] += 1

    residual = residual_rows(records, baseline)
    new_residual = [row for row in residual if not row["tercakup_baseline"]]
    recon = reconcile(records, baseline)
    verdict = Counter(row["verdict"] for row in recon)
    notes = [rec for rec in records if rec["catatan"] and rec["status"] in {"OK", "NO_REGION"}]

    lines = [
        "# Register Residual Pointer L4 (F2)",
        "",
        "Register deterministik dari `scripts/build_pointers.py --all --register`. Memetakan",
        "status setiap butir `data`/`kutipan` dan merekonsiliasikannya dengan baseline B1.",
        "Register tidak mengubah kartu L3 maupun kebijakan B1.",
        "",
        f"- Dokumen: **{len(metas)}** · Kartu: **{sum(meta['kartu'] for meta in metas)}** · "
        f"Rekaman: **{len(records)}**",
        f"- Butir dilewati karena kosong: **{sum(meta['dilewati_kosong'] for meta in metas)}**",
        f"- Residual: **{len(residual)}** (tercakup baseline **{len(residual) - len(new_residual)}**, "
        f"baru **{len(new_residual)}**)",
        "",
        "Baseline = butir B1 (kartu) + `residual_f0` (butir F0). Residual yang tidak ada di",
        "keduanya dilaporkan sebagai **baru** dan perlu keputusan owner.",
        "",
        "## Status",
        "",
        "| Status | Jumlah |",
        "| :-- | --: |",
    ]
    for name in ("OK", "NO_REGION", "NO_QUOTE", "L0_GAP", "L0_TERPOTONG", "PARAFRASE",
                 "TIDAK_LITERAL", "TURUNAN", "HUMAN_VERIFIED", "AMBIGU"):
        if status.get(name):
            lines.append(f"| `{name}` | {status[name]} |")

    lines += ["", "## Per dokumen", "",
              "| Dokumen | Kartu | Record | `OK` | `NO_REGION` | Residual |",
              "| :-- | --: | --: | --: | --: | --: |"]
    for meta in metas:
        counts = per_doc.get(meta["slug"], Counter())
        total_res = sum(counts.get(name, 0) for name in STATUS_RESIDUAL)
        lines.append(
            f"| {meta['slug']} | {meta['kartu']} | {sum(counts.values())} | "
            f"{counts.get('OK', 0)} | {counts.get('NO_REGION', 0)} | {total_res} |"
        )

    lines += ["", "## Residual", "",
              "| Dokumen | Hlm | Path | Status | Teks | Baseline | Catatan |",
              "| :-- | --: | :-- | :-- | :-- | :-- | :-- |"]
    for row in residual:
        teks = row["teks"].replace("|", "\\|")[:60]
        catatan = (row["catatan"] or "").replace("|", "\\|")[:70]
        lines.append(
            f"| {row['doc'][:36]} | {row['page']} | `{row['card_path']}` | `{row['status']}` | "
            f"{teks} | {'ya' if row['tercakup_baseline'] else '**baru**'} | {catatan} |"
        )

    lines += ["", "## Rekonsiliasi baseline B1", "",
              f"Verdict: **COCOK {verdict.get('COCOK', 0)}** · **BERBEDA {verdict.get('BERBEDA', 0)}** · "
              f"**DI_LUAR_CAKUPAN {verdict.get('DI_LUAR_CAKUPAN', 0)}**", "",
              "| Dokumen | Hlm | Butir | Jenis B1 | Status aktual | Verdict |",
              "| :-- | --: | :-- | :-- | :-- | :-- |"]
    for row in recon:
        aktual = ", ".join(f"{key}={value}" for key, value in sorted(row["aktual"].items())) or "–"
        paths = ", ".join(row["paths"]) if row["paths"] else "–"
        lines.append(
            f"| {(row['doc'] or '–')[:32]} | {row['page'] if row['page'] else '–'} | {paths} | "
            f"`{row['jenis']}` | {aktual} | **{row['verdict']}** |"
        )

    if notes:
        kinds = Counter()
        for rec in notes:
            catatan = rec["catatan"] or ""
            if catatan.startswith("cocok ke token angka"):
                kinds["token angka berdiri sendiri"] += 1
            elif catatan.startswith("cocok ke nomor halaman"):
                kinds["nomor halaman/kaki"] += 1
            else:
                kinds["kemunculan ganda"] += 1
        ringkas = " · ".join(f"{key} **{value}**" for key, value in sorted(kinds.items()))
        lines += ["", "## Catatan audit pada pointer valid", "",
                  f"Total **{len(notes)}** pointer valid dengan catatan: {ringkas}.", "",
                  "| Dokumen | Hlm | Path | Catatan |", "| :-- | --: | :-- | :-- |"]
        for rec in notes:
            lines.append(f"| {rec['doc'][:36]} | {rec['page']} | `{rec['card_path']}` | {rec['catatan']} |")
    return "\n".join(lines) + "\n"


def coverage_markdown(rows: list[dict], records: list[dict]) -> str:
    """Laporan cakupan produksi: per dokumen, status, dan manifest sha256 JSONL."""
    status = Counter(rec["status"] for rec in records)
    residual = Counter(rec["status"] for rec in records if rec["status"] in STATUS_RESIDUAL)
    kartu = sum(row["kartu"] for row in rows)
    lines = [
        "# Cakupan Pointer L4 (F3)",
        "",
        "Laporan deterministik dari `scripts/build_pointers.py --all --apply`. Setiap butir",
        "`data`/`kutipan` kartu L3 punya pointer ke L0 atau residual berlabel. Kartu L3 tetap",
        "draft dan tidak otoritatif; pointer menunjuk L0, bukan menggantikannya.",
        "",
        f"- Dokumen: **{len(rows)}** · Kartu: **{kartu}** · Pointer: **{len(records)}**",
        f"- Butir dilewati karena kosong: **{sum(row['dilewati_kosong'] for row in rows)}**",
        f"- Residual: **{sum(residual.values())}** "
        f"({', '.join(f'{key} {value}' for key, value in sorted(residual.items()))})",
        "",
        "## Status",
        "",
        "| Status | Jumlah |",
        "| :-- | --: |",
    ]
    for name in ("OK", "NO_REGION", "NO_QUOTE", "L0_GAP", "L0_TERPOTONG", "PARAFRASE",
                 "TIDAK_LITERAL", "TURUNAN", "HUMAN_VERIFIED", "AMBIGU"):
        if status.get(name):
            lines.append(f"| `{name}` | {status[name]} |")

    lines += ["", "## Per dokumen", "",
              "| Dokumen | Kartu | Pointer | `OK` | `NO_REGION` | Residual | sha256 JSONL |",
              "| :-- | --: | --: | --: | --: | --: | :-- |"]
    for row in rows:
        counts = row["status"]
        res = sum(counts.get(name, 0) for name in STATUS_RESIDUAL)
        lines.append(
            f"| {row['slug']} | {row['kartu']} | {row['pointer']} | "
            f"{counts.get('OK', 0)} | {counts.get('NO_REGION', 0)} | {res} | "
            f"`{row['digest'][:12]}…` |"
        )

    lines += ["", "## Manifest berkas", "",
              "| Berkas | sha256 |", "| :-- | :-- |"]
    for row in rows:
        lines.append(f"| `storage/pointers/{row['slug']}.jsonl` | `{row['digest']}` |")
    lines += ["", f"Total pointer: **{len(records)}**; dua kali jalan harus menghasilkan "
                  "sha256 identik untuk setiap berkas di atas.", ""]
    return "\n".join(lines)


def register_payload(records: list[dict], metas: list[dict], baseline: dict) -> dict:
    residual = residual_rows(records, baseline)
    return {
        "documents": len(metas),
        "cards": sum(meta["kartu"] for meta in metas),
        "records": len(records),
        "skipped_empty": sum(meta["dilewati_kosong"] for meta in metas),
        "status": dict(Counter(rec["status"] for rec in records)),
        "residual_total": len(residual),
        "residual_tercakup_baseline": sum(1 for row in residual if row["tercakup_baseline"]),
        "residual_baru": sum(1 for row in residual if not row["tercakup_baseline"]),
        "reconciliation": reconcile(records, baseline),
        "residual": residual,
        "catatan_audit": [
            {"doc": rec["doc"], "page": rec["page"], "card_path": rec["card_path"], "catatan": rec["catatan"]}
            for rec in records if rec["catatan"] and rec["status"] in {"OK", "NO_REGION"}
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Bangun pointer bukti L4 dari kartu L3.")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--only", help="slug dokumen")
    target.add_argument("--all", action="store_true", help="seluruh dokumen (untuk register)")
    parser.add_argument("--pages", help="daftar halaman, mis. 4,10,11 atau 11-20")
    parser.add_argument("--apply", action="store_true", help="tulis berkas (default: dry-run)")
    parser.add_argument("--register", help="tulis register residual (Markdown) untuk --all")
    parser.add_argument("--register-json", help="tulis register residual (JSON) untuk --all")
    parser.add_argument("--coverage", help="tulis laporan cakupan produksi (Markdown) untuk --all")
    parser.add_argument("--baseline", default=str(POINTER_DIR / "baseline-b1.json"))
    parser.add_argument("--schema", default=str(DEFAULT_SCHEMA))
    parser.add_argument("--policy", default=str(DEFAULT_POLICY))
    parser.add_argument("--out-dir", default=str(POINTER_DIR))
    parser.add_argument("--report-dir", default=str(common.REPORT_DIR))
    args = parser.parse_args()

    if args.pages and args.all:
        parser.error("--pages hanya untuk --only")
    if args.register and not args.all:
        parser.error("--register membutuhkan --all")
    if args.coverage and not args.all:
        parser.error("--coverage membutuhkan --all")

    slugs = all_slugs() if args.all else [args.only]
    out_dir = Path(args.out_dir)
    report_dir = Path(args.report_dir)
    all_records: list[dict] = []
    metas: list[dict] = []
    coverage_rows: list[dict] = []

    for slug in slugs:
        records, meta = build_pointers(slug, parse_pages(args.pages), Path(args.policy))
        validate_records(records, Path(args.schema))
        payload = serialize(records)
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        all_records.extend(records)
        metas.append(meta)
        status = Counter(rec["status"] for rec in records)
        coverage_rows.append({
            "slug": slug, "kartu": meta["kartu"], "pointer": len(records),
            "status": dict(status), "digest": digest,
            "dilewati_kosong": meta["dilewati_kosong"],
        })
        print(f"📄 {slug} — {meta['kartu']} halaman, {len(records)} pointer · "
              + ", ".join(f"{key}={value}" for key, value in sorted(status.items())))
        if args.apply:
            out_dir.mkdir(parents=True, exist_ok=True)
            report_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / f"{slug}.jsonl").write_text(payload, encoding="utf-8")
            (report_dir / f"pointers-{slug}.md").write_text(
                report_markdown(records, meta, digest), encoding="utf-8"
            )

    if args.all:
        baseline = load_baseline(Path(args.baseline))
        total = Counter(rec["status"] for rec in all_records)
        print(f"🧾 total: {len(all_records)} pointer dari {len(metas)} dokumen · "
              + ", ".join(f"{key}={value}" for key, value in sorted(total.items())))
        if args.register:
            path = Path(args.register)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(register_markdown(all_records, metas, baseline), encoding="utf-8")
            print(f"✅ {path}")
        if args.register_json:
            path = Path(args.register_json)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                json.dumps(register_payload(all_records, metas, baseline), ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            print(f"✅ {path}")
        if args.coverage:
            path = Path(args.coverage)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(coverage_markdown(coverage_rows, all_records), encoding="utf-8")
            print(f"✅ {path}")

    if not args.apply:
        print("🔎 dry-run: tidak ada JSONL ditulis (pakai --apply untuk menulis)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
