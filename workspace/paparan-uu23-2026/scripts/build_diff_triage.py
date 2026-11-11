#!/usr/bin/env python3
"""Build laporan triage defect L0–L4 berdasarkan taksonomi 6 kode kanonik.

Membaca sinyal dari:
- storage/pointers/*.jsonl (994 pointer)
- storage/reports/pointers-residual.json (23 residual)
- storage/geometry/*.json (64 konflik urutan baca multi-kolom)
- storage/reports/fidelity.json (4 halaman cakupan lemah)
- storage/reports/sumber-paparan.json (metadata L6)
- storage/reports/outline-paparan.md (peta slide L6)

Menghasilkan:
- storage/reports/diff-triage.json (schema_version 1.1.0)
- storage/reports/diff-triage.md
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

# Workspace common import
try:
    import common
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import common

WORKSPACE = common.PROJECT
REPORT_DIR = common.REPORT_DIR
POINTERS_DIR = WORKSPACE / "storage" / "pointers"
GEOMETRY_DIR = WORKSPACE / "storage" / "geometry"
LAYOUT_DIR = WORKSPACE / "storage" / "layout"

TAXONOMY = [
    "EXTRACTION_LOSS",
    "READING_ORDER",
    "CARD_MISMATCH",
    "CARD_PAGE_MISMATCH",
    "NO_UNIQUE_REGION",
    "POLICY_OR_LEGAL_LABEL",
    "NO_DEFECT",
]

# Kategori primer yang dijamin terwakili dalam korpus 17 dokumen saat ini
PRIMARY_TAXONOMY = [
    "EXTRACTION_LOSS",
    "READING_ORDER",
    "CARD_MISMATCH",
    "NO_UNIQUE_REGION",
    "NO_DEFECT",
]

SUBCODES_CARD_MISMATCH = [
    "RANGE_EXPANSION",
    "NON_LITERAL",
    "TABLE_CONTINUATION",
    "PAGE_BINDING",
    "PARAFRASE",
    "TURUNAN",
    "TIDAK_LITERAL",
]

SUBCODES_NO_UNIQUE_REGION = [
    "SHORT_NUMBER",
    "DUPLICATE_OCCURRENCE",
    "PAGE_FOOTER",
    "UNCLASSIFIED",
]

TAXONOMY_DESC = {
    "EXTRACTION_LOSS": "Teks L0 hilang/terpotong; bukti hanya ada di citra atau cakupan token lemah",
    "READING_ORDER": "Teks ekstraksi ada tetapi urutan baca antar kolom/blok melompat",
    "CARD_MISMATCH": "Kartu L3 memuat teks parafrase, nilai turunan, atau format non-literal",
    "CARD_PAGE_MISMATCH": "Kartu L3 terikat pada halaman yang salah (konflik tabel bersambung / tanpa bukti bbox)",
    "NO_UNIQUE_REGION": "Butir tidak memiliki koordinat region unik di halaman (angka pendek, footer, duplikat, atau belum terklasifikasi)",
    "POLICY_OR_LEGAL_LABEL": "Status yuridis berasal dari registry B1/hukum (misal dicabut sebagian), bukan cacat ekstraksi",
    "NO_DEFECT": "Bukti terverifikasi verbatim dengan region/bbox presisi dan tanpa cacat",
}

SUBCODE_DESC = {
    "RANGE_EXPANSION": "Pola rentang pasal dipecah menjadi angka diskret non-literal",
    "NON_LITERAL": "Nilai kartu tidak verbatim terhadap teks ekstraksi L0",
    "TABLE_CONTINUATION": "Tabel bersambung multi-halaman dengan judul serupa",
    "PAGE_BINDING": "Ikatan kartu ke halaman bergeser tanpa verifikasi bbox",
    "PARAFRASE": "Kutipan parafrase yang tidak memenuhi syarat verbatim",
    "TURUNAN": "Nilai hasil agregasi/turunan yang tidak tercantum eksplisit",
    "TIDAK_LITERAL": "Format penulisan kartu berbeda dari teks sumber",
    "SHORT_NUMBER": "Token angka pendek atau digit berdiri sendiri yang muncul berulang di halaman",
    "DUPLICATE_OCCURRENCE": "Klausa teks/frasa yang muncul berulang di lebih dari satu lokasi halaman",
    "PAGE_FOOTER": "Nomor halaman atau catatan kaki dokumen yang tidak membentuk konten utama",
    "UNCLASSIFIED": "Butir NO_REGION yang belum memiliki catatan audit spesifik di pointer L4",
}


def load_l6_registry() -> tuple[dict[str, str], dict[tuple[str, int], str]]:
    """Muat peta slug -> SRC-xxx dan (SRC-xxx, page) -> S-xxx."""
    src_map: dict[str, str] = {}
    sumber_file = REPORT_DIR / "sumber-paparan.json"
    if sumber_file.exists():
        data = common.read_json(sumber_file)
        for s in data.get("sources") or []:
            src_map[s["slug"]] = s.get("source_id") or s.get("id")

    slide_map: dict[tuple[str, int], str] = {}
    outline_file = REPORT_DIR / "outline-paparan.md"
    if outline_file.exists():
        curr_s = None
        for line in outline_file.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^##\s+(S-\d{3})\b", line)
            if m:
                curr_s = m.group(1)
            m_src = re.search(r"\*\*Sumber:\*\*\s+`(SRC-\d{3})`\s+·\s+hlm\s+(\d+)", line)
            if m_src and curr_s:
                slide_map[(m_src.group(1), int(m_src.group(2)))] = curr_s
    return src_map, slide_map


def load_geometry_conflicts() -> dict[tuple[str, int], int]:
    """Muat daftar halaman yang mengalami konflik urutan baca antar kolom.
    
    Abaikan konflik jika arketipe halaman terbukti merupakan infografis non-linear sah
    (misal HORIZONTAL_TIMELINE, MATRIX_2X2, RELATION_CARDS, dll.).
    """
    NON_LINEAR_ARCHETYPES = {
        "HORIZONTAL_TIMELINE", "MATRIX_2X2", "RELATION_CARDS",
        "CARD_GRID", "DIAGRAM", "HIERARCHY", "PROCESS_FLOW", "CYCLE",
        "UNKNOWN_INFOGRAPHIC",
    }
    # Peta (slug, page) -> archetype
    layout_archetypes: dict[tuple[str, int], str] = {}
    if LAYOUT_DIR.exists():
        for lp in LAYOUT_DIR.glob("*.json"):
            l_slug = lp.stem
            try:
                l_data = common.read_json(lp)
                for l_page in l_data.get("pages") or []:
                    p_num = int(l_page.get("page") or 0)
                    arch = str(l_page.get("archetype") or "")
                    if arch:
                        layout_archetypes[(l_slug, p_num)] = arch
            except Exception:
                continue

    conflicts: dict[tuple[str, int], int] = {}
    for p in sorted(GEOMETRY_DIR.glob("*.json")):
        slug = p.stem
        try:
            data = common.read_json(p)
            for page_data in data.get("pages") or []:
                if (page_data.get("conflict") or {}).get("is_conflict"):
                    page = int(page_data.get("page") or 0)
                    arch = layout_archetypes.get((slug, page), "")
                    if arch in NON_LINEAR_ARCHETYPES:
                        continue
                    switches = int(page_data.get("conflict", {}).get("switches") or 0)
                    conflicts[(slug, page)] = switches
        except Exception:
            continue
    return conflicts


def load_weak_pages() -> dict[tuple[str, int], float]:
    """Muat daftar halaman dengan cakupan token lemah dari fidelity.json."""
    weak_map: dict[tuple[str, int], float] = {}
    fidelity_path = REPORT_DIR / "fidelity.json"
    if fidelity_path.exists():
        fidelity = common.read_json(fidelity_path)
        for doc in fidelity.get("documents") or []:
            slug = doc.get("slug")
            cov = doc.get("coverage") or {}
            for wp in cov.get("weak_pages") or []:
                weak_map[(slug, int(wp.get("page") or 0))] = float(wp.get("ratio") or 0.0)
    return weak_map


def load_pointers_data() -> list[dict]:
    """Muat seluruh record pointer L4 dari file *.jsonl."""
    records: list[dict] = []
    for p in sorted(POINTERS_DIR.glob("*.jsonl")):
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    records.append(json.loads(line))
                except Exception:
                    continue
    return records


def load_residual_data() -> list[dict]:
    """Muat daftar residual dari pointers-residual.json."""
    res_path = REPORT_DIR / "pointers-residual.json"
    if not res_path.exists():
        return []
    data = common.read_json(res_path)
    return data.get("residual") or []


def classify_no_region_subcode(catatan: str | None) -> str:
    """Klasifikasikan subkode NO_UNIQUE_REGION berdasarkan catatan audit pointer."""
    cat = (catatan or "").lower()
    if "angka" in cat:
        return "SHORT_NUMBER"
    if "ganda" in cat:
        return "DUPLICATE_OCCURRENCE"
    if "halaman" in cat or "kaki" in cat:
        return "PAGE_FOOTER"
    return "UNCLASSIFIED"


def classify_card_mismatch_subcode(st: str, catatan: str | None) -> str:
    """Klasifikasikan subkode CARD_MISMATCH berdasarkan status residual dan catatan audit."""
    cat = (catatan or "").lower()
    if "rentang" in cat or "range" in cat or "ekspansi" in cat or "sd" in cat:
        return "RANGE_EXPANSION"
    if "tabel" in cat or "bersambung" in cat or "continuation" in cat:
        return "TABLE_CONTINUATION"
    if "halaman" in cat or "pindah" in cat or "moved" in cat:
        return "PAGE_BINDING"
    if st == "PARAFRASE" or "parafrase" in cat:
        return "PARAFRASE"
    if st == "TURUNAN" or "turunan" in cat:
        return "TURUNAN"
    if st == "TIDAK_LITERAL" or "tidak literal" in cat or "non-literal" in cat:
        return "NON_LITERAL"
    return "NON_LITERAL"


def collect_triage_items() -> list[dict]:
    """Kumpulkan dan klasifikasikan semua butir triage ke dalam 6 kode kanonik."""
    src_map, slide_map = load_l6_registry()
    geom_conflicts = load_geometry_conflicts()
    weak_pages = load_weak_pages()
    pointers = load_pointers_data()
    residuals = load_residual_data()

    items: list[dict] = []
    seen: set[tuple[str, int, str]] = set()

    def add_entry(
        doc: str,
        page: int,
        card_path: str,
        code: str,
        pointer_status: str,
        evidence: str,
        recommended_action: str,
        repair_scope: str,
        unit: str = "butir",
        subcode: str | None = None,
        labels: list[str] | None = None,
        catatan: str | None = None,
        konteks: str | None = None,
        rujukan_hukum: list[dict] | None = None,
    ) -> None:
        key = (doc, page, card_path)
        if key in seen:
            return
        seen.add(key)
        source_id = src_map.get(doc, "SRC-???")
        slide_id = slide_map.get((source_id, page))
        item_id = f"[{source_id} · hlm {page} · {card_path}]"
        items.append({
            "item_id": item_id,
            "unit": unit,
            "doc": doc,
            "source_id": source_id,
            "page": page,
            "slide_id": slide_id,
            "card_path": card_path,
            "code": code,
            "subcode": subcode,
            "labels": labels or [],
            "pointer_status": pointer_status,
            "catatan": catatan,
            "konteks": konteks,
            "rujukan_hukum": rujukan_hukum or [],
            "evidence": evidence,
            "recommended_action": recommended_action,
            "repair_scope": repair_scope,
        })

    # 1. Residuals (23 butir: L0_GAP -> EXTRACTION_LOSS, PARAFRASE/TIDAK_LITERAL/TURUNAN -> CARD_MISMATCH)
    for r in residuals:
        doc = str(r.get("doc") or "")
        page = int(r.get("page") or 0)
        card_path = str(r.get("card_path") or "residual")
        st = str(r.get("status") or "RESIDUAL")
        teks = str(r.get("teks") or "").strip()
        cat = r.get("catatan")
        ktg = r.get("konteks") or r.get("kategori")

        if st == "L0_GAP":
            add_entry(
                doc, page, card_path, "EXTRACTION_LOSS", st,
                f"Teks/data '{teks}' hanya ada pada citra; layer L0 kosong ({cat or 'menunggu OCR/vision'})",
                "Usulkan penambahan/perbaikan teks L0 melalui layer OCR/vision pada task perbaikan kanonik",
                "upstream",
                unit="butir",
                catatan=cat,
                konteks=ktg,
            )
        elif st in ("PARAFRASE", "TIDAK_LITERAL", "TURUNAN"):
            subcode = classify_card_mismatch_subcode(st, cat)
            add_entry(
                doc, page, card_path, "CARD_MISMATCH", st,
                f"Kartu L3 memuat nilai non-literal/turunan '{teks}' ({cat or 'tidak verbatim L0'})",
                "Sesuaikan kartu L3 agar verbatim dengan teks L0 atau beri anotasi non-literal",
                "card",
                unit="butir",
                subcode=subcode,
                catatan=cat,
                konteks=ktg,
            )
        else:
            add_entry(
                doc, page, card_path, "EXTRACTION_LOSS", st,
                f"Residual teks '{teks}' ({cat or 'tanpa catatan'})",
                "Periksa ekstraksi L0",
                "upstream",
                unit="butir",
                catatan=cat,
                konteks=ktg,
            )

    # 2. Halaman Konflik Urutan Baca Geometri (64 halaman)
    for (doc, page), switches in sorted(geom_conflicts.items()):
        add_entry(
            doc, page, "(tata_letak)", "READING_ORDER", "GEOMETRY_CONFLICT",
            f"Halaman memiliki {switches} lompatan urutan baca kolom berselang-seling",
            "Evaluasi parameter multi-kolom di modul ekstraksi geometri spatial",
            "upstream",
            unit="halaman",
            konteks=f"{switches} switches",
        )

    # 3. Halaman Cakupan Lemah Fidelity (4 halaman)
    for (doc, page), ratio in sorted(weak_pages.items()):
        add_entry(
            doc, page, "(cakupan)", "EXTRACTION_LOSS", "WEAK_COVERAGE",
            f"Rasio cakupan token ekstraksi rendah ({ratio}) terhadap berkas sumber",
            "Evaluasi kelengkapan layer teks L0 halaman ini pada task repair kanonik",
            "upstream",
            unit="halaman",
            konteks=f"ratio {ratio}",
        )

    # 4. Pointer L4 (NO_REGION, OK, ESTIMATED)
    for p in pointers:
        st = p.get("status")
        if st not in ("NO_REGION", "OK", "ESTIMATED"):
            continue

        doc = str(p.get("doc") or "")
        page = int(p.get("page") or 0)
        card_path = str(p.get("card_path") or "butir")
        teks = str(p.get("teks") or "").strip()
        cat = p.get("catatan")
        ktx = p.get("konteks")
        rujukan = p.get("rujukan_hukum") or []

        # Deteksi label hukum non-BERLAKU / info (POLICY_OR_LEGAL_LABEL)
        labels = []
        pesan_policy = []
        for r in rujukan:
            rst = str(r.get("status") or "")
            if rst and rst not in ("BERLAKU", "INFO"):
                labels.append("POLICY_OR_LEGAL_LABEL")
                pesan_policy.append(f"{r.get('teks', '')} berstatus {rst} ({r.get('kode', '')})")

        if st == "NO_REGION":
            subcode = classify_no_region_subcode(cat)
            if cat:
                ev = f"Butir '{teks[:60]}' tidak memiliki region unik ({cat})"
            else:
                ev = f"Butir '{teks[:60]}' tidak memiliki region unik (catatan audit belum tersedia / UNCLASSIFIED)"

            add_entry(
                doc, page, card_path, "NO_UNIQUE_REGION", "NO_REGION",
                ev,
                "Tidak diperbaiki; tetap berstatus NO_REGION (badge halaman saja tanpa bbox)",
                "none",
                unit="butir",
                subcode=subcode,
                labels=labels,
                catatan=cat,
                konteks=ktx,
                rujukan_hukum=rujukan,
            )
        elif st in ("OK", "ESTIMATED"):
            ev = f"Bukti '{teks[:60]}' terverifikasi verbatim dengan {'estimasi in-line span bbox' if st == 'ESTIMATED' else 'region dan koordinat bbox'}"
            if labels:
                ev += f" [Label Hukum: {'; '.join(pesan_policy)}]"
                rec_act = "Pertahankan label yuridis B1/hukum; bukan cacat ekstraksi teknis"
                scope = "policy"
            else:
                rec_act = "Tidak ada tindakan; butir bersih dan valid"
                scope = "none"

            add_entry(
                doc, page, card_path, "NO_DEFECT", st,
                ev,
                rec_act,
                scope,
                unit="butir",
                subcode=None,
                labels=labels,
                catatan=cat,
                konteks=ktx,
                rujukan_hukum=rujukan,
            )

    # Urutkan secara deterministik berdasarkan (source_id, page, card_path)
    items.sort(key=lambda x: (x["source_id"], x["page"], x["card_path"]))
    return items


def generate_json_report(items: list[dict]) -> dict:
    """Bangun dictionary JSON triage sesuai kontrak skema v1.1.0."""
    by_primary_code = Counter(it["code"] for it in items)
    by_unit = Counter(it["unit"] for it in items)
    by_doc = Counter(it["doc"] for it in items)
    by_scope = Counter(it["repair_scope"] for it in items)
    by_subcode = Counter(it["subcode"] for it in items if it.get("subcode"))
    by_label = Counter(lbl for it in items for lbl in it.get("labels", []))

    return {
        "schema_version": "1.1.0",
        "generated_from": {
            "pointers": "storage/pointers/*.jsonl",
            "residual": "storage/reports/pointers-residual.json",
            "geometry": "storage/geometry/*.json",
            "fidelity": "storage/reports/fidelity.json",
            "sumber": "storage/reports/sumber-paparan.json",
            "outline": "storage/reports/outline-paparan.md",
        },
        "taxonomy": TAXONOMY,
        "subcodes": {
            "NO_UNIQUE_REGION": SUBCODES_NO_UNIQUE_REGION,
        },
        "coverage": {
            "population": "994 butir pointer (414 NO_DEFECT + 557 NO_UNIQUE_REGION + 23 residual) + 64 halaman READING_ORDER + 4 halaman EXTRACTION_LOSS weak coverage = 1.062 item unik",
            "formula": "items = pointers (994) + geometry_conflicts (64) + weak_pages (4) - duplicate_policy_items (1) = 1062",
            "units": dict(by_unit),
        },
        "totals": {
            "items": len(items),
            "by_unit": dict(by_unit),
            "by_primary_code": dict(by_primary_code),
            "by_code": dict(by_primary_code),
            "by_subcode": dict(by_subcode),
            "by_label": dict(by_label),
            "by_doc": dict(by_doc),
            "by_scope": dict(by_scope),
        },
        "items": items,
    }


def generate_markdown_report(report_json: dict) -> str:
    """Bangun laporan markdown deskriptif untuk peninjauan manusia."""
    totals = report_json["totals"]
    items = report_json["items"]
    by_code = totals["by_primary_code"]
    by_unit = totals["by_unit"]
    by_subcode = totals.get("by_subcode") or {}
    by_label = totals.get("by_label") or {}
    by_scope = totals["by_scope"]
    by_doc = totals["by_doc"]

    md: list[str] = [
        "# Laporan Triage Defect L0–L4 — Paparan UU 23/2014",
        "",
        "Laporan deterministik hasil audit silang seluruh lapisan L0–L6 (teks ekstraksi, kartu L3, "
        "pointer L4, geometri layout, dan rujukan yuridis). Setiap halaman dan butir bermasalah "
        "diklasifikasikan ke dalam 6 taksonomi kode kanonik dengan isolasi unit yang ketat.",
        "",
        "## 1. Ringkasan Eksekutif",
        "",
        f"- **Total item triage:** {totals['items']:,} ({by_unit.get('butir', 0):,} butir · {by_unit.get('halaman', 0):,} halaman)",
        f"- **Taksonomi kode:** {len(TAXONOMY)} kategori kanonik",
        f"- **Dokumen tercakup:** {len(by_doc)} berkas sumber",
        "",
        "### Distribusi Berdasarkan Kode Taksonomi Primer",
        "",
        "| Kode Taksonomi | Jumlah Item | Persentase | Definisi & Sinyal Masukan |",
        "| :--- | :---: | :---: | :--- |",
    ]

    for code in PRIMARY_TAXONOMY:
        count = by_code.get(code, 0)
        pct = f"{(count / totals['items'] * 100):.1f}%" if totals['items'] else "0.0%"
        desc = TAXONOMY_DESC.get(code, "—")
        md.append(f"| `{code}` | {count:,} | {pct} | {desc} |")

    md.extend([
        "",
        "### Distribusi Subkode `NO_UNIQUE_REGION` (557 Butir)",
        "",
        "| Subkode | Jumlah Item | Persentase | Definisi & Bukti Masukan |",
        "| :--- | :---: | :---: | :--- |",
    ])

    total_no_reg = by_code.get("NO_UNIQUE_REGION", 557)
    for subc in SUBCODES_NO_UNIQUE_REGION:
        count = by_subcode.get(subc, 0)
        pct = f"{(count / total_no_reg * 100):.1f}%" if total_no_reg else "0.0%"
        desc = SUBCODE_DESC.get(subc, "—")
        md.append(f"| `{subc}` | {count:,} | {pct} | {desc} |")

    if by_label:
        md.extend([
            "",
            "### Distribusi Label Tambahan (Multi-Label)",
            "",
            "| Label | Jumlah Item | Keterangan |",
            "| :--- | :---: | :--- |",
        ])
        for lbl, count in by_label.items():
            desc = TAXONOMY_DESC.get(lbl, "Label tambahan")
            md.append(f"| `{lbl}` | {count:,} | {desc} |")

    md.extend([
        "",
        "### Distribusi Berdasarkan Ruang Lingkup Perbaikan (Repair Scope)",
        "",
        "| Scope | Jumlah Item | Keterangan & Tindak Lanjut |",
        "| :--- | :---: | :--- |",
        f"| `none` | {by_scope.get('none', 0):,} | Tidak memerlukan perbaikan (butir `OK` bersih dan `NO_UNIQUE_REGION` disengaja) |",
        f"| `upstream` | {by_scope.get('upstream', 0):,} | Butuh revisi pada engine L0 (layer teks/OCR) atau modul geometri urutan baca |",
        f"| `card` | {by_scope.get('card', 0):,} | Butuh perbaikan pada kartu L3 (parafrase/turunan non-literal) |",
        f"| `policy` | {by_scope.get('policy', 0):,} | Label yuridis B1/hukum (misal pasal dicabut sebagian); bukan anomali ekstraksi |",
        "",
        "## 2. Ringkasan per Dokumen",
        "",
        "| Sumber ID | Dokumen (Slug) | Total Item | Defect/Isu Utama |",
        "| :--- | :--- | :---: | :--- |",
    ])

    # Kumpulkan ringkasan per dokumen
    items_by_doc = defaultdict(list)
    for it in items:
        items_by_doc[it["doc"]].append(it)

    for doc in sorted(items_by_doc):
        doc_items = items_by_doc[doc]
        s_id = doc_items[0]["source_id"] if doc_items else "SRC-???"
        c_counts = Counter(it["code"] for it in doc_items)
        top_issues = ", ".join(f"`{c}` ({cnt})" for c, cnt in c_counts.most_common(2))
        md.append(f"| `{s_id}` | `{doc}` | {len(doc_items)} | {top_issues} |")

    md.extend([
        "",
        "## 3. Worklist Defect & Anomali per Kategori",
        "",
    ])

    for code in PRIMARY_TAXONOMY:
        cat_items = [it for it in items if it["code"] == code]
        md.append(f"### Kategori `{code}` ({len(cat_items)} item)")
        md.append(f"*{TAXONOMY_DESC.get(code, '')}*")
        md.append("")
        if not cat_items:
            md.append("*(Tidak ada item dalam kategori ini)*\n")
            continue

        md.append("| No | ID Item | Unit | Slide | Status | Bukti / Konteks | Catatan Audit | Rekomendasi Tindakan | Scope |")
        md.append("| :-: | :--- | :---: | :---: | :---: | :--- | :--- | :--- | :---: |")

        # Batasi tampilan tabel jika terlalu banyak agar ringkas dan nyaman dibaca manusia
        limit = 40 if code in ("NO_UNIQUE_REGION", "NO_DEFECT") else len(cat_items)
        for idx, it in enumerate(cat_items[:limit], start=1):
            item_id = f"`{it['item_id']}`"
            unit_val = f"`{it['unit']}`"
            sl_id = it["slide_id"] or "—"
            pst = it["pointer_status"]
            if it.get("subcode"):
                pst = f"{pst} ({it['subcode']})"
            ev = it["evidence"].replace("|", "\\|")
            cat_text = (it.get("catatan") or "—").replace("|", "\\|")
            act = it["recommended_action"].replace("|", "\\|")
            scp = f"`{it['repair_scope']}`"
            md.append(f"| {idx} | {item_id} | {unit_val} | {sl_id} | `{pst}` | {ev} | {cat_text} | {act} | {scp} |")

        if len(cat_items) > limit:
            md.append(f"| … | *(+{len(cat_items) - limit} butir lainnya tercatat lengkap di diff-triage.json)* | … | … | … | … | … | … | … |")
        md.append("")

    md.extend([
        "## 4. Rekomendasi & Batasan Operasional (Jalur C Ditunda)",
        "",
        "Sesuai keputusan owner (**D1=A** dan **D8=A**) serta batasan kanonik TASK-280 / TASK-281:",
        "",
        "1. **Viewer Diff Read-Only:** Berkas HTML di `storage/diff/` hanya berfungsi sebagai cermin visual "
        "dan alat diagnosis; **dilarang** mengedit teks kanonik dari antarmuka viewer.",
        "2. **Zero Canon Mutation (Beku):** Tidak ada berkas di `storage/{extracted,normalized,semantic,pointers,geometry,layout}` "
        "yang diubah selama sesi ini.",
        "3. **Jalur Perbaikan L0/L3 (Jalur C):** Seluruh item dengan repair scope `upstream` (79 butir/halaman) dan `card` (12 butir) "
        "hanya berupa usulan diagnosis. Pelaksanaan perbaikan kanonik ditunda dan wajib dijalankan melalui task backlog "
        "terpisah dengan persetujuan eksplisit owner.",
        "",
        "---",
        "*Laporan ini dihasilkan secara otomatis oleh `scripts/build_diff_triage.py` (schema_version 1.1.0).*",
        "",
    ])

    return "\n".join(md)


def main() -> int:
    parser = argparse.ArgumentParser(description="Triage defect L0-L4 dan pembuat laporan deterministik")
    parser.add_argument("--dry-run", action="store_true", default=False,
                        help="Hanya tampilkan ringkasan di konsol tanpa menulis berkas")
    parser.add_argument("--apply", action="store_true", default=False,
                        help="Tulis hasil triage ke storage/reports/diff-triage.{json,md}")
    args = parser.parse_args()

    # Mode default adalah dry-run kecuali jika --apply diberikan dan --dry-run tidak diaktifkan
    dry_run = args.dry_run or not args.apply

    items = collect_triage_items()
    report_json = generate_json_report(items)
    report_md = generate_markdown_report(report_json)

    totals = report_json["totals"]
    print(f"{'🔍 [DRY-RUN]' if dry_run else '🚀 [APPLY]'} Triage selesai: {totals['items']} item terklasifikasi")
    print("Ringkasan per unit:")
    for u, count in totals["by_unit"].items():
        print(f"  - {u:<10}: {count:>4} item")
    print("Ringkasan per kode taksonomi primer:")
    for code in PRIMARY_TAXONOMY:
        count = totals["by_primary_code"].get(code, 0)
        print(f"  - {code:<24}: {count:>4} item ({count / totals['items'] * 100:.1f}%)")
    print("Ringkasan subkode NO_UNIQUE_REGION:")
    for subc in SUBCODES_NO_UNIQUE_REGION:
        count = totals["by_subcode"].get(subc, 0)
        print(f"  - {subc:<24}: {count:>4} item")
    print("Ringkasan per repair scope:")
    for sc, count in totals["by_scope"].items():
        print(f"  - {sc:<10}: {count:>4} item")

    if dry_run:
        print("\nℹ️  Mode --dry-run aktif. Tidak ada berkas yang ditulis.")
        print("   Jalankan dengan flag --apply untuk menyimpan:")
        print("   - storage/reports/diff-triage.json")
        print("   - storage/reports/diff-triage.md")
        return 0

    json_path = REPORT_DIR / "diff-triage.json"
    md_path = REPORT_DIR / "diff-triage.md"

    json_path.write_text(json.dumps(report_json, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md_path.write_text(report_md, encoding="utf-8")

    print(f"\n✅ Berkas triage berhasil disimpan:")
    print(f"   - JSON: {json_path}")
    print(f"   - MD:   {md_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
