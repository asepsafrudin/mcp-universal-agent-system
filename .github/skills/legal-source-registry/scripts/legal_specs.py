#!/usr/bin/env python3
"""Pemuatan spec peraturan + gerbang ekspektasi (jumlah, pasal wajib, daftar isi)."""

from __future__ import annotations

import json
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
SPEC_DIR = SKILL_ROOT / "references" / "laws"


def load_specs(specs_dir: Path = SPEC_DIR) -> dict[str, dict]:
    specs: dict[str, dict] = {}
    for path in sorted(Path(specs_dir).glob("*.json")):
        spec = json.loads(path.read_text(encoding="utf-8"))
        specs[spec["law_id"]] = spec
    return specs


def resolve_local_path(spec: dict, project_root: Path, repo_root: Path) -> Path:
    source = spec["source"]
    path = Path(source["local_path"])
    if path.is_absolute():
        return path
    root = Path(repo_root) if source.get("path_root") == "repo" else Path(project_root)
    return root / path


def check_law(law: dict, spec: dict) -> list[str]:
    """Bandingkan hasil parsing dengan `expectations` di spec."""
    law_id = spec["law_id"]
    expectations = spec.get("expectations") or {}
    pasal = law.get("pasal") or {}
    keys = set(pasal)
    problems: list[str] = []

    expected_count = expectations.get("pasal_count")
    actual_count = law.get("pasal_count", len(pasal))
    if expected_count is not None and actual_count != expected_count:
        problems.append(f"{law_id}: pasal_count {actual_count} != {expected_count}")

    missing_required = set(expectations.get("required_pasal") or []) - keys
    if missing_required:
        problems.append(f"{law_id}: pasal wajib hilang: {', '.join(sorted(missing_required))}")

    if expectations.get("require_contiguous", True):
        numeric = sorted(int(key) for key in keys if key.isdigit())
        if numeric:
            missing = [str(number) for number in range(1, numeric[-1] + 1) if str(number) not in keys]
            if missing:
                preview = ", ".join(missing[:5]) + (" …" if len(missing) > 5 else "")
                problems.append(f"{law_id}: pasal numerik tidak kontinu, hilang: {preview}")

    toc = expectations.get("toc_pasal")
    if toc:
        expected = set(toc)
        missing = expected - keys
        extra = keys - expected
        if missing:
            problems.append(f"{law_id}: daftar isi memuat pasal yang tidak ditemukan: {', '.join(sorted(missing)[:5])}")
        if extra:
            problems.append(f"{law_id}: pasal di luar daftar isi: {', '.join(sorted(extra)[:5])}")

    return problems
