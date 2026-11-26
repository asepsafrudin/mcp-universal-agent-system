"""Isolasi sys.path dan sys.modules agar pytest lintas paket tidak bentrok pada modul top-level."""

from __future__ import annotations

import sys
from pathlib import Path

SRC_DIR = str(Path(__file__).resolve().parents[1] / "src")
_LOCAL_MODULES = (
    "config",
    "ledger",
    "midtrans",
    "packages",
    "server",
)


def _activate_satria_billing_src() -> None:
    if SRC_DIR in sys.path:
        sys.path.remove(SRC_DIR)
    sys.path.insert(0, SRC_DIR)
    for mod_name in _LOCAL_MODULES:
        mod = sys.modules.get(mod_name)
        mod_file = getattr(mod, "__file__", "") or ""
        if mod is not None and SRC_DIR not in mod_file:
            sys.modules.pop(mod_name, None)


def pytest_collectstart(collector) -> None:  # noqa: ARG001
    _activate_satria_billing_src()


def pytest_runtest_setup(item) -> None:  # noqa: ARG001
    _activate_satria_billing_src()
