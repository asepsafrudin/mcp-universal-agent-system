"""
Pytest bootstrap for the repository-wide modular server tests.

Adds the repository root to sys.path so `servers.*` and `scripts/*.py` are
importable even though `servers/` is a namespace package with no __init__.py.
"""
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault(
    "MCP_ALLOWED_HOSTS",
    "127.0.0.1,localhost,[::1],::1,testserver",
)

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def pytest_configure(config):
    """Daftarkan marker `live` agar koleksi `pytest servers/` bebas UnknownMarkWarning."""
    config.addinivalue_line(
        "markers",
        "live: tes yang membutuhkan jaringan/API/servis eksternal live",
    )
