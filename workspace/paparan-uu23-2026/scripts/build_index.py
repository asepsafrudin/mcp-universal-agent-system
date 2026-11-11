#!/usr/bin/env python3
"""Bangun indeks per dokumen dan INDEX.md master dari hasil ekstraksi + verdict."""

from __future__ import annotations

import argparse
import re
import time
from collections import Counter
from pathlib import Path

import common


def load_fidelity() -> dict[str, dict]:
    path = common.REPORT_DIR / "fidelity.json"
    if not path.exists():
        return {}
    payload = common.read_json(path)
    return {item["slug"]: item for item in payload.get("documents", [])}


def topic_terms(body: str, limit: int = 15) -> list[tuple[str, int]]:
    words = re.findall(r"[0-9a-zA-Z\u00c0-\u024f]+", common.normalize_text(body))
    counter = Counter(
        word for word in words if len(word) >= 5 and word not in common.STOPWORDS and not word.isdigit()
    )
    return counter.most_common(limit)


def bold_markers(body: str, limit: int = 40) -> list[str]:
    seen: list[str] = []
    for match in re.findall(r"\*\*([^*\n]{3,90})\*\*", body):
        text = match.strip().rstrip(".")
        if text and text not in seen:
            seen.append(text)
        if len(seen) >= limit:
            break
    return seen


def page_titles(meta: dict, limit: int = 120) -> list[tuple[int, str]]:
    source = common.source_path(meta)
    if not source.exists():
        return []
    titles: list[tuple[int, str]] = []
    for number, page in enumerate(common.baseline_pages(source), start=1):
        title = ""
        for line in page.splitlines():
            candidate = re.sub(r"\s+", " ", line).strip()
            if len(candidate.split()) >= 2:
                title = candidate[:limit]
                break
        titles.append((number, title))
    return titles


