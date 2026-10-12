import os
import json
import fitz
import docx

def run_sampling():
    matriks_path = '/home/aseps/MCP/storage/reports/matriks_komparasi_lampiran_uu23.json'
    with open(matriks_path, 'r', encoding='utf-8') as f:
        matriks_data = json.load(f)

    # Collect all usulan_daerah entries across all levels
    matriks_daerah_entries = []
    for bidang in matriks_data.get('data_komparasi', []):
        nama_bidang = bidang.get('nama_bidang', '')
        # bidang level
        for u in bidang.get('usulan_daerah_bidang', []):
            matriks_daerah_entries.append({
                'bidang': nama_bidang,
                'sub_urusan': '(Level Bidang)',
                'sumber': u.get('instansi', '') or u.get('sumber', '') or u.get('file_name', ''),
                'file_name': u.get('file_name', ''),
                'permasalahan': u.get('permasalahan', '') or u.get('isu_strategis', ''),
                'usulan': u.get('rekomendasi', '') or u.get('usulan', '')
            })
        # sub urusan level
        for sub in bidang.get('sub_urusan_list', []):
            nama_sub = sub.get('nama_sub_urusan', '')
            for u in sub.get('usulan_daerah', []):
                matriks_daerah_entries.append({
                    'bidang': nama_bidang,
                    'sub_urusan': nama_sub,
                    'sumber': u.get('instansi', '') or u.get('sumber', '') or u.get('file_name', ''),
                    'file_name': u.get('file_name', ''),
                    'permasalahan': u.get('permasalahan', '') or u.get('isu_strategis', ''),
                    'usulan': u.get('rekomendasi', '') or u.get('usulan', '')
                })

    print(f'=== TOTAL REKAMAN USULAN DAERAH DI MATRIKS MASTER: {len(matriks_daerah_entries)} ===')
    
    sumber_set = set(e['sumber'] for e in matriks_daerah_entries if e['sumber'])
    print(f'Sumber daerah terdaftar ({len(sumber_set)} entitas):')
    for s in sorted(sumber_set):
        cnt = sum(1 for e in matriks_daerah_entries if e['sumber'] == s)
        print(f' - {s[:80]}: {cnt} usulan')

    # Sampling 8 daerah
    base_gdrive = '/home/aseps/MCP/storage/reports/gdrive_materi_uu23/Sarmak Pemerintah Daerah'
    
    samples = [
        ('Provinsi Jawa Timur', 'Matriks Saran dan Masukan UU 23 2014 Tentang Pemda (Prov Jatim).pdf', ['Jawa Timur', 'Jatim']),
        ('Provinsi Bali', 'Matriks Saran dan Masukan UU Pemda (BALI).docx', ['Bali']),
        ('Prov Sulawesi Selatan', 'Surat Penyampaian Usulan UU Pemda - Pemprov Sulsel.pdf', ['Sulawesi Selatan', 'Sulsel']),
        ('Prov Kalimantan Barat', 'Matriks Saran dan Masukan UU Pemda Prov. Kalbar revisi 041125 pukul 10.40 (1).pdf', ['Kalimantan Barat', 'Kalbar']),
        ('Kab. Kulon Progo', 'matriks.pdf', ['Kulon Progo', 'Progo']),
        ('Kota Pontianak', 'lampiran saran perubahan uu23 dari pemkot pontianak.docx', ['Pontianak']),
        ('Kab Minahasa Selatan', 'Saran dan Masukan Minsel.pdf', ['Minahasa Selatan', 'Minsel']),
        ('Kab Bandung 2024', 'Copy of Kab. Bandung - Saran dan Masukan Inventarisasi Permasalahan Penyelenggaraan Pemerintahan Daerah.pdf', ['Bandung'])
    ]

    report = []

    for folder, fname, keywords in samples:
        fpath = os.path.join(base_gdrive, folder, fname)
        sample_res = {
            'daerah': folder,
            'filename': fname,
            'keywords': keywords,
            'file_exists': os.path.exists(fpath),
            'extracted_snippets': [],
            'matched_records_in_system': []
        }
        
        if fname.endswith('.pdf') and os.path.exists(fpath):
            doc = fitz.open(fpath)
            sample_res['total_pages'] = len(doc)
            for pno in range(min(4, len(doc))):
                text = doc[pno].get_text().strip()
                if len(text) > 30:
                    lines = [l.strip() for l in text.splitlines() if len(l.strip()) > 15]
                    sample_res['extracted_snippets'].extend(lines[:3])
        elif fname.endswith('.docx') and os.path.exists(fpath):
            doc = docx.Document(fpath)
            sample_res['total_paragraphs'] = len(doc.paragraphs)
            sample_res['total_tables'] = len(doc.tables)
            if doc.tables:
                for row in doc.tables[0].rows[1:5]:
                    cells = [c.text.strip() for c in row.cells if c.text.strip()]
                    if cells:
                        sample_res['extracted_snippets'].append(' | '.join(cells[:3]))
            else:
                lines = [p.text.strip() for p in doc.paragraphs if len(p.text.strip()) > 15]
                sample_res['extracted_snippets'].extend(lines[:3])

        # Match against matriks entries
        matched = []
        for e in matriks_daerah_entries:
            for kw in keywords:
                if kw.lower() in e['sumber'].lower() or kw.lower() in e['file_name'].lower():
                    matched.append(e)
                    break
                    
        sample_res['matched_count'] = len(matched)
        sample_res['matched_records_in_system'] = matched[:3]

        report.append(sample_res)

    out_report = '/home/aseps/MCP/storage/reports/sampling_ocr_verification_report.json'
    with open(out_report, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print(f'\\n[SUCCESS] Sampling report saved to: {out_report}')
    for r in report:
        print(f"\\n--- {r['daerah']} ({r['filename']}) ---")
        print(f"  Matched in Matriks System: {r['matched_count']} usulan")
        if r['matched_count'] > 0:
            sample_rec = r['matched_records_in_system'][0]
            print(f"  Sample Bidang: {sample_rec['bidang']}")
            print(f"  Sample Sumber: {sample_rec['sumber'][:70]}")
            print(f"  Sample Masalah: {str(sample_rec['permasalahan'])[:100]}...")
            print(f"  Sample Usulan: {str(sample_rec['usulan'])[:100]}...")

if __name__ == '__main__':
    run_sampling()
