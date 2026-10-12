#!/usr/bin/env python3
"""
Sinkronisasi Grand Master DIM Pemda (201 Butir dari 16 Pemda)
ke dalam Matriks Komparasi Batang Tubuh dan Matriks Komparasi Lampiran 32 Urusan UU 23/2014.
"""

import os
import sys
import json
import re
from datetime import datetime

BASE_DIR = "/home/aseps/MCP"
STORAGE_REPORTS_DIR = os.path.join(BASE_DIR, "storage", "reports")

DIM_PEMDA_PATH = os.path.join(STORAGE_REPORTS_DIR, "master_dim_pemda_uu23.json")
BATANG_TUBUH_PATH = os.path.join(STORAGE_REPORTS_DIR, "matriks_komparasi_batang_tubuh_uu23.json")
LAMPIRAN_PATH = os.path.join(STORAGE_REPORTS_DIR, "matriks_komparasi_lampiran_uu23.json")
INDEX_RELASI_PATH = os.path.join(STORAGE_REPORTS_DIR, "master_index_relasi_pemda_gdrive.json")

def load_json(path):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return None

def sync_pemda_data():
    print("=" * 80)
    print("SINKRONISASI GRAND MASTER DIM PEMDA KE BATANG TUBUH & LAMPIRAN 32 URUSAN")
    print("=" * 80)

    dim_pemda_data = load_json(DIM_PEMDA_PATH)
    if not dim_pemda_data:
        print(f"Error: {DIM_PEMDA_PATH} tidak ditemukan.")
        return

    bt_data = load_json(BATANG_TUBUH_PATH)
    if not bt_data:
        print(f"Error: {BATANG_TUBUH_PATH} tidak ditemukan.")
        return

    lampiran_data = load_json(LAMPIRAN_PATH)
    if not lampiran_data:
        print(f"Error: {LAMPIRAN_PATH} tidak ditemukan.")
        return

    dim_items = dim_pemda_data.get("items", [])
    print(f"Memuat {len(dim_items)} butir DIM Pemda terstandarisasi.")

    # 1. Update Batang Tubuh
    pasal_map = {}
    for entry in bt_data.get("data_komparasi_pasal", []):
        p_num = entry.get("pasal_nomor")
        if p_num is not None:
            pasal_map[p_num] = entry
            entry["usulan_daerah"] = []

    pasal_matching_rules = {
        "Kabupaten Bandung": [221, 222, 224, 229],
        "Kabupaten Minahasa Selatan": [67, 76, 208, 212],
        "Kabupaten Gunungkidul": [12, 15],
        "Kabupaten Gunung Kidul": [12, 15],
        "Kabupaten Kulon Progo": [18, 65, 91, 208, 331, 363],
        "Kabupaten Natuna": [27, 28, 29, 30],
        "Kabupaten Tapanuli Tengah": [27, 393, 395],
        "Kota Madiun": [12, 18, 391],
        "Kota Pontianak": [18],
        "Kota Samarinda": [360, 363],
        "Kota Yogyakarta": [221, 229],
        "Provinsi Kalimantan Barat": [361, 362],
        "Provinsi Kalimantan Utara": [31, 32, 44, 361],
        "Provinsi Sulawesi Selatan": [12, 15, 65, 91, 208],
        "Provinsi Bali": [12],
        "Provinsi Jawa Tengah": [62, 67, 76],
        "Provinsi Jawa Timur": [91, 92, 224, 245],
        "Jawa Tengah": [62, 67, 76]
    }

    total_bt_mapped = 0
    for dim_it in dim_items:
        daerah = dim_it["daerah"]
        pasal_terkait = dim_it.get("pasal_terkait", "")
        
        extracted_pasals = []
        p_nums = re.findall(r'pasal\s+(\d+)', pasal_terkait, re.IGNORECASE)
        if p_nums:
            extracted_pasals.extend([int(n) for n in p_nums])
        
        if not extracted_pasals:
            for d_name, p_list in pasal_matching_rules.items():
                if d_name.lower() in daerah.lower() or daerah.lower() in d_name.lower():
                    bidang_lower = dim_it.get("bidang_urusan", "").lower()
                    if "kecamatan" in bidang_lower or "kelurahan" in bidang_lower or "kemantren" in bidang_lower:
                        extracted_pasals.extend([p for p in p_list if p in [221, 222, 224, 229]])
                    elif "perangkat" in bidang_lower or "kepegawaian" in bidang_lower:
                        extracted_pasals.extend([p for p in p_list if p in [208, 212]])
                    elif "gwpp" in bidang_lower or "pengawasan" in bidang_lower or "gubernur" in bidang_lower:
                        extracted_pasals.extend([p for p in p_list if p in [91, 92, 245]])
                    elif "perbatasan" in bidang_lower or "dob" in bidang_lower:
                        extracted_pasals.extend([p for p in p_list if p in [31, 32, 44, 361, 362]])
                    elif "laut" in bidang_lower or "kepulauan" in bidang_lower or "pesisir" in bidang_lower:
                        extracted_pasals.extend([p for p in p_list if p in [27, 28, 29, 30]])
                    elif "kdh" in bidang_lower or "berhalangan" in bidang_lower:
                        extracted_pasals.extend([p for p in p_list if p in [62, 67, 76]])
                    else:
                        extracted_pasals.extend([p_list[0]])
                    break

        if not extracted_pasals:
            extracted_pasals = [12]

        for p_num in set(extracted_pasals):
            if p_num in pasal_map:
                p_entry = pasal_map[p_num]
                
                card = {
                    "id_dim": dim_it["id_dim"],
                    "daerah": dim_it["daerah"],
                    "tingkat_wilayah": dim_it["tingkat_wilayah"],
                    "instansi": dim_it["instansi_pengusul"],
                    "nomor_surat": dim_it["nomor_surat"],
                    "tanggal_surat": dim_it["tanggal_surat"],
                    "penandatangan": dim_it["penandatangan"],
                    "substansi": dim_it["pokok_substansi"],
                    "pokok_substansi": dim_it["pokok_substansi"],
                    "permasalahan": dim_it["permasalahan"],
                    "rekomendasi": dim_it["usulan_perubahan"],
                    "usulan_perubahan": dim_it["usulan_perubahan"],
                    "status_norma": dim_it["status_rekomendasi"],
                    "is_usulan_baru_bold": dim_it["format_visual"].get("has_bold", False),
                    "format_visual": dim_it["format_visual"],
                    "pilar_dim": dim_it["pilar_dim"],
                    "taksonomi_7_pilar": dim_it["taksonomi_7_pilar"],
                    "disposisi_kode": dim_it["disposisi_kode"],
                    "status_rekomendasi": dim_it["status_rekomendasi"],
                    "gdrive_url": dim_it["gdrive_url"],
                    "filename": dim_it["filename"],
                    "sumber_kutipan": dim_it["sumber_kutipan"]
                }
                if not any(x.get("id_dim") == card["id_dim"] for x in p_entry["usulan_daerah"]):
                    p_entry["usulan_daerah"].append(card)
                    total_bt_mapped += 1

    bt_data["metadata"]["total_usulan_daerah"] = total_bt_mapped
    bt_data["metadata"]["terakhir_diperbarui"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    bt_data["metadata"]["sumber_dim_daerah"] = f"master_dim_pemda_uu23.json ({len(dim_items)} Butir dari 16 Pemda)"

    with open(BATANG_TUBUH_PATH, "w", encoding="utf-8") as f:
        json.dump(bt_data, f, indent=2, ensure_ascii=False)
    print(f"✅ Batang Tubuh diperbarui: {total_bt_mapped} tautan usulan daerah terhubung ke pasal-pasal.")

    # 2. Update Matriks Lampiran 32 Urusan
    data_komparasi = lampiran_data.get("data_komparasi", [])
    total_lamp_mapped = 0

    # Bidang mapping keywords
    bidang_keywords = {
        "A": ["pendidikan", "sekolah", "guru", "kurikulum"],
        "B": ["kesehatan", "obat", "makanan", "farmasi", "rumah sakit", "puskesmas", "alkes"],
        "C": ["pekerjaan umum", "pupr", "jalan", "jembatan", "irigasi", "drainase", "air minum"],
        "D": ["perumahan", "permukiman", "kumuh", "mbr", "rusun", "hunian"],
        "E": ["ketenteraman", "ketertiban", "satpol pp", "damkar", "bencana"],
        "F": ["sosial", "pemberdayaan", "kemiskinan", "panti"],
        "G": ["tenaga kerja", "ketenagakerjaan", "pelatihan", "buruh", "vokasi", "migran"],
        "H": ["perempuan", "anak", "gender", "kekerasan"],
        "I": ["pangan", "cadangan pangan", "ketahanan pangan"],
        "J": ["pertanahan", "agraria", "redistribusi", "tanah", "sengketa"],
        "K": ["lingkungan hidup", "amdal", "sampah", "pencemaran", "keanekaragaman hayati"],
        "L": ["administrasi kependudukan", "adminduk", "ktp", "dukcapil"],
        "M": ["pemberdayaan masyarakat", "desa", "kelurahan", "posyandu"],
        "N": ["pengendalian penduduk", "kb", "bkkbn", "stunting"],
        "O": ["perhubungan", "transportasi", "terminal", "pelabuhan", "bandara", "lalu lintas"],
        "P": ["komunikasi", "informatika", "spbe", "digital", "internet", "sandi", "statistik"],
        "Q": ["koperasi", "umkm", "usaha mikro", "usaha kecil"],
        "R": ["penanaman modal", "investasi", "oss", "perizinan modal"],
        "S": ["pemuda", "olahraga", "sarana olahraga", "prasarana pemuda"],
        "T": ["kebudayaan", "cagar budaya", "kesenian", "adat"],
        "U": ["perpustakaan", "koleksi buku", "minat baca"],
        "V": ["kearsipan", "arsip", "anri"],
        "W": ["kelautan", "perikanan", "nelayan", "tangkap", "budidaya", "pesisir", "pulau-pulau kecil", "0-4 mil"],
        "X": ["pariwisata", "destinasi", "wisata", "ekonomi kreatif", "hotel"],
        "Y": ["pertanian", "perkebunan", "peternakan", "hortikultura", "pupuk", "benih"],
        "Z": ["kehutanan", "hutan", "tahura", "konservasi", "kayu"],
        "AA": ["energi", "sumber daya mineral", "esdm", "galian c", "tambang", "listrik"],
        "BB": ["perdagangan", "pasar", "ekspor", "impor", "metrologi"],
        "CC": ["perindustrian", "industri", "kawasan industri", "ikm"]
    }

    # Reset usulan_daerah_bidang in every bidang
    for b_item in data_komparasi:
        b_item["usulan_daerah_bidang"] = []
        b_kode = b_item.get("kode", "").upper()
        b_nama = (b_item.get("nama_bidang") or b_item.get("judul") or "").lower()
        sub_list = b_item.get("sub_urusan_list", [])

        # Reset sub_urusan usulan_daerah
        for sub_it in sub_list:
            sub_it["usulan_daerah"] = []

        # Cari usulan daerah yang cocok dengan bidang ini
        for dim_it in dim_items:
            d_bidang = dim_it.get("bidang_urusan", "").lower()
            d_sub = dim_it.get("sub_urusan", "").lower()
            d_text = (dim_it.get("pokok_substansi", "") + " " + dim_it.get("usulan_perubahan", "") + " " + dim_it.get("permasalahan", "")).lower()

            match = False
            # 1. Matching nama bidang langsung
            if d_bidang and (d_bidang in b_nama or b_nama in d_bidang):
                match = True
            # 2. Matching kode bidang keywords
            elif b_kode in bidang_keywords:
                for kw in bidang_keywords[b_kode]:
                    if kw in d_bidang or kw in d_sub or kw in d_text:
                        match = True
                        break

            if match:
                card_lamp = {
                    "id_dim": dim_it["id_dim"],
                    "daerah": dim_it["daerah"],
                    "daerah_nama": dim_it["instansi_pengusul"],
                    "tingkat_wilayah": dim_it["tingkat_wilayah"],
                    "provinsi": dim_it["provinsi"],
                    "file_name": dim_it["filename"],
                    "file_url": dim_it["gdrive_url"],
                    "nomor_surat": dim_it["nomor_surat"],
                    "tanggal_surat": dim_it["tanggal_surat"],
                    "penandatangan": dim_it["penandatangan"],
                    "substansi": dim_it["pokok_substansi"],
                    "permasalahan": dim_it["permasalahan"],
                    "rekomendasi": dim_it["usulan_perubahan"],
                    "format_visual": dim_it["format_visual"],
                    "taksonomi_7_pilar": dim_it["taksonomi_7_pilar"],
                    "pilar_dim": dim_it["pilar_dim"],
                    "disposisi_kode": dim_it["disposisi_kode"],
                    "status_rekomendasi": dim_it["status_rekomendasi"],
                    "keterangan": f"Usulan Pemda {dim_it['daerah']} (Taksonomi 7 Pilar DIM v2.0)",
                    "sumber_kutipan": dim_it["sumber_kutipan"]
                }
                
                # Masukkan ke bidang level
                if not any(x.get("id_dim") == card_lamp["id_dim"] for x in b_item["usulan_daerah_bidang"]):
                    b_item["usulan_daerah_bidang"].append(card_lamp)
                    total_lamp_mapped += 1

                # Masukkan juga ke sub-urusan spesifik jika cocok
                for sub_it in sub_list:
                    s_nama = (sub_it.get("nama") or "").lower()
                    if d_sub and (d_sub in s_nama or s_nama in d_sub):
                        if not any(x.get("id_dim") == card_lamp["id_dim"] for x in sub_it["usulan_daerah"]):
                            sub_it["usulan_daerah"].append(card_lamp)

    if "metadata" in lampiran_data:
        lampiran_data["metadata"]["total_usulan_daerah"] = total_lamp_mapped
        lampiran_data["metadata"]["terakhir_diperbarui"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with open(LAMPIRAN_PATH, "w", encoding="utf-8") as f:
        json.dump(lampiran_data, f, indent=2, ensure_ascii=False)
    print(f"✅ Lampiran 32 Urusan diperbarui: {total_lamp_mapped} kartu usulan daerah terpetakan ke bidang & sub-urusan.")

if __name__ == "__main__":
    if os.environ.get("MCP_ALLOW_LEGACY") != "1":
        raise SystemExit(
            "[DEPRECATED] sync_pemda_to_matriks_komparasi.py adalah mutator out-of-band (audit §4b/§4c). "
            "Gunakan scripts/matriks_pipeline/run_pipeline.py. Set MCP_ALLOW_LEGACY=1 untuk memaksa."
        )
    sync_pemda_data()
