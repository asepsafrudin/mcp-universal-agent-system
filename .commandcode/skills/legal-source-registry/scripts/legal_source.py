#!/usr/bin/env python3
"""CLI skill legal-source-registry.

Perintah:
    legal_source.py add --all --sources storage/legal/sources.json [--download]
    legal_source.py add --spec references/laws/uud-1945.json --sources ... --dry-run
    legal_source.py verify --all --sources ...
    legal_source.py registry build --sources ... --out ... [--catalog-state ...]
    legal_source.py registry verify --registry ... --sources ...
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from legal_core import sha256_file
from legal_registry_build import build_registry, verify_registry, verify_sources
from legal_source_io import build_markdown, download, extract_pages
from legal_specs import load_specs, resolve_local_path
from validate_legal_specs import SOURCES_SCHEMA, SPEC_SCHEMA, validate_instance

KEBIJAKAN = (
    "Hanya naskah resmi (BPK/JDIH). sha256 dihitung dari berkas yang tersimpan; "
    "teks hukum tidak pernah dikarang atau diringkas."
)


def _roots(args) -> tuple[Path, Path]:
    project = Path(args.project_root).resolve()
    repo = Path(args.repo_root).resolve() if args.repo_root else project
    return project, repo


def _selected_specs(args) -> dict[str, dict]:
    if args.spec:
        spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        return {spec["law_id"]: spec}
    return load_specs(Path(args.specs_dir))


def _validate_spec(spec: dict) -> list[str]:
    return validate_instance(spec, SPEC_SCHEMA, spec.get("law_id", "spec"))


def _source_entry(spec: dict, pdf_path: Path, pages: list[str], md_path: Path, project_root: Path) -> dict:
    stat = pdf_path.stat()
    source = spec["source"]

    def relative(path: Path) -> str:
        try:
            return str(path.resolve().relative_to(project_root))
        except ValueError:
            return str(path)

    entry = {
        "law_id": spec["law_id"],
        "judul": spec["judul"],
        "varian": source.get("variant") or "",
        "penerbit": source["penerbit"],
        "detail_url": source["detail_url"],
        "retrieved_at": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(stat.st_mtime)),
        "path": relative(pdf_path),
        "sha256": sha256_file(pdf_path),
        "bytes": stat.st_size,
        "pages": len(pages),
        "empty_pages": [index for index, text in enumerate(pages, start=1) if not text.strip()],
        "chars": sum(len(text) for text in pages),
        "markdown": relative(md_path),
        "markdown_sha256": sha256_file(md_path),
        "catatan": source.get("notes") or "",
    }
    if source.get("file_url"):
        entry["file_url"] = source["file_url"]
    if source.get("related_urls"):
        entry["related_urls"] = source["related_urls"]
    return entry


def command_add(args) -> int:
    specs = _selected_specs(args)
    project, repo = _roots(args)
    sources_path = Path(args.sources)
    existing = {}
    if sources_path.exists():
        payload = json.loads(sources_path.read_text(encoding="utf-8"))
        existing = {entry["law_id"]: entry for entry in payload.get("sources", [])}

    entries = dict(existing)
    changed = 0
    for law_id in sorted(specs):
        spec = specs[law_id]
        problems = _validate_spec(spec)
        if problems:
            for problem in problems:
                print(f"❌ {problem}")
            return 1

        pdf_path = resolve_local_path(spec, project, repo)
        if pdf_path.suffix.lower() != ".pdf":
            print(f"ℹ️  {law_id}: sumber markdown-only, dilewati add")
            continue
        if not pdf_path.exists():
            if args.dry_run:
                target = spec["source"].get("file_url") or "(tidak ada URL unduh)"
                print(f"ℹ️  {law_id}: berkas belum ada; sumber {target} -> {pdf_path}")
                continue
            if not args.download:
                print(f"❌ {law_id}: berkas tidak ada: {pdf_path} — jalankan --download atau --dry-run")
                return 1
            if not spec["source"].get("file_url"):
                print(f"❌ {law_id}: tidak ada file_url untuk diunduh; sediakan berkas di {pdf_path}")
                return 1
            print(f"↓ mengunduh {law_id} …")
            download(spec["source"]["file_url"], pdf_path)

        pages = extract_pages(pdf_path)
        if not pages or all(not text.strip() for text in pages):
            print(f"❌ {law_id}: tidak ada layer teks; perlu OCR (Protokol §13)")
            return 1
        md_path = pdf_path.with_suffix(".md")
        if args.dry_run:
            print(f"ℹ️  {law_id}: {len(pages)} hlm -> {md_path} (dry-run)")
            continue
        if args.force or not md_path.exists():
            md_path.write_text(build_markdown(spec, pdf_path, pages, project), encoding="utf-8")
        entries[law_id] = _source_entry(spec, pdf_path, pages, md_path, project)
        changed += 1

    if args.dry_run:
        print(f"✅ dry-run: {len(entries)} sumber terencana, tidak ada berkas ditulis")
        return 0

    payload = {
        "schema_version": 1,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "kebijakan": KEBIJAKAN,
        "sources": list(entries.values()),
    }
    problems = validate_instance(payload, SOURCES_SCHEMA, "sources")
    if problems:
        for problem in problems:
            print(f"❌ {problem}")
        return 1
    sources_path.parent.mkdir(parents=True, exist_ok=True)
    sources_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"✅ sources -> {sources_path} ({changed} entri diperbarui, {len(entries)} total)")
    return 0


def command_verify(args) -> int:
    specs = _selected_specs(args)
    project, repo = _roots(args)
    sources_path = Path(args.sources)
    entries = {}
    if sources_path.exists():
        payload = json.loads(sources_path.read_text(encoding="utf-8"))
        entries = {entry["law_id"]: entry for entry in payload.get("sources", [])}

    problems: list[str] = []
    for law_id in sorted(specs):
        spec = specs[law_id]
        problems.extend(_validate_spec(spec))
        path = resolve_local_path(spec, project, repo)
        if not path.exists():
            problems.append(f"{law_id}: berkas sumber hilang: {path}")
            continue
        entry = entries.get(law_id)
        if not entry:
            if path.suffix.lower() == ".pdf":
                problems.append(f"{law_id}: belum diimpor ke sources.json")
            continue
        if sha256_file(path) != entry["sha256"]:
            problems.append(f"{law_id}: sha256 berubah: {entry['path']}")
        markdown = project / entry["markdown"]
        if not markdown.exists():
            problems.append(f"{law_id}: markdown hilang: {entry['markdown']}")
        elif sha256_file(markdown) != entry["markdown_sha256"]:
            problems.append(f"{law_id}: sha256 markdown berubah: {entry['markdown']}")

    if problems:
        print(f"❌ {len(problems)} masalah verifikasi")
        for problem in problems:
            print(f"   - {problem}")
        return 1
    print(f"✅ verifikasi sumber lolos: {len(specs)} spec")
    return 0


def command_registry_build(args) -> int:
    specs = load_specs(Path(args.specs_dir))
    project, repo = _roots(args)
    problems: list[str] = []
    for law_id in sorted(specs):
        problems.extend(_validate_spec(specs[law_id]))
    if problems:
        print(f"❌ {len(problems)} masalah spec")
        for problem in problems:
            print(f"   - {problem}")
        return 1

    problems = verify_sources(Path(args.sources), project)
    if problems:
        print(f"❌ {len(problems)} masalah sumber")
        for problem in problems:
            print(f"   - {problem}")
        return 1

    try:
        registry, problems = build_registry(
            specs,
            sources_path=Path(args.sources),
            project_root=project,
            repo_root=repo,
            out_path=Path(args.out),
            catalog_state=Path(args.catalog_state) if args.catalog_state else None,
            catalog_pdf_dir=Path(args.catalog_pdf_dir) if args.catalog_pdf_dir else None,
            missing_texts=args.missing_text or [],
        )
    except ValueError as exc:
        print(f"❌ {exc}")
        return 1
    if problems or registry is None:
        print(f"❌ {len(problems)} masalah ekspektasi pasal")
        for problem in problems:
            print(f"   - {problem}")
        return 1

    print(f"✅ registry -> {args.out}")
    for law_id in sorted(registry["laws"]):
        law = registry["laws"][law_id]
        print(f"   {law_id}: {law['pasal_count']} pasal")
    print(f"   katalog: {registry['coverage']['catalog_entries']} entri")
    return 0


def command_registry_verify(args) -> int:
    specs = load_specs(Path(args.specs_dir))
    project, repo = _roots(args)
    problems = verify_registry(
        Path(args.registry),
        specs,
        sources_path=Path(args.sources),
        project_root=project,
        repo_root=repo,
    )
    if problems:
        print(f"❌ {len(problems)} masalah registry")
        for problem in problems:
            print(f"   - {problem}")
        return 1
    print(f"✅ registry lolos verifikasi: {len(specs)} spec")
    return 0


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--repo-root", default=None)


def _add_spec_selection(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--spec", default=None)
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--specs-dir", default=str(Path(__file__).resolve().parents[1] / "references" / "laws"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="legal_source.py", description="Impor & verifikasi sumber hukum")
    sub = parser.add_subparsers(dest="command", required=True)

    add = sub.add_parser("add", help="Impor PDF resmi + markdown + sumber")
    _add_spec_selection(add)
    add.add_argument("--sources", required=True)
    add.add_argument("--download", action="store_true")
    add.add_argument("--dry-run", action="store_true")
    add.add_argument("--force", action="store_true")
    _add_common(add)
    add.set_defaults(func=command_add)

    verify = sub.add_parser("verify", help="Verifikasi berkas sumber dan hash")
    _add_spec_selection(verify)
    verify.add_argument("--sources", required=True)
    _add_common(verify)
    verify.set_defaults(func=command_verify)

    registry = sub.add_parser("registry", help="Bangun/verifikasi registry pasal-level")
    registry_sub = registry.add_subparsers(dest="registry_command", required=True)

    build = registry_sub.add_parser("build")
    build.add_argument("--specs-dir", default=str(Path(__file__).resolve().parents[1] / "references" / "laws"))
    build.add_argument("--sources", required=True)
    build.add_argument("--out", required=True)
    build.add_argument("--catalog-state", default=None)
    build.add_argument("--catalog-pdf-dir", default=None)
    build.add_argument("--missing-text", action="append")
    _add_common(build)
    build.set_defaults(func=command_registry_build)

    reg_verify = registry_sub.add_parser("verify")
    reg_verify.add_argument("--registry", required=True)
    reg_verify.add_argument("--specs-dir", default=str(Path(__file__).resolve().parents[1] / "references" / "laws"))
    reg_verify.add_argument("--sources", required=True)
    _add_common(reg_verify)
    reg_verify.set_defaults(func=command_registry_verify)

    args = parser.parse_args(argv)
    if args.command in {"add", "verify"} and args.spec and args.all:
        parser.error("pilih --spec atau --all, bukan keduanya")
    if args.command in {"add", "verify"} and not args.spec and not args.all:
        parser.error("wajib memilih --spec <file> atau --all")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
