"""
Bridge to convert MCP Unified tools into LangChain tools.
"""
import sys
import asyncio
import inspect
from typing import List, Any
from langchain_core.tools import StructuredTool, ToolException
from pydantic import create_model
from functools import lru_cache

mcp_unified_path = "/home/aseps/MCP/core/mcp-unified"
if mcp_unified_path not in sys.path:
    sys.path.insert(0, mcp_unified_path)

try:
    from execution.registry import registry
except ImportError:
    registry = None
    print("[MCP Bridge] Warning: Could not import registry from mcp-unified")

def _create_safe_args_schema(func: Any, model_name: str):
    """Creates a Pydantic model with primitive types to avoid JSON Schema generation errors."""
    sig = inspect.signature(func)
    fields = {}
    for param_name, param in sig.parameters.items():
        if param_name in ("self", "args", "kwargs"):
            continue
            
        field_type = str
        if param.annotation != inspect.Parameter.empty:
            if param.annotation == str: field_type = str
            elif param.annotation == int: field_type = int
            elif param.annotation == float: field_type = float
            elif param.annotation == bool: field_type = bool
            elif param.annotation == list: field_type = list
            elif param.annotation == dict: field_type = dict
            else: field_type = Any
            
        if param.default == inspect.Parameter.empty:
            fields[param_name] = (field_type, ...)
        else:
            fields[param_name] = (field_type, param.default)
            
    return create_model(model_name, **fields)

@lru_cache(maxsize=1)
def get_dynamic_mcp_tools() -> List[StructuredTool]:
    """Mengambil semua tools dari MCP Unified Registry, disaring agar tidak lebih dari 128 tools limit LLM."""
    if not registry:
        return []
        
    mcp_tools = []
    registered_tools = registry.list_tools()
    
    # Gunakan Whitelist (Hanya izinkan kategori tertentu) untuk menghemat limit & konteks
    ALLOWED_PREFIXES = [
        # Database SQL Tools
        "query_db", "list_tables", "describe_table", "count_rows",
        
        # RAG / Knowledge Base Tools
        "knowledge_", 
        
        # Filesystem & Shell (Produktivitas & Temp Scripts)
        "read_file", "write_file", "create_text_file", "list_dir", 
        "execute_shell_command", "run_shell",
        
        # Scheduler / Automations
        "scheduler_",
        
        # LTM (Memory System)
        "memory_"
    ]
    
    for t in registered_tools:
        tool_name = t["name"]
        
        # Cek apakah tool masuk dalam daftar whitelist
        if not any(tool_name.startswith(p) for p in ALLOWED_PREFIXES):
            continue
            
        tool_desc = t.get("description", "MCP Tool")
        
        tool_func = registry.get_tool(tool_name)
        if tool_func:
            try:
                def create_sync_wrapper(name=tool_name):
                    def sync_wrapper(*args, **kwargs) -> Any:
                        try:
                            loop = asyncio.get_event_loop()
                            if loop.is_running():
                                import threading
                                result = [None]
                                err = [None]
                                def run_in_thread():
                                    new_loop = asyncio.new_event_loop()
                                    asyncio.set_event_loop(new_loop)
                                    try:
                                        result[0] = new_loop.run_until_complete(registry.execute(name, kwargs))
                                    except Exception as e:
                                        err[0] = e
                                    finally:
                                        new_loop.close()
                                t_thread = threading.Thread(target=run_in_thread)
                                t_thread.start()
                                t_thread.join()
                                if err[0]:
                                    raise err[0]
                                return result[0]
                            else:
                                return loop.run_until_complete(registry.execute(name, kwargs))
                        except RuntimeError:
                            loop = asyncio.new_event_loop()
                            asyncio.set_event_loop(loop)
                            return loop.run_until_complete(registry.execute(name, kwargs))
                        except Exception as e:
                            raise ToolException(f"Error calling MCP tool '{name}': {e}")
                    return sync_wrapper

                safe_schema = _create_safe_args_schema(tool_func, f"{tool_name}_schema")

                langchain_tool = StructuredTool(
                    name=tool_name,
                    description=tool_desc,
                    func=create_sync_wrapper(tool_name),
                    args_schema=safe_schema,
                    handle_tool_error=True
                )
                
                async def patched_arun(name=tool_name, **kwargs):
                    return await registry.execute(name, kwargs)
                langchain_tool._arun = patched_arun
                
                mcp_tools.append(langchain_tool)
            except Exception as e:
                print(f"[MCP Bridge] Gagal membungkus tool '{tool_name}': {e}")
                
    return mcp_tools
