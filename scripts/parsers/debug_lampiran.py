import re

def clean_num(val):
    val = val.replace('.', '').replace(',', '').strip()
    return int(val) if val and val != '-' else 0

with open("/home/aseps/MCP/workspace/SIP-DADES/storage/processed/perbup_add_no_1_2026_lampiran.md", 'r') as f:
    for line in f:
        line = line.strip()
        if not line.startswith('|'): continue
        cols = [c.strip() for c in line.split('|')][1:-1]
        if len(cols) < 3: continue
        if "Nama Desa" in cols[1] or "---" in cols[1]: continue
        if cols[0].isdigit() and cols[1]:
            try:
                print(clean_num(cols[2]))
            except Exception as e:
                print(f"ERR: {e}")
