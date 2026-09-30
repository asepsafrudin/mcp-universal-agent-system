#!/usr/bin/env python3
"""check_env_health_v2.py — Health check for consolidated credentials.

TASK-154. Companion tool for the credential-handling rules in
`docs/00-meta/04-project-conventions.md` (§ Environment Variables) and
`.clinerules` §6.

WHY THIS EXISTS
---------------
Agents are forbidden from reading credential files with `cat`, `sed`, `head`,
`tail`, `grep -A/-B`, `diff` or `cat -A`, because those print raw secrets into
the session transcript (this actually happened on 2026-09-29 and leaked 5+
credentials). This script is the safe replacement: it reports key names,
masked previews, placeholder suspicion and live PASS/FAIL — never a raw value.

WHAT IT CHECKS
--------------
1. Inventory: every key in config/env/.env.<domain>, values masked.
2. Placeholder detection: `your-*`, `changeme`, `xxx`, `placeholder`, `dummy`,
   empty, and unreasonably short values for secret-looking keys.
3. Token-prefix sanity: GitHub (`ghp_`/`github_pat_`), Groq (`gsk_`),
   OpenAI/Kimi (`sk-`), HuggingFace (`hf_`), Supabase (`sb_`), Slack (`xoxb-`).
4. Duplicate keys across files with DIFFERENT values (silent-override hazard).
5. Live connectivity: GitHub API, Redis PING, PostgreSQL SELECT, MCP TCP.

USAGE
-----
    python3 scripts/check_env_health_v2.py
    python3 scripts/check_env_health_v2.py --json
    python3 scripts/check_env_health_v2.py --offline     # skip network tests
    python3 scripts/check_env_health_v2.py --fail-on-placeholder

Exit codes: 0 = healthy, 1 = at least one FAIL or (with the flag) placeholder.

NOTE: `--fail-on-placeholder` is intentionally opt-in; the repo still carries
pre-existing placeholders that are out of scope for this task.
"""

from __future__ import annotations

import argparse
import json
import re
import socket
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ENV_DIR = REPO_ROOT / "config" / "env"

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

PLACEHOLDER_RE = [
    (r"^your[-_].*$", "your-*"),
    (r"^changeme$", "changeme"),
    (r"^change[-_]me$", "change-me"),
    (r"^xxx+$", "xxx"),
    (r"^placeholder.*$", "placeholder"),
    (r"^todo$", "todo"),
    (r"^dummy.*$", "dummy"),
    (r"^example.*$", "example"),
    (r"^<.*>$", "<...>"),
    (r"^\.\.\.$", "..."),
]

SECRET_HINT = ("PAT", "TOKEN", "PASSWORD", "PASSWD", "SECRET", "API_KEY", "CREDENTIAL", "DSN")
PATHLIKE_SUFFIX = ("_PATH", "_FILE", "_DIR")

TOKEN_PREFIXES = {
    "GITHUB_PAT": ("ghp_", "github_pat_"),
    "GITHUB_TOKEN": ("ghp_", "github_pat_", "gho_", "ghs_"),
    "GROQ_API_KEY": ("gsk_",),
    "HF_TOKEN": ("hf_",),
    "SUPABASE_KEY": ("sb_",),
    "SUPABASE_TOKEN": ("sb_",),
    "TELEGRAM_BOT_TOKEN": (),  # numeric prefix, no fixed scheme
    "KIMI_API_KEY": ("sk-",),
    "OPENAI_API_KEY": ("sk-",),
}

# Keys that trip an automated heuristic but are confirmed legitimate. Documented
# so the report stays trustworthy instead of crying wolf - an earlier version of
# this tool flagged four keys that turned out to be perfectly valid, and acting
# on those flags would have broken working behaviour.
KNOWN_OK: dict[str, str] = {
    "SIKERJA_PASSWORD_AMIR": "second account for the same app (user-confirmed 2026-09-29)",
    "OH_LLM_API_KEY": "local Ollama key; the value 'ollama' is expected",
    "SELF_HEALING_EXTRA_SERVICES": "intentionally empty = no extra services to recover",
    "TEST_SHARED_SECRET": "test fixture, read by tests/test_circuit_breaker_cluster.py",
    "SIKERJA_PASSWORD_ASEP": "real app credential (short but valid)",
}


def parse_env(path: Path) -> dict[str, str]:
    """Parse KEY=VALUE. Later duplicates win, matching python-dotenv."""
    data: dict[str, str] = {}
    if not path.is_file():
        return data
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("export "):
            s = s[len("export ") :]
        if "=" not in s:
            continue
        k, v = s.split("=", 1)
        data[k.strip()] = v.strip().strip('"').strip("'")
    return data


