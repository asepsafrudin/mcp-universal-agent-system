#!/usr/bin/env python3
import sys
import os
from pathlib import Path
import py_compile

def get_indent(line):
    return len(line) - len(line.lstrip())

def fix_file(filepath):
    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        content = f.read()
        
    if "***REMOVED***" not in content:
        return True, 0
        
    lines = content.splitlines(keepends=True)

    except_indices = []
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith(("except ", "except:", "finally:", "finally ")):
            except_indices.append((i, get_indent(line)))

    try_indices = set()
    for e_idx, e_indent in except_indices:
        for j in range(e_idx - 1, -1, -1):
            s = lines[j].strip()
            if s.startswith("try:"):
                if get_indent(lines[j]) == e_indent:
                    break
                continue
                
            if "***REMOVED***" in lines[j]:
                nxt = j + 1
                while nxt < e_idx and (not lines[nxt].strip() or lines[nxt].strip().startswith("#")):
                    nxt += 1
                if nxt < e_idx and get_indent(lines[nxt]) == e_indent + 4:
                    try_indices.add(j)
                    lines[j] = " " * e_indent + "try:\n"
                    break

    scopes = []
    scopes.append((-1, 0)) # module scope
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith(("def ", "class ", "async def ")):
            scopes.append((i, get_indent(line)))
    scopes.append((len(lines), 0))

    for s_idx in range(len(scopes) - 1):
        start_line, scope_indent = scopes[s_idx]
        end_line, _ = scopes[s_idx + 1]
        
        scope_tokens = []
        for i in range(start_line + 1, end_line):
            if "***REMOVED***" in lines[i] and i not in try_indices:
                scope_tokens.append(i)
                
        if not scope_tokens:
            continue
            
        doc_open = scope_tokens[0]
        doc_close = -1
        
        for t_idx in scope_tokens[1:]:
            nxt = t_idx + 1
            while nxt < end_line and (not lines[nxt].strip() or lines[nxt].strip().startswith("#")):
                nxt += 1
                
            if nxt < end_line:
                s = lines[nxt].strip()
                if "=" in s or s.startswith(("return ", "pass", "yield", "raise ", "cursor.", "self.", "await ", "if ", "for ", "while ", "try:")):
                    doc_close = t_idx
                    break
                    
        if doc_close == -1:
            doc_close = scope_tokens[-1]
            
        target_indent = scope_indent + 4 if scope_indent >= 0 else 0
        
        for t_idx in scope_tokens:
            s = lines[t_idx].strip()
            after = s[len("***REMOVED***"):]
            
            if t_idx == doc_open or t_idx == doc_close:
                lines[t_idx] = " " * target_indent + '"""' + after + ("" if after.endswith("\n") else "\n")
            elif t_idx > doc_open and t_idx < doc_close:
                nxt = t_idx + 1
                while nxt < end_line and not lines[nxt].strip(): nxt += 1
                
                has_colon = False
                if nxt < end_line:
                    sn = lines[nxt].strip()
                    if ":" in sn and " " not in sn.split(":")[0]:
                        has_colon = True
                        
                if has_colon:
                    lines[t_idx] = " " * target_indent + "Args:\n"
                else:
                    lines[t_idx] = " " * target_indent + "Returns:\n"
            else:
                # Inline strings
                nxt = t_idx + 1
                while nxt < len(lines) and (not lines[nxt].strip() or lines[nxt].strip().startswith("#")):
                    nxt += 1
                    
                prev = t_idx - 1
                while prev >= 0 and (not lines[prev].strip() or lines[prev].strip().startswith("#")):
                    prev -= 1
                    
                t_ind = 4
                if prev >= 0 and lines[prev].strip().endswith(":"):
                    t_ind = get_indent(lines[prev]) + 4
                elif nxt < len(lines):
                    nxt_ind = get_indent(lines[nxt])
                    prev_ind = get_indent(lines[prev]) if prev >= 0 else 0
                    if prev >= 0 and nxt_ind < prev_ind:
                        t_ind = prev_ind
                    else:
                        t_ind = nxt_ind
                elif prev >= 0:
                    t_ind = get_indent(lines[prev])
                    
                lines[t_idx] = " " * t_ind + '"""' + after + ("" if after.endswith("\n") else "\n")

    new_content = "".join(lines)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(new_content)
        
    try:
        py_compile.compile(filepath, doraise=True)
        return True, len(try_indices) + 1
    except Exception as e:
        return False, 0

def main():
    skip_dirs = {".git", ".venv", "venv", "node_modules", "__pycache__", "brain", ".pytest_cache", ".serena"}
    for root, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        for f in files:
            if f.endswith(".py") and f != "antigravity_perfect_repair.py":
                path = os.path.join(root, f)
                success, changes = fix_file(path)
                if not success:
                    print(f"[FAIL] {path}")
                elif changes > 0:
                    print(f"[OK] {path}")

if __name__ == "__main__":
    main()