def build_document_index(
    meta: dict,
    item: dict,
    body: str,
    figures: list | None = None,
    elements: dict | None = None,
) -> Path:
    slug = meta["slug"]
    headings = common.count_headings(body)
    source = meta["source"]

    lines = [
        f"# Indeks: {meta['file']}",
        "",
        "| Atribut | Nilai |",
        "| :--- | :--- |",
        f"| Berkas hasil (ternormalisasi) | [`storage/normalized/{slug}.md`](../normalized/{slug}.md) |",
        f"| Berkas canonical (verbatim) | [`storage/extracted/{slug}.md`](../extracted/{slug}.md) |",
        f"| Berkas sumber | `{source['path']}` |",
        f"| sha256 | `{source['sha256']}` |",
        f"| Ukuran sumber | {source['bytes']:,} byte |",
        f"| Format | {item.get('format')} |",
        f"| Halaman/Slide | {item.get('pages')} |",
        f"| Tabel terdeteksi | {meta.get('engine', {}).get('table_count')} |",
        f"| Gambar (PPTX) | {meta.get('images', '-')} |",
        f"| Halaman gambar tanpa teks tersisa | {len(item.get('image_only_pages', []))} |",
        f"| Slide bergambar teks tipis tersisa | {len(item.get('thin_slides', []))} |",
        f"| Halaman/slide diisi OCR | {len(item.get('ocr_pages', [])) + len(item.get('ocr_slides', []))} |",
        f"| Halaman/slide diisi Vision | {len(item.get('vision_pages', [])) + len(item.get('vision_slides', []))} |",
        f"| Karakter lampiran OCR | {item.get('ocr_chars', 0):,} |",
        f"| Karakter lampiran Vision | {item.get('vision_chars', 0):,} |",
        f"| Retensi karakter | {item.get('retention')} |",
        f"| Cakupan halaman/slide | {item.get('coverage', {}).get('ratio')} |",
        f"| Gate engine | {item.get('gate_engine', {}).get('score')} |",
        f"| Gate + pembanding | {item.get('gate_with_baseline', {}).get('score')} |",
        f"| Skor independen | {item.get('independent_score')} |",
        f"| Verdict | **{item.get('verdict')}** |",
    ]
    if item.get("reasons"):
        lines.append(f"| Catatan gerbang | {'; '.join(item['reasons'])} |")

    if headings:
        lines += ["", f"## Daftar Bagian ({len(headings)})", ""]
        for level, text, anchor in headings:
            indent = "  " * max(0, level - 1)
            lines.append(f"{indent}- {text}")

    titles = page_titles(meta) if len(headings) < 3 else []
    if titles:
        lines += ["", f"## Daftar Halaman/Slide (judul dari sumber, {len(titles)})", ""]
        for number, title in titles:
            lines.append(f"- Halaman/Slide {number} — {title or '*(judul tidak terdeteksi)*'}")

    if len(headings) < 3:
        markers = bold_markers(body)
        if markers:
            lines += ["", f"## Penanda Struktur / Teks Tebal ({len(markers)})", ""]
            lines += [f"- {text}" for text in markers]

    if item.get("image_only_pages"):
        lines += ["", "## Halaman Tanpa Layer Teks (belum di-OCR)", ""]
        lines.append("- Halaman: " + ", ".join(str(p) for p in item["image_only_pages"]))

    if item.get("thin_slides"):
        lines += ["", "## Slide Bergambar dengan Teks Tipis (belum di-OCR)", ""]
        lines.append("- Slide: " + ", ".join(str(s) for s in item["thin_slides"]))

    if item.get("ocr_pages") or item.get("ocr_slides"):
        lines += ["", "## Halaman/Slide Diisi OCR (belum diverifikasi manusia)", ""]
        if item.get("ocr_pages"):
            lines.append("- Halaman: " + ", ".join(str(p) for p in item["ocr_pages"]))
        if item.get("ocr_slides"):
            lines.append("- Slide: " + ", ".join(str(s) for s in item["ocr_slides"]))
        lines.append(f"- Teks OCR: [berkas hasil](../extracted/{meta['slug']}.md), bagian *Lampiran OCR*")

    if item.get("weak_pages") or item.get("weak_slides"):
        lines += ["", "## OCR Lemah — Perlu Tinjauan Visual", ""]
        weak = [f"hlm {p}" for p in item.get("weak_pages", [])] + [
            f"slide {s}" for s in item.get("weak_slides", [])
        ]
        lines.append("- " + ", ".join(weak))
        lines.append("- Teks OCR pada halaman ini berupa fragmen/kata lepas (halaman bergambar diagram).")

    if item.get("vision_pages") or item.get("vision_slides"):
        lines += ["", "## Halaman/Slide Dibaca Vision Qwen2.5-VL (deskripsi model)", ""]
        if item.get("vision_pages"):
            lines.append("- Halaman: " + ", ".join(str(p) for p in item["vision_pages"]))
        if item.get("vision_slides"):
            lines.append("- Slide: " + ", ".join(str(s) for s in item["vision_slides"]))
        lines.append(
            f"- Uraian model: [berkas hasil](../extracted/{meta['slug']}.md), bagian *Lampiran Vision*"
        )

    if figures:
        lines += ["", f"## Halaman Bergrafik/Visual ({len(figures)})", ""]
        for figure in figures:
            lines.append(
                f"- Halaman {figure['page']} — {figure['reason']} — [lihat gambar](../{figure['image']})"
            )

    if elements:
        counts = elements.get("counts", {})
        archetypes = counts.get("archetypes", {})
        pages = elements.get("pages", [])
        if archetypes:
            lines += ["", "## Struktur Halaman (L2)", ""]
            lines.append("- Arketipe: " + ", ".join(f"{k} {v}" for k, v in archetypes.items()))
        scans = [p for p in pages if any(i["kind"] == "embedded_scan" for i in p["images"])]
        if scans:
            links = ", ".join(
                f"[{p['page']}](../diff/{meta['slug']}/p{p['page']:03d}.png)" for p in scans[:20]
            )
            lines.append(
                f"- Gambar tempelan pada halaman: {links}"
                + (f" (+{len(scans) - 20} lain)" if len(scans) > 20 else "")
            )
        paired = [p for p in pages if p.get("pairs")]
        if paired:
            lines.append("- Pasangan gambar↔callout:")
            for page in paired[:10]:
                first = page["pairs"][0]
                lines.append(
                    f"  - Halaman {page['page']} ({len(page['pairs'])} pasangan) — "
                    f"callout {first['side']}: “{first['callout_excerpt'][:70]}”"
                )
            if len(paired) > 10:
                lines.append(f"  - … {len(paired) - 10} halaman lain")

    terms = topic_terms(body)
    lines += ["", "## Topik Utama (frekuensi istilah)", ""]
    if terms:
        lines.append("| Istilah | Frekuensi |")
        lines.append("| :--- | ---: |")
        for term, count in terms:
            lines.append(f"| {term} | {count} |")
    else:
        lines.append("- *(Tidak ada istilah bermakna.)*")

    word_count = len(re.findall(r"\S+", body))
    lines += [
        "",
        "## Statistik",
        "",
        f"- Karakter (tanpa spasi): {common.nonspace_len(body):,}",
        f"- Kata: {word_count:,}",
        f"- Heading: {len(headings)}",
    ]

    path = common.INDEX_DIR / f"{slug}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def vision_failures() -> int:
    failures = 0
    for path in sorted(common.VISION_DIR.glob("*.json")):
        sidecar = common.read_json(path)
        for bucket in ("pdf_pages", "slides"):
            failures += sum(1 for entry in (sidecar.get(bucket) or {}).values() if not entry.get("success"))
    return failures


