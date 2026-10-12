#!/usr/bin/env python3
"""
Skrip Penyempurnaan Ekstraksi Dokumen BPOM
Sumber: MATRIKS USULAN PERUBAHAN UU 23 TAHUN 2014 BPOM_KIRIM.xlsx (GDrive)
Target: usulan K/L resmi BPOM pada Bidang B (Kesehatan) dan Perdagangan.

F-7 refactor: payload dipindah ke:
  configs/inject_payloads/bpom_meta.json
  configs/inject_payloads/bpom_usulan.json (3 butir + sub-level summary)
Catatan: import csv & BPOM_CSV lama ternyata dead code — dihapus.

Fix audit §4c (2026-10-12): blok "Bidang Perdagangan" dulu cek `kode == "T"`,
padahal skema kini PERDAGANGAN = "DD" (T = STATISTIK). Akibatnya usulan BPOM
Perlindungan Konsumen mendarat di STATISTIK. Kini: cek `"DD"`, dedup berbasis
`substansi` (bukan instansi), dan bersihkan salinan yang salah tempat dari
bidang non-perdagangan. Lihat audit-matriks-komparasi-lampiran.md §4c/§4d.
"""
import os
import json

MATRIKS_PATH = "/home/aseps/MCP/storage/reports/matriks_komparasi_lampiran_uu23.json"
WORKSPACE_DIR = os.environ.get("MCP_WORKSPACE_DIR", "/home/aseps/MCP")
PAYLOAD_DIR = os.path.join(WORKSPACE_DIR, "configs", "inject_payloads")

def load_payload():
    with open(os.path.join(PAYLOAD_DIR, "bpom_meta.json"), "r", encoding="utf-8") as f:
        bpom_meta = json.load(f)
    with open(os.path.join(PAYLOAD_DIR, "bpom_usulan.json"), "r", encoding="utf-8") as f:
        bpom_payload = json.load(f)
    for u in bpom_payload["usulan"]:
        if u.get("source_metadata") == "META_REF:bpom":
            u["source_metadata"] = bpom_meta
    return bpom_meta, bpom_payload

bpom_meta, bpom_payload = load_payload()
bpom_usulan_list = bpom_payload["usulan"]
GDRIVE_FILE_ID = bpom_meta["file_id"]
GDRIVE_VIEW_URL = bpom_meta["gdrive_view_url"]

with open(MATRIKS_PATH, "r", encoding="utf-8") as f:
    master_data = json.load(f)

# Update Bidang B (Kesehatan)
for b in master_data.get("data_komparasi", []):
    if b.get("kode") == "B" or "KESEHATAN" in b.get("nama_bidang", "").upper():
        print(f"Updating Bidang {b.get('kode')} - {b.get('nama_bidang')}...")
        # Add GDrive source document if not present (derived from bpom_meta payload)
        doc_sources = b.setdefault("dokumen_sumber_gdrive", [])
        if not any(d.get("file_id") == GDRIVE_FILE_ID for d in doc_sources):
            doc_sources.append({
                "instansi": bpom_meta["instansi"],
                "filename": bpom_meta["filename"],
                "file_id": bpom_meta["file_id"],
                "url": GDRIVE_VIEW_URL,
                "gdrive_view_url": GDRIVE_VIEW_URL,
                "format": bpom_meta["format"]
            })
        
        # Replace or update BPOM usulan in usulan_kl_bidang
        existing_kl = b.setdefault("usulan_kl_bidang", [])
        # Filter out older shallow BPOM entries
        existing_kl = [u for u in existing_kl if "BPOM" not in u.get("instansi", "").upper()]
        existing_kl.extend(bpom_usulan_list[:2]) # Add Sediaan Farmasi & Sub Urusan Baru Makanan Minuman
        b["usulan_kl_bidang"] = existing_kl
        
        # Update Sub Urusan Sediaan Farmasi & Makanan Minuman
        for sub in b.get("sub_urusan_list", []):
            if "SEDIAAN FARMASI" in sub.get("nama_sub_urusan", "").upper() or "MAKANAN" in sub.get("nama_sub_urusan", "").upper():
                sub_kl = sub.setdefault("usulan_kl", [])
                sub_kl = [u for u in sub_kl if "BPOM" not in u.get("instansi", "").upper()]
                sub_kl.append(bpom_payload['sub_level_summary'])
                sub["usulan_kl"] = sub_kl

    # Update Bidang Perdagangan.
    # Fix audit §4c: kode perdagangan = "DD" (bukan "T" yang berarti STATISTIK).
    consumer_substansi = bpom_usulan_list[2].get("substansi", "")
    is_perdagangan = b.get("kode") == "DD" or "PERDAGANGAN" in b.get("nama_bidang", "").upper()
    if is_perdagangan:
        print(f"Updating Bidang {b.get('kode')} - {b.get('nama_bidang')} with BPOM Consumer Protection Link...")
        existing_kl = b.setdefault("usulan_kl_bidang", [])
        # Dedup berbasis substansi (generator bisa sudah menaruh entri BPOM D.5 lain).
        if not any(u.get("substansi") == consumer_substansi for u in existing_kl):
            existing_kl.append(bpom_usulan_list[2])
            b["usulan_kl_bidang"] = existing_kl
    else:
        # Bersihkan salinan salah tempat (mis. sisa bug "T" = STATISTIK).
        existing_kl = b.get("usulan_kl_bidang", [])
        if any(u.get("substansi") == consumer_substansi for u in existing_kl):
            b["usulan_kl_bidang"] = [u for u in existing_kl if u.get("substansi") != consumer_substansi]
            print(f"  [cleanup] removed misplaced BPOM consumer-protection entry from Bidang {b.get('kode')} - {b.get('nama_bidang')}")

with open(MATRIKS_PATH, "w", encoding="utf-8") as f:
    json.dump(master_data, f, indent=2, ensure_ascii=False)

print("✅ Sukses menyempurnakan ekstraksi BPOM pada matriks master!")
