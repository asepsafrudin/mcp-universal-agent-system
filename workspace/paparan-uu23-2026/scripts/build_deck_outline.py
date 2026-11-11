#!/usr/bin/env python3
"""Bangun outline kandidat slide L6 (TASK-279) dari registry sumber + pointer L4.

Keputusan owner (D1–D9 = A, 2026-10-25) yang diterapkan:
- D1: outline = keluaran kedua setelah registry sumber.
- D4: bagian spesifik `hlm N · card_path · region/role`; bbox hanya untuk `OK`.
- D5: bukti = `OK` + `NO_REGION`; residual dilaporkan terpisah, tidak pernah jadi bullet.
- D6: judul slide = judul kartu L3 berlabel `(draft)`.
- D8: semua halaman berbukti menjadi kandidat; tanpa seleksi editorial.
- D9: atribusi per sumber + disclaimer lisensi.

Prinsip:
- Tidak mengarang kutipan: bullet diambil apa adanya dari `teks` butir pointer.
- Tidak mengklaim presisi: `NO_REGION` tidak menampilkan bbox.
- Deterministik: urutan SRC → halaman menaik; tanpa timestamp.
- Mode aman: `--dry-run` default; `--only` hanya untuk pratinjau.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

import common

REGISTRY = common.REPORT_DIR / "sumber-paparan.json"
DEFAULT_OUT = common.REPORT_DIR / "outline-paparan.md"
POINTER_DIR = common.PROJECT / "storage" / "pointers"
SEMANTIC_DIR = common.PROJECT / "storage" / "semantic"

EVIDENCE_STATUS = ("OK", "NO_REGION", "ESTIMATED")
RESIDUAL_ORDER = (
    "L0_GAP", "L0_TERPOTONG", "NO_QUOTE", "TIDAK_LITERAL", "PARAFRASE",
    "TURUNAN", "HUMAN_VERIFIED", "AMBIGU",
)
BULLET_LIMIT = 320
TITLE_LIMIT = 110
CATATAN_LIMIT = 160


def clean_inline(text: str | None) -> str:
    text = re.sub(r"<[^>]+>", " ", str(text or ""))
    text = text.replace("\u00ad", "").replace("**", " ")
    return re.sub(r"\s+", " ", text).strip()


def cell(text: str | None, limit: int = BULLET_LIMIT) -> str:
    value = clean_inline(text).replace("|", "\\|")
    if limit and len(value) > limit:
        value = value[: limit - 1].rstrip() + "…"
    return value or "–"


def catatan_code(note: str | None) -> str | None:
    if not note:
        return None
    lowered = note.lower()
    if lowered.startswith("cocok ke token angka"):
        return "angka"
    if lowered.startswith("cocok ke nomor halaman"):
        return "halaman"
    return "ganda"


def is_evidence(record: dict) -> bool:
    return record.get("status") in EVIDENCE_STATUS


def load_registry(path: Path = REGISTRY) -> dict:
    if not path.exists():
        raise SystemExit(
            f"❌ registry sumber belum ada: {path}\n"
            "   jalankan: build_source_manifest.py --apply"
        )
    return json.loads(path.read_text(encoding="utf-8"))


def load_records(slug: str, pointer_dir: Path = POINTER_DIR) -> list[dict]:
    path = pointer_dir / f"{slug}.jsonl"
    if not path.exists():
        raise SystemExit(f"❌ pointer tidak ditemukan: {path}")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load_cards(slug: str, semantic_dir: Path = SEMANTIC_DIR) -> dict[int, dict]:
    path = semantic_dir / f"{slug}.json"
    if not path.exists():
        raise SystemExit(f"❌ kartu L3 tidak ditemukan: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {
        int(key): entry.get("card") or {}
        for key, entry in (payload.get("model_cards") or {}).items()
    }


def select_sources(sources: list[dict], only: list[str] | None) -> list[dict]:
    if not only:
        return sources
    wanted: set[str] = set()
    by_slug = {source["slug"]: source["source_id"] for source in sources}
    for raw in only:
        value = raw.strip()
        if not value:
            continue
        match = re.fullmatch(r"(?i)src-?(\d{1,3})", value)
        if match:
            wanted.add(f"SRC-{int(match.group(1)):03d}")
        elif value in by_slug:
            wanted.add(by_slug[value])
        else:
            raise SystemExit(f"❌ sumber tidak dikenal: {value}")
    unknown = wanted - {source["source_id"] for source in sources}
    if unknown:
        raise SystemExit("❌ sumber tidak ada di registry: " + ", ".join(sorted(unknown)))
    return [source for source in sources if source["source_id"] in wanted]


def evidence_id(source_id: str, record: dict) -> str:
    return f"[{source_id} · hlm {record['page']} · {record['card_path']}]"


def precision_suffix(record: dict) -> str:
    if record["status"] == "NO_REGION":
        return "`NO_REGION` · halaman saja"
    sumber = record.get("sumber") or {}
    role = sumber.get("region_id") or "region"
    label = f"`OK` · region `{role}`"
    bbox = sumber.get("bbox")
    if bbox and len(bbox) == 4:
        label += " · bbox `" + ",".join(f"{value:g}" for value in bbox) + "`"
    return label


def legal_summary(records: list[dict]) -> str:
    parts: list[str] = []
    seen: set[str] = set()
    for record in records:
        for ref in record.get("rujukan_hukum") or []:
            if ref.get("status") == "BERLAKU":
                continue
            label = f"`{ref.get('status') or 'INFO'}` \"{clean_inline(ref.get('teks'))}\""
            if ref.get("oleh"):
                label += f" → {ref['oleh']}"
            if label not in seen:
                seen.add(label)
                parts.append(label)
    return " · ".join(parts) or "–"


def catatan_summary(records: list[dict]) -> str:
    counter: Counter = Counter()
    for record in records:
        code = catatan_code(record.get("catatan"))
        if code:
            counter[code] += 1
    if not counter:
        return "–"
    return " · ".join(f"`{code}` {counter[code]}" for code in ("angka", "halaman", "ganda") if counter.get(code))


def residual_summary(records: list[dict]) -> str:
    if not records:
        return "–"
    return " · ".join(f"`{record['card_path']}` `{record['status']}`" for record in records)


def owner_label(candidate: dict) -> str:
    parts = [
        value
        for value in (candidate.get("nama"), candidate.get("jabatan"), candidate.get("institusi"))
        if value
    ]
    body = " — ".join(parts) if parts else "–"
    status = candidate.get("status") or "tidak_teridentifikasi"
    if status == "kandidat":
        return f"{body} · `belum terverifikasi`"
    return f"{body} · `belum terverifikasi` (`{status}`; perlu konfirmasi owner)"


def slide_lines(number: int, source: dict, page: int, card: dict, records: list[dict]) -> list[str]:
    source_id = source["source_id"]
    evidence = [record for record in records if is_evidence(record)]
    residual = [record for record in records if not is_evidence(record)]
    oke = sum(1 for record in evidence if record["status"] == "OK")
    no_region = len(evidence) - oke
    judul = clean_inline(card.get("judul")) or "tanpa judul"

    lines = [
        "",
        f"## S-{number:03d} · {cell(judul, TITLE_LIMIT)} (draft)",
        "",
        f"**Sumber:** `{source_id}` · hlm {page} · kartu `model_cards[{page}]`",
        f"**Pemilik kandidat:** {owner_label(source['pemilik_kandidat'])}",
        f"**Presisi halaman:** `OK` {oke} · `NO_REGION` {no_region}",
        "",
        "**Bukti:**",
        "",
    ]
    for record in evidence:
        lines.append(
            f"- “{cell(record['teks'], BULLET_LIMIT)}” {evidence_id(source_id, record)} · "
            f"{precision_suffix(record)}"
        )
    lines += [
        "",
        f"**Catatan audit:** {catatan_summary(evidence)}",
        f"**Rujukan hukum (non-`BERLAKU`):** {legal_summary(evidence)}",
        f"**Residual halaman ini (bukan bukti):** {residual_summary(residual)}",
    ]
    return lines


def collection(
    registry: dict,
    pointer_dir: Path = POINTER_DIR,
    semantic_dir: Path = SEMANTIC_DIR,
) -> tuple[list[dict], dict]:
    rows: list[dict] = []
    totals: Counter = Counter()
    for source in registry["sources"]:
        slug = source["slug"]
        records = load_records(slug, pointer_dir)
        cards = load_cards(slug, semantic_dir)
        by_page: dict[int, list[dict]] = {}
        for record in records:
            by_page.setdefault(record["page"], []).append(record)
        pages = sorted(page for page, items in by_page.items() if any(is_evidence(item) for item in items))
        cards_with_items = [
            page for page, card in sorted(cards.items()) if card.get("data") or card.get("kutipan")
        ]
        residual_only = sorted(
            page for page, items in by_page.items()
            if items and not any(is_evidence(item) for item in items)
        )
        rows.append(
            {
                "source": source,
                "records": records,
                "cards": cards,
                "pages": pages,
                "cards_with_items": cards_with_items,
                "cards_without_items": sorted(set(cards) - set(cards_with_items)),
                "residual_only_pages": residual_only,
            }
        )
        totals["kartu"] += len(cards)
        totals["kartu_berbutir"] += len(cards_with_items)
        totals["kartu_tanpa_butir"] += len(cards) - len(cards_with_items)
        totals["halaman_berbukti"] += len(pages)
        totals["bukti"] += sum(1 for record in records if is_evidence(record))
        totals["ok"] += sum(1 for record in records if record["status"] == "OK")
        totals["no_region"] += sum(1 for record in records if record["status"] == "NO_REGION")
        totals["residual"] += sum(1 for record in records if not is_evidence(record))
        totals["pemilik_terverifikasi"] += 1 if source["pemilik_kandidat"].get("terverifikasi") else 0
    return rows, dict(totals)


def summary_section(rows: list[dict], totals: dict) -> list[str]:
    verified = totals.get("pemilik_terverifikasi", 0)
    lines = [
        "## Ringkasan",
        "",
        "| Item | Jumlah |",
        "| :-- | --: |",
        f"| Sumber (SRC) | {len(rows)} |",
        f"| Kartu L3 | {totals['kartu']} |",
        f"| Kartu berbutir | {totals['kartu_berbutir']} |",
        f"| Halaman berbukti (kandidat slide) | {totals['halaman_berbukti']} |",
        f"| Bukti | {totals['bukti']} (`OK` {totals['ok']} · `NO_REGION` {totals['no_region']}) |",
        f"| Residual (tidak dipakai) | {totals['residual']} |",
        f"| Pemilik terverifikasi | {verified}/{len(rows)} |",
    ]
    deltas = [
        f"`{row['source']['source_id']} · hlm {page}`"
        for row in rows
        for page in row["residual_only_pages"]
    ]
    if deltas:
        lines += [
            "",
            f"**Selisih kartu berbutir vs kandidat slide:** {len(deltas)} halaman hanya berisi "
            "residual sehingga tidak menjadi slide: " + " · ".join(deltas) + ".",
        ]
    pptx = [
        row for row in rows
        if row["source"]["format"] == ".pptx"
    ]
    if pptx:
        parts = [
            f"`{row['source']['source_id']}` slide {row['source']['halaman_atau_slide']} vs "
            f"kartu {row['source']['jumlah_kartu']} (selisih {row['source']['selisih_kartu_halaman']})"
            for row in pptx
        ]
        lines += [
            "",
            "**PPTX:** " + " · ".join(parts)
            + ". `pages` manifest bernilai 0; jumlah slide diambil dari `total_halaman` frontmatter.",
        ]
    return lines


def residual_section(rows: list[dict]) -> list[str]:
    entries = [
        (row["source"]["source_id"], record)
        for row in rows
        for record in row["records"]
        if not is_evidence(record)
    ]
    lines = [
        "",
        "## Residual (bukan bukti)",
        "",
        f"**{len(entries)} butir** berstatus residual. Butir di bawah **tidak boleh** menjadi "
        "bullet slide dan tidak dihitung sebagai bukti.",
        "",
        "| SRC | Hlm | Butir | Status | Teks | Catatan |",
        "| :-- | --: | :-- | :-- | :-- | :-- |",
    ]
    for source_id, record in entries:
        lines.append(
            f"| {source_id} | {record['page']} | `{record['card_path']}` | `{record['status']}` | "
            f"{cell(record.get('teks'), 140)} | {cell(record.get('catatan'), CATATAN_LIMIT)} |"
        )
    return lines


def gaps_section(rows: list[dict]) -> list[str]:
    without_items = [
        (row["source"]["source_id"], page, clean_inline(row["cards"][page].get("judul")))
        for row in rows
        for page in row["cards_without_items"]
    ]
    residual_only = [
        (row["source"]["source_id"], page)
        for row in rows
        for page in row["residual_only_pages"]
    ]
    lines = [
        "",
        "## Kartu tanpa bukti",
        "",
        f"**{len(without_items)} kartu** tidak memiliki butir `data`/`kutipan` (tidak punya "
        f"pointer). **{len(residual_only)} halaman** berbutir tetapi seluruh butirnya residual. "
        "Keduanya tidak menjadi slide kandidat.",
    ]
    if without_items:
        lines += [
            "",
            "| SRC | Hlm | Judul kartu |",
            "| :-- | --: | :-- |",
        ]
        for source_id, page, judul in without_items:
            lines.append(f"| {source_id} | {page} | {cell(judul, 90)} |")
    if residual_only:
        lines += [
            "",
            "**Halaman berbutir tetapi hanya residual:** "
            + " · ".join(f"`{source_id} · hlm {page}`" for source_id, page in residual_only)
            + ".",
        ]
    return lines


def sumber_bukti_label(candidate: dict) -> str:
    source = candidate.get("sumber_bukti")
    if source == "l0_teks_halaman_1":
        return "teks L0"
    if source == "l0_lampiran_ocr_halaman_1":
        return "OCR hlm 1"
    return "–"


def sources_section(rows: list[dict]) -> list[str]:
    lines = [
        "",
        "## Sumber",
        "",
        "| SRC | Slug | Format | Halaman/Slide | sha256 | Bukti hlm 1 | Pemilik kandidat | Status |",
        "| :-- | :-- | :-- | --: | :-- | :-- | :-- | :-- |",
    ]
    for row in rows:
        source = row["source"]
        candidate = source["pemilik_kandidat"]
        lines.append(
            f"| {source['source_id']} | {source['slug']} | `{source['format']}` | "
            f"{source['halaman_atau_slide']} | `{source['sha256']}` | "
            f"{sumber_bukti_label(candidate)} | "
            f"{cell(owner_label(candidate), 220)} | `{candidate.get('status')}` |"
        )
    return lines


def render(registry: dict, pointer_dir: Path = POINTER_DIR, semantic_dir: Path = SEMANTIC_DIR) -> tuple[str, dict]:
    rows, totals = collection(registry, pointer_dir, semantic_dir)
    lines = [
        "# Outline Paparan UU 23/2014 — KANDIDAT",
        "",
        "> **Status: KANDIDAT, bukan deck final.** Satu slide = satu halaman kartu L3 yang",
        "> memiliki ≥1 bukti `OK`/`NO_REGION`. Judul memakai judul kartu L3 dan masih **draft**;",
        "> bullet adalah kutipan butir yang dapat diaudit ke `storage/pointers/`. Residual",
        "> **bukan bukti** dan tidak pernah menjadi bullet. Pemilik berstatus **kandidat**",
        "> sampai dikonfirmasi owner.",
        ">",
        "> **Kutipan untuk bahan internal; verifikasi lisensi dan kredit sebelum publikasi.**",
        "",
        "Dibangun dari `storage/reports/sumber-paparan.json` + `storage/pointers/*.jsonl`.",
        "",
    ]
    lines += summary_section(rows, totals)

    number = 0
    for row in rows:
        for page in row["pages"]:
            number += 1
            lines += slide_lines(
                number,
                row["source"],
                page,
                row["cards"].get(page, {}),
                [record for record in row["records"] if record["page"] == page],
            )

    lines += residual_section(rows)
    lines += gaps_section(rows)
    lines += sources_section(rows)
    lines += [
        "",
        "---",
        "",
        "> **Disclaimer:** kutipan untuk bahan internal. Verifikasi lisensi dan kredit per",
        "> sumber sebelum publikasi. Pemilik masih kandidat (`terverifikasi: false`) dan",
        "> outline ini bukan deck final.",
    ]
    text = "\n".join(lines).rstrip() + "\n"
    totals["slide"] = number
    return text, totals


def main() -> int:
    parser = argparse.ArgumentParser(description="Bangun outline kandidat slide L6.")
    parser.add_argument("--registry", default=str(REGISTRY))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--only", action="append", help="SRC-xxx atau slug (boleh diulang)")
    parser.add_argument("--apply", action="store_true", help="tulis berkas (default: dry-run)")
    parser.add_argument("--dry-run", action="store_true", help="tidak menulis berkas (default)")
    parser.add_argument("--preview", type=int, default=0, help="cetak N baris pertama")
    args = parser.parse_args()

    if args.apply and args.dry_run:
        parser.error("--apply dan --dry-run tidak dapat digabung")
    if args.apply and args.only:
        parser.error("--only hanya untuk pratinjau; jangan menulis keluaran parsial")

    registry = load_registry(Path(args.registry))
    registry = dict(registry)
    registry["sources"] = select_sources(registry["sources"], args.only)

    text, totals = render(registry)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()

    print(
        f"🗂️  {len(registry['sources'])} sumber · {totals['slide']} slide kandidat · "
        f"{totals['bukti']} bukti (OK {totals['ok']}, NO_REGION {totals['no_region']}) · "
        f"residual {totals['residual']} · pemilik terverifikasi "
        f"{totals['pemilik_terverifikasi']}/{len(registry['sources'])}"
    )
    print(f"🔑 sha256: {digest}")
    if args.preview:
        print("-" * 80)
        print("\n".join(text.splitlines()[: args.preview]))

    if args.apply:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"✅ {out}")
    else:
        print("🔎 dry-run: tidak ada berkas ditulis (pakai --apply untuk menulis)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
