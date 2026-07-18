import re

files = [
    'services/ai-orchestrator/mcp_tools.py',
    'services/ai-orchestrator/graph.py',
    'services/telegram-bot/services/knowledge_service.py'
]

for path in files:
    with open(path, 'r') as f:
        content = f.read()

    # Remove ONLY standalone lines that contain only """
    # This avoids corrupting strings or code
    lines = content.split('\n')
    cleaned = []
    for line in lines:
        stripped = line.strip()
        if stripped == '"""':
            continue
        cleaned.append(line)
    content = '\n'.join(cleaned)

    # Now fix cases where removing markers left broken docstrings:
    # Pattern: def foo(...):"""..."""  -> should be def foo(...):\n    """..."""
    # Use a simple approach: add newline after colon if triple quote follows immediately
    content = content.replace('):"""', '):\n    """')
    content = content.replace('):\n\n"""', '):\n    """')

    with open(path, 'w') as f:
        f.write(content)
    print(f'Fixed {path}')

print('Done')