#!/usr/bin/env python3
"""Gerbang akhir: verifikasi silang manifest, hasil ekstraksi, indeks, dan verdict."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

import common
import identity
import pagemodel_v2


def check_manifest(source_dir: Path) -> list[str]:
    problems: list[str] = []
    if not common.MANIFEST.exists():
        return ["manifests/sumber.json tidak ada"]

    manifest = common.read_json(common.MANIFEST)
    documents = manifest.get("documents", [])
    discovered = common.discover_sources(source_dir)

    if manifest.get("count") != len(documents):
        problems.append(f"count manifest {manifest.get('count')} != jumlah entri {len(documents)}")
    if len(documents) != len(discovered):
        problems.append(f"entri manifest {len(documents)} != berkas sumber {len(discovered)}")

    by_name = {doc["file"]: doc for doc in documents}
    for path in discovered:
        doc = by_name.get(path.name)
        if not doc:
            problems.append(f"berkas sumber tidak tercatat: {path.name}")
            continue
        if common.sha256_file(path) != doc["sha256"]:
            problems.append(f"sha256 berubah: {path.name}")
    return problems


def check_outputs() -> tuple[list[str], list[dict]]:
    problems: list[str] = []
    metas = sorted(common.META_DIR.glob("*.meta.json"))
    if not metas:
        return ["tidak ada sidecar meta"], []

    loaded = []
    for meta_path in metas:
        meta = common.read_json(meta_path)
        loaded.append(meta)
        md_path = common.EXTRACT_DIR / f"{meta['slug']}.md"
        index_path = common.INDEX_DIR / f"{meta['slug']}.md"
        if not md_path.exists():
            problems.append(f"hasil hilang: {meta['slug']}.md")
        elif md_path.stat().st_size == 0:
            problems.append(f"hasil kosong: {meta['slug']}.md")
        if not index_path.exists():
            problems.append(f"indeks dokumen hilang: {meta['slug']}")
        if meta.get("error"):
            problems.append(f"meta mencatat error: {meta['slug']}")

    orphan = [
        path.stem
        for path in common.EXTRACT_DIR.glob("*.md")
        if not (common.META_DIR / f"{path.stem}.meta.json").exists()
    ]
    if orphan:
        problems.append("hasil tanpa sidecar: " + ", ".join(sorted(orphan)))
    return problems, loaded


def check_index(metas: list[dict]) -> list[str]:
    problems: list[str] = []
    index_path = common.PROJECT / "INDEX.md"
    if not index_path.exists():
        return ["INDEX.md tidak ada"]

    text = index_path.read_text(encoding="utf-8")
    rows = re.findall(r"^\|\s*\d+\s*\|", text, re.MULTILINE)
    if len(rows) != len(metas):
        problems.append(f"baris INDEX {len(rows)} != dokumen {len(metas)}")

    for link in re.findall(r"\]\((storage/[^)]+)\)", text):
        if not (common.PROJECT / link).exists():
            problems.append(f"tautan INDEX mati: {link}")
    return problems


def check_legal_registry() -> list[str]:
    path = common.PROJECT / "storage" / "legal" / "registry.json"
    if not path.exists():
        return ["registry hukum belum dibuat (scripts/build_legal_registry.py)"]
    data = common.read_json(path)
    laws = data.get("laws") or {}
    problems: list[str] = []

    uu23 = laws.get("UU-23-2014")
    if not uu23:
        problems.append("UU-23-2014 tidak ada di registry")
    elif uu23.get("pasal_count") != 411:
        problems.append(f"pasal UU-23-2014 di registry {uu23.get('pasal_count')} != 411")

    uud = laws.get("UUD-1945")
    if not uud:
        problems.append("UUD-1945 tidak ada di registry")
    else:
        if uud.get("pasal_count", 0) < 37:
            problems.append(f"UUD-1945 hanya {uud.get('pasal_count')} pasal (<37)")
        missing = {"18A", "18B"} - set(uud.get("pasal", {}))
        if missing:
            problems.append(f"UUD-1945 kehilangan pasal {', '.join(sorted(missing))}")

    hkpd = laws.get("UU-1-2022")
    if not hkpd:
        problems.append("UU-1-2022 tidak ada di registry")
    else:
        if hkpd.get("pasal_count") != 193:
            problems.append(f"pasal UU-1-2022 di registry {hkpd.get('pasal_count')} != 193")
        revocations = hkpd.get("revocations") or {}
        if "189" not in hkpd.get("pasal", {}) or not revocations:
            problems.append("UU-1-2022 tidak memuat revocations Pasal 189")
        affected = set(revocations.get("pasal_uu23_terdampak", []))
        expected = {"1", "245", "279", "285", "288", "289", "290", "291", "296", "302", "324", "325"}
        if affected != expected:
            problems.append(f"pencabutan UU 23/2014 tidak lengkap: {sorted(affected)}")

    uu12 = laws.get("UU-12-2011")
    if not uu12:
        problems.append("UU-12-2011 tidak ada di registry")
    else:
        if uu12.get("pasal_count") != 104:
            problems.append(f"pasal UU-12-2011 di registry {uu12.get('pasal_count')} != 104")
        targets = {affect["law_id"] for affect in (uu12.get("revocations") or {}).get("affects", [])}
        if "UU-10-2004" not in targets:
            problems.append("UU-12-2011 tidak mencatat pencabutan UU-10-2004")

    perpres = laws.get("PERPRES-141-2024")
    if not perpres:
        problems.append("PERPRES-141-2024 tidak ada di registry")
    else:
        if perpres.get("pasal_count") != 55:
            problems.append(f"pasal PERPRES-141-2024 di registry {perpres.get('pasal_count')} != 55")
        targets = {affect["law_id"] for affect in (perpres.get("revocations") or {}).get("affects", [])}
        if "PERPRES-73-2020" not in targets:
            problems.append("PERPRES-141-2024 tidak mencatat pencabutan PERPRES-73-2020")

    permenko = laws.get("PERMENKO-6-2024")
    if not permenko:
        problems.append("PERMENKO-6-2024 tidak ada di registry")
    else:
        if permenko.get("pasal_count") != 355:
            problems.append(f"pasal PERMENKO-6-2024 di registry {permenko.get('pasal_count')} != 355")
        if "68" not in permenko.get("pasal", {}):
            problems.append("PERMENKO-6-2024 tidak memuat Pasal 68")

    for law_id in ("UU-13-2022", "UU-15-2019"):
        law = laws.get(law_id)
        if not law:
            problems.append(f"{law_id} tidak ada di registry")
            continue
        if law.get("pasal_count") != 2:
            problems.append(f"pasal {law_id} di registry {law.get('pasal_count')} != 2")
        missing = {"1", "2"} - set(law.get("pasal", {}))
        if missing:
            problems.append(f"{law_id} kehilangan pasal {', '.join(sorted(missing))}")

    catalog_ids = {entry.get("law_id") for entry in data.get("catalog", [])}
    if "PERPPU-2-2022" not in catalog_ids:
        problems.append("katalog tidak memuat PERPPU-2-2022 (override)")

    sources_path = common.PROJECT / "storage" / "legal" / "sources.json"
    if not sources_path.exists():
        problems.append("storage/legal/sources.json tidak ada")
    else:
        sources = common.read_json(sources_path)
        entries = {entry["law_id"]: entry for entry in sources.get("sources", [])}
        for law_id in ("UUD-1945", "UU-1-2022", "UU-12-2011", "UU-13-2022", "UU-15-2019",
                       "PERPRES-141-2024", "PERMENKO-6-2024"):
            entry = entries.get(law_id)
            if not entry:
                problems.append(f"sources.json tidak memuat {law_id}")
                continue
            pdf = common.PROJECT / entry["path"]
            if not pdf.exists():
                problems.append(f"berkas sumber hilang: {entry['path']}")
            elif common.sha256_file(pdf) != entry["sha256"]:
                problems.append(f"sha256 sumber berubah: {entry['path']}")
    return problems


def load_waivers(today: date | None = None) -> dict[str, dict]:
    """Waiver FAIL yang sah: slug + reason tidak kosong + owner + expires_at >= hari ini."""
    path = common.REPORT_DIR / "fidelity-waivers.json"
    if not path.exists():
        return {}
    today = today or date.today()
    valid: dict[str, dict] = {}
    for waiver in common.read_json(path).get("waivers", []):
        slug = waiver.get("slug")
        if not slug or not str(waiver.get("reason") or "").strip() or not waiver.get("owner"):
            continue
        try:
            expires = date.fromisoformat(str(waiver.get("expires_at")))
        except ValueError:
            continue
        if expires >= today:
            valid[slug] = waiver
    return valid


def check_fidelity(metas: list[dict]) -> list[str]:
    path = common.REPORT_DIR / "fidelity.json"
    if not path.exists():
        return ["fidelity.json belum dibuat"]
    payload = common.read_json(path)
    documents = payload.get("documents", [])
    slugs = {item["slug"] for item in documents}
    missing = [meta["slug"] for meta in metas if meta["slug"] not in slugs]
    problems = [f"verdict belum ada: {slug}" for slug in missing]
    waivers = load_waivers()
    for item in documents:
        if item.get("verdict") == "FAIL" and item["slug"] not in waivers:
            problems.append(f"verdict FAIL tanpa waiver sah: {item['slug']}")
    return problems


def check_pagemodel(metas: list[dict]) -> list[str]:
    """PageModel v2: ada, sesuai skema, `node_id` konsisten, `reading_order` = leaf."""
    manifest_path = common.REPORT_DIR / "pagemodel-v2.json"
    if not manifest_path.exists():
        return ["pagemodel v2 belum dibangun (scripts/build_pagemodel_v2.py --all --apply)"]
    manifest = {doc["slug"]: doc for doc in common.read_json(manifest_path).get("docs", [])}

    validator = None
    try:
        import jsonschema

        validator = jsonschema.Draft202012Validator(
            common.read_json(common.PAGEMODEL_DIR / "schema.json"))
    except ImportError:
        print("⚠ jsonschema tidak tersedia; validasi skema PageModel dilewati")

    problems: list[str] = []
    for meta in metas:
        slug = meta["slug"]
        path = common.PAGEMODEL_DIR / f"{slug}.json"
        if not path.exists():
            problems.append(f"pagemodel hilang: {slug} "
                            "(jalankan scripts/build_pagemodel_v2.py --all --apply)")
            continue
        raw = path.read_text(encoding="utf-8")
        payload = json.loads(raw)

        if validator is not None:
            errors = sorted(validator.iter_errors(payload), key=lambda error: str(error.path))
            if errors:
                problems.append(f"pagemodel tidak sesuai skema: {slug} — {errors[0].message}")
                continue
        if payload.get("doc") != slug:
            problems.append(f"pagemodel doc tidak cocok slug: {slug}")
        if payload.get("schema_version") != pagemodel_v2.SCHEMA_VERSION:
            problems.append(f"pagemodel versi skema salah: {slug}")
        if payload.get("source_fingerprint") != identity.source_fingerprint(meta):
            problems.append(f"pagemodel source_fingerprint tidak cocok meta: {slug}")

        geometry_path = common.GEOMETRY_DIR / f"{slug}.json"
        expected_pages = [page["page"] for page in common.read_json(geometry_path).get("pages", [])]
        pages = payload.get("pages") or []
        if [page.get("page") for page in pages] != expected_pages:
            problems.append(f"halaman pagemodel tidak lengkap: {slug}")

        inconsistencies = pagemodel_v2.recompute_node_id(payload)
        if inconsistencies:
            first = inconsistencies[0]
            problems.append(f"node_id tidak konsisten: {slug} hlm {first['page']} "
                            f"{first.get('struct_path')} ({len(inconsistencies)} simpul)")
        node_ids = [node["node_id"] for page_payload in pages
                    for node in pagemodel_v2.iter_nodes(page_payload)]
        if len(node_ids) != len(set(node_ids)):
            problems.append(f"node_id ganda dalam satu dokumen: {slug}")

        for page_payload in pages:
            leaves = [node_id for region in page_payload.get("regions") or []
                      for node_id in pagemodel_v2.leaves(region)]
            if page_payload.get("reading_order") != leaves:
                problems.append(f"reading_order bukan urutan leaf: {slug} "
                                f"hlm {page_payload.get('page')}")

        sha = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        if slug not in manifest:
            problems.append(f"pagemodel tidak tercatat di manifest: {slug}")
        elif manifest[slug].get("sha256") != sha:
            problems.append(f"sha256 pagemodel tidak cocok manifest: {slug}")
    return problems


def check_ocr_regions() -> list[str]:
    """Validasi integritas sidecar storage/ocr/regions/<slug>.json jika ada (Subtask 295-E)."""
    problems: list[str] = []
    reg_dir = common.OCR_REGIONS_DIR
    if not reg_dir.exists():
        return problems
    for reg_file in sorted(reg_dir.glob("*.json")):
        try:
            data = common.read_json(reg_file)
            for r in data.get("regions") or []:
                if not r.get("bbox") or len(r["bbox"]) != 4:
                    problems.append(f"{reg_file.name}: region tanpa bbox valid [x0,y0,x1,y1]")
                if not r.get("engine"):
                    problems.append(f"{reg_file.name}: region tanpa informasi engine")
                if "reviewed_by_human" not in r:
                    problems.append(f"{reg_file.name}: region tanpa flag reviewed_by_human")
        except Exception as exc:
            problems.append(f"Gagal membaca {reg_file.name}: {exc}")
    return problems


def run_checks(source_dir: Path) -> list[str]:
    """Jalankan seluruh pemeriksaan; kembalikan daftar masalah ([] = bersih)."""
    problems = check_manifest(source_dir)
    output_problems, metas = check_outputs()
    problems += output_problems
    problems += check_index(metas)
    problems += check_fidelity(metas)
    problems += check_pagemodel(metas)
    problems += check_legal_registry()
    problems += check_ocr_regions()
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description="Verifikasi silang keluaran proyek")
    parser.add_argument("--source-dir", default=str(common.source_dir()))
    args = parser.parse_args()

    problems = run_checks(Path(args.source_dir))
    total = len(list(common.META_DIR.glob("*.meta.json")))

    if problems:
        print(f"❌ {len(problems)} masalah")
        for problem in problems:
            print(f"   - {problem}")
        return 1

    print(f"✅ Verifikasi lolos: {total} dokumen, manifest, INDEX, dan verdict konsisten")
    return 0


if __name__ == "__main__":
    sys.exit(main())
