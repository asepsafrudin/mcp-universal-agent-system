#!/usr/bin/env python3
"""
Safe API-key rotation helper for the MCP credential files.

Performs an atomic, verifiable rotation of a single key inside a dotenv file:

    backup -> write -> live-verify -> (rollback on failure) -> masked report

Guarantees:
  * The secret is only ever read from STDIN or an environment variable —
    never from argv, so it cannot leak via the process list (`ps`).
  * The secret is never printed. Only masked previews (`abc…yz (len=N)`) and
    key NAMES appear in output.
  * A timestamped backup (mode 600) is written before any modification.
  * If live verification fails, the original file is restored automatically.

Usage
-----
    # Rotate GEMINI_API_KEY (value from stdin — preferred)
    printf '%s' "$NEW_KEY" | python3 scripts/rotate_gemini_key.py \
        --key-name GEMINI_API_KEY

    # Or via environment variable
    NEW_KEY_VALUE='...' python3 scripts/rotate_gemini_key.py \
        --key-name GOOGLE_API_KEY

    # Verify the currently-stored keys without changing anything
    python3 scripts/rotate_gemini_key.py --verify-only

    # Target a different file / key
    python3 scripts/rotate_gemini_key.py --key-name GROQ_API_KEY \
        --target-file config/env/.env.ai --provider generic

Exit codes
----------
    0  success (rotated + verified, or verify-only all-good)
    1  usage / input error
    2  verification failed — original file restored
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

REPO_ROOT = Path("/home/aseps/MCP")
DEFAULT_TARGET = REPO_ROOT / "config" / "env" / ".env.ai"

GEN_LANG_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models"

# Key names this helper knows how to live-verify
GEMINI_KEY_NAMES = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_VISION_API_KEY")


# --------------------------------------------------------------------------- #
# dotenv helpers
# --------------------------------------------------------------------------- #
def parse_env(path: Path) -> Dict[str, str]:
    """Parse KEY=VALUE pairs (comments and blanks skipped)."""
    out: Dict[str, str] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        out[key.strip()] = value.strip().strip('"').strip("'")
    return out


def mask(value: str) -> str:
    """Non-reversible display form."""
    if not value:
        return "<EMPTY>"
    if len(value) <= 6:
        return "*" * len(value)
    return f"{value[:3]}…{value[-2:]} (len={len(value)})"


def replace_key(path: Path, key_name: str, new_value: str) -> bool:
    """
    Replace the value of `key_name` in-place, preserving everything else.

    Returns True if an existing line was updated, False if the key was appended.
    """
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    pattern = re.compile(rf"^(\s*){re.escape(key_name)}(\s*)=.*$")
    replaced = False

    for idx, line in enumerate(lines):
        if pattern.match(line.rstrip("\n")):
            newline = "\n" if line.endswith("\n") else ""
            lines[idx] = f"{key_name}={new_value}{newline}"
            replaced = True
            break

    if not replaced:
        if lines and not lines[-1].endswith("\n"):
            lines[-1] += "\n"
        lines.append(f"{key_name}={new_value}\n")

    path.write_text("".join(lines), encoding="utf-8")
    return replaced


def backup_file(path: Path) -> Path:
    """
    Create a timestamped backup with restrictive permissions.

    The backup is written into a sibling dot-directory
    (`<parent>/.backup-rotate-<ts>/`) rather than next to the live file.
    Placing it beside the original would risk a stale copy being read as live
    config — `.env.ai.bak-…` sorts after `.env.ai` and would silently override it.
    """
    stamp = time.strftime("%Y%m%d_%H%M%S")
    backup_dir = path.parent / f".backup-rotate-{stamp}"
    backup_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(backup_dir, 0o700)

    backup = backup_dir / path.name
    shutil.copy2(path, backup)
    os.chmod(backup, 0o600)
    return backup


# --------------------------------------------------------------------------- #
# live verification
# --------------------------------------------------------------------------- #
def verify_gemini_key(key_name: str, key_value: str, model: str = "gemini-3.5-flash-lite") -> Tuple[bool, str]:
    """
    Verify a Gemini-family key with a minimal request.

    The key travels in the `x-goog-api-key` header, never in the URL, so it
    cannot leak through redirects or error payloads.
    """
    try:
        import httpx
    except ImportError:
        return False, "httpx not installed"

    url = f"{GEN_LANG_ENDPOINT}/{model}:generateContent"
    payload = {
        "contents": [{"role": "user", "parts": [{"text": "ping"}]}],
        "generationConfig": {"maxOutputTokens": 8, "temperature": 0.0},
    }

    try:
        resp = httpx.post(
            url,
            json=payload,
            headers={"x-goog-api-key": key_value, "Content-Type": "application/json"},
            timeout=30.0,
        )
    except Exception as exc:  # noqa: BLE001
        return False, f"network error: {exc}"

    if resp.status_code == 200:
        return True, "HTTP 200 OK"

    # Extract a short, safe reason (status + message), no credentials involved
    reason = ""
    try:
        body = resp.json()
        reason = str(body.get("error", {}).get("message", ""))[:160]
    except Exception:  # noqa: BLE001
        reason = resp.text[:160]

    return False, f"HTTP {resp.status_code}: {reason}"


def verify_generic(key_name: str, key_value: str) -> Tuple[bool, str]:
    """Format-only check for providers this helper cannot live-verify."""
    if not key_value or len(key_value) < 10:
        return False, "value looks too short to be a valid key"
    return True, "format check passed (no live provider probe configured)"


def verify(key_name: str, key_value: str, provider: str, model: str = "gemini-3.5-flash-lite") -> Tuple[bool, str]:
    if provider == "generic":
        return verify_generic(key_name, key_value)
    return verify_gemini_key(key_name, key_value, model=model)


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def read_secret(args: argparse.Namespace) -> Optional[str]:
    """Read the new secret from env or stdin. Never from argv."""
    if args.new_value_env:
        value = os.environ.get(args.new_value_env, "")
        if not value:
            print(f"ERROR: environment variable {args.new_value_env} is empty/unset", file=sys.stderr)
            return None
        return value

    if args.from_stdin:
        if sys.stdin.isatty():
            import getpass
            return getpass.getpass("New key value (input hidden): ").strip()
        data = sys.stdin.read().strip()
        return data or None

    return None


def cmd_verify_only(args: argparse.Namespace) -> int:
    env = parse_env(args.target_file)
    print(f"Verifying keys in {args.target_file}")
    print(f"  provider: {args.provider}   model: {args.model}\n")

    names = [n for n in GEMINI_KEY_NAMES] if args.provider != "generic" else list(env.keys())
    overall_ok = True
    for name in names:
        value = env.get(name)
        if not value:
            print(f"  {name:<30} <not set>")
            continue
        ok, detail = verify(name, value, args.provider, model=args.model)
        overall_ok &= ok
        status = "OK  " if ok else "FAIL"
        print(f"  {name:<30} {mask(value):<22} {status} {detail}")

    print()
    print(f"RESULT: {'all configured keys verified' if overall_ok else 'one or more keys failed'}")
    return 0 if overall_ok else 2


def cmd_rotate(args: argparse.Namespace) -> int:
    path: Path = args.target_file
    if not path.exists():
        print(f"ERROR: target file not found: {path}", file=sys.stderr)
        return 1

    new_value = read_secret(args)
    if not new_value:
        print(
            "ERROR: no new key value supplied.\n"
            "  Pipe it on stdin:  printf '%s' \"$NEW\" | ... \n"
            "  or set an env var: ... --new-value-env NEW_KEY_VALUE",
            file=sys.stderr,
        )
        return 1

    if new_value == parse_env(path).get(args.key_name):
        print(f"ERROR: the supplied value is identical to the current {args.key_name} — nothing to rotate",
              file=sys.stderr)
        return 1

    print(f"Rotating {args.key_name} in {path}")
    print(f"  new value preview: {mask(new_value)}")
    print(f"  provider: {args.provider}   model: {args.model}")

    if args.dry_run:
        print("\nDRY RUN — no changes written.")
        ok, detail = verify(args.key_name, new_value, args.provider, model=args.model)
        print(f"  verification: {'OK' if ok else 'FAIL'} — {detail}")
        return 0 if ok else 2

    backup = backup_file(path)
    print(f"  backup created:    {backup.parent.name}/{backup.name} (mode 600)")

    original_text = path.read_text(encoding="utf-8")
    try:
        replaced = replace_key(path, args.key_name, new_value)
        os.chmod(path, 0o600)
        print(f"  {'updated' if replaced else 'appended'} {args.key_name} (mode 600)")

        ok, detail = verify(args.key_name, new_value, args.provider, model=args.model)
        if not ok:
            path.write_text(original_text, encoding="utf-8")
            os.chmod(path, 0o600)
            print("\n  VERIFICATION FAILED — original file restored")
            print(f"  reason: {detail}")
            print(f"  backup kept at: {backup}")
            return 2

        print(f"  live verification: OK — {detail}")
        print("\nROTATION COMPLETE")
        print(f"  key:    {args.key_name}")
        print(f"  value:  {mask(new_value)}")
        print(f"  backup: {backup}")
        print("\nRemaining manual step (Google side):")
        print("  Revoke/delete the OLD key so the leaked value becomes useless.")
        print("  AI Studio keys:  https://aistudio.google.com/apikey")
        print("  Cloud keys:      https://console.cloud.google.com/apis/credentials")
        return 0
    except Exception as exc:  # noqa: BLE001
        path.write_text(original_text, encoding="utf-8")
        os.chmod(path, 0o600)
        print(f"\n  ERROR during rotation: {exc}\n  original file restored", file=sys.stderr)
        return 2


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Safely rotate an API key inside a dotenv credential file "
                    "(backup -> write -> verify -> rollback on failure).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--key-name", default="GEMINI_API_KEY",
                   help="Key to rotate (default: GEMINI_API_KEY)")
    p.add_argument("--target-file", type=Path, default=DEFAULT_TARGET,
                   help=f"dotenv file to modify (default: {DEFAULT_TARGET})")
    p.add_argument("--provider", choices=("gemini", "generic"), default="gemini",
                   help="Verification strategy (default: gemini)")
    p.add_argument("--model", default="gemini-3.5-flash-lite",
                   help="Model used for the live verification probe")
    p.add_argument("--from-stdin", action="store_true",
                   help="Read the new value from stdin (hidden if a TTY)")
    p.add_argument("--new-value-env",
                   help="Read the new value from this environment variable")
    p.add_argument("--verify-only", action="store_true",
                   help="Only verify the keys already stored; change nothing")
    p.add_argument("--dry-run", action="store_true",
                   help="Verify the supplied value but write nothing")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)

    if args.verify_only:
        return cmd_verify_only(args)

    # Default to stdin when no explicit source was given
    if not args.new_value_env:
        args.from_stdin = True

    return cmd_rotate(args)


if __name__ == "__main__":
    sys.exit(main())
