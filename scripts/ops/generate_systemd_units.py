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

import importlib.util
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()), Path(__file__).resolve().parents[2])
MANAGER = ROOT / "scripts" / "ops" / "mcp_servers.py" if (ROOT / "scripts" / "ops" / "mcp_servers.py").exists() else ROOT / "scripts" / "mcp_servers.py"
OUT_DIR = ROOT / "infrastructure" / "systemd"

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
ExecStart={python} -m uvicorn {module}:app --host {host} --port {port}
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

    return UNIT_TEMPLATE.format(
        description=f"{spec.get('description', spec['id'])} (modular MCP server, port {spec['port']})",
        root=root,
        module=spec["module"],
        host=spec.get("bind_host", "127.0.0.1"),
        port=spec["port"],
        id=spec["id"],
        python=manifest.get("venv_python", sys.executable),
        restart_sec=spec.get("restart_sec", 5),
        start_timeout=spec.get("start_timeout_sec", 60),
        after_deps=after,
        wants_deps=wants,
        env_files=_env_files_block(root),
    )


def main() -> int:
    mgr = _load_manager()
    manifest = mgr.load_manifest()
    root = str(ROOT)

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    written: List[str] = []
    unit_names: List[str] = []

    for spec in mgr.specs_by_start_order(manifest):
        unit = f"mcp-{spec['id']}-server.service"
        path = OUT_DIR / unit
        path.write_text(render_unit(spec, manifest, root), encoding="utf-8")
        written.append(str(path.relative_to(ROOT)))
        unit_names.append(unit)

    target = OUT_DIR / "mcp-modular.target"
    target.write_text(
        TARGET_TEMPLATE.format(root=root, wants=" ".join(unit_names)),
        encoding="utf-8",
    )
    written.append(str(target.relative_to(ROOT)))

    print(f"Generated {len(written)} systemd files from config/modular-servers.json:")
    for name in written:
        print(f"  {name}")

    duplicates = sorted({s['port'] for s in manifest['servers']})
    print(f"\nPorts covered: {', '.join(str(p) for p in duplicates)}")
    print("Install with: bash scripts/install-modular-servers-service.sh")
    return 0


if __name__ == "__main__":
    sys.exit(main())
