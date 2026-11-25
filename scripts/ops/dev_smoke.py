#!/usr/bin/env python3
"""Smoke check satu jalur untuk developer (Fase 5 / F5.2).

Satu perintah yang menjawab: "apakah server ini benar-benar hidup dan memenuhi
kontraknya di mesin saya?" — tanpa kredensial, tanpa jaringan, tanpa port terbuka.

Yang diperiksa per server:
    stdio : `initialize` + jumlah `tools/list` == `expected_tools` manifest
    http  : `GET /health` == 200 dan `GET /tools` == jumlah manifest (ASGI in-process)

Contoh:
    python3 scripts/ops/dev_smoke.py --quick           # core + memory (~5 detik)
    python3 scripts/ops/dev_smoke.py --server office   # satu server
    python3 scripts/ops/dev_smoke.py --json            # ringkasan mesin
    python3 scripts/ops/dev_smoke.py --plan            # hanya tampilkan rencana

Exit code 0 hanya bila seluruh pemeriksaan lulus.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

ROOT = next(
    (
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "config" / "modular-servers.json").exists()
    ),
    Path(__file__).resolve().parents[2],
)
MANIFEST_REL = "config/modular-servers.json"
QUICK_SERVERS = ("core", "memory")
STDIO_TIMEOUT = 90.0
HTTP_TIMEOUT = 180.0
# Host virtual TestClient wajib diizinkan oleh guard host server (sama seperti conftest tes).
PROBE_ALLOWED_HOSTS = "127.0.0.1,localhost,[::1],::1,testserver"

HTTP_PROBE = r"""
import json
from fastapi.testclient import TestClient

module = __import__(MODULE, fromlist=["app"])
with TestClient(getattr(module, "app")) as client:
    health = client.get("/health")
    tools = client.get("/tools")
    body = None
    try:
        body = tools.json()
    except Exception:
        body = None
    daftar = []
    if isinstance(body, dict):
        daftar = body.get("tools", [])
    elif isinstance(body, list):
        daftar = body
    hasil = {
        "health_status": health.status_code,
        "tools_status": tools.status_code,
        "count": body.get("count", len(daftar)) if isinstance(body, dict) else len(daftar),
        "body_hint": (tools.text or "")[:120] if body is None else None,
    }
