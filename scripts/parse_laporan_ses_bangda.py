import docx
import json
import os

def parse_laporan():
    src_path = '/home/aseps/MCP/storage/reports/LAPORAN_INVENTARISASI_MASALAH_UU23_Ses.docx'
    doc = docx.Document(src_path)

    laporan_data = {
        'judul': 'LAPORAN INVENTARISASI MASALAH IMPLEMENTASI UU 23 TAHUN 2014 TENTANG PEMERINTAHAN DAERAH',
        'kepada': 'Bapak Sekretaris Direktorat Jenderal Bina Pembangunan Daerah, Kementerian Dalam Negeri',
        'penyusun': 'Bagian Substansi Perundang-undangan, Sekretariat Ditjen Bina Pembangunan Daerah',
        'tanggal': '10 Maret 2026',
        'bab_list': [],
        'tabel_statistik': [],
        'bidang_list': [],
        'blank_spots': []
    }

    # 1. Parse Table
    if doc.tables:
        t = doc.tables[0]
        for row in t.rows[1:]:
            cells = [c.text.strip() for c in row.cells]
            if len(cells) >= 4:
                laporan_data['tabel_statistik'].append({
                    'kode': cells[0],
                    'nama_bidang': cells[1],
                    'total_sub': cells[2],
                    'terisi': cells[3]
                })

    # 2. Parse Paragraphs
    current_bab = None
    current_bidang = None
    current_sub_urusan = None
    in_bab5 = False

    for p in doc.paragraphs:
        text = p.text.strip()
        if not text:
            continue
        style = p.style.name

        if style.startswith('Heading 1'):
            if 'BAB V:' in text:
                in_bab5 = True
            else:
                in_bab5 = False
            current_bab = {
                'judul': text,
                'paragraf': [],
                'sub_items': []
            }
            laporan_data['bab_list'].append(current_bab)
            current_bidang = None
            current_sub_urusan = None
            continue

        if in_bab5:
            if style.startswith('List') or text.startswith('•') or text.startswith('-') or (len(text) > 2 and text[0].isdigit() and text[1] in ('.', ' ')):
                laporan_data['blank_spots'].append(text)
            elif current_bab:
                current_bab['paragraf'].append({'style': style, 'text': text})
            continue

        if style.startswith('Heading 2'):
            bidang_name = text.replace('Bidang:', '').strip()
            current_bidang = {
                'nama_bidang': bidang_name,
                'sub_urusan_list': []
            }
            laporan_data['bidang_list'].append(current_bidang)
            current_sub_urusan = None
            if current_bab:
                current_bab['sub_items'].append({'type': 'bidang', 'nama': bidang_name})
            continue

        if style.startswith('Heading 3'):
            sub_name = text.replace('Sub-Urusan:', '').strip()
            current_sub_urusan = {
                'nama_sub_urusan': sub_name,
                'konten': []
            }
            if current_bidang:
                current_bidang['sub_urusan_list'].append(current_sub_urusan)
            continue

        # Content Item
        is_heading_letter = text.startswith('A.') or text.startswith('B.') or text.startswith('C.') or text.startswith('D.') or text.startswith('E.')
        item_obj = {
            'style': style,
            'text': text,
            'is_bullet': style.startswith('List') or text.startswith('•') or text.startswith('-'),
            'is_heading_letter': is_heading_letter
        }

        if current_sub_urusan:
            current_sub_urusan['konten'].append(item_obj)
        elif current_bab:
            current_bab['paragraf'].append(item_obj)

    out_path = '/home/aseps/MCP/storage/reports/laporan_ses_bangda_structured.json'
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(laporan_data, f, indent=2, ensure_ascii=False)

    print(f'Parsed successfully: {len(laporan_data["bidang_list"])} bidang, {len(laporan_data["bab_list"])} bab.')

if __name__ == '__main__':
    parse_laporan()
