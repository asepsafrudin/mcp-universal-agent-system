#!/usr/bin/env python3
"""Perakitan registry hukum dari spec (tanpa path proyek hardcoded)."""

from __future__ import annotations

import json
import time
from pathlib import Path

from legal_catalog import parse_catalog
from legal_core import parse_law_markdown, parse_revocations, parse_uu23, sha256_file
from legal_specs import check_law, resolve_local_path

CATALOG_OVERRIDES = Path(__file__).resolve().parents[1] / "references" / "catalog-overrides.json"
RELATIONS_EDGES = Path(__file__).resolve().parents[1] / "references" / "relations.json"
INVERSE_RELATIONS = {"amends": "amended_by", "revokes": "revoked_by"}


def markdown_for(spec: dict, resolved_path: Path) -> Path:
    path = Path(resolved_path)
    return path.with_suffix(".md") if path.suffix.lower() == ".pdf" else path


def _relation_edges(laws: dict[str, dict]) -> list[dict]:
    """Gabungkan edge dari relations.json, insertions, dan revocations."""
    payload = json.loads(RELATIONS_EDGES.read_text(encoding="utf-8")) if RELATIONS_EDGES.exists() else {}
    edges = [dict(edge) for edge in payload.get("edges", [])]
    for law_id, law in laws.items():
        for pasal, insertion in (law.get("insertions") or {}).items():
            oleh = insertion.get("oleh")
            if not oleh:
                continue
            target = next((edge for edge in edges
                           if edge.get("from") == oleh and edge.get("to") == law_id
                           and edge.get("type") == "amends"), None)
            if target is None:
                target = {"from": oleh, "to": law_id, "type": "amends", "pasal": [],
                          "sumber": insertion.get("sumber", "")}
                edges.append(target)
            if pasal not in target.setdefault("pasal", []):
                target["pasal"].append(pasal)
        revocations = law.get("revocations") or {}
        source = revocations.get("sumber_pasal") or {}
        for affect in revocations.get("affects", []):
            pasal = sorted({item for entry in affect.get("pasal", [])
                            for item in entry.get("pasal_terdampak", [])},
                           key=lambda value: (len(value), value))
            sumber = f"{source.get('law_id', law_id)} Pasal {source.get('pasal', '?')}"
            if source.get("ayat"):
                sumber += f" ayat ({source['ayat']})"
            edges.append({
                "from": law_id,
                "to": affect["law_id"],
                "type": "revokes",
                "lingkup": affect.get("lingkup"),
                "pasal": pasal,
                "sumber": sumber,
                "sumber_pasal": source,
            })
    edges.sort(key=lambda edge: (edge["from"], edge["to"], edge["type"]))
    return edges


def relation_index(edges: list[dict]) -> dict[str, dict]:
    """Indeks dua arah: amends/amended_by, revokes/revoked_by, alias_of/aliases."""
    by_law: dict[str, dict] = {}
    for edge in edges:
        detail = {key: edge[key] for key in ("pasal", "sumber", "lingkup") if key in edge}
        source = by_law.setdefault(edge["from"], {})
        if edge["type"] == "alias_of":
            source["alias_of"] = edge["to"]
        else:
            source.setdefault(edge["type"], []).append({"to": edge["to"], **detail})
        target = by_law.setdefault(edge["to"], {})
        if edge["type"] == "alias_of":
            target.setdefault("aliases", []).append(edge["from"])
            continue
        inverse = INVERSE_RELATIONS.get(edge["type"])
        if inverse:
            target.setdefault(inverse, []).append({"from": edge["from"], **detail})
    return by_law


def build_relations(laws: dict[str, dict]) -> dict:
    payload = json.loads(RELATIONS_EDGES.read_text(encoding="utf-8")) if RELATIONS_EDGES.exists() else {}
    edges = _relation_edges(laws)
    return {
        "sumber": payload.get("sumber", []),
        "edges": edges,
        "by_law": relation_index(edges),
    }


def verify_sources_payload(payload: dict, project_root: Path) -> list[str]:
    entries = payload.get("sources", [])
    if not entries:
        return ["sources.json tidak memuat sumber"]
    problems: list[str] = []
    for entry in entries:
        source = Path(project_root) / entry["path"]
        if not source.exists():
            problems.append(f"berkas sumber hilang: {entry['path']}")
            continue
        if sha256_file(source) != entry["sha256"]:
            problems.append(f"sha256 sumber berubah: {entry['path']}")
        markdown = Path(project_root) / entry["markdown"]
        if not markdown.exists():
            problems.append(f"markdown sumber hilang: {entry['markdown']}")
        elif sha256_file(markdown) != entry["markdown_sha256"]:
            problems.append(f"sha256 markdown berubah: {entry['markdown']}")
    return problems


def verify_sources(sources_path: Path, project_root: Path) -> list[str]:
    path = Path(sources_path)
    if not path.exists():
        return [f"sources.json tidak ada: {path}"]
    payload = json.loads(path.read_text(encoding="utf-8"))
    return verify_sources_payload(payload, Path(project_root))


