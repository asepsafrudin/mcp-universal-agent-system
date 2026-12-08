"""Guard hardening Redis (TASK-351 P3): eksposur jaringan, AUTH, dan persistensi.

Konteks: audit 2026-12-08 menemukan bahwa `redis-server 0.0.0.0:6379` pada `ps` **bukan**
Redis host yang terbuka, melainkan container Docker `mcp-redis` yang di-publish
**loopback-only** (`127.0.0.1:6379->6379/tcp`). Bind `0.0.0.0` di dalam container wajib
agar port-mapping berfungsi.

Tes ini membaca `deployments/services/database/compose.yaml` (submodule) secara statis dan
memastikan properti keamanannya tidak meluruh: publish tidak boleh `0.0.0.0`/tanpa host,
password tidak boleh literal, AUTH wajib lewat env, dan persistensi harus aktif.
"""

from __future__ import annotations

from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

REPO_ROOT = Path(__file__).resolve().parents[1]
COMPOSE = REPO_ROOT / "deployments" / "services" / "database" / "compose.yaml"
REGISTRY = REPO_ROOT / "config" / "port-registry.json"

pytestmark = pytest.mark.skipif(
    not COMPOSE.is_file(), reason="submodule deployments tidak ada di checkout ini"
)


def _redis_service() -> dict:
    data = yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))
    return data["services"]["redis"]


# ── Eksposur jaringan ───────────────────────────────────────────────────
def test_redis_publish_is_loopback_only():
    ports = [str(p) for p in _redis_service().get("ports", [])]
    redis_ports = [p for p in ports if p.rstrip("/tcp").endswith(":6379") or p.startswith("6379")]
    assert redis_ports, "blok redis harus mem-publish port 6379"
    for entry in redis_ports:
        assert entry.startswith("127.0.0.1:"), (
            f"publish 6379 wajib loopback-only, ditemukan: {entry}"
        )
        assert not entry.startswith("0.0.0.0:"), f"publish 6379 tidak boleh 0.0.0.0: {entry}"


# ── Kredensial ──────────────────────────────────────────────────────────
def test_redis_password_comes_from_env_not_literal():
    svc = _redis_service()
    env_blob = " ".join(str(item) for item in svc.get("environment", []))
    assert "REDIS_PASSWORD=" in env_blob, "REDIS_PASSWORD wajib dideklarasikan lewat environment"

    command = [str(item) for item in svc.get("command", [])]
    if "--requirepass" in command:
        idx = command.index("--requirepass")
        value = command[idx + 1]
        assert "${REDIS_PASSWORD" in value, (
            "--requirepass wajib memakai interpolasi ${REDIS_PASSWORD}, bukan literal"
        )
    # Tidak boleh ada literal password berbentuk apa pun di argumen command
    joined = " ".join(command)
    assert "MNnG" not in joined, "literal password terdeteksi di command compose"


# ── Persistensi & ketahanan ─────────────────────────────────────────────
def test_redis_persistence_and_restart_policy():
    svc = _redis_service()
    command = [str(item) for item in svc.get("command", [])]
    assert "--appendonly" in command, "AOF wajib aktif agar job queue selamat dari restart"
    assert command[command.index("--appendonly") + 1] == "yes"
    assert svc.get("restart") == "unless-stopped", "restart policy wajib unless-stopped"
    assert svc.get("volumes"), "volume data Redis wajib dipasang (persistensi)"


def test_redis_maxmemory_bounded():
    command = [str(item) for item in _redis_service().get("command", [])]
    assert "--maxmemory" in command, "maxmemory wajib dibatasi agar tidak OOM host"


# ── Registry Tier-1 konsisten ──────────────────────────────────────────
def test_port_registry_documents_loopback_publish():
    import json

    data = json.loads(REGISTRY.read_text(encoding="utf-8"))
    entry = next(item for item in data["allocations"] if item["port"] == 6379)
    desc = entry["description"]
    assert "loopback" in desc.lower(), "deskripsi registry 6379 wajib menyebut publish loopback"
    assert "mcp-redis" in desc, "deskripsi registry 6379 wajib menyebut container mcp-redis"
