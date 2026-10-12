import os
import json
import re

# F-7: path source data sebagai konstanta (bukan literal inline dalam fungsi)
WORKSPACE_DIR = os.environ.get("MCP_WORKSPACE_DIR", "/home/aseps/MCP")
STORAGE_REPORTS_DIR = os.path.join(WORKSPACE_DIR, "storage", "reports")
GDRIVE_INDEX_PATH = os.path.join(STORAGE_REPORTS_DIR, "index_sarmak_pemda_gdrive.json")
MASTER_JSON_PATH = os.path.join(STORAGE_REPORTS_DIR, "matriks_komparasi_lampiran_uu23.json")

def enrich_matriks_with_metadata():
    # 1. Load GDrive Index
    index_file = GDRIVE_INDEX_PATH
    with open(index_file, 'r', encoding='utf-8') as f:
        gdrive_index = json.load(f)

    print(f'Loaded {len(gdrive_index)} source files from GDrive index.')

    # Build matcher helper
    def find_source_meta(instansi_or_filename):
        if not instansi_or_filename:
            return None
        text = str(instansi_or_filename).lower()
        
        # 1. Exact filename match
        for item in gdrive_index:
            if item['filename'].lower() in text or text in item['filename'].lower():
                return item
                
        # 2. Match by daerah name keywords
        for item in gdrive_index:
            daerah_clean = item['daerah'].lower().replace('kab.', '').replace('kab', '').replace('prov.', '').replace('prov', '').replace('provinsi', '').replace('kota', '').strip()
            words = [w for w in re.split(r'[\s_]+', daerah_clean) if len(w) > 3]
            for w in words:
                if w in text:
                    return item
        return None

    # 2. Load Matriks Master
    matriks_path = MASTER_JSON_PATH
    with open(matriks_path, 'r', encoding='utf-8') as f:
        matriks_data = json.load(f)

    total_enriched = 0
    unique_sources_used = set()

    for bidang in matriks_data.get('data_komparasi', []):
        bidang_sources = []
        
        # K/L existing sources
        for u in bidang.get('usulan_kl_bidang', []):
            if u.get('file_url') and u.get('instansi'):
                bidang_sources.append({
                    'instansi': u.get('instansi'),
                    'daerah': u.get('instansi'),
                    'file_name': u.get('file_name') or u.get('instansi'),
                    'filename': u.get('file_name') or u.get('instansi'),
                    'file_id': u.get('file_id') or '',
                    'url': u.get('file_url'),
                    'gdrive_view_url': u.get('file_url'),
                    'format': 'XLSX' if 'xlsx' in str(u.get('file_name', '')).lower() else 'PDF'
                })

        # Enrich usulan_daerah_bidang
        for u in bidang.get('usulan_daerah_bidang', []):
            src_key = u.get('file_name') or u.get('daerah') or u.get('instansi') or u.get('sumber') or ''
            meta = find_source_meta(src_key)
            if meta:
                # Set direct file_url for compatibility
                u['file_url'] = meta['gdrive_view_url']
                u['file_name'] = meta['filename']
                u['file_id'] = meta['file_id']
                u['daerah_nama'] = meta['daerah']
                u['source_metadata'] = {
                    'daerah': meta['daerah'],
                    'filename': meta['filename'],
                    'format': meta['format'],
                    'file_id': meta['file_id'],
                    'size': meta['size'],
                    'pages_or_paragraphs': meta['pages_or_paragraphs'],
                    'gdrive_view_url': meta['gdrive_view_url'],
                    'gdrive_download_url': meta['gdrive_download_url'],
                    'local_path': meta['local_path']
                }
                total_enriched += 1
                unique_sources_used.add(meta['filename'])
                
                # Add to bidang sources if not present
                if meta['filename'] not in [s.get('filename') or s.get('file_name') for s in bidang_sources]:
                    bidang_sources.append({
                        'instansi': meta['daerah'],
                        'daerah': meta['daerah'],
                        'file_name': meta['filename'],
                        'filename': meta['filename'],
                        'file_id': meta['file_id'],
                        'url': meta['gdrive_view_url'],
                        'gdrive_view_url': meta['gdrive_view_url'],
                        'gdrive_download_url': meta['gdrive_download_url'],
                        'local_path': meta['local_path'],
                        'format': meta['format'],
                        'size': meta['size']
                    })

        bidang['dokumen_sumber_gdrive'] = bidang_sources

    # Update metadata
    if 'metadata' in matriks_data:
        matriks_data['metadata']['source_file_metadata_enriched'] = True
        matriks_data['metadata']['total_enriched_usulan_daerah'] = total_enriched
        matriks_data['metadata']['unique_gdrive_sources_count'] = len(unique_sources_used)

    # Save enriched master
    with open(matriks_path, 'w', encoding='utf-8') as f:
        json.dump(matriks_data, f, indent=2, ensure_ascii=False)

    print(f'[SUCCESS] Enriched Matriks Master JSON:')
    print(f' - Total usulan daerah with direct file_url & metadata: {total_enriched}')
    print(f' - Total unique GDrive sources: {len(unique_sources_used)}')

if __name__ == '__main__':
    enrich_matriks_with_metadata()
