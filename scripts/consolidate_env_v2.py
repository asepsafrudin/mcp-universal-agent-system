#!/usr/bin/env python3
"""Consolidate /home/aseps/MCP/.env into config/env/.env.<domain> files.

TASK-154 — credential consolidation.

Principle: PRESERVE EFFECTIVE RUNTIME BEHAVIOUR.
Today the root `.env` is loaded last by scripts/load_env.py, so it overrides
every config/env file. Therefore, where a key is defined in both places, the
ROOT value is the one that is actually in effect — and that is the value the
consolidated config/env files must receive. Consolidation relocates secrets,
it must not silently change them.

Guarantee asserted at the end:
    set(union of config/env/* keys) == set(root .env keys)
so no key can be lost.

Usage:
    python3 consolidate.py            # dry-run (default)
    python3 consolidate.py --apply    # write changes (backs up first)
"""

from __future__ import annotations

import argparse
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
ENV_DIR = ROOT / "config" / "env"
ROOT_ENV = ROOT / ".env"

# Domain files, in loader priority order (later = higher priority).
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

# Routing for the 55 keys that currently exist ONLY in the root .env.
ROUTING: dict[str, str] = {
    # --- core infrastructure ------------------------------------------------
    "DATABASE_URL": ".env.core",
    "PG_DATABASE": ".env.core",
    "PG_HOST": ".env.core",
    "PG_PORT": ".env.core",
    "PG_USER": ".env.core",
    "POSTGRES_SERVER": ".env.core",
    "REDIS_MAXMEMORY": ".env.core",
    "REDIS_MEM_LIMIT": ".env.core",
    "REDIS_PASSWORD": ".env.core",
    "SYS_DB_PASS": ".env.core",
    "SYS_DB_USER": ".env.core",
    "JWT_SECRET": ".env.core",
    "LTM_TABLE": ".env.core",
    "EMBEDDING_DIM": ".env.core",
    "EMBEDDING_MODEL": ".env.core",
    "RAG_NAMESPACE": ".env.core",
    "RAG_SIMILARITY_THRESHOLD": ".env.core",
    "RAG_TOP_K": ".env.core",
    "STATIC_CACHE_ENABLED": ".env.core",
    "STATIC_CACHE_PREFIX": ".env.core",
    "STATIC_CACHE_TTL": ".env.core",
    "USE_HYBRID_SQL": ".env.core",
    "PYTHONPATH": ".env.core",
    "WEBHOOK_SECRET": ".env.core",
    "TEST_SHARED_SECRET": ".env.core",
    "SUDO": ".env.core",
    # --- AI providers -------------------------------------------------------
    "AI_PROVIDER": ".env.ai",
    "DISABLE_MODEL_SOURCE_CHECK": ".env.ai",
    "PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK": ".env.ai",
    "GEMINI_API_KEY_HAIDIR": ".env.ai",
    "HF_TOKEN": ".env.ai",
    "OPENAI_API_KEY_AGENTIC_SHEDULER": ".env.ai",
    # --- integrations -------------------------------------------------------
    "GDRIVE_CREDENTIALS_PATH": ".env.integrations",
    "GDRIVE_FOLDER_ID": ".env.integrations",
    "GDRIVE_OAUTH_CLIENT_FILE": ".env.integrations",
    "GDRIVE_SERVICE_ACCOUNT_FILE": ".env.integrations",
    "GDRIVE_TOKEN": ".env.integrations",
    "GDRIVE_TOKEN_PATH": ".env.integrations",
    "GOOGLE_WORKSPACE_CREDENTIALS_PATH": ".env.integrations",
    "GOOGLE_WORKSPACE_OAUTH_CLIENT_FILE": ".env.integrations",
    "GOOGLE_WORKSPACE_SERVICE_ACCOUNT_FILE": ".env.integrations",
    "GOOGLE_WORKSPACE_TOKEN_FILE": ".env.integrations",
    "SUPABASE_YOLO_KEY": ".env.integrations",
    "SUPABASE_YOLO_TOKEN": ".env.integrations",
    "SUPABASE_YOLO_URL": ".env.integrations",
    "UNSPLASH_ACCES_KEY": ".env.integrations",
    # --- messaging ----------------------------------------------------------
    "TEST_TELEGRAM_BOT_TOKEN": ".env.messaging",
    "WHATSAPP_BOT_URL": ".env.messaging",
    "WHATSAPP_MEMORY_CONSOLIDATION_BATCH": ".env.messaging",
    "WHATSAPP_MEMORY_CONSOLIDATION_CRON": ".env.messaging",
    "WHATSAPP_MEMORY_CONSOLIDATION_SIMILARITY": ".env.messaging",
    # --- workspace / repo ---------------------------------------------------
    "SELF_HEALING_DAILY_TIME": ".env.workspace",
    "SELF_HEALING_ENABLED": ".env.workspace",
    "SELF_HEALING_EXTRA_SERVICES": ".env.workspace",
    "SELF_HEALING_RECOVERY_SCRIPTS": ".env.workspace",
}

APPEND_HEADER = "# --- Consolidated from root .env by TASK-154 on {date} ---"


def parse_env(path: Path) -> dict[str, str]:
    """Parse KEY=VALUE pairs. Later duplicates win, matching dotenv behaviour."""
    data: dict[str, str] = {}
    if not path.is_file():
        return data
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :]
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        data[k.strip()] = v.strip()
    return data


