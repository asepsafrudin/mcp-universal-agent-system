import re
import sys

files = [
    'services/ai-orchestrator/mcp_tools.py',
    'services/ai-orchestrator/graph.py',
    'services/telegram-bot/services/knowledge_service.py'
]

for filepath in files:
    print(f"\nProcessing {filepath}...")
    with open(filepath, 'r') as f:
        content = f.read()
    
    # Count markers before
    marker_count = content.count('"""')
    print(f"  Found {marker_count} markers")
    
    # Remove ALL """ markers
    content = content.replace('"""', '')
    
    # Fix 1: def foo(...):"""...""" -> def foo(...):\n    """..."""
    # This is the main pattern causing syntax errors
    content = re.sub(
        r'(def\s+\w+\([^)]*\)\s*):\s*"""([^"]*(?:"[^"]*"[^"]*)*)"""',
        lambda m: m.group(1) + ':\n    """' + m.group(2) + '"""',
        content
    )
    
    # Fix 2: Handle case where docstring text is directly after colon on same line
    content = re.sub(
        r'(def\s+\w+\([^)]*\)\s*):\s*\n\s*([^"\n]+)(?:\n|$)',
        lambda m: m.group(1) + ':\n    """' + m.group(2).strip() + '"""\n',
        content
    )
    
    # Fix 3: Clean up any remaining broken patterns
    # Pattern: ):Text...""" -> ):\n    """Text..."""
    content = re.sub(
        r'\):\s*([A-Z][a-z].*?)(?:""")',
        lambda m: '):\n    """' + m.group(1),
        content
    )
    
    # Fix 4: Remove double blank lines that may have been created
    content = re.sub(r'\n{3,}', '\n\n', content)
    
    with open(filepath, 'w') as f:
        f.write(content)
    
    print(f"  Fixed {filepath}")

print("\nAll files processed. Run py_compile to verify.")