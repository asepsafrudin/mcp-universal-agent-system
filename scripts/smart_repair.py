#!/usr/bin/env python3
import os
import sys
import ast
from pathlib import Path
import itertools
import re

REPO_ROOT = Path("/home/aseps/MCP")
    """EMOVED***"
INTENTIONAL = ("REMOVED_SECRET", "REMOVED_DB_URL", "REMOVED_TOKEN")
Q3 = '"""'

def iter_py_files():
    for p in sorted(REPO_ROOT.rglob("*.py")):
        if any(part in {".git", ".venv", "venv", "node_modules", "__pycache__", ".serena", ".pytest_cache", "brain"} for part in p.parts):
            continue
        yield p

def get_combinations(lines):
    token_indices = []
    base_lines = list(lines)
    for i, line in enumerate(lines):
        if TOKEN not in line: continue
        if any(k in line for k in INTENTIONAL): continue
        stripped = line.strip()
        indent = line[:len(line) - len(line.lstrip())]
        after = stripped[len(TOKEN):].strip() if stripped.startswith(TOKEN) else None
        
        if after and after.endswith(Q3) and after != Q3:
            base_lines[i] = f"{indent}{Q3}{after}"
        elif after and after and after[0] in "),":
            base_lines[i] = f"{indent}{Q3}{after}"
        elif stripped == TOKEN:
            token_indices.append(i)
        else:
            if stripped.startswith(TOKEN):
                after = stripped[len(TOKEN):]
                if after.endswith(Q3):
                    base_lines[i] = f"{indent}{Q3}{after}"
                    continue
            token_indices.append(i)
            
    return base_lines, token_indices

def check_syntax(src):
    try:
        compile(src, "<string>", "exec")
        return True
    except SyntaxError:
        return False

def solve_file(path):
    src = path.read_text(encoding="utf-8", errors="replace")
    if TOKEN not in src:
        return False
        
    lines = src.splitlines()
    base_lines, token_indices = get_combinations(lines)
    
    if not token_indices:
        new_src = "\n".join(base_lines) + ("\n" if src.endswith("\n") else "")
        if new_src != src and check_syntax(new_src):
            path.write_text(new_src, encoding="utf-8")
            print(f"Fixed (direct): {path.relative_to(REPO_ROOT)}")
            return True
        return False

    if len(token_indices) > 20:
        print(f"Skipping {path.relative_to(REPO_ROOT)}: too many tokens ({len(token_indices)})")
        return False
        
    # We need to guess the indentation for each standalone token.
    # It might be 0, or it might be the indentation of the NEXT line minus 4 for `try:`,
    # or the same as the NEXT line for `"""`.
    
    # Let's collect possible lines for each token index
    token_options = []
    for idx in token_indices:
        line = base_lines[idx]
        stripped = line.strip()
        
        # Find next non-empty line indentation
        next_indent = 0
        for nxt in range(idx + 1, len(base_lines)):
            if base_lines[nxt].strip() and not base_lines[nxt].strip().startswith(TOKEN):
                next_indent = len(base_lines[nxt]) - len(base_lines[nxt].lstrip())
                break
                
        # Find prev non-empty line indentation
        prev_indent = 0
        for prv in range(idx - 1, -1, -1):
            if base_lines[prv].strip() and not base_lines[prv].strip().startswith(TOKEN):
                prev_indent = len(base_lines[prv]) - len(base_lines[prv].lstrip())
                break
                
        options_for_this_token = []
        if stripped == TOKEN:
            # Option 1: original indent + Q3
            orig_indent = line[:len(line) - len(line.lstrip())]
            options_for_this_token.append(f"{orig_indent}{Q3}")
            # Option 2: prev_indent + 4 spaces + Q3
            options_for_this_token.append(f"{' ' * (prev_indent + 4)}{Q3}")
            # Option 3: next_indent + Q3
            options_for_this_token.append(f"{' ' * next_indent}{Q3}")
            
            options_for_this_token.append(f"{orig_indent}try:")
            options_for_this_token.append(f"{' ' * prev_indent}try:")
            if next_indent >= 4:
                options_for_this_token.append(f"{' ' * (next_indent - 4)}try:")
                
            # Add Args: and Returns:
            options_for_this_token.append(f"{orig_indent}Args:")
            options_for_this_token.append(f"{' ' * prev_indent}Args:")
            options_for_this_token.append(f"{orig_indent}Returns:")
            options_for_this_token.append(f"{' ' * prev_indent}Returns:")
        else:
            # Not standalone, just replace TOKEN with Q3 and try:
            orig_indent = line[:len(line) - len(line.lstrip())]
            if stripped.startswith(TOKEN):
                after = stripped[len(TOKEN):]
                options_for_this_token.append(f"{orig_indent}{Q3}{after}")
                options_for_this_token.append(f"{orig_indent}try:{after}")
            else:
                options_for_this_token.append(f"{orig_indent}{stripped.replace(TOKEN, Q3)}")
                options_for_this_token.append(f"{orig_indent}{stripped.replace(TOKEN, 'try:')}")
                
        # deduplicate
        token_options.append(list(set(options_for_this_token)))
        
    for combo in itertools.product(*token_options):
        test_lines = list(base_lines)
        for idx, choice in zip(token_indices, combo):
            test_lines[idx] = choice
            
        new_src = "\n".join(test_lines) + ("\n" if src.endswith("\n") else "")
        if check_syntax(new_src):
            path.write_text(new_src, encoding="utf-8")
            print(f"Fixed (bruteforce): {path.relative_to(REPO_ROOT)}")
            return True
            
    print(f"Failed to find valid combination for {path.relative_to(REPO_ROOT)}")
    return False

def main():
    fixed_count = 0
    for p in iter_py_files():
        if solve_file(p):
            fixed_count += 1
    print(f"Total files fixed: {fixed_count}")

if __name__ == "__main__":
    main()
