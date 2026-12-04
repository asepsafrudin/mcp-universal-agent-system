#!/usr/bin/env python3
"""Verifikasi kemasan skill: frontmatter, rujukan, mirror, kompilasi, dan spec."""

from __future__ import annotations

import py_compile
import re
import sys
from pathlib import Path

import validate_legal_specs

SKILL_ROOT = Path(__file__).resolve().parents[1]
SKILL_MD = SKILL_ROOT / "SKILL.md"
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)
FIELD_RE = re.compile(r"^(name|description):\s*(.+)$", re.MULTILINE)
REFERENCE_RE = re.compile(r"\]\(((?:references|scripts)/[^)#]+)\)")


def parse_frontmatter(text: str) -> dict[str, str]:
    match = FRONTMATTER_RE.match(text)
    if not match:
        return {}
    return {key: value.strip().strip("\"'") for key, value in FIELD_RE.findall(match.group(1))}


def check_frontmatter(text: str) -> list[str]:
    problems: list[str] = []
    meta = parse_frontmatter(text)
    name = meta.get("name", "")
    description = meta.get("description", "")
    if not name:
        problems.append("frontmatter: name kosong")
    elif name != SKILL_ROOT.name:
        problems.append(f"frontmatter: name '{name}' != folder '{SKILL_ROOT.name}'")
    if name and (len(name) > 64 or not NAME_RE.match(name)):
        problems.append(f"frontmatter: name tidak valid: {name}")
    if not description:
        problems.append("frontmatter: description kosong")
    elif len(description) > 1024:
        problems.append(f"frontmatter: description {len(description)} > 1024 char")
    if len(text.splitlines()) > 500:
        problems.append(f"SKILL.md {len(text.splitlines())} baris (>500); pindahkan ke references/")
    return problems


def check_references(text: str) -> list[str]:
    problems: list[str] = []
    for reference in sorted(set(REFERENCE_RE.findall(text))):
        if not (SKILL_ROOT / reference).exists():
            problems.append(f"rujukan tidak ada: {reference}")
    return problems


def check_mirror() -> list[str]:
    parts = SKILL_ROOT.parts
    if ".commandcode" in parts:
        root = SKILL_ROOT.parents[2]
        mirror = root / ".agents" / "skills" / SKILL_ROOT.name
    elif ".agents" in parts:
        root = SKILL_ROOT.parents[2]
        mirror = root / ".commandcode" / "skills" / SKILL_ROOT.name
    else:
        return [f"skill tidak berada di .commandcode/ atau .agents/: {SKILL_ROOT}"]
    if not mirror.exists():
        return [f"mirror tidak ada: {mirror}"]
    if not mirror.is_symlink():
        return [f"mirror bukan symlink (rawan drift): {mirror}"]
    if mirror.resolve() != SKILL_ROOT.resolve():
        return [f"mirror menunjuk ke {mirror.resolve()}, bukan {SKILL_ROOT.resolve()}"]
    return []


def check_scripts() -> list[str]:
    problems: list[str] = []
    for path in sorted((SKILL_ROOT / "scripts").glob("*.py")):
        try:
            py_compile.compile(str(path), doraise=True)
        except py_compile.PyCompileError as exc:
            problems.append(f"kompilasi gagal: {path.name}: {exc.msg}")
    return problems


def main() -> int:
    if not SKILL_MD.exists():
        print(f"❌ SKILL.md tidak ada: {SKILL_MD}")
        return 1
    text = SKILL_MD.read_text(encoding="utf-8")
    problems = check_frontmatter(text)
    problems.extend(check_references(text))
    problems.extend(check_mirror())
    problems.extend(check_scripts())
    problems.extend(validate_legal_specs.validate_specs())

    if problems:
        print(f"❌ {len(problems)} masalah kemasan skill")
        for problem in problems:
            print(f"   - {problem}")
        return 1
    print(f"✅ skill '{SKILL_ROOT.name}' valid: frontmatter, rujukan, mirror, {len(list((SKILL_ROOT/'scripts').glob('*.py')))} skrip, spec")
    return 0


if __name__ == "__main__":
    sys.exit(main())
