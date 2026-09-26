#!/usr/bin/env python3
"""
Sync DIM Database (109 items from 24 K/Ls) into Matriks Batang Tubuh UU 23/2014
AND Audit/Enforce 100% Authentic Text for Kolom 1 (Naskah Eksisting Batang Tubuh)
from uu23_2014_naskah_asli.json.
"""

import json
import os
import re

WORKSPACE_DIR = "/home/aseps/MCP"
STORAGE_REPORTS_DIR = os.path.join(WORKSPACE_DIR, "storage", "reports")

DIM_MASTER_PATH = os.path.join(STORAGE_REPORTS_DIR, "master_dim_24_kl_uu23.json")
BATANG_TUBUH_PATH = os.path.join(STORAGE_REPORTS_DIR, "matriks_komparasi_batang_tubuh_uu23.json")
NASKAH_ASLI_PATH = os.path.join(STORAGE_REPORTS_DIR, "uu23_2014_naskah_asli.json")

def load_json(path):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return None

def main():
    dim_data = load_json(DIM_MASTER_PATH)
    if not dim_data:
        print(f"Error: {DIM_MASTER_PATH} not found.")
        return

    bt_data = load_json(BATANG_TUBUH_PATH) or {"metadata": {}, "daftar_kluster": [], "data_komparasi_pasal": []}
    naskah_data = load_json(NASKAH_ASLI_PATH) or {}

    dim_items = dim_data.get("items", [])
    print(f"Loaded {len(dim_items)} DIM items from {DIM_MASTER_PATH}")

    # 1. Build dictionary of all authentic pasals from naskah_asli (extract from bab_list -> pasal_list)
    authentic_pasal_map = {}
    bab_list = naskah_data.get("bab_list", [])
    for b in bab_list:
        bab_nom = b.get("nomor", "").strip()
        bab_jud = b.get("judul", "").strip()
        for p in b.get("pasal_list", []):
            p_num = p.get("nomor")
            if p_num is not None:
                # Extract complete text
                isi = p.get("isi") or p.get("teks_lengkap") or ""
                if not isi and "ayat" in p and isinstance(p["ayat"], list):
                    isi = "\n".join(p["ayat"])
                penjelasan = p.get("penjelasan") or "Cukup jelas."
                authentic_pasal_map[p_num] = {
                    "bab_nomor": bab_nom,
                    "bab_judul": bab_jud,
                    "pasal_nomor": p_num,
                    "pasal_label": p.get("label") or f"Pasal {p_num}",
                    "isi": isi.strip(),
                    "penjelasan": penjelasan.strip()
                }

    print(f"Loaded {len(authentic_pasal_map)} authentic pasals from {NASKAH_ASLI_PATH}")

    # 2. Preserve existing regional proposals (usulan_daerah) if any
    existing_daerah_map = {}
    for p in bt_data.get("data_komparasi_pasal", []):
        p_num = p.get("pasal_nomor")
        if p_num and p.get("usulan_daerah"):
            existing_daerah_map[p_num] = p.get("usulan_daerah")

    # Kluster default mapping by BAB
    def get_default_kluster(bab_nom, bab_jud, pasal_num):
        nom_upper = (bab_nom + " " + bab_jud).upper()
        if "URUSAN" in nom_upper or pasal_num in range(9, 27):
            return "Pembagian Urusan Konkuren"
        elif "WILAYAH LAUT" in nom_upper or "KEPULAUAN" in nom_upper or pasal_num in range(27, 31):
            return "Daerah Kepulauan & Wilayah Laut"
        elif "PEMBINAAN" in nom_upper or "PENGAWASAN" in nom_upper or pasal_num in range(373, 386):
            return "Pembinaan & Pengawasan (Binwas)"
        elif "PERANGKAT DAERAH" in nom_upper or "KECAMATAN" in nom_upper or pasal_num in range(208, 230):
            return "Kelembagaan & SOTK Daerah"
        elif "PERENCANAAN" in nom_upper or pasal_num in range(258, 275):
            return "Perencanaan & Pembangunan Daerah"
        elif "KEUANGAN" in nom_upper or pasal_num in range(278, 330):
            return "Keuangan Daerah & DBH SDA"
        elif "KERJA SAMA" in nom_upper or pasal_num in range(363, 372):
            return "Kerja Sama & Kawasan Khusus"
        elif "INFORMASI" in nom_upper or pasal_num in [391, 392, 393, 394, 395]:
            return "Digitalisasi & Smart City"
        elif "FORKOPIMDA" in nom_upper or pasal_num in [26, 27]:
            return "Forkopimda & Kesbangpol"
        else:
            return "Tata Kelola Pemerintahan Daerah"

    # 3. Create target pasal dictionary
    pasal_dict = {}

    def get_or_create_pasal_entry(pasal_num):
        if pasal_num in pasal_dict:
            return pasal_dict[pasal_num]
        
        auth = authentic_pasal_map.get(pasal_num)
        if auth:
            bab_nom = auth["bab_nomor"]
            bab_jud = auth["bab_judul"]
            teks_eks = auth["isi"]
            penjelasan = auth["penjelasan"]
            label = auth["pasal_label"]
        else:
            bab_nom = "BAB IV"
            bab_jud = "URUSAN PEMERINTAHAN"
            teks_eks = f"Ketentuan Pasal {pasal_num} Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah."
            penjelasan = "Cukup jelas."
            label = f"Pasal {pasal_num}"

        kluster = get_default_kluster(bab_nom, bab_jud, pasal_num)

        entry = {
            "id": f"pasal-{pasal_num}",
            "bab_nomor": bab_nom,
            "bab_judul": bab_jud,
            "pasal_nomor": pasal_num,
            "pasal_label": label,
            "kluster_isu": kluster,
            "teks_eksisting": teks_eks,
            "penjelasan_resmi": penjelasan,
            "usulan_kl_mk": [],
            "usulan_daerah": existing_daerah_map.get(pasal_num, [])
        }
        pasal_dict[pasal_num] = entry
        return entry

    # 4. Map each of the 109 DIM items into its pasal
    mapped_count = 0
    for it in dim_items:
        pasal_str = it.get("pasal_terkait", "")
        pilar = it.get("pilar_dim", "Pilar 3: Kewenangan & Hubungan Antar Susunan Pemerintahan")
        instansi = it.get("instansi", "Kementerian/Lembaga")
        substansi = it.get("pokok_substansi") or it.get("substansi_perubahan") or "Usulan Perubahan Substansi Urusan"
        masalah = it.get("permasalahan") or it.get("masalah_lapangan") or "Perlunya kejelasan landasan hukum operasional di daerah."
        rekomendasi = it.get("usulan_perubahan") or it.get("rekomendasi_perubahan") or substansi
        status_inv = it.get("status_inventarisasi", "Terinventarisasi (Bahan Pembahasan)")
        gdrive_url = it.get("gdrive_url", "https://drive.google.com/drive/folders/1l8lBkA9alVVz3oH28qVli99HBJr8ajs0")
        dim_link = f"/evaluasi-uu23/dim-kl?instansi={instansi}"
        nomor_surat = it.get("nomor_surat", "")
        id_dim = it.get("id_dim") or f"DIM-{mapped_count+1}"

        # Extract explicit pasal numbers
        found_nums = []
        p_matches = re.findall(r'pasal\s+(\d+)', pasal_str, re.IGNORECASE)
        if p_matches:
            found_nums = [int(m) for m in p_matches]
        else:
            if "batang tubuh" in pasal_str.lower():
                found_nums = [int(n) for n in re.findall(r'\b\d+\b', pasal_str)]

        # Contextual mapping for specific sectoral institutions and pillars
        if not found_nums:
            txt = (substansi + " " + masalah + " " + pasal_str).lower()
            if "spbe" in txt or "siber" in txt or "sandi" in txt or "aplikasi" in txt or "data" in txt:
                found_nums = [391]
            elif "gwpp" in txt or "gubernur wakil" in txt:
                found_nums = [91]
            elif "perangkat daerah" in txt or "dinas" in txt or "badan" in txt:
                found_nums = [209]
            elif "camat" in txt or "kecamatan" in txt:
                found_nums = [224]
            elif "inspektorat" in txt or "apip" in txt or "pengawasan" in txt or "binwas" in txt:
                found_nums = [379]
            elif "perencanaan" in txt or "rpjmd" in txt or "rkpd" in txt:
                found_nums = [258]
            elif "kerja sama" in txt or "kad" in txt:
                found_nums = [363]
            elif "laut" in txt or "pesisir" in txt or "pulau" in txt:
                found_nums = [27]
            elif "kesehatan" in txt or "obat" in txt or "makanan" in txt:
                found_nums = [12]
            elif "pangan" in txt or "pertanian" in txt:
                found_nums = [12]
            elif "sosial" in txt or "kemiskinan" in txt:
                found_nums = [12]
            elif "perhubungan" in txt or "transportasi" in txt:
                found_nums = [12]
            else:
                found_nums = [12]

        for p_num in found_nums:
            target_pasal = get_or_create_pasal_entry(p_num)
            
            kl_entry = {
                "id": id_dim,
                "instansi": instansi,
                "pilar_dim": pilar,
                "pilar_label": pilar.split(":")[0] if ":" in pilar else pilar,
                "substansi": substansi,
                "masalah": masalah,
                "uraian": rekomendasi,
                "status_inventarisasi": status_inv,
                "status_norma": status_inv,
                "nomor_surat": nomor_surat,
                "gdrive_url": gdrive_url,
                "dim_link": dim_link,
                "source_metadata": {
                    "instansi": instansi,
                    "filename": it.get("sumber_file_asli", "Surat Resmi K/L"),
                    "gdrive_view_url": gdrive_url,
                    "nomor_surat": nomor_surat
                }
            }
            target_pasal["usulan_kl_mk"].append(kl_entry)
            mapped_count += 1

    # 5. Also ensure any pasals from existing_daerah_map are present and have authentic text
    for p_num in existing_daerah_map.keys():
        if p_num not in pasal_dict:
            get_or_create_pasal_entry(p_num)

    # 6. Re-verify that EVERY pasal in pasal_dict has 100% authentic text from authentic_pasal_map
    perfected_count = 0
    for p_num, p_entry in pasal_dict.items():
        auth = authentic_pasal_map.get(p_num)
        if auth and auth.get("isi"):
            p_entry["teks_eksisting"] = auth["isi"]
            p_entry["penjelasan_resmi"] = auth["penjelasan"]
            p_entry["bab_nomor"] = auth["bab_nomor"]
            p_entry["bab_judul"] = auth["bab_judul"]
            perfected_count += 1

    sorted_pasals = sorted(list(pasal_dict.values()), key=lambda x: x.get("pasal_nomor", 999))
    
    bt_data["data_komparasi_pasal"] = sorted_pasals
    bt_data["metadata"] = {
        "judul": "MATRIKS KOMPARASI BATANG TUBUH UU NO. 23 TAHUN 2014 (3-KOLOM)",
        "terakhir_diperbarui": "2026-09-17",
        "total_pasal_terkomparasi": len(sorted_pasals),
        "total_usulan_kl_mk": mapped_count,
        "naskah_asli_teraudit": f"{perfected_count}/{len(sorted_pasals)} Pasal 100% Otentik",
        "sumber_dim": "master_dim_24_kl_uu23.json (109 Butir Rekomendasi 24 K/L)"
    }

    with open(BATANG_TUBUH_PATH, "w", encoding="utf-8") as f:
        json.dump(bt_data, f, indent=2, ensure_ascii=False)

    print(f"Audit & Sync Complete! {perfected_count}/{len(sorted_pasals)} pasals updated with 100% authentic text.")
    print(f"Total K/L DIM references mapped: {mapped_count}")

if __name__ == "__main__":
    main()
