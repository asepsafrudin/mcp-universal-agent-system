#!/usr/bin/env python3
import re
from pathlib import Path

txt_file = Path("/home/aseps/MCP/storage/admin_data/perbup_add_1_2026_text.txt")
with open(txt_file, encoding="utf-8") as f:
    text = f.read()

print(f"Total characters: {len(text)}")

# Find all BAB and Pasal
bab_matches = list(re.finditer(r'(BAB\s+[IVXLCDM]+\s*\n[^\n]+)', text, re.IGNORECASE))
pasal_matches = list(re.finditer(r'(Pasal\s+\d+)', text, re.IGNORECASE))

print(f"\n--- TOTAL BAB DITEMUKAN: {len(bab_matches)} ---")
for bm in bab_matches:
    print(bm.group(1).replace('\n', ' : '))

print(f"\n--- TOTAL PASAL DITEMUKAN: {len(pasal_matches)} ---")
for pm in pasal_matches:
    start = pm.start()
    snippet = text[start:start+120].replace('\n', ' ')
    print(f"[{pm.group(1)}] -> {snippet}")
