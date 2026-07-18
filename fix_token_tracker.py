with open('core/mcp-unified/memory/token_tracker.py', 'r') as f:
    lines = f.readlines()

out = []
for idx, line in enumerate(lines):
    if line.strip() == '"""':
        # determine indentation from context
        if idx > 0 and (lines[idx-1].strip().endswith(':') or lines[idx-1].strip() == ')' or lines[idx-1].strip() == 'str:' or '->' in lines[idx-1] or lines[idx-1].strip().endswith('}')):
            # it's a docstring for a function or class
            out.append('    ' + line)
            continue
        elif 'execute(' in ''.join(lines[max(0, idx-2):idx]):
            out.append('            ' + line)
            continue
        elif 'cur.execute(' in lines[idx-1]:
            out.append('            ' + line)
            continue
        elif '"""' in line and not line.startswith(' '):
            if idx > 0 and lines[idx-1].strip().startswith('def '):
                out.append('    """\n')
                continue
            elif idx > 0 and lines[idx-1].strip().startswith('class '):
                out.append('    """\n')
                continue
            elif idx > 0 and lines[idx-1].strip() == ') -> str:':
                out.append('    """\n')
                continue
            elif idx > 0 and '->' in lines[idx-1]:
                out.append('    """\n')
                continue
            elif idx > 0 and lines[idx-1].strip() == 'cur.execute(':
                out.append('            """\n')
                continue
            elif idx > 0 and '"""' in lines[idx-1]:
                pass
    out.append(line)

# Let's just use a simpler heuristic
out2 = []
for idx, line in enumerate(lines):
    if line.strip() == '"""':
        prev_idx = idx - 1
        while prev_idx >= 0 and not lines[prev_idx].strip():
            prev_idx -= 1
        prev_line = lines[prev_idx].strip() if prev_idx >= 0 else ''
        
        if prev_line.endswith(':') or prev_line == ') -> str:' or prev_line == ') -> Dict:' or prev_line == ') -> List[Dict]:':
            indent = len(lines[prev_idx]) - len(lines[prev_idx].lstrip())
            out2.append((' ' * (indent + 4)) + '"""\n')
        elif prev_line == 'cur.execute(' or prev_line.endswith('('):
            indent = len(lines[prev_idx]) - len(lines[prev_idx].lstrip())
            out2.append((' ' * (indent + 4)) + '"""\n')
        elif lines[idx+1].strip().startswith('INSERT') or lines[idx+1].strip().startswith('SELECT') or lines[idx+1].strip().startswith('UUID'):
            # inside string
            out2.append('            """\n')
        else:
            # check next lines
            if '"""' in out2[-1] and '"""\n' not in out2[-1]: 
                pass
            
            # just guess based on surrounding
            out2.append('    """\n') # default
    else:
        out2.append(line)

with open('core/mcp-unified/memory/token_tracker.py', 'w') as f:
    f.writelines(out2)