print(json.dumps(hasil))
"""


def load_manifest(root: Path = ROOT) -> Dict[str, Any]:
    """Baca manifest otoritatif; gagal keras bila tidak ada."""
    manifest = Path(root) / MANIFEST_REL
    if not manifest.is_file():
        raise FileNotFoundError(f"manifest tidak ditemukan: {manifest}")
    return json.loads(manifest.read_text(encoding="utf-8"))


def build_plan(
    manifest: Dict[str, Any],
    servers: Optional[Sequence[str]] = None,
    quick: bool = False,
) -> List[Dict[str, Any]]:
    """Susun rencana pemeriksaan dari manifest (bukan daftar hardcoded)."""
    specs = {spec["id"]: spec for spec in manifest.get("servers", [])}
    if servers:
        tidak_dikenal = [name for name in servers if name not in specs]
        if tidak_dikenal:
            raise ValueError("server tidak dikenal: " + ", ".join(tidak_dikenal))
        dipilih = list(servers)
    elif quick:
        dipilih = [name for name in QUICK_SERVERS if name in specs]
    else:
        dipilih = list(specs)
    return [
        {
            "id": name,
            "module": specs[name]["module"],
            "port": specs[name].get("port"),
            "expected_tools": int(specs[name]["expected_tools"]),
        }
        for name in dipilih
    ]


async def _stdio_check(server_id: str, expected_tools: int) -> Dict[str, Any]:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "servers.stdio_runner", server_id],
        cwd=str(ROOT),
        env={**os.environ},
    )
    try:
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                init = await asyncio.wait_for(session.initialize(), STDIO_TIMEOUT)
                listed = await asyncio.wait_for(session.list_tools(), STDIO_TIMEOUT)
    except Exception as exc:  # noqa: BLE001 - dilaporkan sebagai kegagalan smoke
        return {"ok": False, "reason": type(exc).__name__, "tools": None}
    jumlah = len(listed.tools)
    ok = jumlah == expected_tools and bool(init.protocolVersion)
    return {
        "ok": ok,
        "tools": jumlah,
        "expected_tools": expected_tools,
        "protocol": init.protocolVersion,
        "reason": None if ok else f"tools {jumlah} != {expected_tools}",
    }


def _http_check(module: str, expected_tools: int) -> Dict[str, Any]:
    script = f"MODULE = {module!r}\n" + HTTP_PROBE
    env = dict(os.environ)
    hosts = env.get("MCP_ALLOWED_HOSTS", "")
    if "testserver" not in hosts:
        env["MCP_ALLOWED_HOSTS"] = ",".join(filter(None, [hosts, PROBE_ALLOWED_HOSTS]))
    try:
        hasil = subprocess.run(
            [sys.executable, "-c", script],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=HTTP_TIMEOUT,
            env=env,
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "reason": "timeout"}
    if hasil.returncode != 0:
        return {"ok": False, "reason": "probe_gagal", "detail": hasil.stderr.strip()[-300:]}
    baris = [line for line in hasil.stdout.splitlines() if line.startswith("{")]
    if not baris:
        return {"ok": False, "reason": "tanpa_keluaran_json"}
    data = json.loads(baris[-1])
    ok = (
        data.get("health_status") == 200
        and data.get("tools_status") == 200
        and data.get("count") == expected_tools
    )
    alasan = None
    if not ok:
        alasan = data.get("body_hint") or "health/tools tidak sesuai manifest"
    return {
        "ok": ok,
        "health": data.get("health_status"),
        "tools": data.get("count"),
        "expected_tools": expected_tools,
        "reason": alasan,
    }


def run_checks(plan: Sequence[Dict[str, Any]], skip_http: bool = False) -> List[Dict[str, Any]]:
    """Jalankan pemeriksaan stdio (dan HTTP bila tidak dilewati)."""
    hasil: List[Dict[str, Any]] = []
    for item in plan:
        stdio = asyncio.run(_stdio_check(item["id"], item["expected_tools"]))
        http = (
            {"ok": True, "skipped": True}
            if skip_http
            else _http_check(item["module"], item["expected_tools"])
        )
        hasil.append({"id": item["id"], "stdio": stdio, "http": http})
    return hasil


def summary_payload(hasil: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    total = len(hasil)
    gagal = [
        item["id"] for item in hasil if not (item["stdio"]["ok"] and item["http"]["ok"])
    ]
    return {"ok": not gagal, "total": total, "failed": gagal, "servers": list(hasil)}


def exit_code(hasil: Sequence[Dict[str, Any]]) -> int:
    return 0 if all(item["stdio"]["ok"] and item["http"]["ok"] for item in hasil) else 1


def render_summary(hasil: Sequence[Dict[str, Any]]) -> str:
    baris = [f"{'SERVER':12} {'STDIO':18} {'HTTP':18} KETERANGAN"]
    for item in hasil:
        stdio, http = item["stdio"], item["http"]
        stdio_teks = "OK" if stdio["ok"] else "GAGAL"
        stdio_sel = f"{stdio_teks} ({stdio.get('tools')}/{stdio.get('expected_tools')})"
        if http.get("skipped"):
            http_sel = "DILEWATI"
        else:
            http_sel = (
                f"{'OK' if http['ok'] else 'GAGAL'} "
                f"({http.get('tools')}/{http.get('expected_tools')})"
            )
        ket = stdio.get("reason") or http.get("reason") or ""
        baris.append(f"{item['id']:12} {stdio_sel:18} {http_sel:18} {ket}")
    return "\n".join(baris)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Smoke check developer untuk server MCP modular (tanpa kredensial)."
    )
    parser.add_argument("--server", action="append", default=[], help="server id (boleh berulang)")
    parser.add_argument("--quick", action="store_true", help="hanya core + memory")
    parser.add_argument("--skip-http", action="store_true", help="lewati pemeriksaan HTTP/ASGI")
    parser.add_argument("--plan", action="store_true", help="tampilkan rencana, tidak menjalankan")
    parser.add_argument("--json", action="store_true", help="ringkasan JSON")
    args = parser.parse_args(argv)

    try:
        plan = build_plan(load_manifest(ROOT), servers=args.server, quick=args.quick)
    except (FileNotFoundError, ValueError) as exc:
        print(f"GAGAL: {exc}", file=sys.stderr)
        return 2

    if args.plan:
        for item in plan:
            print(
                f"{item['id']:12} {item['module']:34} "
                f"port={item['port']} tools={item['expected_tools']}"
            )
        return 0

    hasil = run_checks(plan, skip_http=args.skip_http)
    if args.json:
        print(json.dumps(summary_payload(hasil), indent=2, ensure_ascii=False))
    else:
        print(render_summary(hasil))
    return exit_code(hasil)


if __name__ == "__main__":  # pragma: no cover - entrypoint CLI
    raise SystemExit(main())
