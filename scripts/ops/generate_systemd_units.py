#!/usr/bin/env python3
"""
Generate systemd units for the modular MCP servers from config/modular-servers.json.

Keeping the manifest as the single source of truth means ports, modules and
dependencies can never drift between the process manager, the units and the
compose file.

Writes:
    infrastructure/systemd/mcp-<id>-server.service   (one per server)
    infrastructure/systemd/mcp-modular.target         (grouping target)

Run after editing the manifest, then install with:
    bash scripts/install-modular-servers-service.sh
"""
from __future__ import annotations

import argparse
import importlib.util
import shlex
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()), Path(__file__).resolve().parents[2])
MANAGER = ROOT / "scripts" / "ops" / "mcp_servers.py" if (ROOT / "scripts" / "ops" / "mcp_servers.py").exists() else ROOT / "scripts" / "mcp_servers.py"
OUT_DIR = ROOT / "infrastructure" / "systemd"

OPS_MODES = ("runner", "unit", "container")
DEFAULT_OPS_MODE = "runner"
UNIT_GLOB = "mcp-*-server.service"
TARGET_NAME = "mcp-modular.target"

UNIT_TEMPLATE = """[Unit]
Description={description}
Documentation=file://{root}/servers/README.md
After=network.target{after_deps}
Wants=network.target{wants_deps}

[Service]
Type=simple
User=aseps
Group=aseps
WorkingDirectory={root}
ExecStart={exec_start}
# Fail loudly if the port never binds or the app dies on import: systemd would
# otherwise report `active (running)` for a server that is not serving.
ExecStartPost={python} {root}/scripts/ops/mcp_health_gate.py {id}
Restart=always
RestartSec={restart_sec}
TimeoutStartSec={start_timeout}
TimeoutStopSec=5
Environment=PYTHONPATH={root}
Environment=PYTHONUNBUFFERED=1
# Ambient env is not authoritative for this project (see config/env/); load the
# real configuration files so the process sees the same values as the CLI.
{env_files}
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
"""

TARGET_TEMPLATE = """[Unit]
Description=Modular MCP Servers (grouping target)
Documentation=file://{root}/servers/README.md
Wants={wants}

[Install]
WantedBy=multi-user.target
"""


def _load_manager():
    spec = importlib.util.spec_from_file_location("mcp_servers", MANAGER)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load {MANAGER}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _env_files_block(root: str) -> str:
    """EnvironmentFile lines for the domain files that exist."""
    env_dir = Path(root) / "config" / "env"
    domains = [
        "core", "ai", "integrations", "messaging", "workspace",
        "cloud", "openhands", "remote-access", "office",
    ]
    lines: List[str] = []
    for domain in domains:
        path = env_dir / f".env.{domain}"
        if path.is_file():
            lines.append(f"EnvironmentFile=-{path}")
    return "\n".join(lines) if lines else "# (no config/env/.env.* files found)"


def render_unit(spec: Dict[str, Any], manifest: Dict[str, Any], root: str) -> str:
    deps: List[str] = spec.get("depends_on") or []
    after = "".join(f" mcp-{d}-server.service" for d in deps)
    wants = "".join(f" mcp-{d}-server.service" for d in deps)

    manager = _load_manager()
    exec_start = shlex.join(
            manager.build_server_command(
                spec, manifest, root=root, honor_runtime_override=False,
            )
        )
    return UNIT_TEMPLATE.format(
        description=f"{spec.get('description', spec['id'])} (modular MCP server, port {spec['port']})",
        root=root,
        exec_start=exec_start,
        id=spec["id"],
        python=manifest.get("venv_python", sys.executable),
        restart_sec=spec.get("restart_sec", 5),
        start_timeout=spec.get("start_timeout_sec", 60),
        after_deps=after,
        wants_deps=wants,
        env_files=_env_files_block(root),
    )


def ops_mode_of(spec: Dict[str, Any]) -> str:
    """Kanal operasi server; default ``runner`` (non-sudo)."""
    return str(spec.get("ops_mode", DEFAULT_OPS_MODE)).strip().lower()


