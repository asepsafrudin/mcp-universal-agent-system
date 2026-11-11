#!/usr/bin/env python3
"""Penerap errata deklaratif hasil audit visual (TASK-292 / F1 epic TASK-290).

Manifest `storage/reports/audit-errata.json` menjadi satu-satunya sumber operasi.
Runner ini idempoten, default `--dry-run`, dan mencatat before/after sha256 untuk
setiap berkas yang berubah. Beberapa entri pada berkas yang sama diterapkan
atomik: satu pembacaan, satu penulisan.

Perintah:
    python3 scripts/apply_audit_errata.py --dry-run
    python3 scripts/apply_audit_errata.py --apply --id R2 --id R3 --id R6
    python3 scripts/apply_audit_errata.py --apply --all

Kode keluar: 0 sukses, 5 hash tidak cocok, 6 approval/operasi tidak valid.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import common

PROJECT = common.PROJECT
DEFAULT_MANIFEST = common.REPORT_DIR / "audit-errata.json"
DEFAULT_REPORT = common.REPORT_DIR / "errata-application.json"

EXIT_OK = 0
EXIT_HASH = 5
EXIT_INVALID = 6
APPLICABLE = {"pending"}


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _tokens(pointer: str) -> list[str]:
    return [part.replace("~1", "/").replace("~0", "~")
            for part in pointer.strip("/").split("/") if part != ""]


def _resolve(payload: Any, pointer: str) -> tuple[Any, str]:
    tokens = _tokens(pointer)
    if not tokens:
        raise ValueError("pointer kosong")
    node = payload
    for token in tokens[:-1]:
        node = node[int(token)] if isinstance(node, list) else node[token]
    return node, tokens[-1]


def _set(payload: Any, pointer: str, value: Any) -> None:
    parent, last = _resolve(payload, pointer)
    if isinstance(parent, list):
        index = int(last)
        if index < len(parent):
            parent[index] = value
        else:
            parent.append(value)
    else:
        parent[last] = value


def _delete(payload: Any, pointer: str) -> bool:
    try:
        parent, last = _resolve(payload, pointer)
    except (KeyError, IndexError, ValueError):
        return False
    if isinstance(parent, list):
        index = int(last)
        if 0 <= index < len(parent):
            del parent[index]
            return True
        return False
    if last in parent:
        del parent[last]
        return True
    return False


def _get(payload: Any, pointer: str) -> Any:
    node = payload
    for token in _tokens(pointer):
        node = node[int(token)] if isinstance(node, list) else node[token]
    return node


def _delete_matching(payload: Any, pointer: str, match: dict) -> int:
    try:
        node = _get(payload, pointer)
    except (KeyError, IndexError, ValueError):
        return 0
    if not isinstance(node, list):
        return 0
    keep = [item for item in node if not (isinstance(item, dict)
                                          and all(item.get(k) == v for k, v in match.items()))]
    removed = len(node) - len(keep)
    node[:] = keep
    return removed


def apply_operations(payload: dict, operations: list[dict]) -> tuple[dict, list[str]]:
    result = copy.deepcopy(payload)
    notes: list[str] = []
    for operation in operations:
        op = operation.get("op")
        if op == "set":
            _set(result, operation["path"], operation.get("value"))
            notes.append(f"set {operation['path']}")
        elif op == "delete":
            removed = _delete(result, operation["path"])
            notes.append(f"delete {operation['path']} ({'ya' if removed else 'tidak ada'})")
        elif op == "delete_matching":
            removed = _delete_matching(result, operation["path"], operation.get("match") or {})
            notes.append(f"delete_matching {operation['path']} ({removed} entri)")
        elif op == "move":
            source, target = operation["from"], operation["to"]
            try:
                parent, last = _resolve(result, source)
                value = parent[int(last)] if isinstance(parent, list) else parent[last]
            except (KeyError, IndexError, ValueError):
                notes.append(f"move {source} → {target} (sumber tidak ada)")
                continue
            _delete(result, source)
            _set(result, target, value)
            notes.append(f"move {source} → {target}")
        else:
            raise ValueError(f"operasi tidak dikenal: {op}")
    return result, notes


def validate_entry(entry: dict, project: Path) -> list[str]:
    errors: list[str] = []
    for field in ("id", "kind", "slug", "page", "file", "evidence_ref"):
        if entry.get(field) in (None, ""):
            errors.append(f"{entry.get('id', '?')}: field '{field}' wajib")
    path = (project / str(entry.get("file", ""))).resolve()
    if project.resolve() not in path.parents:
        errors.append(f"{entry.get('id', '?')}: file keluar dari proyek")
    if entry.get("status") in APPLICABLE:
        if not entry.get("approved_by"):
            errors.append(f"{entry.get('id', '?')}: approved_by wajib untuk status pending")
        if not entry.get("operations"):
            errors.append(f"{entry.get('id', '?')}: operations wajib untuk status pending")
    return errors


def _skip(entry: dict) -> dict:
    return {"id": entry["id"], "file": entry["file"], "status": entry.get("status"),
            "reason": entry.get("reason") or entry.get("status")}


def process_group(entries: list[dict], project: Path, write: bool) -> list[dict]:
    """Terapkan seluruh entri satu berkas secara atomik (satu tulis)."""
    path = (project / entries[0]["file"]).resolve()
    if not path.exists():
        return [{"id": entry["id"], "file": entry["file"], "status": "error",
                 "reason": "berkas tidak ada"} for entry in entries]

    before_sha = file_sha256(path)
    before_payload = read_json(path)

    working = before_payload
    records: list[dict] = []
    for entry in entries:
        try:
            working, notes = apply_operations(working, entry["operations"])
        except (KeyError, IndexError, ValueError) as exc:
            records.append({"id": entry["id"], "file": entry["file"], "status": "error",
                            "reason": f"operasi gagal: {exc}", "before_sha256": before_sha})
            continue
        records.append({"id": entry["id"], "file": entry["file"], "status": "planned",
                        "operations": notes, "before_sha256": before_sha,
                        "after_sha256": "<dry-run>"})

    if any(record["status"] == "error" for record in records):
        return records

    if working == before_payload:
        by_id = {entry["id"]: entry for entry in entries}
        for record in records:
            entry = by_id.get(record["id"], {})
            record.update(status="already_applied",
                          before_sha256=entry.get("expected_before_sha256") or before_sha,
                          after_sha256=before_sha)
        return records

    misfit = [entry for entry in entries
              if entry.get("expected_before_sha256")
              and entry["expected_before_sha256"] != before_sha]
    if misfit:
        return [{"id": entry["id"], "file": entry["file"], "status": "error",
                 "reason": "sha256 awal tidak cocok", "before_sha256": before_sha,
                 "expected_before_sha256": entry.get("expected_before_sha256")}
                for entry in misfit]

    if write:
        write_json(path, working)
        after_sha = file_sha256(path)
        for record in records:
            record.update(status="applied", after_sha256=after_sha)
    return records


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Penerap errata audit visual (deklaratif, idempoten)")
    parser.add_argument("--project", type=Path, default=PROJECT)
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--report", type=Path, default=None)
    parser.add_argument("--apply", action="store_true", help="tulis perubahan (default dry-run)")
    parser.add_argument("--dry-run", action="store_true", help="eksplisit tidak menulis (default)")
    parser.add_argument("--id", action="append", default=[], help="terapkan hanya ID tertentu")
    parser.add_argument("--all", action="store_true", help="terapkan seluruh entri pending")
    args = parser.parse_args(argv)
    if args.apply and args.dry_run:
        parser.error("--apply dan --dry-run tidak boleh bersamaan")

    project = args.project.resolve()
    manifest_path = (args.manifest or project / "storage" / "reports" / "audit-errata.json").resolve()
    report_path = (args.report or project / "storage" / "reports" / "errata-application.json").resolve()

    if not manifest_path.exists():
        print(f"❌ manifest tidak ada: {manifest_path}")
        return EXIT_INVALID
    manifest = read_json(manifest_path)
    entries = manifest.get("entries") if isinstance(manifest, dict) else None
    if not isinstance(entries, list):
        print("❌ manifest tidak memuat 'entries'")
        return EXIT_INVALID

    errors: list[str] = []
    for entry in entries:
        errors.extend(validate_entry(entry, project))
    if errors:
        for error in errors:
            print(f"❌ {error}")
        return EXIT_INVALID

    known = {entry["id"] for entry in entries}
    if args.id:
        missing = set(args.id) - known
        if missing:
            print(f"❌ ID tidak ditemukan: {', '.join(sorted(missing))}")
            return EXIT_INVALID
        selected = [entry for entry in entries if entry["id"] in set(args.id)]
    elif args.all:
        selected = list(entries)
    else:
        selected = list(entries)
        if args.apply:
            print("❌ --apply memerlukan --id atau --all")
            return EXIT_INVALID

    records: list[dict] = []
    groups: dict[str, list[dict]] = {}
    for entry in selected:
        if entry.get("status") in APPLICABLE:
            groups.setdefault(entry["file"], []).append(entry)
        else:
            records.append(_skip(entry))
    for group in groups.values():
        records.extend(process_group(group, project, write=args.apply))

    exit_code = EXIT_OK
    errors = [record for record in records if record["status"] == "error"]
    if errors:
        exit_code = EXIT_HASH if any("sha256" in (record.get("reason") or "") for record in errors) else EXIT_INVALID

    if args.apply:
        existing = read_json(report_path) if report_path.exists() else {}
        merged = {record["id"]: record for record in existing.get("records", [])}
        for record in records:
            previous = merged.get(record["id"])
            if previous and previous.get("status") == "applied" and record["status"] == "already_applied":
                continue
            merged[record["id"]] = record
        write_json(report_path, {
            "manifest": str(manifest_path),
            "applied": [record for record in merged.values()
                        if record["status"] in {"applied", "already_applied"}],
            "records": sorted(merged.values(), key=lambda item: item["id"]),
        })

    for record in records:
        icon = {"applied": "✅", "planned": "•", "already_applied": "↺",
                "error": "❌"}.get(record["status"], "-")
        reason = f" — {record['reason']}" if record.get("reason") else ""
        print(f"{icon} {record['id']}: {record['status']}{reason}")
        for note in record.get("operations") or []:
            print(f"    {note}")
    if not args.apply:
        print("\n(dry-run: tidak ada berkas yang diubah)")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
