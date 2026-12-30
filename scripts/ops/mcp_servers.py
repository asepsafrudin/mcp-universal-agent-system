#!/usr/bin/env python3
"""
Modular MCP Server process manager.

Replaces ad-hoc `nohup uvicorn ...` invocations with something that actually
verifies what happened:

  * checks the port is free BEFORE spawning (the failure we hit repeatedly)
  * writes a pidfile under storage/run/ and detects stale ones
  * waits for /health and asserts the *expected* tool count, so a registry leak
    or a half-started server is reported instead of silently ignored
  * starts servers in dependency order (the orchestrator needs the decision
    server up first)

Usage:
    python3 scripts/ops/mcp_servers.py start [id ...]
    python3 scripts/ops/mcp_servers.py stop [id ...]
    python3 scripts/ops/mcp_servers.py restart [id ...]
    python3 scripts/ops/mcp_servers.py status
    python3 scripts/ops/mcp_servers.py health
    python3 scripts/ops/mcp_servers.py logs <id> [-n 50]
    python3 scripts/ops/mcp_servers.py list
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()), Path(__file__).resolve().parents[2])
MANIFEST = ROOT / "config" / "modular-servers.json"
RUN_DIR = ROOT / "storage" / "run"

# ── colours (disabled when not a TTY) ────────────────────────────────────────
_TTY = sys.stdout.isatty()


def _c(code: str, text: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _TTY else text


def green(t: str) -> str: return _c("0;32", t)
def red(t: str) -> str: return _c("0;31", t)
def yellow(t: str) -> str: return _c("1;33", t)
def blue(t: str) -> str: return _c("0;34", t)
def cyan(t: str) -> str: return _c("0;36", t)


# ── manifest ────────────────────────────────────────────────────────────────
def load_manifest() -> Dict[str, Any]:
    """Load and validate the server manifest."""
    if not MANIFEST.is_file():
        raise SystemExit(f"manifest not found: {MANIFEST}")
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))

    servers = data.get("servers") or []
    if not servers:
        raise SystemExit("manifest contains no servers")

    seen_ids, seen_ports = set(), set()
    for spec in servers:
        sid = spec.get("id")
        port = spec.get("port")
        if not sid or not port:
            raise SystemExit(f"manifest entry missing id/port: {spec}")
        if sid in seen_ids:
            raise SystemExit(f"duplicate server id: {sid}")
        if port in seen_ports:
            raise SystemExit(f"duplicate port {port} (server {sid})")
        try:
            runtime_of(spec, honor_override=False)
        except ValueError as exc:
            raise SystemExit(str(exc)) from exc
        seen_ids.add(sid)
        seen_ports.add(port)
    return data


def specs_by_start_order(manifest: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Servers sorted so dependencies start first."""
    return sorted(manifest["servers"], key=lambda s: (s.get("start_order", 100), s["id"]))


def select(manifest: Dict[str, Any], ids: List[str]) -> List[Dict[str, Any]]:
    """Resolve requested ids (or all) in dependency order."""
    ordered = specs_by_start_order(manifest)
    if not ids:
        return ordered

    known = {s["id"] for s in ordered}
    unknown = [i for i in ids if i not in known]
    if unknown:
        raise SystemExit(
            f"unknown server id(s): {', '.join(unknown)}\nknown: {', '.join(sorted(known))}"
        )
    return [s for s in ordered if s["id"] in set(ids)]


