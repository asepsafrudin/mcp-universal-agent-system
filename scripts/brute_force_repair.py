#!/usr/bin/env python3
"""
brute_force_repair.py — TASK-104
=================================
Brute-forces the correct replacements and indentations for lines containing "***REMOVED***"
using in-memory Python compile() validation.
"""

from __future__ import annotations
import os
import sys
import argparse
import itertools
from pathlib import Path

TOKEN = "***REMOVED***"
Q3 = '"""'
INTENTIONAL = ("REMOVED_SECRET", "REMOVED_DB_URL", "REMOVED_TOKEN")

def walk_fast(root: Path):
    skip_dirs = {".git", ".venv", "venv", "node_modules", "__pycache__", "brain", ".pytest_cache", ".serena"}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        for f in filenames:
            if f.endswith(".py") and "repair_removed_docstrings" not in f and "brute_force_repair" not in f:
                yield Path(dirpath) / f

def get_indent(line: str) -> int:
    return len(line) - len(line.lstrip())

def make_indent(n: int) -> str:
    return " " * n

def solve_file(path: Path) -> str | None:
    src = path.read_text(encoding="utf-8", errors="replace")
    if TOKEN not in src:
        return None
        
    lines = src.splitlines()
    corrupted_indices = []
    for idx, line in enumerate(lines):
        if TOKEN in line:
            if any(k in line for k in INTENTIONAL):
                continue
            corrupted_indices.append(idx)
            
    if not corrupted_indices:
        return None
        
    print(f"Solving {path.relative_to(path.cwd())} with {len(corrupted_indices)} corrupted lines...")
    
    # For each corrupted line, generate possible candidates
    candidates_per_line = []
    for idx in corrupted_indices:
        line = lines[idx]
        stripped = line.strip()
        
        # Determine likely indentation values
        prev_indent = get_indent(lines[idx - 1]) if idx > 0 else 0
        next_indent = 0
        for j in range(idx + 1, len(lines)):
            if lines[j].strip():
                next_indent = get_indent(lines[j])
                break
                
        possible_indents = sorted(list(set([
            0, 4, 8, 12, 16, 20, 24,
            prev_indent, prev_indent + 4,
            next_indent, max(0, next_indent - 4), max(0, next_indent - 8)
        ])))
        
        candidates = []
        
        # If line has text like ***REMOVED***some text"""
        if stripped.startswith(TOKEN) and stripped.endswith(Q3) and stripped != TOKEN:
            after = stripped[len(TOKEN):]
            for indent in possible_indents:
                candidates.append(f"{make_indent(indent)}{Q3}{after}")
        elif stripped.startswith(TOKEN) and len(stripped) > len(TOKEN) and stripped[len(TOKEN)] in "),":
            after = stripped[len(TOKEN):]
            for indent in possible_indents:
                candidates.append(f"{make_indent(indent)}{Q3}{after}")
        else:
            # Standalone TOKEN
            # Try: """ (docstring delimiter), try:, Args:, Returns:
            replacements = [Q3, "try:", "Args:", "Returns:"]
            for rep in replacements:
                for indent in possible_indents:
                    candidates.append(f"{make_indent(indent)}{rep}")
                    
        candidates_per_line.append(candidates)
        
    # We will try combinations.
    # To avoid combinatorial explosion if len(corrupted_indices) is large,
    # we can try to solve them. But usually len(corrupted_indices) <= 4.
    total_combinations = 1
    for c in candidates_per_line:
        total_combinations *= len(c)
        
    print(f"  Total combinations to test: {total_combinations}")
    
    if total_combinations > 100000:
        print("  Too many combinations! Skipping for manual review.")
        return None
        
    # Try combinations
    for combo in itertools.product(*candidates_per_line):
        # Apply combo
        test_lines = list(lines)
        for c_idx, val in zip(corrupted_indices, combo):
            test_lines[c_idx] = val
            
        test_src = "\n".join(test_lines) + ("\n" if src.endswith("\n") else "")
        
        try:
            compile(test_src, "<string>", "exec")
            # If compiles, double check if there are other syntax warnings or obvious issues
            return test_src
        except SyntaxError:
            continue
            
    return None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    
    root = Path(__file__).resolve().parent.parent
    
    solved_count = 0
    failed_count = 0
    
    for path in walk_fast(root):
        try:
            fixed_src = solve_file(path)
            if fixed_src is not None:
                solved_count += 1
                if args.apply:
                    path.write_text(fixed_src, encoding="utf-8")
                    print(f"  [OK] Applied solution to {path.relative_to(root)}")
                else:
                    print(f"  [OK] Solved {path.relative_to(root)} (dry run)")
        except Exception as e:
            print(f"  [ERR] Failed to process {path.relative_to(root)}: {e}")
            failed_count += 1
            
    print(f"\nCompleted. Solved: {solved_count}, Failed/Skipped: {failed_count}")
    if not args.apply:
        print("Run with --apply to write the solutions.")

if __name__ == "__main__":
    main()
