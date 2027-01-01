"""
Consistency tests for the modular server manifest (Phase 9).

config/modular-servers.json is the single source of truth for the process
manager, the systemd units, the compose file and this test suite. These tests
exist so the copies cannot silently drift — the exact class of problem that
caused the audit findings (documentation claiming one thing, code doing another).

All checks are static: no servers are started and no ports are bound.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = ROOT / "config" / "modular-servers.json"
PORT_REGISTRY = ROOT / "config" / "port-registry.json"
UNITS_DIR = ROOT / "infrastructure" / "systemd"
COMPOSE_PATH = ROOT / "deployments" / "modular-mcp" / "docker-compose.yml"

EXPECTED_SERVERS = {
    "core": 8002,
    "memory": 8004,
    "knowledge": 8005,
    "skills": 8006,
    "document": 8007,
    "bridge": 8008,
    "decision": 8009,
    "orchestrator": 8010,
    "office": 8017,
    "ula": 8018,
    "legal": 8019,
    "fs": 8020,
}


@pytest.fixture(scope="module")
def manifest() -> dict:
    assert MANIFEST_PATH.is_file(), f"manifest missing: {MANIFEST_PATH}"
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def servers(manifest) -> list:
    return manifest["servers"]


# --------------------------------------------------------------------------- #
# Manifest structure
# --------------------------------------------------------------------------- #
class TestManifestStructure:
    def test_contains_exactly_the_expected_servers(self, servers):
        assert {s["id"] for s in servers} == set(EXPECTED_SERVERS)

    def test_ports_match_expected_mapping(self, servers):
        actual = {s["id"]: s["port"] for s in servers}
        assert actual == EXPECTED_SERVERS

    def test_ids_and_ports_are_unique(self, servers):
        ids = [s["id"] for s in servers]
        ports = [s["port"] for s in servers]
        assert len(ids) == len(set(ids))
        assert len(ports) == len(set(ports))

    def test_required_fields_present(self, servers):
        for s in servers:
            for field in ("id", "service", "port", "module", "path", "log", "expected_tools"):
                assert field in s, f"{s.get('id')} missing '{field}'"

    def test_ops_mode_valid(self, servers):
        """ops_mode menentukan kanal operasi; nilai tak dikenal harus ditolak."""
        allowed = {"runner", "unit", "container"}
        for s in servers:
            mode = s.get("ops_mode", "runner")
            assert mode in allowed, f"{s['id']} ops_mode tidak dikenal: {mode}"

    def test_log_paths_live_under_logs(self, servers):
        for s in servers:
            assert s["log"].startswith("logs/"), f"{s['id']} log outside logs/: {s['log']}"

    def test_service_names_are_prefixed(self, servers):
        for s in servers:
            assert s["service"].startswith("mcp-"), f"{s['id']} service name not prefixed"


# --------------------------------------------------------------------------- #
# Cross-file consistency
# --------------------------------------------------------------------------- #
class TestPortRegistryConsistency:
    def test_every_manifest_port_is_registered(self, servers):
        allocations = json.loads(PORT_REGISTRY.read_text(encoding="utf-8"))["allocations"]
        registered = {a["port"] for a in allocations}

        missing = {s["id"]: s["port"] for s in servers if s["port"] not in registered}
        assert not missing, f"ports not in config/port-registry.json: {missing}"

    def test_registry_service_names_carry_the_mcp_prefix(self, servers):
        allocations = json.loads(PORT_REGISTRY.read_text(encoding="utf-8"))["allocations"]
        by_port = {a["port"]: a for a in allocations}
        for s in servers:
            entry = by_port.get(s["port"])
            assert entry is not None
            # the registry names these "<prefix>-<id>-server"
            assert entry["service"].endswith(f"{s['id']}-server"), (
                f"registry service for port {s['port']} is '{entry['service']}', "
                f"expected it to end with '{s['id']}-server'"
            )


class TestToolCountConsistency:
    """expected_tools must match the @register_tool decorators actually present."""

    @staticmethod
    def _count_registered(server_path: Path) -> int:
        tools_dir = server_path / "tools"
        if not tools_dir.is_dir():
            return 0
        count = 0
        for path in sorted(tools_dir.glob("*.py")):
            for line in path.read_text(encoding="utf-8").splitlines():
                stripped = line.strip()
                # decorators sit at column 0; skip docstring/comment mentions
                if stripped.startswith("@register_tool") and not stripped.startswith("#"):
                    count += 1
        return count

    def test_expected_tools_matches_decorator_count(self, servers):
        mismatches = {}
        for s in servers:
            actual = self._count_registered(ROOT / s["path"])
            if actual != s["expected_tools"]:
                mismatches[s["id"]] = {"manifest": s["expected_tools"], "code": actual}
        assert not mismatches, f"tool count drift: {mismatches}"


class TestModuleResolution:
    def test_every_module_is_importable_path(self, servers):
        missing = []
        for s in servers:
            module = s["module"]
            spec = importlib.util.find_spec(module)
            if spec is None:
                missing.append(module)
        assert not missing, f"modules not resolvable: {missing}"

    def test_main_module_declares_the_manifest_port(self, servers):
        """Each main.py's __main__ block must use the manifest port."""
        wrong = {}
        for s in servers:
            source = (ROOT / s["path"] / "main.py").read_text(encoding="utf-8")
            expected = f"port={s['port']}"
            if expected not in source:
                wrong[s["id"]] = expected
        assert not wrong, f"main.py __main__ port mismatch: {wrong}"


