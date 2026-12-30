"""Paritas server Rust `mcp-rust-hub` modul `ula` (18 tool) vs Python.

Kontrak TASK-373:
1. `tools/list` stdio identik baseline `baselines/ula.json` (18 tool);
   `serverInfo.name` = `mcp-ula-server`.
2. Parity SQLite intake, register, rekap, SLA, validasi pra-kirim, dan interactive form
   pada DB sementara (`ULA_DB_PATH`).
3. Transport HTTP: `/health`, `/tools`, `/tools/call`, `/messages/`.
"""
from __future__ import annotations

import asyncio
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "target" / "release" / "mcp-rust-hub"
BASELINE = json.loads(
    (Path(__file__).resolve().parent / "baselines" / "ula.json").read_text(encoding="utf-8")
)

pytestmark = pytest.mark.skipif(
    not BIN.is_file(),
    reason="binary mcp-rust-hub belum dibangun (cargo build -p mcp-rust-hub --release)",
)

CALL_TIMEOUT = 60.0


def _env(extra: Dict[str, str] | None = None) -> Dict[str, str]:
    env = dict(os.environ)
    env["MCP_WORKSPACE_ROOT"] = str(ROOT)
    env["ULA_DISABLE_REALTIME"] = "1"
    if extra:
        env.update(extra)
    return env


def _parse(result: Any) -> Dict[str, Any]:
    text = result.content[0].text
    if getattr(result, "isError", False):
        return {"__error__": text}
    return json.loads(text)


async def _collect(
    command: str,
    args: List[str],
    calls: List[Tuple[str, str, Dict[str, Any]]],
    extra_env: Dict[str, str] | None = None,
) -> Dict[str, Any]:
    params = StdioServerParameters(command=command, args=args, cwd=str(ROOT), env=_env(extra_env))
    out: Dict[str, Any] = {"server_name": None, "tools": None, "calls": {}}
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await asyncio.wait_for(session.initialize(), CALL_TIMEOUT)
            listed = await asyncio.wait_for(session.list_tools(), CALL_TIMEOUT)
            out["server_name"] = init.serverInfo.name
            out["tools"] = sorted(
                [
                    {
                        "name": tool.name,
                        "description": tool.description,
                        "inputSchema": tool.inputSchema,
                    }
                    for tool in listed.tools
                ],
                key=lambda item: item["name"],
            )
            for label, name, payload in calls:
                result = await asyncio.wait_for(
                    session.call_tool(name, payload), CALL_TIMEOUT
                )
                out["calls"][label] = _parse(result)
    return out


def _rust(
    calls: List[Tuple[str, str, Dict[str, Any]]],
    extra_env: Dict[str, str] | None = None,
) -> Dict[str, Any]:
    return asyncio.run(_collect(str(BIN), ["--module", "ula", "--transport", "stdio"], calls, extra_env))


def _python(calls: List[Tuple[str, str, Dict[str, Any]]]) -> Dict[str, Any]:
    return asyncio.run(_collect(sys.executable, ["-m", "servers.stdio_runner", "ula"], calls))


def test_stdio_schema_matches_baseline_and_python():
    rust = _rust([])
    python = _python([])
    expected_tools = sorted(BASELINE["tools"], key=lambda item: item["name"])

    assert rust["server_name"] == "mcp-ula-server"
    assert python["server_name"] == "mcp-ula-server"
    assert len(rust["tools"]) == 18
    assert rust["tools"] == expected_tools
    assert rust["tools"] == python["tools"]


def test_ula_sqlite_intake_rekap_sla_and_forms(tmp_path: Path):
    db_file = tmp_path / "ula_test.db"
    extra = {"ULA_DB_PATH": str(db_file)}

    calls: List[Tuple[str, str, Dict[str, Any]]] = [
        ("klas_ok", "ula_check_klasifikasi_dan_pra_kirim", {"jenis_naskah": "SURAT_DINAS", "kode_klasifikasi": "100.4.3", "unit_pengolah": "SUBDIT_PUU"}),
        ("klas_bad", "ula_check_klasifikasi_dan_pra_kirim", {"jenis_naskah": "SURAT_DINAS", "kode_klasifikasi": "INVALID", "unit_pengolah": "SUBDIT_PUU"}),
        ("reg", "ula_register_intake", {"kanal_asal": "FISIK_LOKET", "pengirim": "Pemprov Jabar", "perihal": "Evaluasi Ranperda"}),
        ("search", "ula_search_intake", {"search": "Pemprov Jabar"}),
        ("reg_stat", "ula_get_register_status", {}),
        ("rekap", "ula_generate_daily_rekap", {"format_keluaran": "JSON"}),
        ("sla", "ula_track_disposisi_sla", {"ambang_batas_jam": 48}),
        ("form", "display_interactive_form", {"preset": "ula_intake"}),
        ("srikandi_bad", "srikandi_check_session", {"profile_id": "invalid id!"}),
    ]
    res = _rust(calls, extra_env=extra)
    c = res["calls"]

    assert c["klas_ok"]["checklist_lolos"] is True
    assert c["klas_bad"]["checklist_lolos"] is False
    assert c["reg"]["success"] is True
    assert c["search"]["total"] == 1
    assert c["reg_stat"]["total_buku_register"] >= 1
    assert c["rekap"]["ringkasan_angka"]["total_masuk_hari_ini"] == 1
    assert "total_overdue" in c["sla"]
    assert c["form"]["preset"] == "ula_intake"
    assert "__error__" in c["srikandi_bad"]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_http_endpoints_shape():
    port = _free_port()
    proc = subprocess.Popen(
        [str(BIN), "--module", "ula", "--transport", "http", "--port", str(port)],
        cwd=str(ROOT),
        env=_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        base = f"http://127.0.0.1:{port}"
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(f"{base}/health", timeout=1.0) as resp:
                    if resp.status == 200:
                        break
            except Exception:
                time.sleep(0.1)

        with urllib.request.urlopen(f"{base}/health", timeout=2.0) as resp:
            health = json.loads(resp.read().decode("utf-8"))
        assert health["status"] in ("ok", "healthy")

        with urllib.request.urlopen(f"{base}/tools", timeout=2.0) as resp:
            tools = json.loads(resp.read().decode("utf-8"))
        assert len(tools["tools"]) == 18

        req = urllib.request.Request(
            f"{base}/tools/call",
            data=json.dumps({
                "tool": "ula_check_klasifikasi_dan_pra_kirim",
                "payload": {"jenis_naskah": "SURAT_DINAS", "kode_klasifikasi": "100.4.3", "unit_pengolah": "SUBDIT_PUU"},
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=2.0) as resp:
            called = json.loads(resp.read().decode("utf-8"))
        assert called["success"] is True

        rpc = urllib.request.Request(
            f"{base}/messages/",
            data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(rpc, timeout=2.0) as resp:
            listed = json.loads(resp.read().decode("utf-8"))
        assert len(listed["result"]["tools"]) == 18
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
