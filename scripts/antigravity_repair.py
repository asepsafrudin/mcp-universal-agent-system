#!/usr/bin/env python3
from __future__ import annotations
import os
import sys
import argparse
from pathlib import Path

Q3 = '"""'
    """EMOVED***"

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
    return " " * max(0, n)

def is_code(line: str) -> bool:
    s = line.strip()
    if not s or s.startswith("#"):
        return False
    if s.startswith(("except", "finally")):
        return True
    
    keywords = ("return ", "yield ", "if ", "elif ", "else:", "for ", "while ", "try:", 
                "with ", "async ", "await ", "pass", "break", "continue", "raise ", 
                "import ", "from ", "def ", "class ", "self.", "logger.", "print(")
    if any(s.startswith(k) for k in keywords):
        return True
        
    if "=" in s and "==" not in s: 
        return True
        
    if s.endswith(":") and " " not in s.split(":")[0]:
        return True
        
    if s in ("return", "yield", "pass", "break", "continue"):
        return True
        
    return False

def solve_file_deterministic(path: Path) -> str | None:
    src = path.read_text(encoding="utf-8", errors="replace")
    if TOKEN not in src:
        return None
        
    lines = src.splitlines()
    out_lines = list(lines)
    
    scopes = []
    scopes.append((-1, "module", -4, "module"))
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if (stripped.startswith("def ") or stripped.startswith("class ") or stripped.startswith("async def ")) and stripped.endswith(":"):
            scopes.append((idx, "scope", get_indent(line), stripped))
            
    scopes.append((len(lines), "eof", 0, ""))
    
    for s_idx in range(len(scopes) - 1):
        start_line, _, scope_indent, _ = scopes[s_idx]
        end_line, _, _, _ = scopes[s_idx + 1]
        
        tokens_in_scope = []
        for idx in range(start_line + 1, end_line):
            if TOKEN in lines[idx]:
                tokens_in_scope.append(idx)
                
        if not tokens_in_scope:
            continue
            
        first_token_idx = tokens_in_scope[0]
        has_code_before = False
        for idx in range(start_line + 1, first_token_idx):
            if is_code(lines[idx]):
                has_code_before = True
                break
                
        has_docstring = not has_code_before
        docstring_tokens = []
        try_tokens = []
        
        if has_docstring:
            closing_idx = -1
            for t_idx in reversed(tokens_in_scope):
                has_code_after = False
                for idx in range(t_idx + 1, end_line):
                    if is_code(lines[idx]):
                        if not lines[idx].strip().startswith(("except", "finally")):
                            has_code_after = True
                        break
                if has_code_after:
                    closing_idx = t_idx
                    break
            
            if closing_idx != -1:
                docstring_tokens = [t for t in tokens_in_scope if t <= closing_idx]
                try_tokens = [t for t in tokens_in_scope if t > closing_idx]
            else:
                docstring_tokens = tokens_in_scope
        else:
            try_tokens = tokens_in_scope
            
        if docstring_tokens:
            open_t = docstring_tokens[0]
            close_t = docstring_tokens[-1]
            
            target_indent = 0 if scope_indent == -4 else scope_indent + 4
            
            after_open = lines[open_t].strip()[len(TOKEN):]
            out_lines[open_t] = make_indent(target_indent) + Q3 + after_open + ("" if after_open else "\n")
            
            if len(docstring_tokens) > 1:
                after_close = lines[close_t].strip()[len(TOKEN):]
                out_lines[close_t] = make_indent(target_indent) + Q3 + after_close + ("" if after_close else "\n")
                
            for t_idx in docstring_tokens[1:-1]:
                next_non_empty = t_idx + 1
                while next_non_empty < len(lines) and not lines[next_non_empty].strip():
                    next_non_empty += 1
                next_indent = get_indent(lines[next_non_empty]) if next_non_empty < len(lines) else target_indent + 4
                
                has_colons = False
                for j in range(next_non_empty, min(len(lines), next_non_empty + 5)):
                    if ":" in lines[j] and not lines[j].strip().startswith("#"):
                        has_colons = True
                        break
                        
                header_indent = max(target_indent, next_indent - 4)
                if has_colons:
                    out_lines[t_idx] = f"{make_indent(header_indent)}Args:\n"
                else:
                    out_lines[t_idx] = f"{make_indent(header_indent)}Returns:\n"
                    
        for t_idx in try_tokens:
            next_non_empty = t_idx + 1
            while next_non_empty < len(lines) and not lines[next_non_empty].strip():
                next_non_empty += 1
            if next_non_empty < len(lines):
                target_indent = get_indent(lines[next_non_empty]) - 4
            else:
                target_indent = scope_indent + 4
            out_lines[t_idx] = make_indent(target_indent) + "try:\n"
            
    return "\n".join(x.rstrip("\n") for x in out_lines) + "\n"

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--file", type=str)
    args = parser.parse_args()
    
    if args.file:
        paths = [Path(args.file)]
    else:
        paths = list(walk_fast(Path(".")))
        
    solved = []
    failed = []
    
    for path in paths:
        try:
            fixed_src = solve_file_deterministic(path)
            if fixed_src:
                try:
                    compile(fixed_src, str(path), "exec")
                    solved.append((path, fixed_src))
                    print(f"[OK] {path}")
                except SyntaxError as e:
                    failed.append((path, e))
                    print(f"[FAIL] {path}: {e}")
        except Exception as e:
            print(f"[ERROR] {path}: {e}")
            
    print(f"\nSummary: {len(solved)} solved, {len(failed)} failed.")
    
    if args.apply and solved:
        for path, content in solved:
            path.write_text(content, encoding="utf-8")
        print("Changes applied!")

if __name__ == "__main__":
    main()