# --------------------------------------------------------------------------- #
# Dependencies
# --------------------------------------------------------------------------- #
class TestDependencies:
    def test_depends_on_references_exist(self, servers):
        known = {s["id"] for s in servers}
        for s in servers:
            for dep in s.get("depends_on", []):
                assert dep in known, f"{s['id']} depends on unknown '{dep}'"

    def test_no_self_dependency(self, servers):
        for s in servers:
            assert s["id"] not in s.get("depends_on", [])

    def test_start_order_respects_dependencies(self, servers):
        order = {s["id"]: s.get("start_order", 0) for s in servers}
        for s in servers:
            for dep in s.get("depends_on", []):
                assert order[dep] < order[s["id"]], (
                    f"{s['id']} (order {order[s['id']]}) starts before its dependency "
                    f"'{dep}' (order {order[dep]})"
                )

    def test_no_dependency_cycles(self, servers):
        graph = {s["id"]: list(s.get("depends_on", [])) for s in servers}
        visiting, done = set(), set()

        def walk(node: str) -> bool:
            if node in done:
                return True
            if node in visiting:
                return False
            visiting.add(node)
            for nxt in graph.get(node, []):
                if not walk(nxt):
                    return False
            visiting.discard(node)
            done.add(node)
            return True

        for node in graph:
            assert walk(node), f"dependency cycle involving '{node}'"


