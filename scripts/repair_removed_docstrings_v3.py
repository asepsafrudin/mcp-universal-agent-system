#!/usr/bin/env python3
"""
repair_removed_docstrings_v3.py — TASK-104
===========================================
Highly robust AST-like block parser and repair script for "***REMOVED***" corruption.
"""

from __future__ import annotations
import argparse
import sys
import os
import re
from pathlib import Path

TOKEN = "***REMOVED***"
Q3 = '"""'
INTENTIONAL = ("REMOVED_SECRET", "REMOVED_DB_URL", "REMOVED_TOKEN")

def walk_fast(root: Path):
    skip_dirs = {".git", ".venv", "venv", "node_modules", "__pycache__", "brain", ".pytest_cache", ".serena"}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        for f in filenames:
            if f.endswith(".py") and "repair_removed_docstrings" not in f:
                yield Path(dirpath) / f

def get_indent(line: str) -> int:
    return len(line) - len(line.lstrip())

def make_indent(n: int) -> str:
    return " " * n

def is_python_code(text: str) -> bool:
    """Check if the text block compiles or looks like Python code."""
    # If it is empty, it is not code
    if not text.strip():
        return True
    # Try compiling a small snippet
    try:
        compile(text, "<string>", "exec")
        return True
    except SyntaxError:
        # If it has simple assignments or function calls, it might be code
        # But if it is like "param: description", it will fail compilation.
        # Let us check if it has common docstring indicators
        stripped = text.strip()
        if ":" in stripped and not stripped.startswith(("if ", "elif ", "else:", "for ", "while ", "try:", "except ", "except:", "finally:", "def ", "class ", "with ")):
            # "param: description" -> likely docstring
            return False
        return False

