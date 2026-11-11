import os
import glob
import json
import re
from bs4 import BeautifulSoup

folder_path = '/mnt/c/Users/aseps/Downloads/Laporan-20260910T042824Z-1-001/Laporan'
html_files = glob.glob(os.path.join(folder_path, '*.html'))

print(f"Ditemukan {len(html_files)} file HTML laporan detail.")

parsed_items = []

for file_path in html_files:
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()

        soup = BeautifulSoup(content, 'html.parser')

        # 1. Header info from cards
        cards = soup.find_all('div', class_='card')
        jenis_urusan = ""
        urusan_bidang = ""
        sub_urusan = ""
        for card in cards:
            h3 = card.find('h3')
            p = card.find('p')
            if h3 and p:
                label = h3.get_text(strip=True).lower()
                val = p.get_text(strip=True)
                if 'jenis' in label:
                    jenis_urusan = val
                elif 'bidang' in label:
                    urusan_bidang = val
                elif 'sub' in label:
                    sub_urusan = val

        # Fallback from filename if empty
        filename = os.path.basename(file_path).replace('Laporan - ', '').replace('.html', '')
        parts = filename.split(' - ')
        if not urusan_bidang and len(parts) >= 1:
            urusan_bidang = parts[0].strip()
        if not sub_urusan and len(parts) >= 2:
            sub_urusan = parts[1].strip()

        # 2. Responden Chips
        chips = [chip.get_text(strip=True) for chip in soup.find_all('span', class_='chip')]

        # 3. Permasalahan (Pusat & Daerah)
        masalah_pusat_list = []
        masalah_daerah_list = []

        problem_cols = soup.find_all('div', class_='problem-col')
        for col in problem_cols:
            col_h3 = col.find('h3')
            col_title = col_h3.get_text(strip=True).lower() if col_h3 else ""
            is_pusat = 'pusat' in col_title

            lis = col.find_all('li')
            for li in lis:
                b_tag = li.find('b')
                point_title = b_tag.get_text(strip=True).rstrip(':') if b_tag else "Isu Permasalahan"
                p_tags = li.find_all('p')
                point_paragraphs = [p.get_text(strip=True) for p in p_tags if p.get_text(strip=True) and p.get_text(strip=True) != '-']
                
                # If no p tags, use raw text excluding b
                if not point_paragraphs:
                    raw_text = li.get_text(strip=True)
                    if b_tag:
                        raw_text = raw_text.replace(b_tag.get_text(strip=True), '').strip()
                    if raw_text and raw_text != '-':
                        point_paragraphs = [raw_text]

                if point_paragraphs:
                    item_data = {
                        'kategori': point_title,
                        'uraian': point_paragraphs
                    }
                    if is_pusat:
                        masalah_pusat_list.append(item_data)
                    else:
                        masalah_daerah_list.append(item_data)

        # 4. Solusi & Tindak Lanjut
        solusi_pusat = []
        tindak_lanjut_pusat = []
        solusi_daerah = []
        tindak_lanjut_daerah = []

        # Find solution blocks
        solution_containers = soup.find_all('div', class_='solution-container')
        for idx, container in enumerate(solution_containers):
            # Check preceding header
            prev_h3 = container.find_previous('h3')
            h3_text = prev_h3.get_text(strip=True).lower() if prev_h3 else ""
            is_pusat_solution = 'pusat' in h3_text or idx == 0

            blocks = container.find_all('div', class_='solution-block')
            for block in blocks:
                sol_titles = block.find_all('span', class_='solution-title')
                follow_titles = block.find_all('span', class_='follow-up-title')
                
                # Process solution paragraphs
                for p in block.find_all('p'):
                    p_text = p.get_text(strip=True)
                    if not p_text or p_text == '-':
                        continue
                    
                    # Check if after follow up title or solution title
                    # Simple heuristic: check parent/sibling
                    if is_pusat_solution:
                        solusi_pusat.append(p_text)
                    else:
                        solusi_daerah.append(p_text)

        parsed_items.append({
            'filename': os.path.basename(file_path),
            'jenis_urusan': jenis_urusan,
            'bidang_urusan': urusan_bidang,
            'sub_urusan': sub_urusan,
            'responden': chips,
            'masalah_pusat_structured': masalah_pusat_list,
            'masalah_daerah_structured': masalah_daerah_list,
            'solusi_pusat_list': solusi_pusat,
            'solusi_daerah_list': solusi_daerah
        })
    except Exception as e:
        print(f"Error parsing {file_path}: {e}")

out_path = '/home/aseps/MCP/storage/reports/bangda_modal_details.json'
with open(out_path, 'w', encoding='utf-8') as f:
    json.dump(parsed_items, f, indent=2, ensure_ascii=False)

print(f"Berhasil mem-parsing {len(parsed_items)} laporan detail ke {out_path}")
