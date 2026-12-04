#!/usr/bin/env python3
"""Sinkronkan mirror native Copilot dari sumber Agent Skills workspace.

Secara default skrip hanya memeriksa drift. Gunakan --sync untuk menyalin berkas
yang hilang; berkas berbeda tidak ditimpa kecuali --overwrite diberikan. Berkas
usang selalu dilaporkan dan tidak pernah dihapus otomatis.
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOT = REPO_ROOT / ".agents" / "skills"
DESTINATION_ROOT = REPO_ROOT / ".github" / "skills"
TRUSTED_SKILL_SYMLINK_ROOT = REPO_ROOT / ".commandcode" / "skills"
IGNORED_DIRECTORIES = {"__pycache__", ".pytest_cache", ".ruff_cache", ".cache"}
IGNORED_SUFFIXES = {".pyc", ".pyo"}


class SyncError(ValueError):
    """Kesalahan sumber atau tujuan mirror yang aman untuk ditampilkan."""


@dataclass(frozen=True)
class MirrorState:
    missing: tuple[str, ...]
    changed: tuple[str, ...]
    stale: tuple[str, ...]

    @property
    def has_drift(self) -> bool:
        return bool(self.missing or self.changed or self.stale)


@dataclass(frozen=True)
class SyncResult:
    before: MirrorState
    after: MirrorState
    copied: tuple[str, ...]
    conflicts: tuple[str, ...]


def _is_within(path: Path, parent: Path) -> bool:
    return path == parent or parent in path.parents


def _include_file(path: Path) -> bool:
    return (
        path.is_file()
        and not any(part in IGNORED_DIRECTORIES for part in path.parts)
        and path.suffix.lower() not in IGNORED_SUFFIXES
    )


def collect_source_files(source_root: Path) -> dict[Path, Path]:
    """Kumpulkan isi setiap skill, hanya mengikuti link kanonik yang dikenal."""
    source_root = Path(source_root)
    if source_root.is_symlink():
        raise SyncError(f"direktori sumber tidak boleh berupa symlink: {source_root}")
    if not source_root.is_dir():
        raise SyncError(f"direktori sumber tidak ditemukan: {source_root}")

    files: dict[Path, Path] = {}
    for skill_entry in sorted(source_root.iterdir()):
        if skill_entry.is_symlink():
            if not skill_entry.is_dir():
                raise SyncError(f"symlink skill bukan direktori: {skill_entry}")
            skill_root = skill_entry.resolve(strict=True)
            if not _is_within(skill_root, TRUSTED_SKILL_SYMLINK_ROOT):
                raise SyncError(f"target symlink skill tidak tepercaya: {skill_entry}")
        elif skill_entry.is_dir():
            skill_root = skill_entry
        else:
            raise SyncError(f"entri di luar direktori skill tidak didukung: {skill_entry}")

        if not (skill_root / "SKILL.md").is_file():
            raise SyncError(f"SKILL.md tidak ditemukan: {skill_entry}")

        for source_file in sorted(skill_root.rglob("*")):
            if source_file.is_symlink():
                raise SyncError(f"symlink aset skill tidak didukung: {source_file}")
            if not _include_file(source_file):
                continue
            relative = Path(skill_entry.name) / source_file.relative_to(skill_root)
            files[relative] = source_file

    return files


def _collect_destination_files(destination_root: Path) -> dict[Path, Path]:
    if destination_root.is_symlink():
        raise SyncError(f"direktori tujuan tidak boleh berupa symlink: {destination_root}")
    if not destination_root.exists():
        return {}
    if not destination_root.is_dir():
        raise SyncError(f"tujuan bukan direktori: {destination_root}")

    files: dict[Path, Path] = {}
    for path in sorted(destination_root.rglob("*")):
        if path.is_symlink():
            raise SyncError(f"symlink tujuan tidak didukung: {path}")
        if path.is_file():
            files[path.relative_to(destination_root)] = path
    return files


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compare_mirror(source_root: Path, destination_root: Path) -> MirrorState:
    source = collect_source_files(source_root)
    destination = _collect_destination_files(destination_root)
    common = source.keys() & destination.keys()
    return MirrorState(
        missing=tuple(sorted(path.as_posix() for path in source.keys() - destination.keys())),
        changed=tuple(sorted(
            path.as_posix()
            for path in common
            if _digest(source[path]) != _digest(destination[path])
        )),
        stale=tuple(sorted(path.as_posix() for path in destination.keys() - source.keys())),
    )


def synchronize_mirror(
    source_root: Path,
    destination_root: Path,
    *,
    overwrite: bool = False,
) -> SyncResult:
    before = compare_mirror(source_root, destination_root)
    if before.changed and not overwrite:
        return SyncResult(
            before=before,
            after=before,
            copied=(),
            conflicts=before.changed,
        )

    source = collect_source_files(source_root)
    destination_root = Path(destination_root)
    source_paths = set(source)
    destination_paths = set(_collect_destination_files(destination_root))
    paths_to_copy = source_paths - destination_paths
    if overwrite:
        paths_to_copy.update(Path(path) for path in before.changed)

    copied = []
    for relative in sorted(paths_to_copy):
        destination = destination_root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source[relative], destination)
        copied.append(relative.as_posix())

    after = compare_mirror(source_root, destination_root)
    return SyncResult(before=before, after=after, copied=tuple(copied), conflicts=())


def _print_state(label: str, state: MirrorState) -> None:
    print(
        f"{label}: missing={len(state.missing)}, "
        f"changed={len(state.changed)}, stale={len(state.stale)}"
    )
    for category, paths in (
        ("missing", state.missing),
        ("changed", state.changed),
        ("stale", state.stale),
    ):
        for path in paths[:20]:
            print(f"  {category}: {path}")
        if len(paths) > 20:
            print(f"  {category}: ... {len(paths) - 20} more")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="read-only drift check (default)")
    mode.add_argument("--sync", action="store_true", help="copy missing files; never delete")
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="with --sync, replace files that differ from canonical source",
    )
    args = parser.parse_args(argv)
    if args.overwrite and not args.sync:
        parser.error("--overwrite requires --sync")

    try:
        if not args.sync:
            state = compare_mirror(SOURCE_ROOT, DESTINATION_ROOT)
            _print_state("Mirror", state)
            return 1 if state.has_drift else 0

        result = synchronize_mirror(
            SOURCE_ROOT,
            DESTINATION_ROOT,
            overwrite=args.overwrite,
        )
        print(f"Disalin: {len(result.copied)} berkas")
        if result.conflicts:
            print(
                "Konflik: berkas mirror berbeda; tinjau manual atau gunakan "
                "--sync --overwrite setelah meninjau perubahan."
            )
        _print_state("Sebelum", result.before)
        _print_state("Sesudah", result.after)
        return 1 if result.conflicts or result.after.has_drift else 0
    except (OSError, SyncError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
