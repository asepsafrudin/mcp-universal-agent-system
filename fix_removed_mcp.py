import sys
file_path = "services/ai-orchestrator/mcp_tools.py"
with open(file_path, "r") as f:
    content = f.read()

# Replace ***REMOVED*** with """ if it's not inside another string
content = content.replace('"""***REMOVED***', '"""')
content = content.replace('***REMOVED***"""', '"""')
content = content.replace('""""""', '"""')
content = content.replace('***REMOVED***', '"""')

with open(file_path, "w") as f:
    f.write(content)
print("Done fixing docstrings.")
