"""Compatibility shim — logika kanonik dipindah ke ``shared/knowledge_namespace.py``."""
from __future__ import annotations

import sys

from shared import knowledge_namespace as _impl

sys.modules[__name__] = _impl
