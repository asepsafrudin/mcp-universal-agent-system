#!/usr/bin/env python3
"""
Skrip Penyempurnaan Ekstraksi Dokumen BPOM
Sumber:
- Google Drive ID: 10zMqK6VzGEmnopai10kVNQaxkU2bgDGa
- File Asli: MATRIKS USULAN PERUBAHAN UU 23 TAHUN 2014 BPOM_KIRIM.xlsx (.csv)
- Target: Menyempurnakan usulan K/L resmi dari Badan Pengawas Obat dan Makanan (BPOM)
  pada Bidang B (Kesehatan) dan Bidang Perdagangan di storage/reports/matriks_komparasi_lampiran_uu23.json
"""

import os
import json
import csv

MATRIKS_PATH = "/home/aseps/MCP/storage/reports/matriks_komparasi_lampiran_uu23.json"
BPOM_CSV = "/home/aseps/MCP/storage/reports/bpom_matriks.csv"
GDRIVE_FILE_ID = "10zMqK6VzGEmnopai10kVNQaxkU2bgDGa"
GDRIVE_VIEW_URL = f"https://docs.google.com/spreadsheets/d/{GDRIVE_FILE_ID}/edit?usp=sharing"

with open(MATRIKS_PATH, "r", encoding="utf-8") as f:
    master_data = json.load(f)

# Detail usulan BPOM hasil ekstraksi presisi
bpom_usulan_list = [
    {
        "instansi": "Badan Pengawas Obat dan Makanan (BPOM RI)",
        "file_name": "MATRIKS USULAN PERUBAHAN UU 23 TAHUN 2014 BPOM_KIRIM.xlsx",
        "file_url": GDRIVE_VIEW_URL,
        "substansi": "Pembinaan dan Pengawasan Terpadu Pre-Market & Post-Market Sediaan Farmasi",
        "permasalahan": "Pengawasan sediaan farmasi di era digital memerlukan penguatan integrasi data antara pusat dan daerah serta perlunya sertifikat distribusi obat sebagai syarat khusus.",
        "rekomendasi": "1. Pusat: Pembinaan dan/atau pengawasan pre-market dan post-market sediaan farmasi (termasuk sarana produksi dan distribusi), penerbitan sertifikat distribusi obat, serta koordinasi binwas dengan Pemda.\n2. Provinsi: Penghapusan izin UKOT (dialihkan ke OSS nasional) dan penambahan fungsi koordinasi binwas dengan Kab/Kota.\n3. Kab/Kota: Penghapusan izin UMOT dan penambahan mandat menindaklanjuti hasil pengawasan sediaan farmasi dari Balai POM.",
        "keterangan": "🔵 USULAN RESMI K/L (BPOM)",
        "source_metadata": {
            "instansi": "Badan Pengawas Obat dan Makanan (BPOM)",
            "filename": "MATRIKS USULAN PERUBAHAN UU 23 TAHUN 2014 BPOM_KIRIM.xlsx",
            "file_id": GDRIVE_FILE_ID,
            "gdrive_view_url": GDRIVE_VIEW_URL,
            "format": "XLSX"
        }
    },
    {
        "instansi": "Badan Pengawas Obat dan Makanan (BPOM RI)",
        "file_name": "MATRIKS USULAN PERUBAHAN UU 23 TAHUN 2014 BPOM_KIRIM.xlsx",
        "file_url": GDRIVE_VIEW_URL,
        "substansi": "Usulan Pembentukan Sub Urusan Baru: B.3. SUB URUSAN MAKANAN DAN MINUMAN",
        "permasalahan": "Pengawasan makanan dan minuman memiliki kompleksitas rantai pasok dan risiko KLB Keracunan Pangan yang tinggi sehingga mendesak dipisahkan menjadi Sub Urusan tersendiri.",
        "rekomendasi": "Membentuk Sub Urusan baru 'Makanan dan Minuman':\n• Pusat (BPOM): Pengawasan pre/post-market terintegrasi, Penanggulangan KLB Keracunan Pangan nasional, Pengelolaan sistem aplikasi SPP-IRT terintegrasi nasional, Koordinasi binwas dengan Pemda, dan Pemberdayaan masyarakat.\n• Provinsi: Koordinasi binwas makanan minuman dengan Kab/Kota, Peningkatan kapasitas Laboratorium Pengujian Makanan Minuman di Provinsi, dan Pemberdayaan masyarakat tingkat provinsi.\n• Kab/Kota: Penerbitan dan pengawasan SPP-IRT (PIRT), Penanggulangan KLB Keracunan Pangan daerah, Pengawasan post-market PIRT & pangan olahan siap saji, Peningkatan kapasitas lab pengujian kab/kota, Menindaklanjuti hasil pengawasan BPOM, dan Pemberdayaan kader masyarakat.",
        "keterangan": "🟢 RESTRUKTURISASI SUB-URUSAN BARU (BPOM)",
        "source_metadata": {
            "instansi": "Badan Pengawas Obat dan Makanan (BPOM)",
            "filename": "MATRIKS USULAN PERUBAHAN UU 23 TAHUN 2014 BPOM_KIRIM.xlsx",
            "file_id": GDRIVE_FILE_ID,
            "gdrive_view_url": GDRIVE_VIEW_URL,
            "format": "XLSX"
        }
    },
    {
        "instansi": "Badan Pengawas Obat dan Makanan (BPOM RI)",
        "file_name": "MATRIKS USULAN PERUBAHAN UU 23 TAHUN 2014 BPOM_KIRIM.xlsx",
        "file_url": GDRIVE_VIEW_URL,
        "substansi": "Harmonisasi Pengawasan Bahan Berbahaya & Mutu Barang Beredar di Pasar Tradisional/Modern",
        "permasalahan": "Peredaran bahan kimia berbahaya yang disalahgunakan pada pangan (formalin, boraks, rhodamin B) dan kosmetik ilegal di pasar daerah membutuhkan sinergi pengawasan perlindungan konsumen.",
        "rekomendasi": "Penegasan wewenang pengawasan barang beredar (termasuk obat, makanan, kosmetik, dan bahan berbahaya) pada Sub Urusan Perlindungan Konsumen & Standardisasi di tingkat Provinsi dan Kabupaten/Kota.",
        "keterangan": "🔵 HARMONISASI LINTAS URUSAN (BPOM - PERDAGANGAN)",
        "source_metadata": {
            "instansi": "Badan Pengawas Obat dan Makanan (BPOM)",
            "filename": "MATRIKS USULAN PERUBAHAN UU 23 TAHUN 2014 BPOM_KIRIM.xlsx",
            "file_id": GDRIVE_FILE_ID,
            "gdrive_view_url": GDRIVE_VIEW_URL,
            "format": "XLSX"
        }
    }
]

