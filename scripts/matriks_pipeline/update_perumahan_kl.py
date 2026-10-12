"""Update usulan K/L Bidang D (Kementerian PKP) di master JSON.

F-7 refactor: payload dipindah ke:
  configs/inject_payloads/pkp_usulan_D.json (1 butir, target_bidang=D)
Script ini hanya berisi LOGIKA update, tanpa literal data inline.
"""
import json
import os

WORKSPACE_DIR = os.environ.get("MCP_WORKSPACE_DIR", "/home/aseps/MCP")
PAYLOAD_DIR = os.path.join(WORKSPACE_DIR, "configs", "inject_payloads")

def load_payload():
    with open(os.path.join(PAYLOAD_DIR, "pkp_usulan_D.json"), "r", encoding="utf-8") as f:
        payload = json.load(f)
    return payload["target_bidang"], payload["usulan"]

def update_perumahan_kl():
    matriks_path = '/home/aseps/MCP/storage/reports/matriks_komparasi_lampiran_uu23.json'
    with open(matriks_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    target_kode, usulan_list = load_payload()

    for bidang in data.get('data_komparasi', []):
        if bidang.get('kode') == target_kode or 'PERUMAHAN' in bidang.get('nama_bidang', '').upper():
            # Update usulan_kl_bidang (replace with authoritative payload)
            bidang['usulan_kl_bidang'] = usulan_list
            print(f"Updated usulan_kl_bidang ({len(usulan_list)} butir) for Bidang {bidang['nama_bidang']}")
            break

    with open(matriks_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    print('[SUCCESS] Matriks Komparasi JSON updated with Kementerian PKP italic proposal details.')

if __name__ == '__main__':
    update_perumahan_kl()