def law_from_spec(spec: dict, project_root: Path, repo_root: Path) -> tuple[dict, list[str]]:
    resolved = resolve_local_path(spec, project_root, repo_root)
    fmt = spec["parsing"]["format"]
    if fmt == "markdown-uu23":
        law = parse_uu23(
            resolved,
            law_id=spec["law_id"],
            jenis=spec["jenis"],
            nomor=spec["nomor"],
            tahun=spec["tahun"],
            judul=spec["judul"],
            status=spec["status"],
        )
    elif fmt == "markdown-law":
        law = parse_law_markdown(
            markdown_for(spec, resolved),
            law_id=spec["law_id"],
            jenis=spec["jenis"],
            nomor=spec["nomor"],
            tahun=spec["tahun"],
            judul=spec["judul"],
            status=spec["status"],
            heading_pattern=(spec.get("parsing") or {}).get("heading_pattern"),
            stop_markers=(spec.get("parsing") or {}).get("stop_markers"),
        )
    else:
        raise ValueError(f"{spec['law_id']}: format parsing tidak dikenal: {fmt}")

    problems = check_law(law, spec)
    if spec.get("insertions"):
        law["insertions"] = spec["insertions"]
    revocations = spec.get("revocations") or {}
    if revocations.get("enabled"):
        try:
            law["revocations"] = parse_revocations(law, revocations)
        except ValueError as exc:
            raise ValueError(f"{spec['law_id']}: pencabutan gagal: {exc}") from exc
        law["revocations"]["sumber_pasal"] = {
            "law_id": spec["law_id"],
            "pasal": str(revocations["source_pasal"]),
            "ayat": str(revocations.get("ayat") or ""),
        }
    return law, problems


def build_registry(
    specs: dict[str, dict],
    *,
    sources_path: Path,
    project_root: Path,
    repo_root: Path,
    out_path: Path,
    catalog_state: Path | None = None,
    catalog_pdf_dir: Path | None = None,
    missing_texts: list[str] | None = None,
) -> tuple[dict | None, list[str]]:
    problems: list[str] = []
    laws: dict[str, dict] = {}
    for law_id in sorted(specs):
        law, law_problems = law_from_spec(specs[law_id], Path(project_root), Path(repo_root))
        problems.extend(law_problems)
        laws[law_id] = law
    if problems:
        return None, problems

    catalog = []
    if catalog_state and catalog_pdf_dir:
        catalog = parse_catalog(Path(catalog_state), Path(catalog_pdf_dir))
    if CATALOG_OVERRIDES.exists():
        known = {entry["law_id"] for entry in catalog}
        overrides = json.loads(CATALOG_OVERRIDES.read_text(encoding="utf-8")).get("entries", [])
        catalog.extend(entry for entry in overrides if entry.get("law_id") not in known)
        catalog.sort(key=lambda entry: entry["law_id"])

    uud = laws.get("UUD-1945")
    if uud:
        variant = (specs["UUD-1945"].get("source") or {}).get("variant") or ""
        constitutional = {
            "source": f"{uud['judul']}" + (f" ({variant})" if variant else ""),
            "pasal": list(uud["pasal"].keys()),
        }
    else:
        constitutional = {"source": "tidak ada naskah UUD di registry", "pasal": []}

    try:
        manifest_path = str(Path(sources_path).resolve().relative_to(Path(project_root).resolve()))
    except ValueError:
        manifest_path = str(sources_path)

    registry = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "coverage": {
            "pasal_level_laws": list(laws.keys()),
            "catalog_entries": len(catalog),
            "constitutional_pasal": len(constitutional["pasal"]),
            "sources_manifest": manifest_path,
            "missing_texts": list(missing_texts or []),
        },
        "laws": laws,
        "catalog": catalog,
        "constitutional": constitutional,
        "relations": build_relations(laws),
    }
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(registry, ensure_ascii=False, indent=1), encoding="utf-8")
    return registry, []


def verify_registry(
    registry_path: Path,
    specs: dict[str, dict],
    *,
    sources_path: Path,
    project_root: Path,
    repo_root: Path,
) -> list[str]:
    path = Path(registry_path)
    if not path.exists():
        return [f"registry tidak ada: {path}"]
    registry = json.loads(path.read_text(encoding="utf-8"))
    problems: list[str] = []

    for law_id, law in (registry.get("laws") or {}).items():
        spec = specs.get(law_id)
        if not spec:
            problems.append(f"{law_id}: tidak ada spec")
            continue
        problems.extend(check_law(law, spec))
        revocations = spec.get("revocations") or {}
        if revocations.get("enabled"):
            actual = (law.get("revocations") or {}).get("pasal_terdampak") or {}
            for target in revocations.get("article_targets") or []:
                expected = sorted({str(value) for value in target.get("expected_pasal") or []}, key=int)
                if actual.get(target["law_id"]) != expected:
                    problems.append(
                        f"{law_id}: pasal terdampak {target['law_id']} tidak cocok: "
                        f"{actual.get(target['law_id'])} != {expected}"
                    )

    problems.extend(verify_sources(sources_path, project_root))
    return problems
