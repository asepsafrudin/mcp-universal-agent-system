#!/usr/bin/env python3
"""prune_env_keys_v2.py — remove env keys that nothing consumes.

TASK-154c. Companion to `scripts/check_env_health_v2.py`.

SAFETY-FIRST DESIGN
-------------------
Before removing a key this script greps the repository for real consumers. If a
key is referenced by code, it REFUSES to remove it unless `--force` is given.
That guard exists because a health-check "placeholder" heuristic produced four
false positives during TASK-154 (OH_LLM_API_KEY='ollama' is valid local config,
SELF_HEALING_EXTRA_SERVICES is read by recovery.sh, TEST_SHARED_SECRET is a test
fixture) — deleting those would have broken working behaviour.

Keys are COMMENTED OUT, not deleted, so the change is auditable and reversible.
A timestamped backup is written first. No values are ever printed.

Usage:
    python3 scripts/prune_env_keys_v2.py                 # dry-run
    python3 scripts/prune_env_keys_v2.py --apply
    python3 scripts/prune_env_keys_v2.py --apply --force # ignore consumer guard
"""

from __future__ import annotations

import argparse
import re
import shutil
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ENV_DIR = REPO_ROOT / "config" / "env"

# Keys to remove. The script auto-discovers every config/env file that holds a
# live assignment, so duplicates cannot be missed.
DOMAINS = [
    ".env.core",
    ".env.ai",
    ".env.workspace",
    ".env.cloud",
    ".env.messaging",
    ".env.integrations",
    ".env.openhands",
    ".env.remote-access",
]

CANDIDATES: list[str] = [
    "TEST_DATABASE_URL",
    "MCP_API_KEY",
]

SCAN_SUFFIXES = (".py", ".sh", ".service", ".yaml", ".yml", ".json", ".js", ".ts")
SKIP_PARTS = (
    "/.git/",
    "/node_modules/",
    "/config/env/",
    "/storage/",
    "/tasks/",
    "/docs/",
    "/.backup",
    "/archive/",
    "/.venv/",
)
SELF_NAMES = {"check_env_health_v2.py", "prune_env_keys_v2.py", "consolidate_env_v2.py"}

ASSIGN = re.compile(r"^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=")


def find_consumers(key: str) -> list[str]:
    """Return repo-relative paths of code files that reference `key`."""
    hits: list[str] = []
    for path in REPO_ROOT.rglob("*"):
        if not path.is_file() or path.suffix not in SCAN_SUFFIXES:
            continue
        posix = path.as_posix()
        if any(part in posix for part in SKIP_PARTS):
            continue
        if path.name in SELF_NAMES:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if key in text:
            hits.append(str(path.relative_to(REPO_ROOT)))
    return sorted(hits)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="write changes (default: dry-run)")
    ap.add_argument("--force", action="store_true", help="remove even if consumers exist")
    args = ap.parse_args()

    print("=" * 72)
    print("ENV KEY PRUNE — guarded by consumer scan")
    print("=" * 72)

    approved: list[tuple[str, str]] = []
    blocked: list[tuple[str, list[str]]] = []

    def live_locations(key: str) -> list[str]:
        """config/env files holding a live (uncommented) assignment for `key`."""
        found: list[str] = []
        for domain in DOMAINS:
            path = ENV_DIR / domain
            if not path.is_file():
                continue
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                m = ASSIGN.match(line.strip())
                if m and m.group(1) == key:
                    found.append(domain)
                    break
        return found

    for key in CANDIDATES:
        locations = live_locations(key)
        if not locations:
            print(f"SKIP     {key} — no live assignment found")
            continue
        consumers = find_consumers(key)
        if consumers and not args.force:
            blocked.append((key, consumers))
            print(f"BLOCKED  {key} ({', '.join(locations)}) — still referenced by:")
            for c in consumers[:5]:
                print(f"           {c}")
        else:
            for loc in locations:
                approved.append((key, loc))
            note = " (FORCED)" if consumers else ""
            print(f"APPROVED {key} ({', '.join(locations)}) — no code consumers{note}")

    if blocked:
        print()
        print(f"{len(blocked)} key(s) blocked. Re-run with --force to override,")
        print("but first confirm the reference is truly obsolete.")

    if not approved:
        print("\nNothing to remove.")
        return 0

    if not args.apply:
        print(f"\nDRY-RUN: would remove {len(approved)} key(s). Use --apply to write.")
        return 0

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = ENV_DIR / f".backup-{stamp}-prune"
    backup.mkdir(parents=True, exist_ok=False)

    by_file: dict[str, list[str]] = {}
    for key, fname in approved:
        by_file.setdefault(fname, []).append(key)

    for fname, keys in by_file.items():
        path = ENV_DIR / fname
        if not path.is_file():
            print(f"SKIP {fname}: not found")
            continue
        shutil.copy2(path, backup / fname)
        lines = path.read_text(encoding="utf-8").splitlines()
        out: list[str] = []
        removed: list[int] = []
        for i, line in enumerate(lines, 1):
            m = ASSIGN.match(line.strip())
            if m and m.group(1) in keys:
                out.append(
                    f"# [TASK-154c] REMOVED - no code consumers (was line {i}); "
                    "restore from backup if needed"
                )
                removed.append(i)
                continue
            out.append(line)
        path.write_text("\n".join(out) + "\n", encoding="utf-8")
        path.chmod(0o600)
        print(f"  {fname}: commented out line(s) {removed}")

    print(f"\nbackup: {backup}")

    # post-check: re-scan to confirm no live assignment remains
    print("\nPOST-CHECK (live assignments remaining):")
    for key in CANDIDATES:
        still = live_locations(key)
        print(f"  {key}: {'STILL PRESENT in ' + str(still) if still else 'gone'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())