# ── process / port helpers ──────────────────────────────────────────────────
def port_is_open(port: int) -> bool:
    """True when something accepts TCP connections on the port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.4)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def port_owner(port: int) -> str:
    """Best-effort description of what owns a port (for error messages)."""
    try:
        out = subprocess.run(
            ["ss", "-ltnp"], capture_output=True, text=True, timeout=5,
        ).stdout
    except Exception:  # noqa: BLE001
        return "unknown"
    for line in out.splitlines():
        if f":{port} " in line or line.rstrip().endswith(f":{port}"):
            parts = line.split()
            return " ".join(parts[-2:]) or line.strip()
    return "unknown"


def pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def pidfile(spec: Dict[str, Any]) -> Path:
    return RUN_DIR / f"{spec['id']}.pid"


def read_pid(spec: Dict[str, Any], *, cleanup_stale: bool = True) -> Optional[int]:
    """Read a live pid; optionally clean stale or malformed pidfiles."""
    path = pidfile(spec)
    if not path.is_file():
        return None
    try:
        pid = int(path.read_text(encoding="utf-8").strip())
    except (ValueError, OSError):
        if cleanup_stale:
            path.unlink(missing_ok=True)
        return None
    if pid_alive(pid):
        return pid
    if not cleanup_stale:
        return None
    # stale
    path.unlink(missing_ok=True)
    stale = path.with_suffix(".pid.stale")
    try:
        stale.write_text(str(pid), encoding="utf-8")
    except OSError:
        pass
    return None


def write_pid(spec: Dict[str, Any], pid: int) -> None:
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    pidfile(spec).write_text(str(pid), encoding="utf-8")


def clear_pid(spec: Dict[str, Any]) -> None:
    pidfile(spec).unlink(missing_ok=True)


# ── HTTP helpers ────────────────────────────────────────────────────────────
def http_json(url: str, timeout: float = 3.0) -> Optional[Dict[str, Any]]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:  # noqa: BLE001
        return None


def probe_readiness(port: int, timeout: float = 3.0) -> Optional[bool]:
    """Probe `/health/ready`; ``None`` berarti endpoint tidak tersedia.

    ``True``  — layanan siap menerima operasi.
    ``False`` — proses hidup tetapi dependensi keras tidak siap (HTTP 503).
    ``None``  — endpoint belum ada (proses pra-Fase-3) atau proses tidak terjangkau,
                sehingga readiness tidak dapat disimpulkan dan tidak boleh
                disamakan dengan sukses.
    """
    url = f"http://127.0.0.1:{port}/health/ready"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return body.get("status") == "ready"
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        return False
    except Exception:  # noqa: BLE001
        return None


def probe_health(spec: Dict[str, Any], timeout: float | None = None) -> Dict[str, Any]:
    """Probe a server's /health, its readiness, and compare against the manifest.

    ``timeout`` default diambil dari ``health_probe_timeout_seconds`` milik server
    (fallback 3 dtk) karena sebagian server memeriksa dependensi di dalam /health.
    """
    port = spec["port"]
    if timeout is None:
        timeout = float(spec.get("health_probe_timeout_seconds", 3.0))
    data = http_json(f"http://127.0.0.1:{port}/health", timeout=timeout)
    if data is None:
        return {"reachable": False, "port": port}

    tools = data.get("tools_available")
    expected = spec.get("expected_tools")
    return {
        "reachable": True,
        "port": port,
        "status": data.get("status"),
        "tools_available": tools,
        "expected_tools": expected,
        "tools_match": (tools == expected) if expected is not None else None,
        "readiness": probe_readiness(port),
        "detail": data,
    }


# ── lifecycle ───────────────────────────────────────────────────────────────
def venv_python(manifest: Dict[str, Any]) -> str:
    """
    Interpreter used to spawn servers.

    Overridable with MCP_VENV_PYTHON so the same manifest works outside the
    developer machine (e.g. inside a container where the absolute .venv path
    does not exist).
    """
    return os.environ.get("MCP_VENV_PYTHON") or manifest.get("venv_python", sys.executable)


def runtime_of(spec: Dict[str, Any], *, honor_override: bool = True) -> str:
    """Resolve the configured runtime, with MCP_RUNTIME as a rollback override."""
    configured = str(spec.get("runtime", "python")).strip().lower()
    if configured not in {"python", "rust"}:
        raise ValueError(f"{spec.get('id', 'server')}: invalid runtime '{configured}' (expected python or rust)")
    override = os.environ.get("MCP_RUNTIME") if honor_override else None
    runtime = str(override).strip().lower() if override else configured
    if runtime not in {"python", "rust"}:
        raise ValueError(f"MCP_RUNTIME has invalid value '{runtime}' (expected python or rust)")
    return runtime


def build_server_command(
    spec: Dict[str, Any], manifest: Dict[str, Any], *, root: Path | str | None = None,
    honor_runtime_override: bool = True,
) -> List[str]:
    """Build the foreground command for a Python server or Rust HTTP sidecar."""
    project_root = Path(root) if root is not None else ROOT
    host = os.environ.get("MCP_BIND_HOST") or spec.get("bind_host", "127.0.0.1")
    if runtime_of(spec, honor_override=honor_runtime_override) == "rust":
        binary = project_root / "target" / "release" / "mcp-rust-hub"
        return [
            str(binary), "--module", spec["id"], "--transport", "http",
            "--host", host, "--port", str(spec["port"]),
        ]
    return [
        venv_python(manifest), "-m", "uvicorn", f"{spec['module']}:app",
        "--host", host, "--port", str(spec["port"]), "--log-level", "info",
    ]


def start_server(spec: Dict[str, Any], manifest: Dict[str, Any]) -> bool:
    """Start one server, verify it became healthy. Returns True on success."""
    sid, port = spec["id"], spec["port"]
    try:
        runtime = runtime_of(spec)
        cmd = build_server_command(spec, manifest)
    except (KeyError, ValueError) as exc:
        print(red(f"  ✗ {sid}: invalid runtime configuration: {exc}"))
        return False

    # 0) dependencies up?
    for dep in spec.get("depends_on", []):
        dep_spec = next((s for s in manifest["servers"] if s["id"] == dep), None)
        if dep_spec and not probe_health(dep_spec)["reachable"]:
            print(red(f"  ✗ {sid}: dependency '{dep}' is not healthy — start it first"))
            return False

    # 1) already running?
    existing = read_pid(spec)
    if existing:
        health = probe_health(spec)
        if health["reachable"]:
            print(yellow(f"  • {sid}: already running (pid {existing}, port {port})"))
            return True
        print(red(f"  ✗ {sid}: pid {existing} is alive but /health is not answering"))
        return False

    # 2) port free?  ← this is the check that was missing before
    if port_is_open(port):
        print(red(f"  ✗ {sid}: port {port} is already in use"))
        print(f"      owner: {port_owner(port)}")
        print("      resolve with: python3 scripts/ops/mcp_servers.py status")
        return False

    # 3) spawn detached
    log_path = ROOT / spec["log"]
    log_path.parent.mkdir(parents=True, exist_ok=True)

    with open(log_path, "a", encoding="utf-8") as log_file:
        log_file.write(f"\n===== start {time.strftime('%Y-%m-%d %H:%M:%S')} =====\n")
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(ROOT),
                stdout=log_file,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
                env={**os.environ, "PYTHONPATH": str(ROOT), "PYTHONUNBUFFERED": "1"},
            )
        except OSError as exc:
            print(red(f"  ✗ {sid}: could not launch {runtime} runtime: {exc}"))
            return False

    write_pid(spec, proc.pid)

    # 4) wait for /health and verify the tool count
    timeout = float(spec.get("health_timeout_seconds",
                             manifest.get("health_timeout_seconds", 25)))
    interval = float(manifest.get("health_poll_interval_seconds", 0.5))
    deadline = time.time() + timeout
    health: Dict[str, Any] = {"reachable": False}

    while time.time() < deadline:
        if proc.poll() is not None:
            print(red(f"  ✗ {sid}: process exited with code {proc.returncode} during startup"))
            print(f"      log: {spec['log']}")
            clear_pid(spec)
            return False
        health = probe_health(spec)
        if health["reachable"]:
            break
        time.sleep(interval)

    if not health["reachable"]:
        print(red(f"  ✗ {sid}: no /health response within {timeout:.0f}s (pid {proc.pid} left running)"))
        print(f"      log: {spec['log']}")
        return False

    # 5) tool-count assertion — catches registry leaks / partial loads
    if runtime == "rust" and (
        health.get("tools_match") is not True or health.get("readiness") is not True
    ):
        print(red(
            f"  ✗ {sid}: Rust health gate failed "
            f"(tools_match={health.get('tools_match')}, readiness={health.get('readiness')})"
        ))
        stop_server(spec)
        return False

    if health.get("tools_match") is False:
        print(yellow(
            f"  ! {sid}: started on {port} but exposes {health['tools_available']} tools "
            f"(manifest expects {health['expected_tools']})"
        ))
    else:
        print(green(f"  ✓ {sid}: up on {port} (pid {proc.pid}, {health['tools_available']} tools)"))

    return True


def stop_server(spec: Dict[str, Any]) -> bool:
    """Stop one server gracefully, escalating to SIGKILL. Returns True if stopped."""
    sid, port = spec["id"], spec["port"]
    pid = read_pid(spec)

    if not pid:
        # maybe orphaned (started by hand) — look for a listener and report it
        if port_is_open(port):
            print(yellow(f"  ! {sid}: no pidfile, but port {port} is occupied"))
            print(f"      owner: {port_owner(port)}")
            print("      not killing it automatically (may belong to another service)")
            return False
        print(f"  • {sid}: not running")
        return True

    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        clear_pid(spec)
        print(f"  • {sid}: process already gone")
        return True

    deadline = time.time() + 10
    while time.time() < deadline:
        if not pid_alive(pid):
            break
        time.sleep(0.2)

    if pid_alive(pid):
        print(yellow(f"  ! {sid}: did not exit after SIGTERM, sending SIGKILL"))
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        time.sleep(0.5)

    clear_pid(spec)
    print(green(f"  ✓ {sid}: stopped (pid {pid})"))
    return True


# ── reporting ───────────────────────────────────────────────────────────────
def collect_status(manifest: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Status of every server: process, port and health."""
    rows = []
    for spec in specs_by_start_order(manifest):
        pid = read_pid(spec, cleanup_stale=False)
        listening = port_is_open(spec["port"])
        health = probe_health(spec) if listening else {"reachable": False}
        rows.append({
            "id": spec["id"],
            "port": spec["port"],
            "pid": pid,
            "listening": listening,
            "healthy": bool(health.get("reachable")),
            "readiness": health.get("readiness"),
            "tools": health.get("tools_available"),
            "expected_tools": spec.get("expected_tools"),
            "tools_match": health.get("tools_match"),
            "status": health.get("status"),
        })
    return rows


