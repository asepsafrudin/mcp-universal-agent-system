"""Uji filter ops_mode pada generator unit systemd.

Generator hanya boleh membuat unit untuk server dengan ``ops_mode="unit"``;
modul ``runner`` (default) dan ``container`` tidak menghasilkan unit.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SKRIP = REPO_ROOT / "scripts/ops/generate_systemd_units.py"


def _muat_modul():
    spesifikasi = importlib.util.spec_from_file_location("generate_systemd_units", SKRIP)
    assert spesifikasi and spesifikasi.loader
    modul = importlib.util.module_from_spec(spesifikasi)
    sys.modules["generate_systemd_units"] = modul
    spesifikasi.loader.exec_module(modul)
    return modul


gen = _muat_modul()


def _server(sid: str, mode: str | None = None) -> dict:
    data = {"id": sid, "port": 9000}
    if mode is not None:
        data["ops_mode"] = mode
    return data


def test_default_mode_runner() -> None:
    assert gen.ops_mode_of(_server("a")) == "runner"
    assert gen.ops_mode_of(_server("b", "UNIT")) == "unit"


def test_unit_specs_only_unit_mode() -> None:
    servers = [_server("a"), _server("b", "unit"), _server("c", "container")]
    assert [s["id"] for s in gen.unit_specs(servers)] == ["b"]


def test_validate_menolak_mode_asing() -> None:
    salah = gen.validate_ops_modes([_server("a", "systemd"), _server("b", "unit")])
    assert len(salah) == 1 and "systemd" in salah[0]


def test_stale_units_mendeteksi_berkas_lama(tmp_path: Path) -> None:
    (tmp_path / "mcp-a-server.service").write_text("x", encoding="utf-8")
    (tmp_path / "mcp-b-server.service").write_text("x", encoding="utf-8")
    (tmp_path / "mcp-modular.target").write_text("x", encoding="utf-8")
    (tmp_path / "lain.service").write_text("x", encoding="utf-8")

    tersisa = {p.name for p in gen.stale_units(tmp_path, ["mcp-a-server.service"])}
    assert tersisa == {"mcp-b-server.service"}

    semua = {p.name for p in gen.stale_units(tmp_path, [])}
    assert semua == {"mcp-a-server.service", "mcp-b-server.service", "mcp-modular.target"}


def test_manifest_saat_ini_hanya_core_yang_unit() -> None:
    """Kebijakan non-sudo: hanya core (unit sistem) yang memakai jalur unit."""
    mgr = gen._load_manager()
    manifest = mgr.load_manifest()
    assert gen.validate_ops_modes(manifest["servers"]) == []
    assert [s["id"] for s in gen.unit_specs(manifest["servers"])] == ["core"]


def test_rust_runtime_execstart_uses_mcp_rust_hub() -> None:
    spec = {"id": "skills", "port": 8006, "module": "servers.skills.main", "runtime": "rust", "ops_mode": "unit"}
    manifest = {"venv_python": "/workspace/.venv/bin/python"}

    unit = gen.render_unit(spec, manifest, "/workspace")

    assert "ExecStart=/workspace/target/release/mcp-rust-hub --module skills --transport http --host 127.0.0.1 --port 8006" in unit
    assert "ExecStartPost=/workspace/.venv/bin/python /workspace/scripts/ops/mcp_health_gate.py skills" in unit


def test_unit_generator_ignores_temporary_runtime_override(monkeypatch) -> None:
    monkeypatch.setenv("MCP_RUNTIME", "rust")
    spec = {"id": "core", "port": 8002, "module": "servers.core.main"}
    manifest = {"venv_python": "/workspace/.venv/bin/python"}

    unit = gen.render_unit(spec, manifest, "/workspace")

    assert "ExecStart=/workspace/.venv/bin/python -m uvicorn servers.core.main:app" in unit
