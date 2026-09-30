#!/usr/bin/env python3
"""
Two-step Gmail OAuth bootstrap (works over SSH / WSL — no callback server needed).

Why two steps: PKCE requires the same `code_verifier` for the authorize request and
the token exchange, so the flow state is persisted between invocations.

Step 1 — print the consent URL and persist flow state:

    python3 scripts/gmail_oauth_bootstrap.py --step url

Step 2 — after approving in a browser, paste the FULL redirect URL back:

    python3 scripts/gmail_oauth_bootstrap.py --step complete \
        --redirect-url 'http://localhost/?code=4/0A...&scope=...'

The redirect page will fail to load (nothing listens on the port) — that is expected.
Copy the URL from the browser address bar anyway; the `code` parameter is what matters.

Scopes requested are the UNION of everything the hub currently uses (Drive, Sheets,
Docs, userinfo) plus Gmail, so the resulting token can replace the older
Drive-only token instead of fragmenting credentials.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import List

REPO_ROOT = Path("/home/aseps/MCP")

DEFAULT_CLIENT_SECRET = (
    REPO_ROOT
    / "config/credentials/google"
    / "client_secret_501243520118-u0oressl06tm82ai5m9ukpbtsosr4s0v.apps.googleusercontent.com.json"
)
DEFAULT_TOKEN_PATH = (
    REPO_ROOT / "config/credentials/google/asepsafrudin/token_full.json"
)
STATE_PATH = Path("/tmp/gmail_oauth_state.json")

GMAIL_SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]
FULL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/userinfo.profile",
    "https://www.googleapis.com/auth/userinfo.email",
]


def _fail(msg: str, code: int = 1) -> int:
    print(f"ERROR: {msg}", file=sys.stderr)
    return code


def step_url(args: argparse.Namespace) -> int:
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError:
        return _fail("google-auth-oauthlib not installed")

    if not args.client_secret.exists():
        return _fail(f"client secret not found: {args.client_secret}")

    scopes: List[str] = GMAIL_SCOPES if args.gmail_only else FULL_SCOPES
    flow = InstalledAppFlow.from_client_secrets_file(str(args.client_secret), scopes)

    # Use the redirect URI registered for this client ("http://localhost").
    # We deliberately do NOT start a local server, so this works over SSH/WSL.
    flow.redirect_uri = "http://localhost"

    auth_url, state = flow.authorization_url(
        access_type="offline",           # required to receive a refresh_token
        include_granted_scopes="true",
        prompt="consent",                # force refresh_token issuance
    )

    STATE_PATH.write_text(json.dumps({
        "client_secret": str(args.client_secret),
        "scopes": scopes,
        "state": state,
        "code_verifier": flow.code_verifier,
        "redirect_uri": flow.redirect_uri,
        "token_path": str(args.token),
        "created": time.time(),
    }), encoding="utf-8")
    os.chmod(STATE_PATH, 0o600)

    print("=" * 78)
    print("GMAIL OAUTH — STEP 1 of 2")
    print("=" * 78)
    print("\n1) Open this URL in a browser (signed in as the mailbox owner):\n")
    print(auth_url)
    print("\n2) Approve the requested scopes.")
    print("3) The browser will fail to load the redirect page — that is expected.")
    print("   Copy the FULL URL from the address bar (it contains `?code=...`).")
    print("\n4) Then run:\n")
    print("   python3 scripts/gmail_oauth_bootstrap.py --step complete \\")
    print("       --redirect-url '<paste the full URL here>'")
    print(f"\nScopes requested: {len(scopes)}  (gmail_only={args.gmail_only})")
    print(f"Token will be written to: {args.token}")
    return 0


def step_complete(args: argparse.Namespace) -> int:
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.auth.transport.requests import Request
    except ImportError:
        return _fail("google-auth-oauthlib not installed")

    if not STATE_PATH.exists():
        return _fail(f"flow state not found at {STATE_PATH} — run --step url first")

    state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    flow = InstalledAppFlow.from_client_secrets_file(state["client_secret"], state["scopes"])
    flow.redirect_uri = state["redirect_uri"]
    flow.code_verifier = state["code_verifier"]
    flow.state = state["state"]

    redirect_url = args.redirect_url.strip().strip("'\"")
    if not redirect_url.startswith("http"):
        return _fail("redirect URL must start with http://localhost/?code=...")

    try:
        flow.fetch_token(authorization_response=redirect_url)
    except Exception as exc:  # noqa: BLE001
        return _fail(f"token exchange failed: {exc}")

    creds = flow.credentials
    token_path = Path(state.get("token_path") or args.token)
    token_path.parent.mkdir(parents=True, exist_ok=True)

    if token_path.exists():
        backup = token_path.parent / f"{token_path.name}.bak-{time.strftime('%Y%m%d_%H%M%S')}"
        backup.write_bytes(token_path.read_bytes())
        os.chmod(backup, 0o600)
        print(f"existing token backed up to: {backup.name}")

    token_path.write_text(creds.to_json(), encoding="utf-8")
    os.chmod(token_path, 0o600)

    granted = creds.scopes or []
    print("\n" + "=" * 78)
    print("GMAIL OAUTH — STEP 2 of 2 — TOKEN WRITTEN")
    print("=" * 78)
    print(f"token file : {token_path} (mode 600)")
    print(f"has refresh: {bool(creds.refresh_token)}")
    print(f"expires    : {creds.expiry}")
    print(f"\ngranted scopes ({len(granted)}):")
    for s in granted:
        print(f"  - {s}")

    missing_gmail = not any("gmail" in s for s in granted)
    print(f"\ngmail scope present: {not missing_gmail}")

    # live verification against both APIs
    print("\nlive verification:")
    try:
        import httpx
        if not creds.valid and creds.refresh_token:
            creds.refresh(Request())
            token_path.write_text(creds.to_json(), encoding="utf-8")
            os.chmod(token_path, 0o600)

        r = httpx.get(
            "https://gmail.googleapis.com/gmail/v1/users/me/profile",
            headers={"Authorization": f"Bearer {creds.token}"}, timeout=30)
        print(f"  Gmail profile : HTTP {r.status_code} "
              f"{r.json().get('emailAddress', '') if r.status_code == 200 else r.text[:120]}")

        r2 = httpx.get(
            "https://www.googleapis.com/drive/v3/files",
            params={"pageSize": 1, "fields": "files(id,name)"},
            headers={"Authorization": f"Bearer {creds.token}"}, timeout=30)
        print(f"  Drive files   : HTTP {r2.status_code}")
    except Exception as exc:  # noqa: BLE001
        print(f"  verification error: {exc}")

    STATE_PATH.unlink(missing_ok=True)
    print("\nflow state cleared.")
    return 0


def main(argv: List[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Two-step Gmail OAuth bootstrap.")
    p.add_argument("--step", choices=("url", "complete"), required=True)
    p.add_argument("--client-secret", type=Path, default=DEFAULT_CLIENT_SECRET)
    p.add_argument("--token", type=Path, default=DEFAULT_TOKEN_PATH)
    p.add_argument("--redirect-url", default="")
    p.add_argument("--gmail-only", action="store_true",
                   help="Request only the Gmail scope (default: union of all hub scopes)")
    args = p.parse_args(argv)

    return step_url(args) if args.step == "url" else step_complete(args)


if __name__ == "__main__":
    sys.exit(main())