# --------------------------------------------------------------------------- #
# Systemd units (generated from the manifest)
# --------------------------------------------------------------------------- #
class TestSystemdUnits:
    @staticmethod
    def _unit_servers(servers):
        """Hanya server dengan ops_mode='unit' yang wajib punya berkas unit."""
        return [s for s in servers if s.get("ops_mode", "runner") == "unit"]

    def test_unit_exists_for_every_unit_server(self, servers):
        missing = [
            s["id"] for s in self._unit_servers(servers)
            if not (UNITS_DIR / f"mcp-{s['id']}-server.service").is_file()
        ]
        assert not missing, (
            f"missing systemd units for {missing} — "
            "run: python3 scripts/ops/generate_systemd_units.py"
        )

    def test_non_unit_servers_have_no_stale_unit(self, servers):
        """Server runner/container tidak boleh menyisakan unit hasil generate."""
        salah = [
            s["id"] for s in servers
            if s.get("ops_mode", "runner") != "unit"
            and (UNITS_DIR / f"mcp-{s['id']}-server.service").is_file()
        ]
        assert not salah, (
            f"unit basi untuk server non-unit: {salah} — "
            "jalankan: python3 scripts/ops/generate_systemd_units.py --prune"
        )

    def test_units_run_as_the_workspace_owner(self, servers):
        """Root-owned services caused the 2026-08-04 ownership incident."""
        for s in self._unit_servers(servers):
            text = (UNITS_DIR / f"mcp-{s['id']}-server.service").read_text(encoding="utf-8")
            assert "User=aseps" in text, f"{s['id']} unit does not run as aseps"
            assert "User=root" not in text

    def test_unit_port_and_module_match_manifest(self, servers):
        for s in self._unit_servers(servers):
            text = (UNITS_DIR / f"mcp-{s['id']}-server.service").read_text(encoding="utf-8")
            assert f"--port {s['port']}" in text, f"{s['id']} unit port mismatch"
            if s.get("runtime", "python") == "rust":
                assert "mcp-rust-hub" in text and f"--module {s['id']}" in text, (
                    f"{s['id']} rust unit mismatch"
                )
            else:
                assert s["module"] in text, f"{s['id']} unit module mismatch"

    def test_unit_has_health_gate(self, servers):
        """Without a gate systemd reports 'running' for a server that never bound."""
        for s in self._unit_servers(servers):
            text = (UNITS_DIR / f"mcp-{s['id']}-server.service").read_text(encoding="utf-8")
            assert "ExecStartPost=" in text
            assert "mcp_health_gate.py" in text

    def test_orchestrator_unit_declares_decision_dependency(self, servers):
        orch = next(s for s in servers if s["id"] == "orchestrator")
        if orch.get("ops_mode", "runner") != "unit":
            pytest.skip("orchestrator memakai kanal runner, bukan unit")
        text = (UNITS_DIR / "mcp-orchestrator-server.service").read_text(encoding="utf-8")
        assert "mcp-decision-server.service" in text

    def test_target_includes_every_unit_server(self, servers):
        target = UNITS_DIR / "mcp-modular.target"
        assert target.is_file(), "mcp-modular.target missing"
        text = target.read_text(encoding="utf-8")
        for s in self._unit_servers(servers):
            assert f"mcp-{s['id']}-server.service" in text, f"{s['id']} absent from target"


# --------------------------------------------------------------------------- #
# Compose file
# --------------------------------------------------------------------------- #
@pytest.mark.skipif(
    not COMPOSE_PATH.is_file(),
    reason=(
        "butuh submodule privat `deployments` (modular-mcp/docker-compose.yml); "
        "tidak di-checkout di runner CI — lihat TASK-348 Fase E"
    ),
)
class TestComposeFile:
    def test_compose_file_is_valid_yaml(self):
        assert COMPOSE_PATH.is_file(), f"compose file missing: {COMPOSE_PATH}"
        data = yaml.safe_load(COMPOSE_PATH.read_text(encoding="utf-8"))
        assert "services" in data

    def test_compose_declares_every_server_port(self, servers):
        data = yaml.safe_load(COMPOSE_PATH.read_text(encoding="utf-8"))
        published = set()
        for svc in data["services"].values():
            for mapping in svc.get("ports", []):
                published.add(str(mapping))

        missing = [s["id"] for s in servers if f"{s['port']}:{s['port']}" not in published]
        assert not missing, f"compose missing published ports for: {missing}"

    def test_compose_services_have_healthchecks(self):
        data = yaml.safe_load(COMPOSE_PATH.read_text(encoding="utf-8"))
        missing = [n for n, svc in data["services"].items() if "healthcheck" not in svc]
        assert not missing, f"compose services without healthcheck: {missing}"
