#!/usr/bin/env python3
"""
deterministic_repair.py — TASK-104
==================================
"""
"""

from __future__ import annotations
import os
import sys
import argparse
import re
from pathlib import Path

"""
Q3 = '"""'
INTENTIONAL = ("REMOVED_SECRET", "REMOVED_DB_URL", "REMOVED_TOKEN")

def walk_fast(root: Path):
    skip_dirs = {".git", ".venv", "venv", "node_modules", "__pycache__", "brain", ".pytest_cache", ".serena"}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        for f in filenames:
            if f.endswith(".py") and "repair_removed_docstrings" not in f and "brute_force_repair" not in f and "deterministic_repair" not in f:
                yield Path(dirpath) / f

def get_indent(line: str) -> int:
    return len(line) - len(line.lstrip())

def make_indent(n: int) -> str:
    return " " * n

def solve_file_deterministic(path: Path) -> str | None:
    src = path.read_text(encoding="utf-8", errors="replace")
    if TOKEN not in src:
        return None
        
    lines = src.splitlines()
    out_lines = list(lines)
    
    # Let's find all function/class boundaries
    # We want to identify the indentation level of def and class
    # and locate all standalone TOKEN lines in the file.
    scopes = [] # list of (idx, type, indent, name)
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if (stripped.startswith("def ") or stripped.startswith("class ")) and stripped.endswith(":"):
            scopes.append((idx, "scope", get_indent(line), stripped))
            
    # Add an end of file scope
    scopes.append((len(lines), "eof", 0, ""))
    
    # For each scope, analyze the standalone TOKEN lines within it
    for s_idx in range(len(scopes) - 1):
        start_line, _, scope_indent, _ = scopes[s_idx]
        end_line, _, _, _ = scopes[s_idx + 1]
        
        # Find all standalone TOKEN lines within this scope
        tokens_in_scope = []
        for idx in range(start_line + 1, end_line):
            if lines[idx].strip() == TOKEN:
                tokens_in_scope.append(idx)
                
        if not tokens_in_scope:
            continue
            
        # Classify the tokens in the scope
        # Usually, a function has a docstring at the beginning.
        # If the first token is near the start of the scope:
        first_token_idx = tokens_in_scope[0]
        # Check if there is any code before the first token
        has_code_before = False
        for idx in range(start_line + 1, first_token_idx):
            if lines[idx].strip() and not lines[idx].strip().startswith("#"):
                has_code_before = True
                break
                
        # If no code before the first token, it opens the docstring!
        has_docstring = not has_code_before
        
        docstring_tokens = []
        try_tokens = []
        
        if has_docstring:
            # The docstring ends at the last token before any code, or the last token in the scope
            # Let's find the closing token.
            # We look for the last token that is followed by lines of docstring text
            # and eventually followed by code.
            closing_idx = -1
            for t_idx in reversed(tokens_in_scope):
                # Check if followed by code in the scope
                has_code_after = False
                for idx in range(t_idx + 1, end_line):
                    stripped_after = lines[idx].strip()
                    if stripped_after and not stripped_after.startswith("#"):
                        # If the line is an except/finally block, it matches a try, not a docstring close
                        if stripped_after.startswith(("except:", "except ", "finally:", "finally ")):
                            continue
                        has_code_after = True
                        break
                if has_code_after:
                    closing_idx = t_idx
                    break
            
            if closing_idx != -1:
                # All tokens from first_token_idx to closing_idx are part of the docstring!
                docstring_tokens = [t for t in tokens_in_scope if t <= closing_idx]
                try_tokens = [t for t in tokens_in_scope if t > closing_idx]
            else:
                # No code after, the whole scope is docstring or try
                docstring_tokens = tokens_in_scope
        else:
            try_tokens = tokens_in_scope
            
        # Process docstring tokens
        if docstring_tokens:
            open_t = docstring_tokens[0]
            close_t = docstring_tokens[-1]
            
            # Opening token: """ at scope_indent + 4
            out_lines[open_t] = f"{make_indent(scope_indent + 4)}{Q3}"
            
            # Closing token: """ at scope_indent + 4
            if len(docstring_tokens) > 1:
                out_lines[close_t] = f"{make_indent(scope_indent + 4)}{Q3}"
                
            # Middle tokens: Args: or Returns:
            for t_idx in docstring_tokens[1:-1]:
                # Find indentation of the next non-empty line
                next_non_empty = t_idx + 1
                while next_non_empty < len(lines) and not lines[next_non_empty].strip():
                    next_non_empty += 1
                next_indent = get_indent(lines[next_non_empty]) if next_non_empty < len(lines) else scope_indent + 8
                
                # Check if it has colons (parameter descriptions)
                has_colons = False
                for j in range(next_non_empty, min(len(lines), next_non_empty + 5)):
                    if ":" in lines[j] and not lines[j].strip().startswith("#"):
                        has_colons = True
                        break
                        
                header_indent = max(scope_indent + 4, next_indent - 4)
                if has_colons:
                    out_lines[t_idx] = f"{make_indent(header_indent)}Args:"
                else:
                    out_lines[t_idx] = f"{make_indent(header_indent)}Returns:"
                    
        # Process try tokens
        for t_idx in try_tokens:
            # Indent should match the corresponding except/finally block
            # Search ahead
            next_non_empty = t_idx + 1
            while next_non_empty < len(lines) and not lines[next_non_empty].strip():
                next_non_empty += 1
            next_indent = get_indent(lines[next_non_empty]) if next_non_empty < len(lines) else scope_indent + 8
            
            expected_try_indent = max(scope_indent + 4, next_indent - 4)
            
            # Search for except: or finally:
            search_limit = min(len(lines), t_idx + 150)
            for j in range(t_idx + 1, search_limit):
                j_line = lines[j]
                j_stripped = j_line.strip()
                if j_stripped.startswith(("except ", "except:", "finally:", "finally ")):
                    expected_try_indent = get_indent(j_line)
                    break
                if get_indent(j_line) < expected_try_indent and j_stripped:
                    break
                    
            out_lines[t_idx] = f"{make_indent(expected_try_indent)}try:"
            
    # Process non-standalone tokens
    for idx, line in enumerate(out_lines):
        if TOKEN in line:
            if any(k in line for k in INTENTIONAL):
                continue
            stripped = line.strip()
            """
            if stripped.startswith(TOKEN) and stripped.endswith(Q3) and stripped != TOKEN:
                after = stripped[len(TOKEN):]
                # Check scope
                target_indent = get_indent(line)
                # Find enclosing scope
                for s in reversed(scopes):
                    if s[0] < idx:
                        target_indent = s[2] + 4
                        break
                out_lines[idx] = f"{make_indent(target_indent)}{Q3}{after}"
                continue
                """
            if stripped.startswith(TOKEN) and len(stripped) > len(TOKEN) and stripped[len(TOKEN)] in "),":
                after = stripped[len(TOKEN):]
                out_lines[idx] = f"{make_indent(get_indent(line))}{Q3}{after}"
                continue
            # Fallback naive replace
            out_lines[idx] = line.replace(TOKEN, Q3)
            
    return "\n".join(out_lines) + ("\n" if src.endswith("\n") else "")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    
    root = Path(__file__).resolve().parent.parent
    
    solved, failed = [], []
    for path in walk_fast(root):
        src = path.read_text(encoding="utf-8", errors="replace")
        if TOKEN not in src:
            continue
            
        fixed_src = solve_file_deterministic(path)
        
        # Test compile
        try:
            compile(fixed_src, str(path), "exec")
            solved.append((path, fixed_src))
        except SyntaxError as e:
            failed.append((path, e))
            
    print(f"Total Python files containing TOKEN: {len(solved) + len(failed)}")
    print(f"Can auto-fix successfully (compiles): {len(solved)}")
    print(f"Failed auto-fix (manual review): {len(failed)}")
    
    if args.apply:
        for path, content in solved:
            path.write_text(content, encoding="utf-8")
        print("Applied fixes to successful files.")
        
    if failed:
        print("\n--- Files requiring manual review ---")
        for path, err in failed:
            print(f"{path.relative_to(root)}: line {err.lineno} - {err.msg}")

if __name__ == "__main__":
    main()