def _cell(text: str, width: int, color=None) -> str:
    """Pad teks polos lalu warnai, agar escape ANSI tidak merusak perataan."""
    padded = f"{text:<{width}}"
    return color(padded) if color else padded


def _readiness_label(readiness: Optional[bool]) -> str:
    """Label readiness (sudah dipad) tanpa menyamakan 'tidak diketahui' dengan siap."""
    if readiness is True:
        return _cell("ready", 11, green)
    if readiness is False:
        return _cell("not-ready", 11, red)
    return _cell("n/a", 11, yellow)


def cmd_status(manifest: Dict[str, Any]) -> int:
    rows = collect_status(manifest)
    print(blue("Modular MCP Server Status"))
    print(
        f"{'SERVER':<16}{'PORT':<7}{'PID':<9}{'LISTEN':<8}{'HEALTH':<15}"
        f"{'READY':<11}{'TOOLS':<10}"
    )
    print("-" * 73)

    problems = 0
    for r in rows:
        if r["healthy"] and r["tools_match"] is not False and r["readiness"] is not False:
            state, marker, color = "ok", "✓", green
        elif r["healthy"] and r["readiness"] is False:
            state, marker, color = "not-ready", "!", red
            problems += 1
        elif r["healthy"]:
            state, marker, color = "tool-mismatch", "!", yellow
            problems += 1
        elif r["listening"]:
            state, marker, color = "no-health", "!", yellow
            problems += 1
        elif r["pid"]:
            state, marker, color = "dead-pid", "✗", red
            problems += 1
        else:
            state, marker, color = "down", "•", None

        tools = f"{r['tools']}/{r['expected_tools']}" if r["tools"] is not None else "-"
        print(
            f"{marker} {_cell(r['id'], 14)}{_cell(str(r['port']), 7)}"
            f"{_cell(str(r['pid'] or '-'), 9)}{_cell(str(r['listening']), 8)}"
            f"{_cell(state, 15, color)}{_readiness_label(r['readiness'])}"
            f"{_cell(tools, 10)}"
        )

    healthy = sum(1 for r in rows if r["healthy"])
    ready = sum(1 for r in rows if r["readiness"] is True)
    not_ready = sum(1 for r in rows if r["readiness"] is False)
    print("-" * 73)
    summary = f"{healthy}/{len(rows)} healthy, {ready}/{len(rows)} ready"
    print(green(summary) if healthy == len(rows) and not not_ready else yellow(summary))
    if problems:
        print(red(f"{problems} server(s) need attention"))
    return 0 if healthy == len(rows) and not not_ready else 1


