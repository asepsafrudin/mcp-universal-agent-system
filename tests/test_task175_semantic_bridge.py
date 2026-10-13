"""
Tests for TASK-175 (175-C semantic bridge + 175-E kerapian semantic_tools.py).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core" / "mcp-unified"))

SEMANTIC_SRC = Path("/home/aseps/MCP/core/mcp-unified/tools/code/semantic_tools.py")


class _FakeExecRegistry:
    def __init__(self):
        self._tools = {}

    def register(self, func, name=None, description_short=None, category=None):
        self._tools[name or func.__name__] = func
        return func

    def get_tool(self, name):
        return self._tools.get(name)


# ---------- 175-C: bridge coverage ----------
def test_semantic_bridge_registers_core_tools():
    from tools.code.semantic_bridge import register_semantic_tools

    reg = _FakeExecRegistry()
    n = register_semantic_tools(reg)
    assert n >= 3
    for name in ("semantic_analyze_file", "get_code_context", "find_references"):
        assert reg.get_tool(name) is not None


def test_semantic_bridge_idempotent():
    from tools.code.semantic_bridge import register_semantic_tools

    reg = _FakeExecRegistry()
    register_semantic_tools(reg)
    assert register_semantic_tools(reg) == 0  # sudah terdaftar -> skip


# ---------- 175-E: kerapian semantic_tools.py ----------
def test_semantic_tools_no_env_name_anomaly():
    src = SEMANTIC_SRC.read_text(encoding="utf-8")
    assert 'os.getenv("NAME"' not in src
    assert 'os.getenv("CI"' not in src


def test_semantic_tools_docstring_first():
    src = SEMANTIC_SRC.read_text(encoding="utf-8")
    assert src.lstrip().startswith('"""')  # module docstring di awal berkas
