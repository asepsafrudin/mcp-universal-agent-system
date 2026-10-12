"""Inject usulan Kalbar (Prov. Kalimantan Barat) ke Bidang D master JSON.

F-7 refactor: payload data (meta + 4 butir usulan) dipindah ke:
  configs/inject_payloads/kalbar_meta.json
  configs/inject_payloads/kalbar_usulan_D.json
Script ini hanya berisi LOGIKA inject, tanpa literal data inline.
"""
import json
import os

WORKSPACE_DIR = os.environ.get("MCP_WORKSPACE_DIR", "/home/aseps/MCP")
PAYLOAD_DIR = os.path.join(WORKSPACE_DIR, "configs", "inject_payloads")

def load_payload():
    with open(os.path.join(PAYLOAD_DIR, "kalbar_meta.json"), "r", encoding="utf-8") as f:
        kalbar_meta = json.load(f)
    with open(os.path.join(PAYLOAD_DIR, "kalbar_usulan_D.json"), "r", encoding="utf-8") as f:
        payload = json.load(f)
    kalbar_usulan_list = payload["usulan"]
    for u in kalbar_usulan_list:
        if u.get("source_metadata") == "META_REF:kalbar":
            u["source_metadata"] = kalbar_meta
    return kalbar_meta, kalbar_usulan_list

def inject_kalbar_perumahan():
    matriks_path = '/home/aseps/MCP/storage/reports/matriks_komparasi_lampiran_uu23.json'
    with open(matriks_path, 'r', encoding='utf-8') as f:
        matriks_data = json.load(f)

    kalbar_meta, kalbar_usulan_list = load_payload()

    for bidang in matriks_data.get('data_komparasi', []):
        if bidang.get('kode') == 'D' or 'PERUMAHAN' in bidang.get('nama_bidang', '').upper():
            # Add to dokumen_sumber_gdrive
            if 'dokumen_sumber_gdrive' not in bidang:
                bidang['dokumen_sumber_gdrive'] = []
            
            existing_doc_files = [d.get('file_name') or d.get('filename') for d in bidang['dokumen_sumber_gdrive']]
            if kalbar_meta['filename'] not in existing_doc_files:
                bidang['dokumen_sumber_gdrive'].append({
                    'instansi': kalbar_meta['daerah'],
                    'daerah': kalbar_meta['daerah'],
                    'file_name': kalbar_meta['filename'],
                    'filename': kalbar_meta['filename'],
                    'file_id': kalbar_meta['file_id'],
                    'url': kalbar_meta['gdrive_view_url'],
                    'gdrive_view_url': kalbar_meta['gdrive_view_url'],
                    'gdrive_download_url': kalbar_meta['gdrive_download_url'],
                    'local_path': kalbar_meta['local_path'],
                    'format': kalbar_meta['format'],
                    'size': kalbar_meta['size']
                })

            # Add usulan to usulan_daerah_bidang
            bidang['usulan_daerah_bidang'] = kalbar_usulan_list
            print(f"Injected {len(kalbar_usulan_list)} usulan items to Bidang {bidang['nama_bidang']}")
            break

    # Recalculate total_usulan_daerah
    total_usulan_daerah = sum(len(b.get('usulan_daerah_bidang', [])) for b in matriks_data.get('data_komparasi', []))
    matriks_data['metadata']['total_usulan_daerah'] = total_usulan_daerah
    print(f'Total Usulan Daerah in metadata updated to: {total_usulan_daerah}')

    with open(matriks_path, 'w', encoding='utf-8') as f:
        json.dump(matriks_data, f, indent=2, ensure_ascii=False)

    print('[SUCCESS] Bidang D Perumahan dan Permukiman successfully updated with Kalbar Red Text suggestions!')

if __name__ == '__main__':
    inject_kalbar_perumahan()