def replace_value(line: str, key: str, new_value: str) -> str:
    """Rewrite a KEY=VALUE line, keeping any leading 'export ' and indentation."""
    prefix = ""
    body = line
    stripped = line.lstrip()
    indent = line[: len(line) - len(stripped)]
    if stripped.startswith("export "):
        prefix = "export "
        body = stripped[len("export ") :]
    else:
        body = stripped
    return f"{indent}{prefix}{key}={new_value}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="write changes (default: dry-run)")
    args = ap.parse_args()

    root_data = parse_env(ROOT_ENV)
    print(f"root .env keys: {len(root_data)}")

    domain_data = {d: parse_env(ENV_DIR / d) for d in DOMAINS}
    covered = {k for d in domain_data.values() for k in d}
    print(f"config/env keys (union): {len(covered)}")

    # 1) keys that need a value refresh (present in both, value differs)
    to_update: dict[str, list[str]] = {}
    for d, data in domain_data.items():
        for k in data:
            if k in root_data and data[k] != root_data[k]:
                to_update.setdefault(d, []).append(k)

    # 2) keys only in root .env -> append to a routed domain
    to_append: dict[str, list[str]] = {}
    unrouted = []
    for k in root_data:
        if k in covered:
            continue
        target = ROUTING.get(k)
        if target is None:
            unrouted.append(k)
        else:
            to_append.setdefault(target, []).append(k)

    print()
    print("=" * 72)
    print("PLAN")
    print("=" * 72)
    print("\n[A] VALUE REFRESH (key exists in both; root .env value wins)")
    total_upd = 0
    for d in DOMAINS:
        keys = sorted(to_update.get(d, []))
        if keys:
            total_upd += len(keys)
            print(f"  {d}: {len(keys)} key(s)")
            for k in keys:
                print(f"      - {k}")
    print(f"  TOTAL value refresh: {total_upd}")

    print("\n[B] NEW KEYS APPENDED (currently only in root .env)")
    total_app = 0
    for d in DOMAINS:
        keys = sorted(to_append.get(d, []))
        if keys:
            total_app += len(keys)
            print(f"  {d}: {len(keys)} key(s)")
            for k in keys:
                print(f"      - {k}")
    print(f"  TOTAL appended: {total_app}")

    if unrouted:
        print("\n[!] UNROUTED KEYS (root-only, no domain assigned) - MUST FIX")
        for k in sorted(unrouted):
            print(f"      - {k}")
        print("  ABORT: add them to ROUTING before applying.")
        return 1

    # 3) post-condition: union of config/env must equal root keys exactly
    expected = set(root_data)
    simulated = set(covered) | set(k for d in to_append.values() for k in d)
    missing = expected - simulated
    extra = simulated - expected
    print("\n[C] POST-CONDITION CHECK")
    print(f"  union(config/env) after apply = {len(simulated)}")
    print(f"  root .env keys                = {len(expected)}")
    print(f"  keys that would be MISSING    = {len(missing)} {sorted(missing)}")
    print(f"  keys NOT in root .env (kept)  = {len(extra)}")
    if missing:
        print("  ABORT: consolidation would lose keys.")
        return 1
    print("  OK: no key is lost.")

    if not args.apply:
        print("\nDRY-RUN complete. Re-run with --apply to write files.")
        return 0

    # ---------------- APPLY ----------------
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = ENV_DIR / f".backup-{stamp}"
    backup.mkdir(parents=True, exist_ok=False)
    for d in DOMAINS:
        src = ENV_DIR / d
        if src.is_file():
            shutil.copy2(src, backup / d)
    shutil.copy2(ROOT_ENV, backup / "root.env.copy")
    print(f"\nBACKUP written to {backup}")

    for d in DOMAINS:
        path = ENV_DIR / d
        updates = to_update.get(d, [])
        appends = to_append.get(d, [])
        if not updates and not appends:
            continue

        if path.is_file():
            lines = path.read_text(encoding="utf-8").splitlines()
        else:
            lines = []
        out: list[str] = []
        done: set[str] = set()
        for line in lines:
            stripped = line.strip()
            key = None
            body = stripped[len("export ") :] if stripped.startswith("export ") else stripped
            if body and not body.startswith("#") and "=" in body:
                key = body.split("=", 1)[0].strip()
            if key in updates:
                out.append(replace_value(line, key, root_data[key]))
                done.add(key)
            else:
                out.append(line)

        if appends:
            if out and out[-1].strip():
                out.append("")
            out.append(APPEND_HEADER.format(date=datetime.now().strftime("%Y-%m-%d")))
            for k in sorted(appends):
                out.append(f"{k}={root_data[k]}")

        path.write_text("\n".join(out) + "\n", encoding="utf-8")
        path.chmod(0o600)
        print(f"  wrote {d}: {len([k for k in updates if k in done])} updated, {len(appends)} appended")

    # ---------------- VERIFY ----------------
    print()
    print("=" * 72)
    print("VERIFICATION AFTER APPLY")
    print("=" * 72)
    final = {d: parse_env(ENV_DIR / d) for d in DOMAINS}
    final_union = {k for d in final.values() for k in d}
    lost = set(root_data) - final_union
    print(f"  union(config/env) = {len(final_union)} keys")
    print(f"  root .env         = {len(root_data)} keys")
    print(f"  lost keys         = {sorted(lost) if lost else 'NONE'}")

    mismatch = []
    for d, data in final.items():
        for k, v in data.items():
            if k in root_data and v != root_data[k]:
                mismatch.append(f"{d}:{k}")
    print(f"  value mismatches vs root .env = {sorted(mismatch) if mismatch else 'NONE'}")

    ok = not lost and not mismatch
    print()
    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())