#!/usr/bin/env python3
"""
compiler_directed_repair.py — TASK-104
======================================
Repairs corrupted docstrings and try blocks using a compiler-directed backtracking search.
"""

from __future__ import annotations
import os
import sys
import argparse
from pathlib import Path

TOKEN = "***REMOVED***"
Q3 = '"""'
INTENTIONAL = ("REMOVED_SECRET", "REMOVED_DB_URL", "REMOVED_TOKEN")

def walk_fast(root: Path):
    skip_dirs = {".git", ".venv", "venv", "node_modules", "__pycache__", "brain", ".pytest_cache", ".serena"}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        for f in filenames:
            if f.endswith(".py") and "repair_removed" not in f and "brute_force" not in f and "compiler_directed" not in f and "ai_repair" not in f:
                yield Path(dirpath) / f

def get_indent(line: str) -> int:
    return len(line) - len(line.lstrip())

def make_indent(n: int) -> str:
    return " " * n

def solve_file_compiler_directed(path: Path) -> str | None:
    src = path.read_text(encoding="utf-8", errors="replace")
    if TOKEN not in src:
        return None
        
    lines = src.splitlines()
    corrupted = []
    for idx, line in enumerate(lines):
        if TOKEN in line:
            if any(k in line for k in INTENTIONAL):
                continue
            corrupted.append(idx)
            
    if not corrupted:
        return None
        
    # Build candidate list for each corrupted line
    candidates_map = {}
    for idx in corrupted:
        line = lines[idx]
        stripped = line.strip()
        
        # Indentations to try
        prev_indent = get_indent(lines[idx - 1]) if idx > 0 else 0
        next_indent = 0
        for j in range(idx + 1, len(lines)):
            if lines[j].strip():
                next_indent = get_indent(lines[j])
                break
                
        possible_indents = [
            prev_indent, prev_indent + 4,
            next_indent, max(0, next_indent - 4), 0
        ]
        # Remove duplicates
        possible_indents = list(dict.fromkeys(possible_indents))
        
        candidates = []
        if stripped.startswith(TOKEN) and stripped.endswith(Q3) and stripped != TOKEN:
            after = stripped[len(TOKEN):]
            for indent in possible_indents:
                candidates.append(f"{make_indent(indent)}{Q3}{after}")
        elif stripped.startswith(TOKEN) and len(stripped) > len(TOKEN) and stripped[len(TOKEN)] in "),":
            after = stripped[len(TOKEN):]
            for indent in possible_indents:
                candidates.append(f"{make_indent(indent)}{Q3}{after}")
        else:
            # Standalone
            next_line = ""
            for j in range(idx + 1, len(lines)):
                if lines[j].strip():
                    next_line = lines[j].strip()
                    break
            
            ordered_reps = []
            if next_line.startswith("def ") and ("(cls" in next_line or "cls," in next_line):
                ordered_reps = ["@classmethod", Q3]
            elif next_line.startswith(("except ", "except:", "finally:", "finally ")):
                ordered_reps = ["try:", Q3]
            elif ":" in next_line and not next_line.startswith(("if ", "for ", "while ", "return", "def ", "class ")):
                ordered_reps = ["Args:", "Returns:", Q3]
            else:
                ordered_reps = [Q3, "try:", "Args:", "Returns:", "return", "return True", "return False", "return None", "@classmethod", "@staticmethod"]
                
            for r in [Q3, "try:", "Args:", "Returns:", "return", "return True", "return False", "return None", "@classmethod", "@staticmethod"]:
                if r not in ordered_reps:
                    ordered_reps.append(r)
                    
            for rep in ordered_reps:
                for indent in possible_indents:
                    candidates.append(f"{make_indent(indent)}{rep}")
                    
        candidates_map[idx] = candidates

    # Backtracking search guided by compile errors
    # active_indices maps corrupted line index to the candidate index currently selected
    active_indices = {idx: 0 for idx in corrupted}
    
    # We keep track of how many times we backtrack to prevent infinite loops
    steps = 0
    max_steps = 10000
    
    while steps < max_steps:
        steps += 1
        
        # Construct source
        test_lines = list(lines)
        for idx in corrupted:
            test_lines[idx] = candidates_map[idx][active_indices[idx]]
            
        test_src = "\n".join(test_lines) + ("\n" if src.endswith("\n") else "")
        
        try:
            compile(test_src, str(path), "exec")
            print(f"  [OK] Solved {path.name} in {steps} steps.")
            return test_src
        except SyntaxError as e:
            # We got a SyntaxError!
            # The error is at e.lineno (1-indexed).
            err_line_idx = (e.lineno - 1) if e.lineno is not None else len(lines)
            
            # Find the corrupted line that is closest to and <= err_line_idx
            target_corrupted_idx = -1
            for c_idx in reversed(corrupted):
                if c_idx <= err_line_idx:
                    target_corrupted_idx = c_idx
                    break
                    
            if target_corrupted_idx == -1:
                # The error is before the first corrupted line? Should not happen.
                # Try the first corrupted line.
                target_corrupted_idx = corrupted[0]
                
            # Increment candidate at target_corrupted_idx
            # If it overflows, reset and backtrack
            cur_cand = active_indices[target_corrupted_idx]
            if cur_cand + 1 < len(candidates_map[target_corrupted_idx]):
                active_indices[target_corrupted_idx] = cur_cand + 1
                # Reset all subsequent corrupted lines to 0 (re-evaluate them)
                for c_idx in corrupted:
                    if c_idx > target_corrupted_idx:
                        active_indices[c_idx] = 0
            else:
                # Overflow! Backtrack further
                solved_backtrack = False
                for c_idx in reversed(corrupted):
                    if c_idx < target_corrupted_idx:
                        if active_indices[c_idx] + 1 < len(candidates_map[c_idx]):
                            active_indices[c_idx] += 1
                            # Reset all subsequent corrupted lines to 0
                            for reset_idx in corrupted:
                                if reset_idx > c_idx:
                                    active_indices[reset_idx] = 0
                            solved_backtrack = True
                            break
                if not solved_backtrack:
                    print(f"  [FAIL] Search space exhausted for {path.name} after {steps} steps.")
                    return None
                        
    print(f"  [LIMIT] Step limit reached for {path.name} after {steps} steps.")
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
            fixed_src = solve_file_compiler_directed(path)
            if fixed_src is not None:
                solved_count += 1
                if args.apply:
                    path.write_text(fixed_src, encoding="utf-8")
                    print(f"  [OK] Applied solution to {path.relative_to(root)}")
                else:
                    print(f"  [OK] Solved {path.relative_to(root)} (dry run)")
            elif TOKEN in path.read_text(encoding="utf-8", errors="replace"):
                # It contains TOKEN but was not solved
                failed_count += 1
        except Exception as e:
            print(f"  [ERR] Failed to process {path.relative_to(root)}: {e}")
            failed_count += 1
            
    print(f"\nCompleted. Solved: {solved_count}, Failed/Skipped: {failed_count}")
    if not args.apply:
        print("Run with --apply to write the solutions.")

if __name__ == "__main__":
    main()
