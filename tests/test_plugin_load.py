import sys
import importlib.util
from pathlib import Path

import pytest
import os

pytestmark = pytest.mark.skipif(
    not (Path(__file__).resolve().parents[1] / "storage").is_dir(),
    reason="butuh artefak storage/ (gitignored; tidak tersedia di runner CI)",
)

# Systemd PYTHONPATH simulation
os.environ["PYTHONPATH"] = ".:/home/aseps/MCP/services/serena/src:/home/aseps/MCP:/home/aseps/MCP/workspace/korespondensi-server:/home/aseps/MCP/core/mcp-unified"

# sys.path mimicking what mcp_server_sse.py does implicitly
sys.path.insert(0, '/home/aseps/MCP/core/mcp-unified')

print("Before loading plugin, is 'services' in sys.modules?", 'services' in sys.modules)
if 'services' in sys.modules:
    print("services path:", sys.modules['services'].__file__ if hasattr(sys.modules['services'], '__file__') else 'No __file__')

print("Is 'skills' in sys.modules?", 'skills' in sys.modules)

plugin_path = Path('/home/aseps/MCP/core/mcp-unified/plugins').resolve()
file_path = Path('/home/aseps/MCP/core/mcp-unified/plugins/tools/correspondence_tools.py')

rel_path = file_path.relative_to(plugin_path)
module_name = ".".join(rel_path.with_suffix("").parts)

# Inject path just like discovery.py does
project_root = "/home/aseps/MCP/core/mcp-unified"
if project_root not in sys.path:
    sys.path.insert(0, project_root)

print("Sys.path:")
for p in sys.path:
    print("  ", p)

try:
    spec = importlib.util.spec_from_file_location(module_name, str(file_path))
    if spec and spec.loader:
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
        print("✅ correspondence_tools loaded successfully")
except Exception as e:
    print(f"❌ FAILED: {e}")
    import traceback
    traceback.print_exc()

print("After loading plugin, is 'services' in sys.modules?", 'services' in sys.modules)
if 'services' in sys.modules:
    print("services path:", sys.modules['services'].__path__ if hasattr(sys.modules['services'], '__path__') else 'No __path__')
