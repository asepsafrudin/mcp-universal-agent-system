import re
import json

def parse_lampiran_tabel(full_text: str):
    lines = full_text.split('\n')
    result = {"daftar_desa": []}
    current_kecamatan = ""
    for line in lines:
        line = line.strip()
        if not line.startswith('|'):
            continue
        cols = [c.strip() for c in line.split('|')][1:-1]
        if len(cols) < 3:
            continue
        if "Nama Desa" in cols[1] or "---" in cols[1]:
            continue
        if "KECAMATAN" in cols[1].upper() and not cols[3]:
            current_kecamatan = cols[1].replace('**', '').replace('KECAMATAN', '').strip()
            continue
        if cols[0].isdigit() and cols[1]:
            try:
                def clean_num(val):
                    val = val.replace('.', '').replace(',', '').strip()
                    return int(val) if val and val != '-' else 0
                desa = {
                    "no_urut_desa": cols[0],
                    "nama_desa": cols[1],
                    "siltap": clean_num(cols[2])
                }
                result["daftar_desa"].append(desa)
            except Exception as e:
                print(f"Error parsing row: {line} -> {e}")
    return result

with open("/home/aseps/MCP/workspace/SIP-DADES/storage/processed/perbup_add_no_1_2026_lampiran.md", 'r') as f:
    text = f.read()
    res = parse_lampiran_tabel(text)
    print("Len daftar_desa:", len(res["daftar_desa"]))

