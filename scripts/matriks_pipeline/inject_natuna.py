"""Inject usulan Kabupaten Natuna ke master JSON (per-domain routing).

F-7 refactor: payload dipindah ke:
  configs/inject_payloads/natuna_meta.json
  configs/inject_payloads/natuna_usulan_multi.json
Script ini hanya berisi LOGIKA inject, tanpa literal data inline.
"""
import json
import os

WORKSPACE_DIR = os.environ.get("MCP_WORKSPACE_DIR", "/home/aseps/MCP")
PAYLOAD_DIR = os.path.join(WORKSPACE_DIR, "configs", "inject_payloads")

def load_payload():
    with open(os.path.join(PAYLOAD_DIR, "natuna_meta.json"), "r", encoding="utf-8") as f:
        natuna_meta = json.load(f)
    with open(os.path.join(PAYLOAD_DIR, "natuna_usulan_multi.json"), "r", encoding="utf-8") as f:
        payload = json.load(f)
    domains = payload["domains"]
    for items in domains.values():
        for u in items:
            sm = u.get("source_metadata")
            if isinstance(sm, str) and sm.startswith("META_REF:natuna"):
                u["source_metadata"] = natuna_meta
    return natuna_meta, domains

def inject_natuna_proposals():
    matriks_path = '/home/aseps/MCP/storage/reports/matriks_komparasi_lampiran_uu23.json'
    with open(matriks_path, 'r', encoding='utf-8') as f:
        matriks_data = json.load(f)

    natuna_meta, domains = load_payload()
    natuna_kelautan = domains["kelautan"]
    natuna_pangan = domains["pangan"]
    natuna_naker = domains["naker"]
    natuna_lintas = domains["lintas"]

    total_injected = 0

    for bidang in matriks_data.get('data_komparasi', []):
        nama = bidang.get('nama_bidang', '').upper()
        kode = bidang.get('kode', '')
        
        target_proposals = []
        if 'KELAUTAN' in nama:
            target_proposals = natuna_kelautan
        elif 'PANGAN' in nama:
            target_proposals = natuna_pangan
        elif 'TENAGA KERJA' in nama:
            target_proposals = natuna_naker
        elif 'LINTAS' in nama or kode == 'LINTAS':
            target_proposals = natuna_lintas

        if target_proposals:
            if 'dokumen_sumber_gdrive' not in bidang:
                bidang['dokumen_sumber_gdrive'] = []
            
            existing_doc_files = [d.get('file_name') or d.get('filename') for d in bidang['dokumen_sumber_gdrive']]
            if natuna_meta['filename'] not in existing_doc_files:
                bidang['dokumen_sumber_gdrive'].append({
                    'instansi': natuna_meta['daerah'],
                    'daerah': natuna_meta['daerah'],
                    'file_name': natuna_meta['filename'],
                    'filename': natuna_meta['filename'],
                    'file_id': natuna_meta['file_id'],
                    'url': natuna_meta['gdrive_view_url'],
                    'gdrive_view_url': natuna_meta['gdrive_view_url'],
                    'gdrive_download_url': natuna_meta['gdrive_download_url'],
                    'local_path': natuna_meta['local_path'],
                    'format': natuna_meta['format'],
                    'size': natuna_meta['size']
                })

            if 'usulan_daerah_bidang' not in bidang:
                bidang['usulan_daerah_bidang'] = []

            # Append proposals
            for p in target_proposals:
                bidang['usulan_daerah_bidang'].append(p)
                total_injected += 1
            print(f"Added {len(target_proposals)} Natuna proposals to Bidang {nama}")

    # Update metadata
    total_usulan_daerah = sum(len(b.get('usulan_daerah_bidang', [])) for b in matriks_data.get('data_komparasi', []))
    matriks_data['metadata']['total_usulan_daerah'] = total_usulan_daerah

    with open(matriks_path, 'w', encoding='utf-8') as f:
        json.dump(matriks_data, f, indent=2, ensure_ascii=False)

    print(f'[SUCCESS] Injected {total_injected} Natuna proposals into Matriks Master JSON! Total usulan daerah: {total_usulan_daerah}')

if __name__ == '__main__':
    inject_natuna_proposals()
