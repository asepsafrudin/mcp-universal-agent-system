#!/usr/bin/env python3
"""Validator statis untuk workflow GitHub Actions (TASK-153).

Latar: pada 2026-09-29 sebuah workflow gagal di-parse GitHub karena `": "` berada di
dalam *plain scalar* pada `run:` (YAML membacanya sebagai mapping, bukan string).
Gate ini menangkap kelas kesalahan itu **sebelum** push, tanpa jaringan.

Pemeriksaan:
1. YAML dapat di-parse (`yaml.safe_load`).
2. Ada trigger `on:` dan `jobs:` yang tidak kosong.
3. Setiap job punya `runs-on`.
4. Setiap step adalah mapping dengan tepat satu `run`/`uses`; `run` wajib **string**
   (menangkap bug `": "`), `uses` wajib `owner/repo@ref`, `./path`, atau `docker://`.
5. `needs:` hanya merujuk job yang ada.
6. `${{ matrix.* }}` yang dipakai harus dideklarasikan di `strategy.matrix`.

Dipakai oleh: `make ci-lint`, hook pre-commit, dan job `workflow-validate` di CI.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any, Dict, List

import yaml

WORKFLOW_DIR = Path(".github/workflows")
USES_RE = re.compile(r"^([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(/[^@]+)?@[^@\s]+|\./[^@\s]+|docker://[^@\s]+)$")
MATRIX_RE = re.compile(r"\$\{\{\s*matrix\.([A-Za-z0-9_]+)\s*\}\}")


def _iter_workflows(targets: List[str]) -> List[Path]:
    if targets:
        return [Path(t) for t in targets]
    if not WORKFLOW_DIR.is_dir():
        return []
    return sorted([*WORKFLOW_DIR.glob("*.yml"), *WORKFLOW_DIR.glob("*.yaml")])


def validate_document(data: Any, label: str = "<doc>") -> List[str]:
    """Validasi struktur workflow yang sudah di-parse. Kembalikan daftar kesalahan."""
    errors: List[str] = []
    if not isinstance(data, dict):
        return [f"{label}: akar workflow harus mapping, bukan {type(data).__name__}"]

    # PyYAML (YAML 1.1) membaca key `on:` sebagai boolean True.
    if "on" not in data and True not in data:
        errors.append(f"{label}: trigger `on:` tidak ada")

    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        errors.append(f"{label}: `jobs:` harus mapping dan tidak kosong")
        return errors

    for job_id, job in jobs.items():
        prefix = f"{label}:jobs.{job_id}"
        if not isinstance(job, dict):
            errors.append(f"{prefix}: job harus mapping")
            continue
        if "runs-on" not in job:
            errors.append(f"{prefix}: `runs-on` wajib ada")

        matrix = ((job.get("strategy") or {}).get("matrix") or {})
        matrix_keys = set(matrix) if isinstance(matrix, dict) else set()

        needs = job.get("needs")
        if needs is not None:
            need_list = [needs] if isinstance(needs, str) else list(needs)
            for need in need_list:
                if need not in jobs:
                    errors.append(f"{prefix}: `needs: {need}` merujuk job yang tidak ada")

        steps = job.get("steps") or []
        if not isinstance(steps, list) or not steps:
            errors.append(f"{prefix}: `steps` wajib ada dan berupa list")
            continue

        for index, step in enumerate(steps, start=1):
            step_prefix = f"{prefix}.steps[{index}]"
            if not isinstance(step, dict):
                errors.append(f"{step_prefix}: step harus mapping")
                continue
            has_run, has_uses = "run" in step, "uses" in step
            if has_run == has_uses:
                errors.append(f"{step_prefix}: harus tepat satu dari `run` atau `uses`")
                continue
            if has_run and not isinstance(step["run"], str):
                errors.append(
                    f"{step_prefix}: `run` harus string, bukan {type(step['run']).__name__} "
                    "(gejala klasik `\": \"` di dalam plain scalar)"
                )
            if has_uses:
                uses = step["uses"]
                if not isinstance(uses, str) or not USES_RE.match(uses):
                    errors.append(f"{step_prefix}: `uses: {uses}` bukan referensi action yang sah")

            payload = step.get("run") if has_run else ""
            if isinstance(payload, str) and matrix_keys:
                for key in MATRIX_RE.findall(payload):
                    if key not in matrix_keys:
                        errors.append(
                            f"{step_prefix}: memakai `matrix.{key}` yang tidak dideklarasikan "
                            f"(matrix: {sorted(matrix_keys)})"
                        )
    return errors


def validate_file(path: Path) -> List[str]:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        return [f"{path}: tidak dapat dibaca ({exc})"]
    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        return [f"{path}: YAML tidak valid -> {exc}"]
    return validate_document(data, label=str(path))


def main(argv: List[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    targets = [a for a in args if not a.startswith("-")]
    files = _iter_workflows(targets)
    if not files:
        print("[validate-workflows] tidak ada workflow untuk divalidasi")
        return 0

    problems: Dict[str, List[str]] = {}
    for path in files:
        found = validate_file(path)
        if found:
            problems[str(path)] = found
        else:
            print(f"  ok   {path}")

    if not problems:
        print(f"[validate-workflows] OK: {len(files)} workflow valid")
        return 0

    print("\n[validate-workflows] GAGAL:", file=sys.stderr)
    for path, messages in problems.items():
        for message in messages:
            print(f"  - {message}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