def cmd_health(manifest: Dict[str, Any]) -> int:
    """Machine-readable health summary (suitable for CI)."""
    rows = collect_status(manifest)
    payload = {
        "total": len(rows),
        "healthy": sum(1 for r in rows if r["healthy"]),
        "ready": sum(1 for r in rows if r["readiness"] is True),
        "not_ready": [r["id"] for r in rows if r["readiness"] is False],
        "readiness_unknown": [
            r["id"] for r in rows if r["healthy"] and r["readiness"] is None
        ],
        "tool_mismatches": [r["id"] for r in rows if r["tools_match"] is False],
        "servers": rows,
    }
    print(json.dumps(payload, indent=2))
    failed = payload["healthy"] != payload["total"] or bool(payload["not_ready"])
    return 1 if failed else 0


def cmd_logs(manifest: Dict[str, Any], sid: str, lines: int) -> int:
    spec = next((s for s in manifest["servers"] if s["id"] == sid), None)
    if not spec:
        print(red(f"unknown server id: {sid}"))
        return 2
    path = ROOT / spec["log"]
    if not path.is_file():
        print(yellow(f"no log yet for {sid} at {spec['log']}"))
        return 1
    content = path.read_text(encoding="utf-8", errors="replace").splitlines()
    for line in content[-lines:]:
        print(line)
    return 0


