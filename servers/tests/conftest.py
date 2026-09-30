"""
Pytest bootstrap for the repository-wide modular server tests.

Adds the repository root to sys.path so `servers.*` and `scripts/*.py` are
importable even though `servers/` is a namespace package with no __init__.py.
"""
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
