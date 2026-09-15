#!/usr/bin/env python3
"""
Membangun master index K/L Google Drive dan memperbarui matriks komparasi batang tubuh UU 23/2014.
"""
import json
import re
import os

RAW_ENTRIES = [
    {"no": 1, "instansi": "Kementerian Sosial", "filename": "Sarmak Kemensos.pdf", "tipe": "PDF", "ukuran": "8.7 MB", "gdrive_url": "https://drive.google.com/file/d/1f81k-thcxG6lDZriuvvzrQHbAIO0385A/view?usp=drivesdk"},
    {"no": 2, "instansi": "Kem Pertahanan", "filename": "sarmak.pdf", "tipe": "PDF", "ukuran": "268 KB", "gdrive_url": "https://drive.google.com/file/d/1DlCzpMd1VBTK-XWG1rnHBBInDZPnoyIk/view?usp=drivesdk"},
    {"no": 3, "instansi": "ANRI", "filename": "Surat Sestama ANRI kepada Dirjen Otoda terkait UU Pemerintahan Daerah.pdf", "tipe": "PDF", "ukuran": "641 KB", "gdrive_url": "https://drive.google.com/file/d/1vVIXrEMvFKhgDGblKI0Okyjj_cO1mYii/view?usp=drivesdk"},
    {"no": 4, "instansi": "Kemenko Polkam", "filename": "Rekomendasi UU Nomor 23 Tahun 2014_POLKAM.pdf", "tipe": "PDF", "ukuran": "3.0 MB", "gdrive_url": "https://drive.google.com/file/d/1ySxY1xj-zJQOzEpQkQJsiYO5y0-6zuLr/view?usp=drivesdk"},
    {"no": 5, "instansi": "BSSN", "filename": "Sarmak BSSN.pdf", "tipe": "PDF", "ukuran": "5.1 MB", "gdrive_url": "https://drive.google.com/file/d/1yFzKCBHVenevHG96tf7qfI5KABb9_XcA/view?usp=drivesdk"},
    {"no": 6, "instansi": "Kemenko Pangan", "filename": "Sarmak Kemenko bidang pangan.pdf", "tipe": "PDF", "ukuran": "529 KB", "gdrive_url": "https://drive.google.com/file/d/1JHId_CPi_HhsXWfyW9W3dUVdX6c8vQBK/view?usp=drivesdk"},
    {"no": 7, "instansi": "Kementerian Ketenagakerjaan", "filename": "Surat Penyampaian Usulan Tim dan Rekomendasi Perubahan UU Nomor 23 Tahun 2014.pdf", "tipe": "PDF", "ukuran": "5.5 MB", "gdrive_url": "https://drive.google.com/file/d/18UwGj666XA0-1FJjmN735ZRppQ1PVrJp/view?usp=drivesdk"},
    {"no": 8, "instansi": "Badan Pangan Nasional", "filename": "Matriks Usulan Perubahan UU No 23 Tahun 2014_FINAL.pdf", "tipe": "PDF", "ukuran": "199 KB", "gdrive_url": "https://drive.google.com/file/d/1LKYe__pd27xRs40lrV6tEQfXKRphNtaE/view?usp=drivesdk"},
    {"no": 8, "instansi": "Badan Pangan Nasional", "filename": "Penyampaian Saran dan Masukan atas usulan Perubahan UU 23/2014 (1).pdf", "tipe": "PDF", "ukuran": "366 KB", "gdrive_url": "https://drive.google.com/file/d/19YI4Fz5bbe5XM2a-lYWiECP0qBBIjj_k/view?usp=drivesdk"},
    {"no": 9, "instansi": "Kementerian Perdagangan 2024", "filename": "Copy of Kementerian Perdagangan.pdf", "tipe": "PDF", "ukuran": "646 KB", "gdrive_url": "https://drive.google.com/file/d/1rov0kq9ix2kZiD6Jhr6Cjn3fb1_a1p4M/view?usp=drivesdk"},
    {"no": 10, "instansi": "Kementerian Agraria 2024", "filename": "Copy of SD 2897 PENY REVISI UU 23 TH 2014 Kirim.pdf", "tipe": "PDF", "ukuran": "850 KB", "gdrive_url": "https://drive.google.com/file/d/1fDo75spKfqxD_4REBEKW86Y1yzJvICHV/view?usp=drivesdk"},
    {"no": 11, "instansi": "Kementerian Pertanian 2024", "filename": "Copy of SURAT PLT SEKJEN KEMENTAN - PENYAMPAIAN MASUKAN...pdf", "tipe": "PDF", "ukuran": "1.6 MB", "gdrive_url": "https://drive.google.com/file/d/1IwKvbK9bY7fBE_ZBScf_O2kC945BtS2l/view?usp=drivesdk"},
    {"no": 12, "instansi": "Kemenko Perekonomian", "filename": "kementerian koordinator perekonomian.pdf", "tipe": "PDF", "ukuran": "5.3 MB", "gdrive_url": "https://drive.google.com/file/d/103bQCAT791PH7voj6f3tnk-ZY-m55rMM/view?usp=drivesdk"},
    {"no": 13, "instansi": "Kementerian Perhubungan", "filename": "MASUKAN PERUB UU23 ALL.pdf", "tipe": "PDF", "ukuran": "174 KB", "gdrive_url": "https://drive.google.com/file/d/1Gf3VAu7LYjWNPhOeAz0sip4lhfF0V-hJ/view?usp=drivesdk"},
    {"no": 13, "instansi": "Kementerian Perhubungan", "filename": "Surat Rekomendasi Arah Kebijakan Penyelenggaraan Otonomi Daerah.pdf", "tipe": "PDF", "ukuran": "62 KB", "gdrive_url": "https://drive.google.com/file/d/1QF8mLItmQaEnUGFjguv8BFV6_jKz7maO/view?usp=drivesdk"},
    {"no": 14, "instansi": "Bappenas", "filename": "B-16849 Surat Penyampaian Masukan Revisi UU 23/SPM Sampah.signed.pdf", "tipe": "PDF", "ukuran": "151 KB", "gdrive_url": "https://drive.google.com/file/d/1s_dSd0UQ27VuBX85MQPLnZvOHRNVlXfl/view?usp=drivesdk"},
    {"no": 14, "instansi": "Bappenas", "filename": "Penyampaian Masukan UU Pemda_sign.pdf", "tipe": "PDF", "ukuran": "569 KB", "gdrive_url": "https://drive.google.com/file/d/1mxc3G_aa1J0DIFJJV8RjtBbYGEcSiilI/view?usp=drivesdk"},
    {"no": 15, "instansi": "Kementerian Pelindungan Pekerja Migran Indonesia", "filename": "Masukan.pdf", "tipe": "PDF", "ukuran": "499 KB", "gdrive_url": "https://drive.google.com/file/d/129ELvLEWXYPF0DG6djUSt8xhtoTHg0JA/view?usp=drivesdk"},
    {"no": 16, "instansi": "Kementerian Pemuda dan Olahraga", "filename": "matriks (Google Doc)", "tipe": "GDoc", "ukuran": "—", "gdrive_url": "https://docs.google.com/document/d/12dZIjIeyDAbmGKj8Ofx4AQmGrpTQ8P7Xh4UALn0pKCI/edit?usp=drivesdk"},
    {"no": 16, "instansi": "Kementerian Pemuda dan Olahraga", "filename": "penyampaian nama pejabat.pdf", "tipe": "PDF", "ukuran": "172 KB", "gdrive_url": "https://drive.google.com/file/d/10nnyKT6eGy5uWlUAhMUeXEumqo7SU0jz/view?usp=drivesdk"},
    {"no": 16, "instansi": "Kementerian Pemuda dan Olahraga", "filename": "penyampaian masukan.pdf", "tipe": "PDF", "ukuran": "167 KB", "gdrive_url": "https://drive.google.com/file/d/10mIMmQHKUAUr30jhWLCxcU2X9J8TmHkE/view?usp=drivesdk"},
    {"no": 16, "instansi": "Kementerian Pemuda dan Olahraga", "filename": "matriks (Word)", "tipe": "DOCX", "ukuran": "23 KB", "gdrive_url": "https://drive.google.com/file/d/10py_-Gcpj3w7gcasBC6dT-SULda24-8K/view?usp=drivesdk"},
    {"no": 17, "instansi": "Kementerian Kelautan dan Perikanan", "filename": "Bagi Tanggapan dan Anggota Tim Penyusun...20250514212211.pdf", "tipe": "PDF", "ukuran": "899 KB", "gdrive_url": "https://drive.google.com/file/d/1e0i3rItFNGjL33uqdPTC_rM1lkYNZ_cw/view?usp=drivesdk"},
    {"no": 18, "instansi": "Kementerian Komunikasi dan Digital", "filename": "Bagi B-1925 - Surat Penyampaian Masukan Rekomendasi Arah Kebijakan RUU Pemda TTE.pdf", "tipe": "PDF", "ukuran": "222 KB", "gdrive_url": "https://drive.google.com/file/d/1e2AfHjXDOFATavDIXwUowEW0sToZmx6-/view?usp=drivesdk"},
    {"no": 19, "instansi": "Kementerian Perumahan › Masukan 2026", "filename": "Bagi Surat Penyampaian Hasil kesepakatan Revisi UU Pemda.pdf", "tipe": "PDF", "ukuran": "21.6 MB", "gdrive_url": "https://drive.google.com/file/d/1tRFmbOJn69d27IGbYjS6BzgZDfhWhCyI/view?usp=drivesdk"},
    {"no": 19, "instansi": "Kementerian Perumahan › Masukan 2025", "filename": "Bagi HK0102-Sj.632 - Penyampaian Rekomendasi Arah Kebijakan...pdf", "tipe": "PDF", "ukuran": "8.1 MB", "gdrive_url": "https://drive.google.com/file/d/1dLtyrvqkLEwXvBNwoyNAp1odT_EnPATu/view?usp=drivesdk"},
    {"no": 19, "instansi": "Kementerian Perumahan › Masukan 2024", "filename": "Copy of Bagi Usulan Masukan Terkait Rencana Revisi UU No 23 Tahun 2014.pdf", "tipe": "PDF", "ukuran": "1.2 MB", "gdrive_url": "https://drive.google.com/file/d/1nnTxOBYeIhe_bFqTv1m3GcfcI__z2re2/view?usp=drivesdk"},
    {"no": 20, "instansi": "Kementerian Ekonomi Kreatif", "filename": "Bagi Surat Penyampaian Rekomendasi dan Usulan...(Google Doc)", "tipe": "GDoc", "ukuran": "—", "gdrive_url": "https://docs.google.com/document/d/192z-mmnzpiOE2AlbvhCh2blzwvtBXPB2EVg2ApY1glo/edit?usp=drivesdk"},
    {"no": 20, "instansi": "Kementerian Ekonomi Kreatif", "filename": "Bagi Surat Penyampaian Rekomendasi dan Usulan...pdf", "tipe": "PDF", "ukuran": "145 KB", "gdrive_url": "https://drive.google.com/file/d/1dTqdsC1ifzxZ4VF1vhZoZ6oEV1xPWtlV/view?usp=drivesdk"},
    {"no": 21, "instansi": "BPOM", "filename": "Surat Masukan BPOM terkait Rekomendasi Arah Kebijakan UU 23/2014.pdf", "tipe": "PDF", "ukuran": "226 KB", "gdrive_url": "https://drive.google.com/file/d/1_-sUJ2x5Zv0nVUYJwPe-73HdTobwu1KI/view?usp=drivesdk"},
    {"no": 21, "instansi": "BPOM", "filename": "MATRIKS USULAN PERUBAHAN UU 23 TAHUN 2014 BPOM_KIRIM.xlsx", "tipe": "XLSX", "ukuran": "70 KB", "gdrive_url": "https://drive.google.com/file/d/10zMqK6VzGEmnopai10kVNQaxkU2bgDGa/view?usp=drivesdk"},
    {"no": 22, "instansi": "Kemendikdasmen", "filename": "DOC-20250516-WA0003_250516_110828.pdf", "tipe": "PDF", "ukuran": "121 KB", "gdrive_url": "https://drive.google.com/file/d/1y5mLswIoLQ97zp-BpOP6fS7-GKnMrRym/view?usp=drivesdk"},
    {"no": 23, "instansi": "Kementerian PU", "filename": "Penyampaian Masukan dan Tim Penyusun Arah Kebijakan...pdf", "tipe": "PDF", "ukuran": "5.0 MB", "gdrive_url": "https://drive.google.com/file/d/1zTcJ74D7ajA3Iz0aIPbIA4wfmeou0fTZ/view?usp=drivesdk"},
    {"no": 24, "instansi": "Kementerian Kependudukan/BKKBN", "filename": "Kajian Akademik Urusan Kependudukan dan Pembangunan Keluarga...pdf", "tipe": "PDF", "ukuran": "1.8 MB", "gdrive_url": "https://drive.google.com/file/d/1qQe8biPgckiKUh6u6XsvkmZbcBFQgfky/view?usp=drivesdk"},
    {"no": 24, "instansi": "Kementerian Kependudukan/BKKBN", "filename": "Gabungan Lampiran_edit.pdf", "tipe": "PDF", "ukuran": "2.2 MB", "gdrive_url": "https://drive.google.com/file/d/1eTidKz1TUutZc5tNRDFLiUqNjPA0xkWh/view?usp=drivesdk"},
    {"no": 24, "instansi": "Kementerian Kependudukan/BKKBN", "filename": "BKKBN jawaban surat ke kemendagri.pdf", "tipe": "PDF", "ukuran": "123 KB", "gdrive_url": "https://drive.google.com/file/d/1pB3J6lPryv8FWYQLMypz7-Q5OC94Ckj3/view?usp=drivesdk"}
]

