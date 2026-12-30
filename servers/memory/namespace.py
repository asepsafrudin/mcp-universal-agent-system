"""Compatibility shim — logika kanonik dipindah ke ``shared/memory_namespace.py``."""
from __future__ import annotations

import sys

from shared import memory_namespace as _impl

sys.modules[__name__] = _impl
