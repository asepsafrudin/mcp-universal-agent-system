import ast
import os
import sys

def measure_docstrings(file_path):
    with open(file_path, "r", encoding="utf-8") as f:
        tree = ast.parse(f.read(), filename=file_path)
        
    functions = []
    
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            # Check if it has @tool decorator
            is_tool = any(
                (isinstance(dec, ast.Name) and dec.id == "tool") or 
                (isinstance(dec, ast.Attribute) and dec.attr == "tool")
                for dec in node.decorator_list
            )
            if is_tool:
                docstring = ast.get_docstring(node) or ""
                functions.append((node.name, len(docstring)))
                
    functions.sort(key=lambda x: x[1], reverse=True)
    return functions

if __name__ == "__main__":
    target_file = "/home/aseps/MCP/services/ai-orchestrator/mcp_tools.py"
    if not os.path.exists(target_file):
        print(f"File not found: {target_file}")
        sys.exit(1)
        
    results = measure_docstrings(target_file)
    
    print(f"Top 15 longest docstrings in {target_file}:")
    for name, length in results[:15]:
        print(f"{name}: {length} characters")
    
    total_length = sum(length for name, length in results)
    print(f"\nTotal tools: {len(results)}")
    print(f"Total docstring length: {total_length} characters")
    print(f"Average docstring length: {total_length / len(results):.2f} characters" if results else 0)
