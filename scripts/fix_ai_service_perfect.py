#!/usr/bin/env python3
import sys

def fix_file(filepath):
    with open(filepath, "r") as f:
        lines = f.readlines()

    def get_indent(line):
        return len(line) - len(line.lstrip())

    # 1. Find try_indices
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
                # Check if this try: matches our e_indent
                if get_indent(lines[j]) == e_indent:
                    break # Already matched
                continue
                
        """D***" in lines[j]:
                nxt = j + 1
                while nxt < e_idx and (not lines[nxt].strip() or lines[nxt].strip().startswith("#")):
                    nxt += 1
                if nxt < e_idx and get_indent(lines[nxt]) == e_indent + 4:
                    try_indices.add(j)
                    lines[j] = " " * e_indent + "try:\n"
                    break

    # 2. Find scopes (def/class)
    scopes = []
    scopes.append((-1, 0)) # module scope
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith(("def ", "class ", "async def ")):
            scopes.append((i, get_indent(line)))
    scopes.append((len(lines), 0))

        Returns:
    for s_idx in range(len(scopes) - 1):
        start_line, scope_indent = scopes[s_idx]
        end_line, _ = scopes[s_idx + 1]
        
        scope_tokens = []
        for i in range(start_line + 1, end_line):
        Returns:
                scope_tokens.append(i)
                
        if not scope_tokens:
            continue
            
        open_idx = scope_tokens[0]
        close_idx = scope_tokens[-1]
        
        target_indent = scope_indent + 4 if scope_indent >= 0 else 0
        
        # Open
        s = lines[open_idx].strip()
        Returns:
        lines[open_idx] = " " * target_indent + '"""' + after + ("" if after.endswith("\n") else "\n")
        
        # Close
        if len(scope_tokens) > 1:
            s_close = lines[close_idx].strip()
        """OVED***"):]
            lines[close_idx] = " " * target_indent + '"""' + after_close + ("" if after_close.endswith("\n") else "\n")
            
        # Middle (Args / Returns)
        for mid_idx in scope_tokens[1:-1]:
            nxt = mid_idx + 1
            while nxt < end_line and (not lines[nxt].strip() or lines[nxt].strip().startswith("#")):
                nxt += 1
            
            has_colon = False
            if nxt < end_line:
                # Arg lines usually have colon, e.g. `param: description`
                if ":" in lines[nxt] and " " not in lines[nxt].strip().split(":")[0]:
                    has_colon = True
                    
            if has_colon:
                lines[mid_idx] = " " * target_indent + "Args:\n"
            else:
                lines[mid_idx] = " " * target_indent + "Returns:\n"

    with open(filepath, "w") as f:
        f.writelines(lines)

fix_file("services/telegram-bot/services/ai_service.py")