# Update Bidang B (Kesehatan)
for b in master_data.get("data_komparasi", []):
    if b.get("kode") == "B" or "KESEHATAN" in b.get("nama_bidang", "").upper():
        print(f"Updating Bidang {b.get('kode')} - {b.get('nama_bidang')}...")
        # Add GDrive source document if not present
        doc_sources = b.setdefault("dokumen_sumber_gdrive", [])
        if not any(d.get("file_id") == GDRIVE_FILE_ID for d in doc_sources):
            doc_sources.append({
                "instansi": "Badan Pengawas Obat dan Makanan (BPOM)",
                "filename": "MATRIKS USULAN PERUBAHAN UU 23 TAHUN 2014 BPOM_KIRIM.xlsx",
                "file_id": GDRIVE_FILE_ID,
                "url": GDRIVE_VIEW_URL,
                "gdrive_view_url": GDRIVE_VIEW_URL,
                "format": "XLSX"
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
                sub_kl.append({
                    "instansi": "Badan Pengawas Obat dan Makanan (BPOM)",
                    "substansi": "Pengawasan Pre-Post Market, Sertifikat Distribusi Obat & Pembentukan Sub-Urusan Makanan Minuman",
                    "rekomendasi": "Penghapusan UKOT/UMOT, Pengelolaan SPP-IRT, dan Penanggulangan KLB Keracunan Pangan terintegrasi.",
                    "gdrive_url": GDRIVE_VIEW_URL
                })
                sub["usulan_kl"] = sub_kl

    # Update Bidang Perdagangan
    if b.get("kode") == "T" or "PERDAGANGAN" in b.get("nama_bidang", "").upper():
        print(f"Updating Bidang {b.get('kode')} - {b.get('nama_bidang')} with BPOM Consumer Protection Link...")
        existing_kl = b.setdefault("usulan_kl_bidang", [])
        if not any("BPOM" in u.get("instansi", "").upper() for u in existing_kl):
            existing_kl.append(bpom_usulan_list[2])
            b["usulan_kl_bidang"] = existing_kl

with open(MATRIKS_PATH, "w", encoding="utf-8") as f:
    json.dump(master_data, f, indent=2, ensure_ascii=False)

print("✅ Sukses menyempurnakan ekstraksi BPOM pada matriks master!")
