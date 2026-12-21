"""Tes drift manifest untuk config/worker-registry.json dan Cargo workspace."""
from __future__ import annotations

import json
from pathlib import Path
import tomllib

ROOT = Path(__file__).resolve().parents[2]
REGISTRY_PATH = ROOT / "config" / "worker-registry.json"
CARGO_TOML_PATH = ROOT / "Cargo.toml"


def test_worker_registry_valid_dan_semua_path_ada() -> None:
    assert REGISTRY_PATH.is_file(), "config/worker-registry.json wajib ada"
    data = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    workers = data.get("workers", [])
    assert workers, "daftar workers tidak boleh kosong"

    seen_ids: set[str] = set()
    for worker in workers:
        wid = worker["id"]
        assert wid not in seen_ids, f"duplikat worker id: {wid}"
        seen_ids.add(wid)

        service_dir = ROOT / worker["service_path"]
        assert service_dir.is_dir(), f"service_path tidak ditemukan: {worker['service_path']}"

        python_client = worker.get("python_client")
        if python_client:
            assert (ROOT / python_client).is_file(), f"python_client tidak ditemukan: {python_client}"

        skill = worker.get("skill")
        if skill:
            skill_file = ROOT / ".agents" / "skills" / skill / "SKILL.md"
            assert skill_file.is_file(), f"skill rujukan tidak ditemukan: {skill_file}"


def test_semua_rust_workspace_members_terdaftar_di_worker_registry() -> None:
    cargo_data = tomllib.loads(CARGO_TOML_PATH.read_text(encoding="utf-8"))
    members = set(cargo_data.get("workspace", {}).get("members", []))
    assert members, "Cargo.toml workspace.members kosong"

    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    registered_paths = {w["service_path"] for w in registry.get("workers", [])}

    missing = sorted(members - registered_paths)
    assert not missing, f"Rust worker di Cargo.toml belum terdaftar di worker-registry.json: {missing}"

