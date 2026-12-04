"""Matriks kontrak MCP — transport HTTP/ASGI (Fase 5 / F5.1).

Setiap server diimpor pada **proses terpisah** lalu diuji lewat `TestClient`
(ASGI in-process, tanpa membuka port dan tanpa menyentuh layanan yang sedang berjalan):

1. `GET /health` → 200.
2. `GET /tools` → 200 dengan jumlah tool **sama dengan manifest**.
3. `POST /tools/call` untuk tool milik domain lain → ditolak (`success=false` atau 4xx),
   bukan dieksekusi; pesan galat tidak memuat jejak exception mentah.

Isolasi proses penting: `tool_registry` global akan terakumulasi bila seluruh server
diimpor dalam satu proses, sehingga jumlah tool tidak lagi mencerminkan domain.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Tuple

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _memory_token() -> str:
    """Token khusus server memori (S0-2), dibaca dari env atau berkas env resmi."""
    token = os.environ.get("MEMORY_MCP_TOKEN", "").strip()
    if token:
        return token
    try:
        for line in (ROOT / "config" / "env" / ".env.workspace").read_text(
            encoding="utf-8"
        ).splitlines():
            if line.startswith("MEMORY_MCP_TOKEN="):
                return line.split("=", 1)[1].strip()
    except OSError:
        return ""
    return ""


MEMORY_TOKEN = _memory_token()
if MEMORY_TOKEN:
    os.environ.setdefault("MEMORY_MCP_TOKEN", MEMORY_TOKEN)
MANIFEST = json.loads((ROOT / "config" / "modular-servers.json").read_text(encoding="utf-8"))
SERVERS: Tuple[Tuple[str, str, int], ...] = tuple(
    (spec["id"], spec["module"], int(spec["expected_tools"])) for spec in MANIFEST["servers"]
)
CROSS_TOOL = {"core": "memory_save"}
DEFAULT_CROSS_TOOL = "read_file"

PROBE = r"""
import json
import os
from fastapi.testclient import TestClient

token = os.environ.get("MEMORY_MCP_TOKEN", "")
headers = {"Authorization": f"Bearer {token}"} if token else {}

module = __import__(MODULE, fromlist=["app"])
# `with TestClient(...)` menjalankan lifespan: registrasi tool terjadi di startup,
# sehingga tanpa konteks ini /tools akan tampak kosong meski runtime sebenarnya terisi.
with TestClient(getattr(module, "app")) as client:
    health = client.get("/health", headers=headers)
    tools = client.get("/tools", headers=headers)
    cross = client.post("/tools/call", headers=headers, json={"tool": CROSS, "payload": {}})
    hasil = {
        "health_status": health.status_code,
        "tools_status": tools.status_code,
        "tools_body": tools.json(),
        "cross_status": cross.status_code,
        "cross_body": cross.json(),
    }
print(json.dumps(hasil))
"""


def _probe(server_id: str, module: str) -> dict:
    script = f"MODULE = {module!r}\nCROSS = {CROSS_TOOL.get(server_id, DEFAULT_CROSS_TOOL)!r}\n" + PROBE
    hasil = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert hasil.returncode == 0, f"{server_id}: probe gagal\n{hasil.stderr[-800:]}"
    baris = [line for line in hasil.stdout.splitlines() if line.startswith("{")]
    assert baris, f"{server_id}: probe tidak menghasilkan JSON\n{hasil.stdout[-400:]}"
    return json.loads(baris[-1])


# TASK-349 Fase F: DB MemForge adalah artefak data (biner, tidak di-commit).
# Tanpa DB, parameter `memory` dilewati agar job manual tidak gagal karena absen data.
_MEMORY_DB = Path(__file__).resolve().parents[2] / "storage" / "admin_data" / "memory_v2.db"
if not _MEMORY_DB.is_file():
    SERVERS = tuple(s for s in SERVERS if s[0] != "memory")


@pytest.mark.parametrize(
    "server_id,module,expected_tools", SERVERS, ids=[s for s, _, _ in SERVERS]
)
def test_kontrak_http_server(server_id, module, expected_tools):
    hasil = _probe(server_id, module)

    assert hasil["health_status"] == 200, f"{server_id}: /health {hasil['health_status']}"
    assert hasil["tools_status"] == 200, f"{server_id}: /tools {hasil['tools_status']}"

    body = hasil["tools_body"]
    daftar = body.get("tools", body if isinstance(body, list) else [])
    jumlah = body.get("count", len(daftar))
    assert jumlah == expected_tools, (
        f"{server_id}: /tools melaporkan {jumlah} tool, manifest {expected_tools}"
    )
    for item in daftar:
        assert item.get("name"), f"{server_id}: tool tanpa nama pada /tools"

    cross = hasil["cross_body"]
    if hasil["cross_status"] == 200:
        assert cross.get("success") is False, (
            f"{server_id}: tool lintas domain dieksekusi lewat HTTP"
        )
    else:
        assert hasil["cross_status"] in {400, 403, 404, 422}, hasil["cross_status"]
    pesan = json.dumps(cross).lower()
    assert "traceback" not in pesan, f"{server_id}: respons galat memuat traceback"