# 1. Simpan master index
index_path = "/home/aseps/MCP/storage/reports/index_sarmak_kl_gdrive.json"
with open(index_path, "w", encoding="utf-8") as f:
    json.dump({
        "parent_folder_name": "Rekomendasi UU 23/2014",
        "parent_folder_id": "1l8lBkA9alVVz3oH28qVli99HBJr8ajs0",
        "total_instansi": 24,
        "total_files": len(RAW_ENTRIES),
        "files": RAW_ENTRIES
    }, f, indent=2, ensure_ascii=False)
print(f"Master index tersimpan di {index_path} ({len(RAW_ENTRIES)} files)")

# Helper mapping instansi ke file list
instansi_map = {}
for e in RAW_ENTRIES:
    # normalize key
    key = e["instansi"].lower()
    if key not in instansi_map:
        instansi_map[key] = []
    instansi_map[key].append(e)

def find_gdrive_match(instansi_name, usulan_text=""):
    name_low = instansi_name.lower()
    
    # Matching rules
    if "bappenas" in name_low:
        if "sampah" in usulan_text.lower() or "spm" in usulan_text.lower():
            return "https://drive.google.com/file/d/1s_dSd0UQ27VuBX85MQPLnZvOHRNVlXfl/view?usp=drivesdk", "B-16849 Surat Penyampaian Masukan Revisi UU 23/SPM Sampah.signed.pdf"
        return "https://drive.google.com/file/d/1mxc3G_aa1J0DIFJJV8RjtBbYGEcSiilI/view?usp=drivesdk", "Penyampaian Masukan UU Pemda_sign.pdf"
    
    if "kominfo" in name_low or "komunikasi" in name_low or "digital" in name_low:
        return "https://drive.google.com/file/d/1e2AfHjXDOFATavDIXwUowEW0sToZmx6-/view?usp=drivesdk", "Bagi B-1925 - Surat Penyampaian Masukan Rekomendasi Arah Kebijakan RUU Pemda TTE.pdf"
        
    if "bpom" in name_low:
        return "https://drive.google.com/file/d/1_-sUJ2x5Zv0nVUYJwPe-73HdTobwu1KI/view?usp=drivesdk", "Surat Masukan BPOM terkait Rekomendasi Arah Kebijakan UU 23/2014.pdf"
        
    if "pangan" in name_low:
        if "kemenko" in name_low:
            return "https://drive.google.com/file/d/1JHId_CPi_HhsXWfyW9W3dUVdX6c8vQBK/view?usp=drivesdk", "Sarmak Kemenko bidang pangan.pdf"
        return "https://drive.google.com/file/d/1LKYe__pd27xRs40lrV6tEQfXKRphNtaE/view?usp=drivesdk", "Matriks Usulan Perubahan UU No 23 Tahun 2014_FINAL.pdf"
        
    if "perhubungan" in name_low or "kemenhub" in name_low:
        return "https://drive.google.com/file/d/1Gf3VAu7LYjWNPhOeAz0sip4lhfF0V-hJ/view?usp=drivesdk", "MASUKAN PERUB UU23 ALL.pdf"
        
    if "tenaga kerja" in name_low or "ketenagakerjaan" in name_low or "kemenaker" in name_low:
        return "https://drive.google.com/file/d/18UwGj666XA0-1FJjmN735ZRppQ1PVrJp/view?usp=drivesdk", "Surat Penyampaian Usulan Tim dan Rekomendasi Perubahan UU Nomor 23 Tahun 2014.pdf"
        
    if "perumahan" in name_low:
        return "https://drive.google.com/file/d/1tRFmbOJn69d27IGbYjS6BzgZDfhWhCyI/view?usp=drivesdk", "Bagi Surat Penyampaian Hasil kesepakatan Revisi UU Pemda.pdf"
        
    if "pertahanan" in name_low or "kemhan" in name_low:
        return "https://drive.google.com/file/d/1DlCzpMd1VBTK-XWG1rnHBBInDZPnoyIk/view?usp=drivesdk", "sarmak.pdf"
        
    if "sosial" in name_low or "kemensos" in name_low:
        return "https://drive.google.com/file/d/1f81k-thcxG6lDZriuvvzrQHbAIO0385A/view?usp=drivesdk", "Sarmak Kemensos.pdf"
        
    if "anri" in name_low:
        return "https://drive.google.com/file/d/1vVIXrEMvFKhgDGblKI0Okyjj_cO1mYii/view?usp=drivesdk", "Surat Sestama ANRI kepada Dirjen Otoda terkait UU Pemerintahan Daerah.pdf"
        
    if "polkam" in name_low:
        return "https://drive.google.com/file/d/1ySxY1xj-zJQOzEpQkQJsiYO5y0-6zuLr/view?usp=drivesdk", "Rekomendasi UU Nomor 23 Tahun 2014_POLKAM.pdf"
        
    if "bssn" in name_low or "sandi" in name_low:
        return "https://drive.google.com/file/d/1yFzKCBHVenevHG96tf7qfI5KABb9_XcA/view?usp=drivesdk", "Sarmak BSSN.pdf"
        
    if "dagang" in name_low or "perdagangan" in name_low:
        return "https://drive.google.com/file/d/1rov0kq9ix2kZiD6Jhr6Cjn3fb1_a1p4M/view?usp=drivesdk", "Copy of Kementerian Perdagangan.pdf"
        
    if "agraria" in name_low or "atrbpn" in name_low or "tata ruang" in name_low:
        return "https://drive.google.com/file/d/1fDo75spKfqxD_4REBEKW86Y1yzJvICHV/view?usp=drivesdk", "Copy of SD 2897 PENY REVISI UU 23 TH 2014 Kirim.pdf"
        
    if "tani" in name_low or "pertanian" in name_low:
        return "https://drive.google.com/file/d/1IwKvbK9bY7fBE_ZBScf_O2kC945BtS2l/view?usp=drivesdk", "Copy of SURAT PLT SEKJEN KEMENTAN - PENYAMPAIAN MASUKAN...pdf"
        
    if "perekonomian" in name_low or "ekonomi" in name_low:
        if "kreatif" in name_low:
            return "https://drive.google.com/file/d/1dTqdsC1ifzxZ4VF1vhZoZ6oEV1xPWtlV/view?usp=drivesdk", "Bagi Surat Penyampaian Rekomendasi dan Usulan...pdf"
        return "https://drive.google.com/file/d/103bQCAT791PH7voj6f3tnk-ZY-m55rMM/view?usp=drivesdk", "kementerian koordinator perekonomian.pdf"
        
    if "migran" in name_low or "bp2mi" in name_low:
        return "https://drive.google.com/file/d/129ELvLEWXYPF0DG6djUSt8xhtoTHg0JA/view?usp=drivesdk", "Masukan.pdf"
        
    if "pemuda" in name_low or "olahraga" in name_low or "kemenpora" in name_low:
        return "https://drive.google.com/file/d/10mIMmQHKUAUr30jhWLCxcU2X9J8TmHkE/view?usp=drivesdk", "penyampaian masukan.pdf"
        
    if "kelautan" in name_low or "perikanan" in name_low or "kkp" in name_low:
        return "https://drive.google.com/file/d/1e0i3rItFNGjL33uqdPTC_rM1lkYNZ_cw/view?usp=drivesdk", "Bagi Tanggapan dan Anggota Tim Penyusun...20250514212211.pdf"
        
    if "pendidikan" in name_low or "dikdasmen" in name_low:
        return "https://drive.google.com/file/d/1y5mLswIoLQ97zp-BpOP6fS7-GKnMrRym/view?usp=drivesdk", "DOC-20250516-WA0003_250516_110828.pdf"
        
    if "pekerjaan umum" in name_low or "pupr" in name_low or "kementerian pu" in name_low:
        return "https://drive.google.com/file/d/1zTcJ74D7ajA3Iz0aIPbIA4wfmeou0fTZ/view?usp=drivesdk", "Penyampaian Masukan dan Tim Penyusun Arah Kebijakan...pdf"
        
    if "kependudukan" in name_low or "bkkbn" in name_low:
        return "https://drive.google.com/file/d/1qQe8biPgckiKUh6u6XsvkmZbcBFQgfky/view?usp=drivesdk", "Kajian Akademik Urusan Kependudukan dan Pembangunan Keluarga...pdf"
        
    # MK
    if "mahkamah konstitusi" in name_low or "putusan mk" in name_low:
        return "https://drive.google.com/drive/folders/1l8lBkA9alVVz3oH28qVli99HBJr8ajs0", "Putusan Mahkamah Konstitusi"
        
    # Fallback ke Root Folder
    return "https://drive.google.com/drive/folders/1l8lBkA9alVVz3oH28qVli99HBJr8ajs0", f"Berkas Usulan {instansi_name}"

# 2. Update Matriks Komparasi Batang Tubuh
matriks_path = "/home/aseps/MCP/storage/reports/matriks_komparasi_batang_tubuh_uu23.json"
with open(matriks_path, "r", encoding="utf-8") as f:
    matriks = json.load(f)

updated_count = 0
for pasal in matriks.get("data_komparasi_pasal", []):
    for uk in pasal.get("usulan_kl_mk", []):
        inst = uk.get("instansi", "")
        usul = uk.get("usulan_perubahan", "")
        gdrive_url, filename = find_gdrive_match(inst, usul)
        
        uk["source_url"] = gdrive_url
        uk["source_metadata"] = {
            "type": "gdrive_direct_file" if "file/d/" in gdrive_url else "gdrive_folder",
            "filename": filename,
            "gdrive_view_url": gdrive_url
        }
        updated_count += 1

with open(matriks_path, "w", encoding="utf-8") as f:
    json.dump(matriks, f, indent=2, ensure_ascii=False)

print(f"Berhasil memperbarui {updated_count} entri usulan K/L & Putusan MK pada {matriks_path} dengan tautan langsung Google Drive!")
