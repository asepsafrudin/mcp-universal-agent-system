#!/usr/bin/env python3
"""Sinkronkan blok struktur pohon README dengan tree_output.txt."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import tempfile

PROJECT_DIR = Path(__file__).resolve().parent
README_FILE = PROJECT_DIR / "README.md"
TREE_FILE = PROJECT_DIR / "tree_output.txt"
TREE_BLOCK_PATTERN = re.compile(
    r"(<summary><b>Klik untuk melihat Struktur Lengkap</b></summary>\s*```text\n)"
    r".*?"
    r"(\n```\s*</details>)",
    re.DOTALL,
)


def render_updated_readme(readme_content: str, tree_content: str) -> str:
    readme_content = readme_content.replace("\r\n", "\n").replace("\r", "\n")
    tree_content = tree_content.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    if not tree_content.strip():
        raise ValueError("tree_output.txt kosong; README tidak diubah.")

    updated, count = TREE_BLOCK_PATTERN.subn(
        lambda match: f"{match.group(1)}{tree_content}{match.group(2)}",
        readme_content,
    )
    if count != 1:
        raise ValueError(
            "Blok struktur README tidak konsisten: "
            f"ditemukan {count} target; diperlukan tepat satu."
        )
    return updated


def verify_readme_tree(readme_content: str, tree_content: str) -> bool:
    readme_content = readme_content.replace("\r\n", "\n").replace("\r", "\n")
    tree_content = tree_content.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    matches = list(TREE_BLOCK_PATTERN.finditer(readme_content))
    if len(matches) != 1:
        raise ValueError(
            "Blok struktur README tidak konsisten: "
            f"ditemukan {len(matches)} target; diperlukan tepat satu."
        )

    match = matches[0]
    content_start = match.start(1) + len(match.group(1))
    content_end = match.end() - len(match.group(2))
    embedded_tree = readme_content[content_start:content_end].strip("\n")
    if embedded_tree != tree_content:
        raise ValueError("Blok pohon README tidak identik dengan tree_output.txt.")
    return True


def write_readme_atomic(content: str, readme_file: Path = README_FILE) -> None:
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            errors="replace",
            dir=readme_file.parent,
            prefix=f".{readme_file.name}.",
            delete=False,
        ) as handle:
            temporary_path = Path(handle.name)
            handle.write(content)
        os.replace(temporary_path, readme_file)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def update_readme(
    readme_file: Path = README_FILE,
    tree_file: Path = TREE_FILE,
    *,
    dry_run: bool = False,
    check_only: bool = False,
    verify_only: bool = False,
) -> bool:
    readme_content = readme_file.read_text(encoding="utf-8", errors="replace")
    tree_content = tree_file.read_text(encoding="utf-8", errors="replace")
    updated = render_updated_readme(readme_content, tree_content)

    if verify_only:
        verify_readme_tree(readme_content, tree_content)
        print("README tree block matches tree_output.txt.")
        return False
    if check_only:
        print("Target blok struktur README valid.")
        return False
    if dry_run:
        print(f"README tree block would be updated ({len(tree_content.splitlines())} lines).")
        return False
    if updated == readme_content:
        print("README tree block already up to date.")
        return False

    write_readme_atomic(updated, readme_file)
    print("README.md updated successfully.")
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Validasi tanpa menulis README.")
    mode.add_argument("--check", action="store_true", help="Validasi target tanpa menulis README.")
    mode.add_argument("--verify", action="store_true", help="Verifikasi README identik dengan tree_output.txt.")
    args = parser.parse_args(argv)
    update_readme(
        dry_run=args.dry_run,
        check_only=args.check,
        verify_only=args.verify,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
