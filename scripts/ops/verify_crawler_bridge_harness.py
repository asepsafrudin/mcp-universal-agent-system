#!/usr/bin/env python3
"""Harness verifikasi & hardening untuk Hybrid Browser-Assisted Crawler & UI Verifier."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path("/home/aseps/MCP")


def check_http_json(url: str, timeout: float = 3.0) -> dict:
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        if resp.status != 200:
            raise RuntimeError(f"{url} returned HTTP {resp.status}")
        return json.loads(resp.read().decode("utf-8"))


def check_bridge_fail_closed() -> int:
    req = urllib.request.Request(
        "http://127.0.0.1:8110/v1/browser-bridge/lease",
        data=json.dumps({"worker_id": "harness-probe"}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=3.0) as resp:
            return resp.status
    except urllib.error.HTTPError as err:
        return err.code


def check_extension_hardening() -> None:
    ext_dir = REPO_ROOT / "services" / "jdih-browser-bridge"
    manifest_path = ext_dir / "manifest.json"
    sw_path = ext_dir / "sw.js"

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("manifest_version") != 3:
        raise RuntimeError("manifest_version bukan 3")
    if "declarativeNetRequest" not in manifest.get("permissions", []):
        raise RuntimeError("permission declarativeNetRequest belum terdaftar")

    sw_text = sw_path.read_text(encoding="utf-8")
    if "ganti-dengan-token-lokal-acak" in sw_text:
        raise RuntimeError("placeholder BRIDGE_TOKEN hardcoded ditemukan di sw.js")
    if "chrome.storage.local.get" not in sw_text:
        raise RuntimeError("sw.js harus membaca bridgeToken dari chrome.storage.local")


def check_storage_isolation() -> None:
    stray = REPO_ROOT / "services" / "rust-crawler" / "storage"
    if stray.exists():
        raise RuntimeError(f"Direktori data terlarang di source: {stray}")
    target = REPO_ROOT / "storage" / "documents" / "browser_assisted"
    target.mkdir(parents=True, exist_ok=True)


def run_cmd(cmd: list[str], extra_env: dict[str, str] | None = None) -> None:
    env = dict(os.environ)
    if extra_env:
        env.update(extra_env)
    proc = subprocess.run(cmd, cwd=REPO_ROOT, env=env, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Perintah gagal ({proc.returncode}): {' '.join(cmd)}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Harness verifikasi crawler & UI verifier.")
    parser.add_argument(
        "--with-tests",
        action="store_true",
        help="Jalankan make rust-lint, make rust-test, dan pytest satria-mcp.",
    )
    args = parser.parse_args()

    rc_health = check_http_json("http://127.0.0.1:8110/health")
    assert rc_health.get("status") == "ok", f"rust-crawler health abnormal: {rc_health}"
    print(f"[OK] rust-crawler :8110 -> {rc_health}")

    bridge_code = check_bridge_fail_closed()
    if bridge_code not in (401, 503):
        raise RuntimeError(f"/v1/browser-bridge/lease tidak fail-closed (HTTP {bridge_code})")
    print(f"[OK] /v1/browser-bridge/lease fail-closed -> HTTP {bridge_code}")

    sm_health = check_http_json("http://127.0.0.1:8107/health")
    assert sm_health.get("tools_registered", 0) >= 10, f"tools_registered < 10: {sm_health}"
    sm_cat = check_http_json("http://127.0.0.1:8107/catalog")
    tool_names = {item.get("name") for item in sm_cat.get("features", [])}
    assert "baca_halaman_web" in tool_names, "baca_halaman_web tidak ditemukan di /catalog"
    print(f"[OK] satria-mcp :8107 -> tools={sm_health['tools_registered']} (baca_halaman_web aktif)")

    check_extension_hardening()
    print("[OK] Ekstensi MV3 services/jdih-browser-bridge tervalidasi (bebas secret literal)")

    check_storage_isolation()
    print("[OK] Storage isolation -> /home/aseps/MCP/storage/documents/browser_assisted")

    if args.with_tests:
        cargo_path = f"{Path.home() / '.cargo' / 'bin'}:{os.environ.get('PATH', '')}"
        run_cmd(["make", "rust-lint"], {"PATH": cargo_path})
        run_cmd(["make", "rust-test"], {"PATH": cargo_path})
        run_cmd([str(REPO_ROOT / ".venv/bin/python"), "-m", "pytest", "services/satria-mcp/tests", "-q"])
        print("[OK] Seluruh test Rust & Python lulus")

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        raise SystemExit(1)
