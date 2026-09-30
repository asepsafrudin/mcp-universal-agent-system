"""
Pytest bootstrap for the Orchestrator Server tests.

pytest's default (prepend) import mode puts the *test* directory on sys.path.
Because `servers/` is a namespace package with no `__init__.py`, that would not
expose `servers.*` to the tests. This conftest makes the repository root
importable — scoped to this directory only, so no other test suite is affected.
"""
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
