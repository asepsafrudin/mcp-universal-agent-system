#!/usr/bin/env python3
"""
repair_removed_docstrings_v2.py — TASK-104
===========================================
Robust repair script for "***REMOVED***" corruption.
"""

from __future__ import annotations
import argparse
import sys
import os
from pathlib import Path

TOKEN = "***REMOVED***"
Q3 = '"""'
INTENTIONAL = ("REMOVED_SECRET", "REMOVED_DB_URL", "REMOVED_TOKEN")

def walk_fast(root: Path):
    skip_dirs = {".git", ".venv", "venv", "node_modules", "__pycache__", "brain", ".pytest_cache", ".serena"}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        for f in filenames:
            if f.endswith(".py"):
                yield Path(dirpath) / f

def get_indent(line: str) -> int:
    return len(line) - len(line.lstrip())

def make_indent(n: int) -> str:
    return " " * n

def fix_file_content(src: str) -> str:
    lines = src.splitlines()
    out = []
    in_triple_quotes = False
    quote_char = Q3
    
    i = 0
    while i < len(lines):
        line = lines[i]
        
        # Track triple quote state
        # (A very simple state tracker for triple quotes)
        # Count occurrences of triple quotes that are not escaped
        # We only do this if TOKEN is not on this line, to avoid self-interference.
        if TOKEN not in line:
            # Check for double quote triple
            idx = 0
            while True:
                q_idx = line.find(Q3, idx)
                if q_idx == -1:
                    break
                # Check if escaped
                if q_idx > 0 and line[q_idx - 1] == '\\':
                    idx = q_idx + 3
                    continue
                in_triple_quotes = not in_triple_quotes
                idx = q_idx + 3
            out.append(line)
            i += 1
            continue
            
        # If line contains intentional tokens
        if any(k in line for k in INTENTIONAL):
            out.append(line)
            i += 1
            continue
            
        # We found a line with TOKEN!
        stripped = line.strip()
        
        # Indent of current line (corrupted)
        curr_indent = get_indent(line)
        
        # If the line is like: ***REMOVED***Some docstring"""
        # or ends with """
        if stripped.startswith(TOKEN) and stripped.endswith(Q3) and stripped != TOKEN:
            after = stripped[len(TOKEN):]
            # Infer indent: if line before ends with :, use prev + 4
            target_indent = curr_indent
            if len(out) > 0:
                prev = out[-1].rstrip()
                if prev.endswith(":"):
                    target_indent = get_indent(out[-1]) + 4
            out.append(f"{make_indent(target_indent)}{Q3}{after}")
            in_triple_quotes = False # Closed by the end of line
            i += 1
            continue

        # If the line is like: ***REMOVED***) or ***REMOVED***,
        if stripped.startswith(TOKEN) and len(stripped) > len(TOKEN) and stripped[len(TOKEN)] in "),":
            after = stripped[len(TOKEN):]
            out.append(f"{make_indent(curr_indent)}{Q3}{after}")
            in_triple_quotes = False
            i += 1
            continue

        # Standalone TOKEN
        if stripped == TOKEN:
            if in_triple_quotes:
                # Must be closing the triple quotes!
                # Indent should match the opening block or the line before
                target_indent = curr_indent
                # Let's look up to find the opening triple quotes
                for j in range(len(out) - 1, -1, -1):
                    if Q3 in out[j]:
                        target_indent = get_indent(out[j])
                        break
                out.append(f"{make_indent(target_indent)}{Q3}")
                in_triple_quotes = False
                i += 1
                continue
            
            # Not in triple quotes: is it try: or """?
            # Let's look ahead to find the next non-empty line
            next_idx = i + 1
            while next_idx < len(lines) and not lines[next_idx].strip():
                next_idx += 1
                
            if next_idx >= len(lines):
                # End of file, default to """
                out.append(f"{make_indent(curr_indent)}{Q3}")
                in_triple_quotes = True
                i += 1
                continue
                
            next_line = lines[next_idx]
            next_indent = get_indent(next_line)
            
            # Search for a matching except: or finally: at next_indent - 4
            expected_try_indent = max(0, next_indent - 4)
            is_try = False
            
            # Let's search ahead
            search_limit = min(len(lines), i + 100)
            for j in range(i + 1, search_limit):
                j_line = lines[j]
                j_stripped = j_line.strip()
                if j_stripped.startswith(("except ", "except:", "finally:", "finally ")):
                    j_indent = get_indent(j_line)
                    if j_indent == expected_try_indent:
                        is_try = True
                        break
                    # If we hit an outer block, stop searching
                    if j_indent < expected_try_indent and j_stripped:
                        break
            
            if is_try:
                out.append(f"{make_indent(expected_try_indent)}try:")
            else:
                # It is a docstring opening!
                # Indentation: if prev line ends with :, prev + 4
                target_indent = expected_try_indent
                if len(out) > 0:
                    prev = out[-1].rstrip()
                    if prev.endswith(":"):
                        target_indent = get_indent(out[-1]) + 4
                out.append(f"{make_indent(target_indent)}{Q3}")
                in_triple_quotes = True
            i += 1
            continue
            
        # Partial match or unknown position, do a naive replace
        out.append(line.replace(TOKEN, Q3))
        i += 1
        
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
