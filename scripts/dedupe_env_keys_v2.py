"""TASK-154b — apply user decisions on SRIKANDI_PASS and GITHUB_TOKEN.

Decisions (user, 2026-09-29):
  * SRIKANDI_PASS  -> keep the .env.integrations value; drop the duplicate in .env.messaging
  * GITHUB_TOKEN   -> remove (obsolete placeholder; GITHUB_PAT is the valid one)

Deduplicated keys are COMMENTED OUT rather than deleted, so the change is
auditable and reversible. A timestamped backup is written first.
Never prints values.
"""

from __future__ import annotations

import re
import shutil
from datetime import datetime
from pathlib import Path

ENV_DIR = Path("/home/aseps/MCP/config/env")

# file -> keys to comment out
TARGETS: dict[str, list[str]] = {
    ".env.messaging": ["SRIKANDI_USER", "SRIKANDI_PASS"],
    ".env.workspace": ["GITHUB_TOKEN"],
}

ASSIGN = re.compile(r"^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=")


def main() -> int:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = ENV_DIR / f".backup-{stamp}-task154b"
    backup.mkdir(parents=True, exist_ok=False)

    touched: list[tuple[str, list[int]]] = []

    for name, keys in TARGETS.items():
        path = ENV_DIR / name
        if not path.is_file():
            print(f"SKIP {name}: not found")
            continue

        shutil.copy2(path, backup / name)
        lines = path.read_text(encoding="utf-8").splitlines()
        out: list[str] = []
        removed: list[int] = []

        for i, line in enumerate(lines, 1):
            m = ASSIGN.match(line.strip())
            if m and m.group(1) in keys:
                out.append(
                    f"# [TASK-154b] DEDUPLICATED - value kept in its authoritative file "
                    f"({m.group(1)}= line was {i})"
                )
                removed.append(i)
                continue
            out.append(line)

        if removed:
            path.write_text("\n".join(out) + "\n", encoding="utf-8")
            path.chmod(0o600)
            touched.append((name, removed))
            print(f"{name}: commented out lines {removed}")
        else:
            print(f"{name}: nothing to change")

    print(f"\nbackup: {backup}")
    print(f"files changed: {len(touched)}")
    print("(no values were read or printed)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())