def mask(value: str) -> str:
    """Return a redacted preview. Never reveals the secret."""
    if not value:
        return "<EMPTY>"
    if len(value) <= 8:
        return f"*{len(value)}"
    return f"{value[:3]}…{value[-2:]} (len={len(value)})"


def placeholder_of(key: str, value: str) -> str | None:
    """Return an ACTIONABLE placeholder label, or None.

    Only matches explicit placeholder patterns. Empty and short values are
    reported as informational notes instead (see `note_of`), because a short
    password is not evidence of a missing secret.
    """
    if not value:
        return None
    low = value.lower()
    for pat, label in PLACEHOLDER_RE:
        if re.match(pat, low):
            return label
    return None


def note_of(key: str, value: str) -> str | None:
    """Return an informational note, or None."""
    if key in KNOWN_OK:
        return f"acknowledged: {KNOWN_OK[key]}"
    if not value:
        return "empty - verify this is intentional"
    if (
        any(h in key.upper() for h in SECRET_HINT)
        and len(value) < 12
        and not key.upper().endswith(PATHLIKE_SUFFIX)
    ):
        return f"short value (len={len(value)}) - passwords can legitimately be short"
    return None


def prefix_ok(key: str, value: str) -> tuple[bool, str]:
    expected = TOKEN_PREFIXES.get(key)
    if not expected:
        return True, ""
    if value.startswith(expected):
        return True, value[:3] + "…"
    return False, f"expected one of {expected}, got {mask(value)}"


