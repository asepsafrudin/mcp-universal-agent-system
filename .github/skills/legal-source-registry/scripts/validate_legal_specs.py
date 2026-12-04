#!/usr/bin/env python3
"""Validasi spec peraturan, manifest sumber, dan registry terhadap JSON Schema.

Contoh:
    python validate_legal_specs.py \
        --registry storage/legal/registry.json \
        --sources storage/legal/sources.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

SKILL_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_DIR = SKILL_ROOT / "references" / "schema"
SPEC_DIR = SKILL_ROOT / "references" / "laws"

SPEC_SCHEMA = SCHEMA_DIR / "law-spec.schema.json"
SOURCES_SCHEMA = SCHEMA_DIR / "sources.schema.json"
REGISTRY_SCHEMA = SCHEMA_DIR / "legal-registry.schema.json"


def load_json(path: Path) -> object:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validate_instance(instance: object, schema_path: Path, label: str) -> list[str]:
    schema = load_json(schema_path)
    validator = Draft202012Validator(schema)
    problems: list[str] = []
    for error in sorted(validator.iter_errors(instance), key=lambda item: list(item.path)):
        location = "/".join(str(part) for part in error.path) or "(root)"
        problems.append(f"{label}: {location}: {error.message}")
    return problems


def validate_specs(specs_dir: Path = SPEC_DIR) -> list[str]:
    problems: list[str] = []
    seen: dict[str, Path] = {}
    for path in sorted(Path(specs_dir).glob("*.json")):
        spec = load_json(path)
        problems.extend(validate_instance(spec, SPEC_SCHEMA, path.name))
        law_id = spec.get("law_id") if isinstance(spec, dict) else None
        if not law_id:
            continue
        if law_id in seen:
            problems.append(f"{path.name}: law_id duplikat dengan {seen[law_id].name}: {law_id}")
        else:
            seen[law_id] = path
    if not seen:
        problems.append(f"tidak ada spec di {specs_dir}")
    return problems


def validate_file(path: Path, schema_path: Path, label: str) -> list[str]:
    path = Path(path)
    if not path.exists():
        return [f"{label}: berkas tidak ada ({path})"]
    return validate_instance(load_json(path), schema_path, label)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validasi spec dan artefak registry hukum")
    parser.add_argument("--specs-dir", default=str(SPEC_DIR))
    parser.add_argument("--registry", default=None)
    parser.add_argument("--sources", default=None)
    args = parser.parse_args()

    problems = validate_specs(Path(args.specs_dir))
    if args.registry:
        problems.extend(validate_file(Path(args.registry), REGISTRY_SCHEMA, "registry"))
    if args.sources:
        problems.extend(validate_file(Path(args.sources), SOURCES_SCHEMA, "sources"))

    if problems:
        print(f"❌ {len(problems)} masalah validasi")
        for problem in problems:
            print(f"   - {problem}")
        return 1

    print(f"✅ validasi lolos: spec={len(list(Path(args.specs_dir).glob('*.json')))}"
          + (", registry" if args.registry else "")
          + (", sources" if args.sources else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
