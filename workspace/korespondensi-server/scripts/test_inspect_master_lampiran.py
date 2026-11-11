import json
import os

MASTER_PATH = "/home/aseps/MCP/storage/reports/matriks_komparasi_lampiran_uu23.json"

with open(MASTER_PATH, "r", encoding="utf-8") as f:
    master = json.load(f)

data_komparasi = master.get("data_komparasi", [])
print(f"Total Bidang Komparasi: {len(data_komparasi)}")

for bidang in data_komparasi[:3]: # inspect first 3
    kode = bidang.get("kode")
    nama = bidang.get("nama_bidang")
    print(f"\n=== HURUF {kode}: {nama} ===")
    for sub in bidang.get("sub_urusan_list", []):
        no = sub.get("nomor")
        nama_sub = sub.get("nama_sub_urusan")
        kew = sub.get("kewenangan_eksisting", {})
        usul = sub.get("usulan_perubahan_kewenangan", [])
        print(f"  [{no}] {nama_sub} -> {len(usul)} usulan perubahan")
        # print kewenangan sample
        for level in ["pusat", "provinsi", "kab_kota"]:
            butir = kew.get(level, {}).get("butir", [])
            print(f"     {level}: {len(butir)} butir eksisting")