def validate_ops_modes(servers: List[Dict[str, Any]]) -> List[str]:
    """Kembalikan daftar mode tidak dikenal (fail-closed sebelum menulis apa pun)."""
    salah = []
    for spec in servers:
        mode = ops_mode_of(spec)
        if mode not in OPS_MODES:
            salah.append(f"{spec.get('id')}: ops_mode='{mode}' (harus {list(OPS_MODES)})")
    return salah


def validate_runtimes(servers: List[Dict[str, Any]]) -> List[str]:
    """Kembalikan runtime manifest yang tidak didukung sebelum unit ditulis."""
    manager = _load_manager()
    salah = []
    for spec in servers:
        try:
            manager.runtime_of(spec, honor_override=False)
        except ValueError as exc:
            salah.append(str(exc))
    return salah


def unit_specs(servers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Server yang memang diminta dijalankan sebagai unit systemd."""
    return [s for s in servers if ops_mode_of(s) == "unit"]


def stale_units(out_dir: Path, dipilih: List[str]) -> List[Path]:
    """Berkas unit/target hasil generate yang tidak lagi masuk pilihan."""
    if not out_dir.is_dir():
        return []
    tersisa = [p for p in sorted(out_dir.glob(UNIT_GLOB)) if p.name not in dipilih]
    target = out_dir / TARGET_NAME
    if target.exists() and not dipilih:
        tersisa.append(target)
    return tersisa


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate systemd units for servers with ops_mode='unit'.")
    parser.add_argument(
        "--prune",
        action="store_true",
        help="hapus unit/target hasil generate yang tidak lagi dipilih",
    )
    args = parser.parse_args(argv)

    mgr = _load_manager()
    manifest = mgr.load_manifest()
    root = str(ROOT)

    salah = validate_ops_modes(manifest["servers"])
    runtime_salah = validate_runtimes(manifest["servers"])
    if salah or runtime_salah:
        if salah:
            print("ABORT: ops_mode tidak dikenal:", file=sys.stderr)
            for baris in salah:
                print(f"  - {baris}", file=sys.stderr)
        if runtime_salah:
            print("ABORT: runtime tidak dikenal:", file=sys.stderr)
            for baris in runtime_salah:
                print(f"  - {baris}", file=sys.stderr)
        return 1

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    ditulis: List[str] = []
    unit_names: List[str] = []
    spec_terpilih = unit_specs(mgr.specs_by_start_order(manifest))

    for spec in spec_terpilih:
        unit = f"mcp-{spec['id']}-server.service"
        path = OUT_DIR / unit
        path.write_text(render_unit(spec, manifest, root), encoding="utf-8")
        ditulis.append(str(path.relative_to(ROOT)))
        unit_names.append(unit)

    if unit_names:
        target = OUT_DIR / TARGET_NAME
        target.write_text(
            TARGET_TEMPLATE.format(root=root, wants=" ".join(unit_names)),
            encoding="utf-8",
        )
        ditulis.append(str(target.relative_to(ROOT)))

    jumlah = {mode: sum(1 for s in manifest["servers"] if ops_mode_of(s) == mode) for mode in OPS_MODES}
    print(f"Generated {len(ditulis)} systemd files from config/modular-servers.json.")
    print(f"ops_mode: {jumlah}")
    for name in ditulis:
        print(f"  {name}")

    if not unit_names:
        print("Tidak ada server dengan ops_mode='unit'; unit systemd bersifat opt-in.")

    tersisa = stale_units(OUT_DIR, unit_names)
    if tersisa:
        print(f"\nBerkas hasil generate yang tidak lagi dipilih ({len(tersisa)}):")
        for path in tersisa:
            print(f"  {path.relative_to(ROOT)}")
        if args.prune:
            for path in tersisa:
                path.unlink()
            print("Dihapus karena --prune.")
        else:
            print("Jalankan ulang dengan --prune untuk menghapus.")

    if unit_names:
        semua_port = sorted({s["port"] for s in spec_terpilih})
        print(f"\nPorts covered: {', '.join(str(p) for p in semua_port)}")
        print("Install with: bash scripts/install-modular-servers-service.sh")
    return 0


if __name__ == "__main__":
    sys.exit(main())
