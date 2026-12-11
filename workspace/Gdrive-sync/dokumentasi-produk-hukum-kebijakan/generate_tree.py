#!/usr/bin/env python3
"""Ambil struktur folder Google Drive dan simpan sebagai tree_output.txt."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
import tempfile

from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parent

load_dotenv(PROJECT_DIR.parent / ".env", override=True)

sys.path.append(str(PROJECT_DIR.parent / "shared"))

from gdrive_ops import GoogleWorkspaceOps  # noqa: E402

ROOT_FOLDER_ID_DEFAULT = "1eKdrcVBpTy53S6wGd20C2QZtAti0yuZy"
OUTPUT_FILE = PROJECT_DIR / "tree_output.txt"
ROOT_FOLDER_NAME = "Dokumentasi Produk Hukum dan Kebijakan"


def get_children(ops, parent_id: str, depth: int, max_depth: int = 8) -> list[dict]:
    if depth > max_depth:
        return []

    files = []
    page_token = None
    while True:
        response = (
            ops.drive_service.files()
            .list(
                q=f"'{parent_id}' in parents and trashed=false",
                pageSize=1000,
                fields="nextPageToken, files(id, name, mimeType)",
                pageToken=page_token,
            )
            .execute()
        )
        files.extend(response.get("files", []))
        page_token = response.get("nextPageToken")
        if not page_token:
            break

    folders = sorted(
        (item for item in files if item.get("mimeType") == "application/vnd.google-apps.folder"),
        key=lambda item: item.get("name", ""),
    )
    non_folders = sorted(
        (item for item in files if item.get("mimeType") != "application/vnd.google-apps.folder"),
        key=lambda item: item.get("name", ""),
    )

    children = []
    for item in folders + non_folders:
        is_dir = item.get("mimeType") == "application/vnd.google-apps.folder"
        children.append(
            {
                "name": item.get("name", ""),
                "is_dir": is_dir,
                "id": item.get("id"),
                "children": (
                    get_children(ops, item.get("id", ""), depth + 1, max_depth)
                    if is_dir
                    else []
                ),
            }
        )
    return children


def print_tree(children: list[dict], prefix: str = "") -> list[str]:
    lines = []
    for index, child in enumerate(children):
        is_last = index == len(children) - 1
        connector = "└── " if is_last else "├── "
        lines.append(f"{prefix}{connector}{child['name']}")

        if child["is_dir"] and child["children"]:
            extension = "    " if is_last else "│   "
            lines.extend(print_tree(child["children"], prefix + extension))
    return lines


def render_tree(ops, root_folder_id: str) -> str:
    children = get_children(ops, root_folder_id, depth=1, max_depth=8)
    return "\n".join([ROOT_FOLDER_NAME, *print_tree(children)])


def write_tree_output(content: str, output_file: Path = OUTPUT_FILE) -> None:
    output_file.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            errors="replace",
            dir=output_file.parent,
            prefix=f".{output_file.name}.",
            delete=False,
        ) as handle:
            temporary_path = Path(handle.name)
            handle.write(content)
        os.replace(temporary_path, output_file)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Ambil dan cetak pohon tanpa memperbarui tree_output.txt.",
    )
    args = parser.parse_args(argv)

    root_folder_id = os.getenv(
        "DOKUMENTASI_PRODUK_HUKUM_KEBIJAKAN_FOLDER_ID",
        ROOT_FOLDER_ID_DEFAULT,
    )

    # Pastikan kredensial Service Account tersedia untuk GoogleWorkspaceOps.
    # Path ini selaras dengan build_index_readme.py (DEFAULT_CREDENTIALS).
    cred_dir = str(PROJECT_DIR.parents[2] / "config/credentials/google/asepsafrudin")
    os.environ["GDRIVE_CREDENTIALS_PATH"] = cred_dir
    os.environ["GDRIVE_SERVICE_ACCOUNT_FILE"] = "sa-new-mcp-unified.json"

    tree = render_tree(GoogleWorkspaceOps(), root_folder_id)
    if args.dry_run:
        print(tree)
        return 0

    write_tree_output(tree, OUTPUT_FILE)
    print(f"Done! Saved {len(tree.splitlines())} entries to {OUTPUT_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
