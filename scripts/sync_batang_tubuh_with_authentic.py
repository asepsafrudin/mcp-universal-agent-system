#!/usr/bin/env python3
"""
Sinkronisasi Matriks Komparasi Batang Tubuh UU 23/2014
dengan naskah otentik terverifikasi BPK RI (uu23_2014_naskah_asli.json):
- Update teks_eksisting dengan naskah otentik bersih (de-paginated & word fixed)
- Tambahkan structured_blocks untuk rendering hanging indent pada Kolom 1
"""

import os
import json

WORKSPACE_DIR = "/home/aseps/MCP"
NASKAH_ASLI_PATH = os.path.join(WORKSPACE_DIR, "storage/reports/uu23_2014_naskah_asli.json")
MATRIKS_BT_PATH = os.path.join(WORKSPACE_DIR, "storage/reports/matriks_komparasi_batang_tubuh_uu23.json")

def sync_batang_tubuh():
    print(f"Membaca naskah asli dari: {NASKAH_ASLI_PATH}")
    with open(NASKAH_ASLI_PATH, "r", encoding="utf-8") as f:
        asli_data = json.load(f)
        
    # Buat map pasal_nomor -> pasal_obj
    pasal_map = {}
    for bab in asli_data.get("bab_list", []):
        for p in bab.get("pasal_list", []):
            pasal_map[p.get("nomor")] = p
            
    print(f"Total pasal otentik terindeks: {len(pasal_map)}")
    
    if not os.path.exists(MATRIKS_BT_PATH):
        print(f"File {MATRIKS_BT_PATH} tidak ditemukan.")
        return
        
    with open(MATRIKS_BT_PATH, "r", encoding="utf-8") as f:
        matriks_data = json.load(f)
        
    pasal_komparasi = matriks_data.get("data_komparasi_pasal", [])
    print(f"Total pasal dalam matriks komparasi: {len(pasal_komparasi)}")
    
    updated_count = 0
    for item in pasal_komparasi:
        p_num = item.get("pasal_nomor")
        if p_num in pasal_map:
            p_asli = pasal_map[p_num]
            # Sinkronkan teks eksisting & structured blocks
            item["teks_eksisting"] = p_asli.get("teks_lengkap") or p_asli.get("isi", "")
            item["structured_blocks"] = p_asli.get("structured_blocks", [])
            item["penjelasan_resmi"] = p_asli.get("penjelasan", "Cukup jelas.")
            updated_count += 1
            
    print(f"Pasal yang berhasil disinkronkan dengan naskah otentik BPK: {updated_count}")
    
    # Update metadata
    if "metadata" in matriks_data:
        matriks_data["metadata"]["title"] = "Matriks Komparasi Batang Tubuh UU 23/2014 (411 Pasal Otentik BPK RI)"
        matriks_data["metadata"]["synced_with_authentic_bpk"] = True
        
    with open(MATRIKS_BT_PATH, "w", encoding="utf-8") as f:
        json.dump(matriks_data, f, indent=2, ensure_ascii=False)
        
    print(f"Sukses memperbarui {MATRIKS_BT_PATH}!")

if __name__ == "__main__":
    sync_batang_tubuh()
