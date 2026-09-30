import json
from bs4 import BeautifulSoup
import re

html_path = "/mnt/c/Users/aseps/Downloads/matriks_komparasi_dan_evaluasi_lampiran_uu23.html"
json_path = "/home/aseps/MCP/storage/reports/matriks_komparasi_lampiran_uu23.json"

print("Loading JSON data...")
with open(json_path, 'r', encoding='utf-8') as f:
    data = json.load(f)

# Build a lookup dictionary
lookup = {}
for bidang in data.get('data_komparasi', []):
    for sub in bidang.get('sub_urusan_list', []):
        name = sub.get('nama_sub_urusan', '').strip()
        if name:
            lookup[name.lower()] = sub.get('kewenangan_eksisting', {})

print(f"Loaded {len(lookup)} sub-urusan from JSON.")

print("Parsing HTML...")
with open(html_path, 'r', encoding='utf-8') as f:
    soup = BeautifulSoup(f, 'html.parser')

current_sub_urusan_kewenangan = None
updates = 0

for tr in soup.find_all('tr'):
    tds = tr.find_all('td')
    if not tds:
        continue
    
    first_td_text = tds[0].get_text(strip=True)
    
    # Detect sub-urusan change
    if "Judul Sub-Urusan" in first_td_text:
        if len(tds) > 1:
            title_text = tds[1].get_text(strip=True)
            # e.g., "B.3. Sediaan Farmasi, Alat Kesehatan, dan Makanan Minuman"
            # Strip the prefix "B.3. " if it exists
            clean_title = re.sub(r'^[A-Z0-9\.]+\s*', '', title_text).lower().strip()
            
            # Find the closest match in lookup
            current_sub_urusan_kewenangan = lookup.get(clean_title)
            
            # If exact match fails, try partial match
            if not current_sub_urusan_kewenangan:
                for key in lookup:
                    if key in clean_title or clean_title in key:
                        current_sub_urusan_kewenangan = lookup[key]
                        break
    
    # If we are inside a sub-urusan and see a level row
    elif current_sub_urusan_kewenangan and len(tds) >= 2:
        level = None
        if "Pusat" in first_td_text:
            level = "pusat"
        elif "Provinsi" in first_td_text:
            level = "provinsi"
        elif "Kab/Kota" in first_td_text or "Kabupaten" in first_td_text:
            level = "kab_kota"
            
        if level:
            kew = current_sub_urusan_kewenangan.get(level, {})
            teks_umum = kew.get("teks_umum", "")
            butir = kew.get("butir", [])
            
            full_text_parts = []
            if teks_umum:
                full_text_parts.append(teks_umum)
            for b in butir:
                full_text_parts.append(f"{b.get('huruf', '')}. {b.get('teks', '')}")
                
            if full_text_parts:
                new_html = "<br>".join(full_text_parts)
                # Replace the content of the second td
                tds[1].clear()
                tds[1].append(BeautifulSoup(new_html, 'html.parser'))
                updates += 1

print(f"Updated {updates} kewenangan blocks.")

out_path = "/mnt/c/Users/aseps/Downloads/matriks_komparasi_dan_evaluasi_lampiran_uu23_fixed.html"
with open(out_path, 'w', encoding='utf-8') as f:
    f.write(str(soup))
print(f"Saved fixed HTML to {out_path}")
