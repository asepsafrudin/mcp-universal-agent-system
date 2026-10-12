#!/usr/bin/env python3
"""
DEPRECATED (audit §4b/§4c, 2026-10-12) — mutator out-of-band, BUKAN tahap pipeline.

Memperbarui dan mendeduplikasi sumber dokumen pada matriks_komparasi_lampiran_uu23.json
menggunakan master index Google Drive (24 K/L).

Script ini berada di luar `run_pipeline.py`; andai dijalankan ia memutasi master
tanpa tercatat di pipeline. Bila masih dibutuhkan, jalankan manual dgn
MCP_ALLOW_LEGACY=1 dan commit hasilnya secara eksplisit.
"""
import json
import os

if os.environ.get("MCP_ALLOW_LEGACY") != "1":
    raise SystemExit(
        "[DEPRECATED] dedup_and_enrich_lampiran.py adalah mutator out-of-band (audit §4b/§4c). "
        "Gunakan scripts/matriks_pipeline/run_pipeline.py. Set MCP_ALLOW_LEGACY=1 untuk memaksa."
    )

INDEX_PATH = "/home/aseps/MCP/storage/reports/index_sarmak_kl_gdrive.json"
LAMPIRAN_PATH = "/home/aseps/MCP/storage/reports/matriks_komparasi_lampiran_uu23.json"

with open(INDEX_PATH, "r", encoding="utf-8") as f:
    kl_master = json.load(f)

gdrive_files = kl_master.get("files", [])

with open(LAMPIRAN_PATH, "r", encoding="utf-8") as f:
    lampiran_data = json.load(f)

def clean_doc_label(doc):
    inst = doc.get("instansi") or doc.get("daerah") or "Dokumen"
    fname = doc.get("file_name") or doc.get("filename") or ""
    # Hapus prefix folder jika ada di nama file, e.g. "BPOM/MATRIKS..." -> "MATRIKS..."
    if "/" in fname:
        fname = fname.split("/")[-1]
    # Bersihkan nama instansi jika ada slash, e.g. "BPOM/MATRIKS..."
    if "/" in inst and ("BPOM" in inst or "Kementerian" in inst):
        inst = inst.split("/")[0]
    return inst, fname

def find_best_gdrive_match(instansi_str, filename_str):
    inst_low = instansi_str.lower()
    file_low = filename_str.lower()
    
    # Special BPOM rule
    if "bpom" in inst_low or "obat dan makanan" in inst_low or "pengawas obat" in inst_low:
        if "matriks" in file_low or "xlsx" in file_low:
            return "https://drive.google.com/file/d/10zMqK6VzGEmnopai10kVNQaxkU2bgDGa/view?usp=drivesdk", "MATRIKS USULAN PERUBAHAN UU 23 TAHUN 2014 BPOM_KIRIM.xlsx", "BPOM"
        if "surat" in file_low or "pdf" in file_low or "rekomendasi" in file_low:
            return "https://drive.google.com/file/d/1_-sUJ2x5Zv0nVUYJwPe-73HdTobwu1KI/view?usp=drivesdk", "Surat Masukan BPOM terkait Rekomendasi Arah Kebijakan UU 23/2014.pdf", "BPOM"
            
    # 1. Exact or partial filename match in master
    for gf in gdrive_files:
        if gf["filename"].lower() in file_low or file_low in gf["filename"].lower():
            return gf["gdrive_url"], gf["filename"], gf["instansi"]
            
    # 2. Instansi match
    for gf in gdrive_files:
        if gf["instansi"].lower() in inst_low or inst_low in gf["instansi"].lower():
            return gf["gdrive_url"], gf["filename"], gf["instansi"]
            
    return None, filename_str, instansi_str

data_list = lampiran_data.get("data_komparasi") or lampiran_data.get("bidang_list") or []

total_bidang = len(data_list)
total_deduped_sources = 0

for bidang in data_list:
    # 1. Deduplikasi & Enrich dokumen_sumber_gdrive
    raw_docs = bidang.get("dokumen_sumber_gdrive", [])
    deduped_docs = []
    seen_keys = set()
    
    for d in raw_docs:
        inst, fname = clean_doc_label(d)
        url = d.get("url") or d.get("gdrive_view_url") or ""
        
        match_url, match_fname, match_inst = find_best_gdrive_match(inst, fname)
        if match_url:
            url = match_url
            fname = match_fname
            inst = match_inst
            
        # Key untuk deduplikasi: kombinasi instansi bersih dan nama file bersih
        dedup_key = f"{inst.lower()}::{fname.lower()}"
        if dedup_key not in seen_keys:
            seen_keys.add(dedup_key)
            deduped_docs.append({
                "instansi": inst,
                "file_name": fname,
                "url": url,
                "type": "gdrive_direct_file" if "file/d/" in url else "gdrive_folder"
            })
            
    bidang["dokumen_sumber_gdrive"] = deduped_docs
    total_deduped_sources += len(deduped_docs)
    
    # 2. Update usulan_kl_bidang
    for uk in bidang.get("usulan_kl_bidang", []):
        inst = uk.get("instansi", "")
        fname = uk.get("file_name", "")
        match_url, match_fname, match_inst = find_best_gdrive_match(inst, fname)
        if match_url:
            uk["file_url"] = match_url
            uk["file_name"] = match_fname
            uk["source_metadata"] = {
                "type": "gdrive_direct_file" if "file/d/" in match_url else "gdrive_folder",
                "filename": match_fname,
                "gdrive_view_url": match_url
            }

with open(LAMPIRAN_PATH, "w", encoding="utf-8") as f:
    json.dump(lampiran_data, f, indent=2, ensure_ascii=False)

print(f"Berhasil membersihkan dan mendeduplikasi {total_bidang} bidang pada {LAMPIRAN_PATH}!")
print(f"Total sumber dokumen terverifikasi setelah deduplikasi: {total_deduped_sources}")
