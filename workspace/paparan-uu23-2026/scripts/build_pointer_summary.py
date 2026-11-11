#!/usr/bin/env python3
"""Bangun rangkuman pointer L5 dari bukti pointer L4 (TASK-278).

Keputusan owner (D1–D9, 2026-10-25) yang diterapkan:
- D1: enumerasi bukti per dokumen + ringkasan maksimum 5 poin per dokumen.
- D2: urutan dokumen → halaman → kartu.
- D3: `OK` + `NO_REGION` adalah bukti; residual dilaporkan terpisah dan tidak pernah
  masuk tabel bukti.
- D4: setiap butir menampilkan halaman, kutipan, dan region/role.
- D5: status hukum hanya yang bukan `BERLAKU`; jumlah `BERLAKU` dilaporkan per dokumen.
- D6: penanda catatan audit inline + tabel catatan per dokumen.
- D7: ID bukti `[<slug> hlm <N> · <card_path>]`.
- D8: satu berkas `storage/reports/rangkuman-pointer.md` + skrip ini.
- D9: `inti_pesan`/`poin` kartu hanya konteks berlabel "tanpa pointer".

Rangkuman tidak menambah klaim, tidak mengubah L0–L4, dan tidak memanggil model.
Mode aman: `--dry-run` adalah default; berkas hanya ditulis dengan `--apply`.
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

POINTER_DIR = common.PROJECT / "storage" / "pointers"
SEMANTIC_DIR = common.PROJECT / "storage" / "semantic"
DEFAULT_OUT = common.REPORT_DIR / "rangkuman-pointer.md"

EVIDENCE_STATUS = ("OK", "NO_REGION", "ESTIMATED")
RESIDUAL_ORDER = (
    "L0_GAP", "L0_TERPOTONG", "NO_QUOTE", "TIDAK_LITERAL", "PARAFRASE",
    "TURUNAN", "HUMAN_VERIFIED", "AMBIGU",
)
STATUS_ORDER = EVIDENCE_STATUS + RESIDUAL_ORDER
SUMMARY_POINTS = 5
TEXT_LIMIT = 260
CONTEXT_LIMIT = 240
CATATAN_LIMIT = 140


# --- pemuatan ---------------------------------------------------------------

def all_slugs(pointer_dir: Path = POINTER_DIR) -> list[str]:
    return sorted(path.stem for path in pointer_dir.glob("*.jsonl") if ".bak-" not in path.name)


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
    cards = {}
    for key, entry in (payload.get("model_cards") or {}).items():
        cards[int(key)] = entry.get("card") or {}
    return cards


# --- format -----------------------------------------------------------------

def clean_inline(text: str | None) -> str:
    text = re.sub(r"<[^>]+>", " ", str(text or ""))
    text = text.replace("\u00ad", "")
    return re.sub(r"\s+", " ", text).strip()


def cell(text: str | None, limit: int = TEXT_LIMIT) -> str:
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


def catatan_counts(records: list[dict]) -> Counter:
    counter: Counter = Counter()
    for rec in records:
        code = catatan_code(rec.get("catatan"))
        if code:
            counter[code] += 1
    return counter


def evidence_id(slug: str, rec: dict) -> str:
    return f"{slug} hlm {rec['page']} · {rec['card_path']}"


def is_evidence(rec: dict) -> bool:
    return rec.get("status") in EVIDENCE_STATUS


def precision_cell(rec: dict) -> str:
    sumber = rec.get("sumber") or {}
    if rec["status"] == "OK":
        role = sumber.get("region_id") or "region"
        return f"`OK` · `{role}`"
    return "`NO_REGION` · halaman"


def legal_cell(refs: list[dict] | None) -> str:
    parts: list[str] = []
    for ref in refs or []:
        if ref.get("status") == "BERLAKU":
            continue
        label = f"`{ref.get('status') or 'INFO'}` {ref.get('teks') or '–'}"
        if ref.get("oleh"):
            label += f" → {ref['oleh']}"
        parts.append(label)
    return "<br>".join(parts) or "–"


def legal_counts(records: list[dict]) -> Counter:
    counter: Counter = Counter()
    for rec in records:
        for ref in rec.get("rujukan_hukum") or []:
            counter[ref.get("status") or "INFO"] += 1
    return counter


def pick_representative(records: list[dict]) -> dict:
    def rank(rec: dict) -> tuple:
        length = len(clean_inline(rec["teks"]))
        return (
            0 if rec["status"] == "OK" else 1,
            0 if length >= 30 else 1,
            0 if not rec.get("catatan") else 1,
            0 if rec["kategori"] == "kutipan" else 1,
            -length,
            rec["page"],
            rec["card_path"],
        )

    return sorted(records, key=rank)[0]


def summary_points(cards: dict[int, dict], records: list[dict], limit: int = SUMMARY_POINTS) -> list[tuple[int, dict, int]]:
    """≤limit poin deterministik: halaman dengan bukti terbanyak (seri → halaman kecil)."""
    by_page: dict[int, list[dict]] = {}
    for rec in records:
        if is_evidence(rec):
            by_page.setdefault(rec["page"], []).append(rec)
    candidates = [
        (page, pick_representative(items), len(items))
        for page, items in by_page.items()
    ]
    candidates.sort(key=lambda item: (-item[2], item[0]))
    return sorted(candidates[:limit], key=lambda item: item[0])


# --- bagian keluaran --------------------------------------------------------

def coverage_table(rows: list[dict], totals: dict) -> list[str]:
    lines = [
        "## Cakupan",
        "",
        "| Dokumen | Kartu | Pointer | Bukti | `OK` | `NO_REGION` | Residual | Catatan audit |",
        "| :-- | --: | --: | --: | --: | --: | --: | --: |",
    ]
    for row in rows:
        lines.append(
            f"| {row['slug']} | {row['kartu']} | {row['pointer']} | {row['bukti']} | "
            f"{row['ok']} | {row['no_region']} | {row['residual']} | {row['catatan']} |"
        )
    lines.append(
        f"| **Total** | **{totals['kartu']}** | **{totals['pointer']}** | **{totals['bukti']}** | "
        f"**{totals['ok']}** | **{totals['no_region']}** | **{totals['residual']}** | "
        f"**{totals['catatan']}** |"
    )
    return lines


def empty_cards_section(rows: list[dict]) -> list[str]:
    entries = [item for row in rows for item in row["empty_cards"]]
    if not entries:
        return []
    lines = [
        "",
        "## Kartu tanpa butir",
        "",
        f"**{len(entries)}** kartu tidak memiliki butir `data`/`kutipan`, sehingga tidak punya "
        "pointer dan tidak masuk tabel bukti. Kartu tetap dihitung pada kolom **Kartu**.",
        "",
        "| Dokumen | Hlm | Judul | Alasan |",
        "| :-- | --: | :-- | :-- |",
    ]
    for entry in entries:
        lines.append(
            f"| {entry['slug']} | {entry['page']} | {cell(entry['judul'], 90)} | "
            f"{entry['alasan']} |"
        )
    return lines


def document_section(index: int, row: dict, records: list[dict], cards: dict[int, dict]) -> list[str]:
    slug = row["slug"]
    lines = [
        "",
        f"## {index}. {slug} ({row['kartu']} kartu · {row['pointer']} pointer)",
        "",
    ]
    catatan = catatan_counts(records)
    catatan_detail = " · ".join(f"{key} {catatan[key]}" for key in ("angka", "halaman", "ganda") if catatan.get(key))
    lines.append(
        f"- Bukti **{row['bukti']}** (`OK` {row['ok']} · `NO_REGION` {row['no_region']}) · "
        f"residual **{row['residual']}** · catatan audit **{row['catatan']}**"
        + (f" ({catatan_detail})" if catatan_detail else "")
        + "."
    )
    legal = legal_counts(records)
    if legal:
        legal_detail = " · ".join(
            f"**{key} {legal[key]}**" for key in sorted(legal) if key != "BERLAKU"
        )
        berlaku = f"**BERLAKU {legal['BERLAKU']}** (tidak dirinci)"
        lines.append(f"- Rujukan hukum: {berlaku}" + (f" · {legal_detail}" if legal_detail else "") + ".")
    else:
        lines.append("- Rujukan hukum: –.")

    points = summary_points(cards, records)
    if points:
        lines += ["", "### Ringkasan dokumen", ""]
        for page, rep, total in points:
            judul = clean_inline(cards.get(page, {}).get("judul")) or "tanpa judul"
            ekstra = f" · +{total - 1} bukti lain di halaman" if total > 1 else ""
            teks = clean_inline(rep["teks"])
            if len(teks) >= 30:
                isi = f"“{cell(teks, 200)}”"
            else:
                isi = f"{total} bukti pendek/angka; mis. `{cell(teks, 60)}`"
            lines.append(
                f"- **hlm {page} — {cell(judul, 90)}** — {isi} "
                f"`[{evidence_id(slug, rep)}]`{ekstra}"
            )

    pages = sorted({rec["page"] for rec in records})
    for page in pages:
        lines += page_section(slug, page, cards.get(page, {}), [rec for rec in records if rec["page"] == page])

    residual = [rec for rec in records if not is_evidence(rec)]
    if residual:
        lines += [
            "",
            f"### Residual dokumen ({len(residual)}) — bukan bukti",
            "",
            "| Hlm | Butir | Status | Teks | Catatan |",
            "| --: | :-- | :-- | :-- | :-- |",
        ]
        for rec in residual:
            lines.append(
                f"| {rec['page']} | `{rec['card_path']}` | `{rec['status']}` | "
                f"{cell(rec['teks'], 120)} | {cell(rec.get('catatan'), CATATAN_LIMIT)} |"
            )

    notes = [rec for rec in records if is_evidence(rec) and rec.get("catatan")]
    if notes:
        lines += [
            "",
            f"### Catatan audit dokumen ({len(notes)})",
            "",
            "| Hlm | Butir | Kode | Catatan |",
            "| --: | :-- | :-- | :-- |",
        ]
        for rec in notes:
            lines.append(
                f"| {rec['page']} | `{rec['card_path']}` | `{catatan_code(rec['catatan'])}` | "
                f"{cell(rec['catatan'], CATATAN_LIMIT)} |"
            )
    return lines


def page_section(slug: str, page: int, card: dict, records: list[dict]) -> list[str]:
    judul = clean_inline(card.get("judul")) or "tanpa judul"
    lines = ["", f"### hlm {page} — {cell(judul, 120)}", ""]
    inti = clean_inline(card.get("inti_pesan"))
    poin = len(card.get("poin") or [])
    if inti:
        suffix = f" ({poin} poin kartu tidak dirinci; lihat `l3-digest.md`)" if poin else ""
        lines.append(f"Konteks kartu (tanpa pointer, bukan bukti): {cell(inti, CONTEXT_LIMIT)}{suffix}")
        lines.append("")

    evidence = [rec for rec in records if is_evidence(rec)]
    residual = [rec for rec in records if not is_evidence(rec)]
    if evidence:
        lines += [
            "| Butir | Teks | Bukti | Presisi | Hukum | Catatan |",
            "| :-- | :-- | :-- | :-- | :-- | :-- |",
        ]
        for rec in evidence:
            lines.append(
                f"| `{rec['card_path']}` | {cell(rec['teks'])} | "
                f"`[{evidence_id(slug, rec)}]` | {precision_cell(rec)} | "
                f"{legal_cell(rec.get('rujukan_hukum'))} | "
                f"{('`' + catatan_code(rec['catatan']) + '`') if rec.get('catatan') else '–'} |"
            )
    else:
        lines.append("Tidak ada bukti valid di halaman ini; seluruh butir berstatus residual.")

    if residual:
        items = " · ".join(
            f"`{rec['card_path']}` `{rec['status']}`"
            + (f" — {cell(rec.get('catatan'), 70)}" if rec.get("catatan") else "")
            for rec in residual
        )
        lines += ["", f"**Residual halaman ini:** {items}"]
    return lines


def render(slugs: list[str], pointer_dir: Path, semantic_dir: Path) -> tuple[str, dict]:
    rows: list[dict] = []
    doc_records: dict[str, list[dict]] = {}
    doc_cards: dict[str, dict[int, dict]] = {}

    for slug in slugs:
        records = load_records(slug, pointer_dir)
        cards = load_cards(slug, semantic_dir)
        doc_records[slug] = records
        doc_cards[slug] = cards
        statuses = Counter(rec["status"] for rec in records)
        pages_with_records = {rec["page"] for rec in records}
        empty_cards = [
            {
                "slug": slug,
                "page": page,
                "judul": clean_inline(card.get("judul")),
                "alasan": "tidak ada butir `data`/`kutipan`",
            }
            for page, card in sorted(cards.items())
            if page not in pages_with_records
        ]
        rows.append({
            "slug": slug,
            "kartu": len(cards),
            "pointer": len(records),
            "bukti": sum(statuses.get(name, 0) for name in EVIDENCE_STATUS),
            "ok": statuses.get("OK", 0),
            "no_region": statuses.get("NO_REGION", 0),
            "residual": sum(statuses.get(name, 0) for name in RESIDUAL_ORDER),
            "catatan": sum(1 for rec in records if is_evidence(rec) and rec.get("catatan")),
            "empty_cards": empty_cards,
            "status": statuses,
        })

    rows.sort(key=lambda row: (-row["pointer"], row["slug"]))
    totals = {
        key: sum(row[key] for row in rows)
        for key in ("kartu", "pointer", "bukti", "ok", "no_region", "residual", "catatan")
    }
    global_status: Counter = Counter()
    for row in rows:
        global_status.update(row["status"])

    residual_detail = " · ".join(
        f"`{name}` {global_status[name]}" for name in RESIDUAL_ORDER if global_status.get(name)
    )
    lines = [
        "# Rangkuman Pointer Paparan — UU 23/2014",
        "",
        "> Ringkasan ini disusun deterministik dari pointer L4. Setiap butir bukti menunjuk",
        "> halaman L0 lewat ID `[<slug> hlm <N> · <card_path>]` yang dapat dicari langsung di",
        "> `storage/pointers/<slug>.jsonl`. Kartu L3 tetap draft; rangkuman bukan verdict.",
        ">",
        "> Legenda: `OK` = bukti punya region/bbox; `NO_REGION` = bukti hanya tingkat halaman",
        "> (tidak ada bbox). Status residual (`L0_GAP`, `PARAFRASE`, `TIDAK_LITERAL`, `TURUNAN`)",
        "> **bukan bukti** dan dilaporkan terpisah. `inti_pesan`/`poin` kartu berlabel",
        "> \"tanpa pointer\" dan tidak dihitung sebagai bukti.",
        "",
        f"- Dokumen: **{len(rows)}** · Kartu: **{totals['kartu']}** "
        f"({totals['kartu'] - sum(len(row['empty_cards']) for row in rows)} dengan butir · "
        f"{sum(len(row['empty_cards']) for row in rows)} tanpa butir)",
        f"- Pointer: **{totals['pointer']}** · Bukti: **{totals['bukti']}** "
        f"(`OK` {totals['ok']} · `NO_REGION` {totals['no_region']})",
        f"- Residual: **{totals['residual']}**" + (f" ({residual_detail})" if residual_detail else ""),
        f"- Catatan audit: **{totals['catatan']}**",
        "",
    ]
    lines += coverage_table(rows, totals)
    lines += empty_cards_section(rows)

    for index, row in enumerate(rows, start=1):
        lines += document_section(
            index, row, doc_records[row["slug"]], doc_cards[row["slug"]]
        )

    text = "\n".join(lines).rstrip() + "\n"
    return text, totals


# --- CLI --------------------------------------------------------------------

def parse_only(raw: list[str] | None) -> list[str] | None:
    if not raw:
        return None
    slugs: list[str] = []
    for chunk in raw:
        slugs.extend(part.strip() for part in chunk.split(",") if part.strip())
    return sorted(set(slugs))


def main() -> int:
    parser = argparse.ArgumentParser(description="Bangun rangkuman pointer L5 dari pointer L4.")
    parser.add_argument("--only", action="append", help="slug dokumen (boleh diulang/koma)")
    parser.add_argument("--all", action="store_true", help="seluruh dokumen (default)")
    parser.add_argument("--apply", action="store_true", help="tulis berkas (default: dry-run)")
    parser.add_argument("--dry-run", action="store_true", help="tidak menulis berkas (default)")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="berkas Markdown keluaran")
    parser.add_argument("--pointer-dir", default=str(POINTER_DIR))
    parser.add_argument("--semantic-dir", default=str(SEMANTIC_DIR))
    parser.add_argument("--preview", type=int, default=0, help="cetak N baris pertama ke stdout")
    args = parser.parse_args()

    if args.apply and args.dry_run:
        parser.error("--apply dan --dry-run tidak dapat digabung")

    slugs = parse_only(args.only) or all_slugs(Path(args.pointer_dir))
    missing = [slug for slug in slugs if not (Path(args.pointer_dir) / f"{slug}.jsonl").exists()]
    if missing:
        raise SystemExit("❌ dokumen tidak dikenal: " + ", ".join(missing))

    text, totals = render(slugs, Path(args.pointer_dir), Path(args.semantic_dir))
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()

    print(
        f"📚 {len(slugs)} dokumen · {totals['kartu']} kartu · {totals['pointer']} pointer · "
        f"bukti {totals['bukti']} (OK {totals['ok']}, NO_REGION {totals['no_region']}) · "
        f"residual {totals['residual']} · catatan audit {totals['catatan']}"
    )
    print(f"🔑 sha256: {digest}")
    if args.preview:
        print("-" * 60)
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