def fix_file_content(src: str) -> str:
    lines = src.splitlines()
    out = []
    
    # First pass: identify docstring blocks and try blocks by analyzing token occurrences
    # We will build a list of replacements for each line index containing TOKEN.
    replacements = {}
    
    # We scan the file and find all indices of standalone TOKEN
    token_indices = [idx for idx, line in enumerate(lines) if line.strip() == TOKEN]
    
    # For each standalone token, let's determine its role
    for idx in token_indices:
        line = lines[idx]
        
        # 1. Look behind to see if we are opening a docstring
        is_opening = False
        prev_idx = idx - 1
        while prev_idx >= 0 and not lines[prev_idx].strip():
            prev_idx -= 1
        if prev_idx >= 0:
            prev_line = lines[prev_idx].strip()
            if prev_line.endswith(":") and (prev_line.startswith("def ") or prev_line.startswith("class ")):
                is_opening = True
                
        if is_opening:
            # Reconstruct indent: prev_line indent + 4
            prev_indent = get_indent(lines[prev_idx])
            replacements[idx] = (f"{make_indent(prev_indent + 4)}{Q3}", "docstring_open")
            continue
            
        # 2. Look ahead to see if it is a try: statement
        # Check if we can find a matching except: or finally: block
        # We look for next non-empty line to find block indent
        next_idx = idx + 1
        while next_idx < len(lines) and not lines[next_idx].strip():
            next_idx += 1
            
        if next_idx < len(lines):
            next_indent = get_indent(lines[next_idx])
            expected_try_indent = max(0, next_indent - 4)
            
            # Search ahead for except/finally at expected_try_indent
            is_try = False
            search_limit = min(len(lines), idx + 150)
            for j in range(idx + 1, search_limit):
                j_line = lines[j]
                j_stripped = j_line.strip()
                if j_stripped.startswith(("except ", "except:", "finally:", "finally ")):
                    j_indent = get_indent(j_line)
                    if j_indent == expected_try_indent:
                        is_try = True
                        break
                    if j_indent < expected_try_indent and j_stripped:
                        break
            
            if is_try:
                replacements[idx] = (f"{make_indent(expected_try_indent)}try:", "try")
                continue

        # 3. If it is not opening and not try:, it is inside a docstring!
        # It could be:
        # - Args: (if followed by parameters like "name: description")
        # - Returns: (if followed by return description)
        # - Closing of the docstring (if followed by Python code at the outer function/class level)
        # Let's inspect the next non-empty line
        if next_idx < len(lines):
            next_line = lines[next_idx]
            next_stripped = next_line.strip()
            next_indent = get_indent(next_line)
            
            # If the next line is Python code at the function level, then this token closes the docstring!
            # How to check if it is function level?
            # We look at the line after next_line as well to see if it compiles or if it is code.
            # Actually, if the next line is a return statement, assignment, or if statement:
            is_code = next_stripped.startswith(("def ", "class ", "if ", "for ", "while ", "return", "self.", "import ", "from ", "raise ", "try:", "pass")) or ("=" in next_stripped and not next_stripped.startswith("#"))
            
            if is_code:
                # This closes the docstring!
                # Indent should match the class/function indent
                # Let's search back to find the opening docstring's indent
                target_indent = get_indent(line)
                for j in range(idx - 1, -1, -1):
                    if j in replacements and replacements[j][1] == "docstring_open":
                        target_indent = get_indent(replacements[j][0])
                        break
                replacements[idx] = (f"{make_indent(target_indent)}{Q3}", "docstring_close")
            else:
                # It is a section header: Args: or Returns:
                # If the lines after contain colons (parameter descriptions), it is Args:
                # Otherwise it is Returns:
                has_param_colons = False
                for j in range(next_idx, min(len(lines), next_idx + 5)):
                    j_line = lines[j]
                    if ":" in j_line and not j_line.strip().startswith("#"):
                        has_param_colons = True
                        break
                
                header_indent = max(0, next_indent - 4)
                if has_param_colons:
                    replacements[idx] = (f"{make_indent(header_indent)}Args:", "docstring_args")
                else:
                    replacements[idx] = (f"{make_indent(header_indent)}Returns:", "docstring_returns")
        else:
            # End of file docstring close
            replacements[idx] = (f"{make_indent(0)}{Q3}", "docstring_close")

    # Second pass: construct new source
    for idx, line in enumerate(lines):
        if idx in replacements:
            out.append(replacements[idx][0])
            continue
            
        if TOKEN in line:
            if any(k in line for k in INTENTIONAL):
                out.append(line)
                continue
            stripped = line.strip()
            # Pola A: ***REMOVED***<teks>"""
            if stripped.startswith(TOKEN) and stripped.endswith(Q3) and stripped != TOKEN:
                after = stripped[len(TOKEN):]
                curr_indent = get_indent(line)
                # If the line before is def or class, use prev_indent + 4
                target_indent = curr_indent
                if idx > 0:
                    prev = lines[idx - 1].strip()
                    if prev.endswith(":") and (prev.startswith("def ") or prev.startswith("class ")):
                        target_indent = get_indent(lines[idx - 1]) + 4
                out.append(f"{make_indent(target_indent)}{Q3}{after}")
                continue
            # Pola B: ***REMOVED***) or ***REMOVED***,
            if stripped.startswith(TOKEN) and len(stripped) > len(TOKEN) and stripped[len(TOKEN)] in "),":
                after = stripped[len(TOKEN):]
                out.append(f"{make_indent(get_indent(line))}{Q3}{after}")
                continue
            # Fallback naive replace
            out.append(line.replace(TOKEN, Q3))
        else:
            out.append(line)
            
    return "\n".join(out) + ("\n" if src.endswith("\n") else "")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    
    root = Path(__file__).resolve().parent.parent
    
    impacted, fixed, failed = [], [], []
    for path in walk_fast(root):
        src = path.read_text(encoding="utf-8", errors="replace")
        if TOKEN not in src:
            continue
        impacted.append(path)
        fixed_src = fix_file_content(src)
        
        # Test compile
        try:
            compile(fixed_src, str(path), "exec")
            fixed.append((path, fixed_src))
        except SyntaxError as e:
            failed.append((path, e))
            
    print(f"Total Python files containing TOKEN: {len(impacted)}")
    print(f"Can auto-fix successfully (compiles): {len(fixed)}")
    print(f"Failed auto-fix (manual review): {len(failed)}")
    
    if args.apply:
        for path, content in fixed:
            path.write_text(content, encoding="utf-8")
        print("Applied fixes to successful files.")
        
    if failed:
        print("\n--- Files requiring manual review ---")
        for path, err in failed:
            print(f"{path.relative_to(root)}: line {err.lineno} - {err.msg}")
            
if __name__ == "__main__":
    main()