def build_master_index(rows: list[dict]) -> Path:
    counts = Counter(row["verdict"] for row in rows)
    total = len(rows)
    formats = Counter(row["format"] or "-" for row in rows)
    override = [row["slug"] for row in rows if row["adapter_override"]]

    lines = [
        "# INDEX — Bahan Paparan UU No. 23 Tahun 2014",
        "",
        f"Indeks {total} dokumen bahan paparan revisi UU 23/2014, dibangun dari hasil ekstraksi",
        f"`universal-document-extractor` dan diverifikasi silang terhadap berkas sumber.",
        "",
        f"- Dibangun: {time.strftime('%Y-%m-%dT%H:%M:%S')}",
        f"- Verdict: **PASS {counts.get('PASS', 0)}** | **WARN {counts.get('WARN', 0)}** | **FAIL {counts.get('FAIL', 0)}**",
        "- Format: " + ", ".join(f"{name} ({count})" for name, count in sorted(formats.items())),
        "",
        "## Daftar Dokumen",
        "",
        "| No | Dokumen | Format | Hlm/Sl | Tabel | Gbr⊥teks | OCR layak/lemah | Vision | Retensi | Cakupan | Gate | Verdict | Hasil | Indeks |",
        "| ---: | :--- | :--- | ---: | ---: | ---: | :--- | ---: | ---: | ---: | ---: | :--- | :--- | :--- |",
    ]

    for number, row in enumerate(sorted(rows, key=lambda r: r["file"].lower()), start=1):
        coverage = row["coverage"].get("ratio")
        lines.append(
            f"| {number} | {row['file']} | {row['format']} | {row['pages']} | {row['tables']} "
            f"| {row['imagery']} | {row['ocr']}/{row['ocr_weak']} | {row['vision']} | {row['retention']} | {coverage} | {row['gate_engine']} | **{row['verdict']}** "
            f"| [md](storage/normalized/{row['slug']}.md) | [indeks](storage/indexes/{row['slug']}.md) |"
        )

    lines += [
        "",
        "## Gerbang Kepercayaan",
        "",
        "| Pemeriksaan | Pembanding | Ambang PASS | Ambang WARN |",
        "| :--- | :--- | :--- | :--- |",
        "| Retensi karakter | `pdftotext` / `python-pptx` | ≥ 0,80 | ≥ 0,60 |",
        "| Cakupan halaman/slide | token per halaman sumber | ≥ 0,80 | ≥ 0,60 |",
        "| Mojibake | `U+FFFD`, `Ã`, `â€`, `Â ` | 0 | 0 |",
        "| Placeholder OCR | teks fallback pindaian | tidak ada | tidak ada |",
        "| Paritas slide | `## Slide N` vs jumlah slide | sama | sama |",
        "| Frontmatter | 12 kunci wajib | lengkap | lengkap |",
        "",
        "Verdict: **FAIL** bila ada kegagalan keras (error, placeholder, retensi < 0,60, cakupan < 0,60,",
        "frontmatter rusak); **WARN** bila berada di antara ambang; **PASS** bila semua di atas ambang.",
        "",
        "## Catatan Metodologis",
        "",
        "- Sumber tidak disalin; integritas lewat `path` + `sha256` di [`manifests/sumber.json`](manifests/sumber.json).",
        "- Gate internal engine dipanggil tanpa `original_raw_text`/`source_path`",
        "  (`universal_extractor_engine.py:180`), sehingga 0,30 bobot skor bersifat buta. Kolom",
        "  **Gate** berasal dari engine; kolom **Verifikasi** berasal dari cek independen atas teks sumber.",
        "- PDF tidak memuat penanda halaman pada markdown engine, karena itu cakupan halaman dihitung",
        "  dengan uji kehadiran token per halaman (ambang 60% token unik per halaman).",
    ]

    if override:
        lines += [
            "",
            f"- Triage pindaian engine salah pada {len(override)} dokumen dan dipaksa ke adapter vektor: "
            + ", ".join(f"`{slug}`" for slug in override)
            + ".",
        ]

    failed_vision = vision_failures()
    if failed_vision:
        lines += [
            "",
            f"- Percobaan vision Qwen2.5-VL gagal pada {failed_vision} halaman/slide karena endpoint RunPod "
            "belum sehat (502/timeout). Halaman tersebut tetap ditandai WARN dan **belum** punya uraian visual; "
            "jalankan `scripts/vision_gaps.py` ulang setelah worker tersedia.",
        ]

    lines += [
        "",
        "## Rujukan",
        "",
        "- Laporan maturitas: [`storage/reports/maturitas-ekstraksi.md`](storage/reports/maturitas-ekstraksi.md)",
        "- Metrik per dokumen: [`storage/reports/fidelity.json`](storage/reports/fidelity.json)",
        "",
    ]

    path = common.PROJECT / "INDEX.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description="Bangun indeks dokumen dan INDEX.md")
    parser.add_argument("--only", default=None)
    args = parser.parse_args()

    fidelity = load_fidelity()
    figures_map: dict = {}
    figures_path = common.REPORT_DIR / "figures.json"
    if figures_path.exists():
        figures_map = common.read_json(figures_path).get("documents", {})

    elements_map: dict = {}
    elements_path = common.REPORT_DIR / "elements.json"
    if elements_path.exists():
        for doc in common.read_json(elements_path).get("documents", []):
            elements_map[doc["slug"]] = doc
    if not fidelity:
        print("⚠️  fidelity.json belum ada; verdict akan diisi '-' (jalankan fidelity_checks.py dulu)")

    metas = sorted(common.META_DIR.glob("*.meta.json"))
    if not metas:
        print("❌ Belum ada hasil ekstraksi")
        return 1

    rows = []
    for meta_path in metas:
        meta = common.read_json(meta_path)
        if args.only and args.only.lower() not in meta["slug"]:
            continue
        canonical = common.EXTRACT_DIR / f"{meta['slug']}.md"
        if not canonical.exists():
            print(f"⚠️  hasil hilang untuk {meta['slug']}; dilewati")
            continue
        md_path = common.NORMALIZED_DIR / f"{meta['slug']}.md"
        if not md_path.exists():
            md_path = canonical
        _, body = common.strip_frontmatter(md_path.read_text(encoding="utf-8"))
        main_body, _, _ = common.split_appendices(body)
        item = fidelity.get(
            meta["slug"],
            {
                "slug": meta["slug"],
                "format": meta.get("engine", {}).get("format"),
                "pages": meta.get("engine", {}).get("total_pages"),
                "retention": None,
                "coverage": {"ratio": None},
                "gate_engine": {"score": (meta.get("engine", {}).get("gate") or {}).get("quality_score")},
                "gate_with_baseline": {"score": None},
                "independent_score": None,
                "verdict": "-",
                "reasons": [],
                "image_only_pages": [],
                "thin_slides": [],
                "ocr_pages": [],
                "ocr_slides": [],
                "weak_pages": [],
                "weak_slides": [],
                "vision_pages": [],
                "vision_slides": [],
                "ocr_chars": 0,
                "vision_chars": 0,
                "adapter_override": meta.get("override", {}).get("applied", False),
            },
        )
        build_document_index(
            meta, item, main_body, figures_map.get(meta["slug"], []), elements_map.get(meta["slug"])
        )
        rows.append(
            {
                "slug": meta["slug"],
                "file": meta["file"],
                "format": item.get("format"),
                "pages": item.get("pages"),
                "tables": meta.get("engine", {}).get("table_count"),
                "retention": item.get("retention"),
                "coverage": item.get("coverage") or {"ratio": None},
                "gate_engine": item.get("gate_engine", {}).get("score"),
                "imagery": len(item.get("image_only_pages", [])) + len(item.get("thin_slides", [])),
                "ocr": len(item.get("ocr_pages", [])) + len(item.get("ocr_slides", [])),
                "ocr_weak": len(item.get("weak_pages", [])) + len(item.get("weak_slides", [])),
                "vision": len(item.get("vision_pages", [])) + len(item.get("vision_slides", [])),
                "verdict": item.get("verdict"),
                "adapter_override": item.get("adapter_override", False),
            }
        )

    index_path = build_master_index(rows)
    print(f"✅ {len(rows)} indeks dokumen -> {common.INDEX_DIR.relative_to(common.PROJECT)}")
    print(f"✅ INDEX.md -> {index_path.relative_to(common.PROJECT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
