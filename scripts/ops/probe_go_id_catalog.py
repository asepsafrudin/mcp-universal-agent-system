#!/usr/bin/env python3
"""Batch probe sopan & terukur untuk katalog domain *.go.id (tanpa bypass CAPTCHA)."""

from __future__ import annotations

import argparse
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

REPO_ROOT = Path("/home/aseps/MCP")
DEFAULT_CATALOG = REPO_ROOT / "config" / "go_id_source_catalog.json"
DEFAULT_OUTPUT = REPO_ROOT / "storage" / "reports" / "go_id_probe_results.json"

DEFAULT_UA = "MCP-Satria-Probe/1.0"
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


async def fetch_probe(
    client: httpx.AsyncClient, url: str, headers: dict[str, str]
) -> dict[str, Any]:
    try:
        resp = await client.get(url, headers=headers, follow_redirects=True)
        cf_mitigated = resp.headers.get("cf-mitigated", "")
        server = resp.headers.get("server", "")
        body_sample = resp.text[:4096].lower()
        return {
            "ok": True,
            "status": resp.status_code,
            "cf_mitigated": cf_mitigated or None,
            "server": server or None,
            "is_empty_spa": resp.status_code == 200 and len(resp.text.strip()) < 200,
            "has_challenge_marker": (
                cf_mitigated.lower() == "challenge"
                or "::im_under_attack_box::" in body_sample
                or "just a moment..." in body_sample
            ),
        }
    except httpx.TimeoutException:
        return {"ok": False, "error": "timeout"}
    except httpx.HTTPError as exc:
        return {"ok": False, "error": type(exc).__name__}


async def probe_site(
    client: httpx.AsyncClient, site: dict[str, Any], env_tag: str
) -> dict[str, Any]:
    domain = site["domain"]
    base_tags = list(site.get("tags", []))
    if site.get("skip_probe") or "ethics:tos-restricted" in base_tags:
        return {
            "domain": domain,
            "tier": site.get("tier"),
            "env_tag": env_tag,
            "skipped": True,
            "reason": site.get("note", "ethics:tos-restricted"),
            "observed_tags": base_tags,
            "evidence_status": "observed",
        }

    url = f"https://{domain}/"
    r_default = await fetch_probe(client, url, {"User-Agent": DEFAULT_UA})
    await asyncio.sleep(0.4)
    r_browser = await fetch_probe(
        client,
        url,
        {
            "User-Agent": BROWSER_UA,
            "Accept-Language": "id-ID,id;q=0.9,en;q=0.8",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        },
    )

    observed_tags = [t for t in base_tags if not t.startswith("resp:")]
    if not r_browser["ok"]:
        err_kind = r_browser.get("error", "network")
        observed_tags.append("resp:dns-fail" if "Connect" in str(err_kind) else f"err:{err_kind}")
    else:
        st_b = r_browser["status"]
        st_d = r_default.get("status") if r_default.get("ok") else None
        if r_browser.get("has_challenge_marker"):
            observed_tags.extend(["block:js-challenge", f"resp:{st_b}-challenge"])
        elif st_b == 200 and r_browser.get("is_empty_spa"):
            observed_tags.append("resp:200-empty")
        else:
            observed_tags.append(f"resp:{st_b}")

        if st_d == 403 and st_b == 200:
            observed_tags.append("block:ua")
        if st_b == 429:
            observed_tags.append("block:rate")

    return {
        "domain": domain,
        "tier": site.get("tier"),
        "env_tag": env_tag,
        "skipped": False,
        "default_ua": r_default,
        "browser_ua": r_browser,
        "observed_tags": sorted(set(observed_tags)),
        "evidence_status": "observed",
    }


async def run_batch(catalog_path: Path, output_path: Path, env_tag: str) -> dict[str, Any]:
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    sites = catalog.get("sites", [])

    limits = httpx.Limits(max_connections=8, max_keepalive_connections=4)
    async with httpx.AsyncClient(timeout=10.0, limits=limits) as client:
        sem = asyncio.Semaphore(4)

        async def _bounded(s: dict[str, Any]) -> dict[str, Any]:
            async with sem:
                res = await probe_site(client, s, env_tag)
                await asyncio.sleep(0.5)
                return res

        results = await asyncio.gather(*(_bounded(s) for s in sites))

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "env_tag": env_tag,
        "total_sites": len(results),
        "skipped_tos": sum(1 for r in results if r["skipped"]),
        "http_200_browser": sum(
            1 for r in results if not r["skipped"] and r["browser_ua"].get("status") == 200
        ),
        "cf_or_403_blocked": sum(
            1
            for r in results
            if not r["skipped"]
            and (
                r["browser_ua"].get("has_challenge_marker")
                or r["browser_ua"].get("status") in (403, 429, 503)
            )
        ),
        "errors_or_timeout": sum(
            1 for r in results if not r["skipped"] and not r["browser_ua"].get("ok")
        ),
        "results": results,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Probe batch katalog domain *.go.id.")
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--env", default="env:local-residential")
    args = parser.parse_args()

    summary = asyncio.run(run_batch(args.catalog, args.output, args.env))
    print(
        json.dumps(
            {
                "output": str(args.output),
                "env_tag": summary["env_tag"],
                "total_sites": summary["total_sites"],
                "skipped_tos": summary["skipped_tos"],
                "http_200_browser": summary["http_200_browser"],
                "cf_or_403_blocked": summary["cf_or_403_blocked"],
                "errors_or_timeout": summary["errors_or_timeout"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
