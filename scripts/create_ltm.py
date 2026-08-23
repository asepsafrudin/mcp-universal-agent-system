#!/usr/bin/env python3
"""
Helper untuk membuat snapshot LTM (Long Term Memory) sesuai protokol MCP Unified.

Menghasilkan file JSON di storage/admin_data/ltm_snapshots/ dan (opsional)
mengirimkannya ke database LTM via memory_save.
"""

import argparse
import asyncio
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

MCP_ROOT = Path(__file__).resolve().parent.parent
LTM_DIR = MCP_ROOT / "storage" / "admin_data" / "ltm_snapshots"
TEMPLATE_PATH = MCP_ROOT / "scripts" / "templates" / "ltm_template.json"


def sanitize_namespace(namespace: str) -> str:
    """Hanya izinkan alfanumerik, hyphen, dan underscore."""
    return re.sub(r"[^a-zA-Z0-9_-]", "", namespace)


def validate_payload(payload: dict) -> None:
    """Validasi minimal payload LTM."""
    required = {"dense_content", "entities", "facts", "outcome"}
    missing = required - set(payload.keys())
    if missing:
        raise ValueError(f"Payload missing required keys: {missing}")

    if payload.get("outcome") not in {"success", "fail", "in_progress"}:
        raise ValueError("outcome must be one of: success, fail, in_progress")

    if len(payload.get("dense_content", "")) > 2000:
        raise ValueError("dense_content exceeds 2000 characters")


def save_snapshot(namespace: str, key: str, payload: dict) -> Path:
    """Simpan snapshot JSON ke storage/admin_data/ltm_snapshots/."""
    LTM_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime("%Y_%m_%d_%H%M%S")
    filename = f"{namespace}_{timestamp}.json"
    snapshot_path = LTM_DIR / filename

    # Include metadata for filesystem organization.
    snapshot = {
        **payload,
        "_meta": {
            "namespace": namespace,
            "key": key,
            "saved_at": datetime.now(timezone.utc).isoformat(),
            "snapshot_path": str(snapshot_path),
        },
    }

    with open(snapshot_path, "w", encoding="utf-8") as f:
        json.dump(snapshot, f, ensure_ascii=False, indent=2)

    return snapshot_path


async def send_to_memory_save(namespace: str, key: str, payload: dict) -> bool:
    """
    Coba kirim ke database LTM via memory_save secara langsung.
    Mengembalikan True jika berhasil, False jika gagal (misal dependency hilang).
    """
    try:
        sys.path.insert(0, str(MCP_ROOT / "core" / "mcp-unified"))
        from memory.longterm import memory_save

        content = json.dumps(payload, ensure_ascii=False)
        result = await memory_save(
            key=key,
            content=content,
            namespace=namespace,
            metadata={
                "task": key,
                "date": datetime.now(timezone.utc).isoformat(),
            },
        )
        if result.get("success"):
            print(f"Saved to LTM database: {result.get('memory_id')}")
            return True
        print(f"[WARN] memory_save returned failure: {result.get('error')}", file=sys.stderr)
        return False
    except Exception as e:
        print(f"[WARN] memory_save failed: {e}", file=sys.stderr)
        return False


async def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create an LTM snapshot for MCP Unified."
    )
    parser.add_argument("--namespace", required=True, help="Memory namespace.")
    parser.add_argument("--key", required=True, help="Unique memory key.")
    parser.add_argument(
        "--title", required=True, help="Short title/summary of the experience."
    )
    parser.add_argument(
        "--summary", required=True, help="Dense content describing what happened."
    )
    parser.add_argument(
        "--entities",
        nargs="+",
        default=[],
        help="Key entities (tools, files, services, namespaces).",
    )
    parser.add_argument(
        "--facts",
        nargs="+",
        default=[],
        help="Actionable facts derived from the task.",
    )
    parser.add_argument(
        "--outcome",
        choices=["success", "fail", "in_progress"],
        default="success",
        help="Outcome of the task.",
    )
    parser.add_argument(
        "--metadata",
        type=json.loads,
        default={},
        help='Optional metadata as JSON string, e.g. \'{"task":"x"}\'.',
    )
    parser.add_argument(
        "--no-memory-save",
        action="store_true",
        help="Skip sending to database; only save filesystem snapshot.",
    )
    args = parser.parse_args()

    namespace = sanitize_namespace(args.namespace)
    if not namespace:
        print("ERROR: namespace cannot be empty after sanitization.", file=sys.stderr)
        return 1

    if namespace == "default" and not args.no_memory_save:
        print(
            "ERROR: using namespace 'default' is discouraged. Use --no-memory-save for tests or pick a real namespace.",
            file=sys.stderr,
        )
        return 1

    payload = {
        "dense_content": args.summary,
        "entities": args.entities,
        "facts": args.facts,
        "outcome": args.outcome,
        "metadata": args.metadata,
    }

    try:
        validate_payload(payload)
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    snapshot_path = save_snapshot(namespace, args.key, payload)
    print(f"Snapshot saved: {snapshot_path}")

    if not args.no_memory_save:
        ok = await send_to_memory_save(namespace, args.key, payload)
        if not ok:
            print(
                "Filesystem snapshot saved. Database sync will retry via auto_sync_ltm.sh or manual sync.",
                file=sys.stderr,
            )

    return 0


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    except KeyboardInterrupt:
        print("Interrupted by user.", file=sys.stderr)
        sys.exit(130)
