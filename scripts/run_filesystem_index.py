#!/usr/bin/env python3
"""
Nightly filesystem index runner for MCP Unified.

Builds/refreshes the SQLite filesystem index used by the
filesystem_index_manager tools. Intended to be invoked from cron.
"""

import os
import sys
import asyncio
import argparse
from pathlib import Path

# Ensure core/mcp-unified is on the path so the tools package is importable.
MCP_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MCP_ROOT / "core" / "mcp-unified"))

from execution.tools.filesystem_index_manager import (
    filesystem_index_build,
    filesystem_index_status,
)


DEFAULT_PATHS = ["/home/aseps/MCP"]
DEFAULT_DB_PATH = None  # Use tool default: ~/.mcp_filesystem_index.db


async def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build or refresh the filesystem index for MCP Unified."
    )
    parser.add_argument(
        "--paths",
        nargs="+",
        default=DEFAULT_PATHS,
        help="Root directories to index (default: /home/aseps/MCP).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Rebuild the index from scratch instead of incremental refresh.",
    )
    parser.add_argument(
        "--db-path",
        default=DEFAULT_DB_PATH,
        help="Optional custom SQLite database path.",
    )
    args = parser.parse_args()

    print(f"Starting filesystem index build: paths={args.paths}, force={args.force}")
    result = await filesystem_index_build(
        paths=args.paths,
        force=args.force,
        db_path=args.db_path,
    )

    if not result.get("success"):
        print(f"FAILED: {result.get('error')}", file=sys.stderr)
        return 1

    print(f"Build complete: {result}")

    status = await filesystem_index_status(db_path=args.db_path)
    print(f"Status: {status}")

    return 0 if status.get("success") else 1


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    except KeyboardInterrupt:
        print("Interrupted by user.", file=sys.stderr)
        sys.exit(130)
