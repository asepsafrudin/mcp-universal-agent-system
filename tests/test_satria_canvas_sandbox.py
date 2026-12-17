"""Pengujian konfigurasi & keamanan services/satria-canvas-sandbox."""

from __future__ import annotations

import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
SANDBOX_DIR = ROOT / "services" / "satria-canvas-sandbox"


def test_port_8113_registered_in_port_registry() -> None:
    registry = json.loads((ROOT / "config" / "port-registry.json").read_text(encoding="utf-8"))
    allocs = [a for a in registry.get("allocations", []) if a.get("port") == 8113]
    assert len(allocs) == 1
    assert allocs[0]["service"] == "satria-canvas-sandbox"


def test_vite_config_binds_loopback_8113() -> None:
    vite_cfg = (SANDBOX_DIR / "vite.config.js").read_text(encoding="utf-8")
    assert 'host: "127.0.0.1"' in vite_cfg
    assert "port: 8113" in vite_cfg


def test_index_html_has_bridge_and_no_cdn() -> None:
    html = (SANDBOX_DIR / "index.html").read_text(encoding="utf-8")
    assert "sandbox-runtime-error" in html
    assert 'window.addEventListener("message"' in html
    assert 'src="/src/main.tsx"' in html
    for forbidden in ("cdnjs.cloudflare.com", "cdn.jsdelivr.net", "unpkg.com", "cdn.tailwindcss.com"):
        assert forbidden not in html


def test_dist_build_exists() -> None:
    assert (SANDBOX_DIR / "dist" / "index.html").is_file()