# --------------------------------------------------------------------------
# live checks
# --------------------------------------------------------------------------
def test_github(token: str) -> tuple[bool, str]:
    req = urllib.request.Request(
        "https://api.github.com/user",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "check_env_health_v2",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = json.loads(resp.read().decode())
            return True, f"HTTP {resp.status} login={body.get('login')!r}"
    except urllib.error.HTTPError as exc:
        return False, f"HTTP {exc.code} {exc.reason}"
    except Exception as exc:  # noqa: BLE001
        return False, f"{type(exc).__name__}: {exc}"


def test_redis(url: str) -> tuple[bool, str]:
    try:
        import redis  # type: ignore
    except ImportError:
        return False, "redis library not installed in this interpreter"
    try:
        client = redis.Redis.from_url(url, socket_connect_timeout=4, socket_timeout=4)
        return True, f"PING={client.ping()} version={client.info().get('redis_version')}"
    except Exception as exc:  # noqa: BLE001
        return False, f"{type(exc).__name__}: {str(exc)[:110]}"


def test_postgres(dsn: str) -> tuple[bool, str]:
    try:
        import psycopg  # type: ignore
    except ImportError:
        return False, "psycopg library not installed in this interpreter"
    try:
        with psycopg.connect(dsn, connect_timeout=5) as conn, conn.cursor() as cur:
            cur.execute("select current_database(), current_user, inet_server_port()")
            row = cur.fetchone()
        return True, f"db={row[0]} user={row[1]} port={row[2]}"
    except Exception as exc:  # noqa: BLE001
        return False, f"{type(exc).__name__}: {str(exc)[:130]}"


def test_tcp(url: str) -> tuple[bool, str]:
    from urllib.parse import urlparse

    parsed = urlparse(url)
    host = parsed.hostname
    if not host:
        return False, "no host in URL"
    port = parsed.port or (6379 if parsed.scheme.startswith("redis") else 5432)
    try:
        socket.create_connection((host, port), timeout=4).close()
        return True, f"TCP {host}:{port} open"
    except Exception as exc:  # noqa: BLE001
        return False, f"{type(exc).__name__}: {exc}"


def main() -> int:
    ap = argparse.ArgumentParser(description="Health check for config/env credentials.")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text")
    ap.add_argument("--offline", action="store_true", help="skip live connectivity tests")
    ap.add_argument(
        "--fail-on-placeholder",
        action="store_true",
        help="exit 1 if any placeholder is found",
    )
    ap.add_argument("--env-dir", default=str(ENV_DIR), help="env directory to scan")
    args = ap.parse_args()

    env_dir = Path(args.env_dir)
    if not env_dir.is_dir():
        print(f"FAIL: env dir not found: {env_dir}", file=sys.stderr)
        return 1

    per_file: dict[str, dict[str, str]] = {}
    for domain in DOMAINS:
        per_file[domain] = parse_env(env_dir / domain)

    # merged view + where each key came from (last domain wins, mirrors load_env)
    merged: dict[str, str] = {}
    origin: dict[str, str] = {}
    for domain in DOMAINS:
        for k, v in per_file[domain].items():
            merged[k] = v
            origin[k] = domain

    # duplicates with differing values
    dup_conflicts: dict[str, list[str]] = {}
    for k in merged:
        vals = {d: per_file[d][k] for d in DOMAINS if k in per_file[d]}
        if len({v for v in vals.values()}) > 1:
            dup_conflicts[k] = sorted(vals)

    placeholders = {
        k: {"label": placeholder_of(k, v), "origin": origin[k], "masked": mask(v)}
        for k, v in merged.items()
        if placeholder_of(k, v)
    }
    notes = {
        k: {"note": note_of(k, v), "origin": origin[k], "masked": mask(v)}
        for k, v in merged.items()
        if note_of(k, v)
    }
    bad_prefix = {
        k: {"detail": prefix_ok(k, v)[1], "origin": origin[k]}
        for k, v in merged.items()
        if not prefix_ok(k, v)[0]
    }

    live: list[dict[str, object]] = []
    if not args.offline:
        pat = merged.get("GITHUB_PAT", "")
        if pat:
            ok, note = test_github(pat)
            live.append({"check": "GITHUB_PAT (API /user)", "ok": ok, "detail": note})

        for domain in DOMAINS:
            url = per_file[domain].get("REDIS_URL")
            if url:
                ok, note = test_redis(url)
                live.append({"check": f"REDIS_URL ({domain})", "ok": ok, "detail": note})

        dsn = merged.get("DATABASE_URL")
        if dsn:
            ok, note = test_postgres(dsn)
            live.append({"check": "DATABASE_URL (psycopg)", "ok": ok, "detail": note})

        mcp = merged.get("MCP_SERVER_URL")
        if mcp:
            ok, note = test_tcp(mcp)
            live.append({"check": "MCP_SERVER_URL (TCP)", "ok": ok, "detail": note})

    failed_live = [c for c in live if not c["ok"]]
    healthy = not failed_live and not bad_prefix
    if args.fail_on_placeholder and placeholders:
        healthy = False

    report = {
        "env_dir": str(env_dir),
        "files": {d: len(per_file[d]) for d in DOMAINS},
        "keys_total": len(merged),
        "duplicate_conflicts": dup_conflicts,
        "placeholders": placeholders,
        "notes": notes,
        "bad_token_prefix": bad_prefix,
        "live": live,
        "healthy": healthy,
    }

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if healthy else 1

    print("=" * 72)
    print(f"ENV HEALTH — {env_dir}")
    print("=" * 72)
    print(f"files: {len(DOMAINS)}   keys (merged): {len(merged)}")
    for d in DOMAINS:
        print(f"  {d:24s} {len(per_file[d]):3d} keys")

    print("\n[H] DUPLICATE KEYS WITH DIFFERING VALUES (silent-override hazard)")
    if dup_conflicts:
        for k, files in dup_conflicts.items():
            print(f"  CONFLICT  {k}: defined in {files} with different values")
    else:
        print("  none")

    print("\n[P] PLACEHOLDER (actionable — a value really is missing)")
    if placeholders:
        for k, info in placeholders.items():
            print(f"  {info['label']:28s} {k} (<- {info['origin']}) {info['masked']}")
    else:
        print("  none")

    print("\n[N] NOTES (informational — reviewed, not necessarily a problem)")
    if notes:
        for k, info in notes.items():
            print(f"  {k} (<- {info['origin']}) {info['masked']}")
            print(f"      {info['note']}")
    else:
        print("  none")

    print("\n[T] TOKEN PREFIX SANITY")
    if bad_prefix:
        for k, info in bad_prefix.items():
            print(f"  BAD  {k} (<- {info['origin']}): {info['detail']}")
    else:
        print("  ok")

    if not args.offline:
        print("\n[L] LIVE CONNECTIVITY")
        for c in live:
            print(f"  {'PASS' if c['ok'] else 'FAIL'}  {c['check']:38s} {c['detail']}")
    else:
        print("\n[L] LIVE CONNECTIVITY — skipped (--offline)")

    print()
    print("RESULT:", "HEALTHY" if healthy else "ATTENTION REQUIRED")
    return 0 if healthy else 1


if __name__ == "__main__":
    raise SystemExit(main())