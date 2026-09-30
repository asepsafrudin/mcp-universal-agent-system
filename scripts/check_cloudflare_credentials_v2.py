#!/usr/bin/env python3
"""check_cloudflare_credentials_v2.py — verify every Cloudflare credential.

TASK-154. Companion to check_env_health_v2.py, focused on Cloudflare.

WHY THIS EXISTS
Cloudflare has two credential types that are verified at DIFFERENT endpoints,
and using the wrong one produces a misleading 401:

  cfut_ / cfu_ prefix  -> USER-owned token    -> GET /user/tokens/verify
  cfat_ prefix         -> ACCOUNT-owned token -> GET /accounts/{id}/tokens/verify

During TASK-154 the account-owned token was first reported "401 Invalid" purely
because it was checked at the user endpoint. This script picks the endpoint from
the token prefix so that mistake cannot recur.

It also maps each tunnel token to the tunnel it belongs to by decoding the
token's base64 payload. Only the `a` (account tag) and `t` (tunnel id) fields are
read; the `s` (secret) field is never accessed or printed. No token value is ever
printed - comparisons use sha256[:8].

Usage:
    python3 scripts/check_cloudflare_credentials_v2.py
    python3 scripts/check_cloudflare_credentials_v2.py --json      # machine output
    python3 scripts/check_cloudflare_credentials_v2.py --no-tunnels
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ENV_DIR = REPO / "config" / "env"
DOMAINS = [
    ".env.core", ".env.ai", ".env.workspace", ".env.cloud",
    ".env.messaging", ".env.integrations", ".env.openhands", ".env.remote-access",
]
API_V4 = "https://api.cloudflare.com/client/v4"


def parse(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    if not path.is_file():
        return data
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        s = raw.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        data[k.strip()] = v.strip().strip('"').strip("'")
    return data


def h8(v: str) -> str:
    return hashlib.sha256(v.encode()).hexdigest()[:8] if v else "<none>"


def mask(v: str) -> str:
    return f"{v[:4]}…{v[-2:]} (len={len(v)})" if len(v) > 8 else "*" * len(v)


def token_prefix(v: str) -> tuple[str, str]:
    """Return (namespace, scope) where namespace is user|account."""
    if v.startswith("cfat_"):
        return "account", "account"
    if v.startswith(("cfut_", "cfu_")):
        return "user", "user"
    return "unknown", "user"


def cf_get(path: str, token: str) -> tuple[int, dict]:
    req = urllib.request.Request(
        f"{API_V4}{path}",
        headers={"Authorization": f"Bearer {token}", "User-Agent": "cf-health"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read().decode())
        except Exception:  # noqa: BLE001
            return exc.code, {}
    except Exception as exc:  # noqa: BLE001
        return -1, {"error": f"{type(exc).__name__}: {exc}"}


def decode_tunnel_id(value: str) -> tuple[str | None, str | None]:
    """Decode only the tunnel id and account tag from a tunnel token."""
    segment = value.split(".")[-1] if "." in value else value
    segment += "=" * (-len(segment) % 4)
    try:
        data = json.loads(base64.urlsafe_b64decode(segment).decode())
    except Exception:  # noqa: BLE001
        return None, None
    return data.get("t"), data.get("a")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-tunnels", action="store_true")
    args = ap.parse_args()

    cur: dict[str, tuple[str, str]] = {}
    for d in DOMAINS:
        for k, v in parse(ENV_DIR / d).items():
            cur[k] = (v, d)

    cf = {k: v for k, v in cur.items() if k.upper().startswith(("CF_", "CLOUDFLARE"))}
    account_id = cur.get("CLOUDFLARE_ACCOUNT_ID", ("", ""))[0] or cur.get("CF_ACCOUNT_ID", ("", ""))[0]

    api_keys = [
        k for k, (v, _o) in cf.items()
        if v and not v.startswith("eyJ") and k.upper().endswith(("TOKEN", "API_KEY"))
    ]
    tunnel_keys = [k for k, (v, _o) in cf.items() if v.startswith("eyJ")]

    report: dict[str, object] = {"api_tokens": [], "tunnels": [], "duplicates": []}

    for key in sorted(api_keys):
        val, origin = cf[key]
        namespace, _scope = token_prefix(val)
        if namespace == "account" and account_id:
            path = f"/accounts/{account_id}/tokens/verify"
        else:
            path = "/user/tokens/verify"
        code, body = cf_get(path, val)
        status = (body.get("result") or {}).get("status")
        report["api_tokens"].append({
            "key": key, "origin": origin, "prefix": val[:5],
            "endpoint": path.split("/tokens")[0], "http": code,
            "success": body.get("success"), "status": status,
            "hash": h8(val), "masked": mask(val),
        })

    if not args.no_tunnels:
        live: dict[str | None, str] = {}
        if account_id:
            code, body = cf_get(f"/accounts/{account_id}/cfd_tunnel?is_deleted=false&per_page=50", cf.get("CF_API_TOKEN", ("", ""))[0])
            if body.get("success"):
                for t in body.get("result") or []:
                    live[t.get("id")] = t.get("name") or "?"
        for key in sorted(tunnel_keys):
            val, origin = cf[key]
            tid, atag = decode_tunnel_id(val)
            report["tunnels"].append({
                "key": key, "origin": origin, "tunnel_id": tid,
                "tunnel_name": live.get(tid, "unknown"),
                "account_tag_matches": atag == account_id,
                "hash": h8(val),
            })

    seen: dict[str, list[str]] = {}
    for k, (v, _o) in cf.items():
        if v:
            seen.setdefault(h8(v), []).append(k)
    report["duplicates"] = {h: ks for h, ks in seen.items() if len(ks) > 1}

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0

    print("=" * 78)
    print("CLOUDFLARE CREDENTIAL HEALTH")
    print("=" * 78)
    print(f"  account_id: {account_id or '<missing>'}")
    print()
    print("  API TOKENS  (endpoint chosen by prefix)")
    print(f"  {'KEY':30s} {'PREFIX':8s} {'HTTP':5s} {'STATUS':9s} VALUE")
    for r in report["api_tokens"]:  # type: ignore[union-attr]
        ok = "OK" if r["success"] else "FAIL"
        print(f"  {r['key']:30s} {r['prefix']:8s} {r['http']:<5} {str(r['status']):9s} {r['masked']} {ok}")

    if not args.no_tunnels:
        print()
        print("  TUNNEL TOKENS  (mapped by decoding the token payload)")
        print(f"  {'KEY':30s} {'TUNNEL':22s} {'ACCT MATCH':10s} VALUE")
        for t in report["tunnels"]:  # type: ignore[union-attr]
            print(f"  {t['key']:30s} {str(t['tunnel_name']):22s} {str(t['account_tag_matches']):10s} hash={t['hash']}")

    print()
    print("  DUPLICATE VALUES ACROSS KEYS (one key, one place violation)")
    dups = report["duplicates"]  # type: ignore[assignment]
    if dups:
        for hh, ks in sorted(dups.items()):
            print(f"    {hh}: {ks}")
    else:
        print("    none")

    failed = [r for r in report["api_tokens"] if not r["success"]]  # type: ignore[union-attr]
    print()
    print("RESULT:", "HEALTHY" if not failed else f"{len(failed)} token(s) rejected by Cloudflare")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