def cmd_list(manifest: Dict[str, Any]) -> int:
    print(blue("Configured modular servers"))
    for spec in specs_by_start_order(manifest):
        deps = ", ".join(spec.get("depends_on") or []) or "-"
        print(
            f"  {spec['id']:<13} {spec['service']:<26} port {spec['port']:<5} "
            f"runtime {runtime_of(spec):<7} tools {spec.get('expected_tools'):<3} depends_on {deps}"
        )
    return 0


# ── CLI ─────────────────────────────────────────────────────────────────────
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mcp_servers.py",
        description="Start/stop/status the modular MCP servers with real health verification.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    for name, help_text in (
        ("start", "Start servers (dependency order) and verify /health"),
        ("stop", "Stop servers gracefully"),
        ("restart", "Stop then start servers"),
    ):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("ids", nargs="*", help="server ids (default: all)")

    sub.add_parser("status", help="Process/port/health table")
    sub.add_parser("health", help="Machine-readable health JSON (nonzero exit if unhealthy)")
    sub.add_parser("list", help="List configured servers")

    logs = sub.add_parser("logs", help="Tail a server log")
    logs.add_argument("id", help="server id")
    logs.add_argument("-n", "--lines", type=int, default=40, help="lines to show (default 40)")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    manifest = load_manifest()
    command = args.command

    if command == "list":
        return cmd_list(manifest)

    if command == "status":
        return cmd_status(manifest)

    if command == "health":
        return cmd_health(manifest)

    if command == "logs":
        return cmd_logs(manifest, args.id, args.lines)

    if command == "start":
        targets = select(manifest, args.ids)
        print(blue(f"Starting {len(targets)} server(s)"))
        results = [start_server(spec, manifest) for spec in targets]
        failed = [spec["id"] for spec, ok in zip(targets, results) if not ok]
        if failed:
            print(red(f"FAILED: {', '.join(failed)}"))
            return 1
        print(green(f"All {len(targets)} server(s) healthy"))
        return 0

    if command == "stop":
        targets = select(manifest, args.ids)
        print(blue(f"Stopping {len(targets)} server(s)"))
        # reverse start order so dependents stop first
        ordered = list(reversed(targets))
        results = [stop_server(spec) for spec in ordered]
        failed = [spec["id"] for spec, ok in zip(ordered, results) if not ok]
        if failed:
            print(red(f"NOT STOPPED: {', '.join(failed)}"))
            return 1
        return 0

    if command == "restart":
        targets = select(manifest, args.ids)
        print(blue(f"Restarting {len(targets)} server(s)"))
        for spec in reversed(targets):
            stop_server(spec)
        results = [start_server(spec, manifest) for spec in targets]
        failed = [spec["id"] for spec, ok in zip(targets, results) if not ok]
        if failed:
            print(red(f"FAILED: {', '.join(failed)}"))
            return 1
        print(green(f"All {len(targets)} server(s) healthy"))
        return 0

    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())



