#!/usr/bin/env python3
"""
Script: map_all_sarmak_to_database.py
Deskripsi: Memetakan seluruh data SarMak (Manual Dataset Daerah 199 butir & K/L 200 butir + 4 OCR Scan-Only Lengkap: Natuna, Gunungkidul, Samarinda, Kaltara)
ke dalam Database PostgreSQL (Batang Tubuh & Lampiran) dan File Master Matriks Komparasi JSON.
"""

import os
import json
import re
import psycopg2

def clean_text(t):
    if not t:
        return ""
    return re.sub(r'\s+', ' ', str(t)).strip()

def main():
    print("=== START PEMETAAN SARMAK KE BATANG TUBUH & LAMPIRAN ===")
    
    # 1. Load Batang Tubuh Master
    bt_path = "/home/aseps/MCP/storage/reports/matriks_komparasi_batang_tubuh_uu23.json"
    with open(bt_path, "r", encoding="utf-8") as f:
        bt_data = json.load(f)
        
    # 2. Load Lampiran Master
    lp_path = "/home/aseps/MCP/storage/reports/matriks_komparasi_lampiran_uu23.json"
    with open(lp_path, "r", encoding="utf-8") as f:
        lp_data = json.load(f)
        
    # 3. Load Manual Dataset
    manual_path = "/home/aseps/MCP/storage/reports/sarmak_manual_parsed.json"
    with open(manual_path, "r", encoding="utf-8") as f:
        raw_sm = json.load(f)
        
    data_daerah = raw_sm.get("data_daerah", [])
    data_kl = raw_sm.get("data_kl", []) or raw_sm.get("data_kementerian_lembaga", [])
    print(f"Loaded: Daerah={len(data_daerah)}, K/L={len(data_kl)}")

    # Batang Tubuh Pasal Mapping
    # Keywords to assign to existing or new pasal objects in data_komparasi_pasal
    pasal_mapping_rules = [
        ("pasal-1", "Pasal 1 (Definisi & Ketentuan Umum)", "BAB I", "KETENTUAN UMUM", "Digitalisasi & Smart City", ["definisi", "ketentuan umum", "smart city", "spbe", "istilah", "satu data"]),
        ("pasal-10", "Pasal 10 (Urusan Agama & Hubungan Pemda)", "BAB II", "URUSAN PEMERINTAHAN", "Agama & Pembinaan Umat", ["agama", "pendidikan keagamaan", "pesantren", "madrasah", "kua", "penyelenggaraan haji"]),
        ("pasal-26", "Pasal 26 (Forkopimda & Urusan Umum)", "BAB II", "URUSAN PEMERINTAHAN", "Forkopimda & Kesbangpol", ["forkopimda", "urusan pemerintahan umum", "kesbangpol", "bakesbangpol", "stabilitas"]),
        ("pasal-27", "Pasal 27 (Pengelolaan Laut & Kepulauan)", "BAB III", "WILAYAH LAUT & DAERAH KEPULAUAN", "Daerah Kepulauan & Wilayah Laut", ["wilayah laut", "daerah kepulauan", "zona laut", "0-12 mil", "pulau terluar", "pesisir", "maritim", "nelayan"]),
        ("pasal-28", "Pasal 28 (Bagi Hasil Pajak & Wilayah Laut)", "BAB III", "WILAYAH LAUT & DAERAH KEPULAUAN", "Daerah Kepulauan & Wilayah Laut", ["bagi hasil", "pajak laut", "dbh laut", "dbh kelautan", "retribusi laut"]),
        ("pasal-208", "Pasal 208-230 (Perangkat Daerah & Kecamatan)", "BAB IX", "PERANGKAT DAERAH", "Kelembagaan & SOTK Daerah", ["kelembagaan", "kecamatan", "kalurahan", "kelurahan", "camat", "lurah", "perangkat daerah", "dinas", "badan", "sotk", "tipologi"]),
        ("pasal-232", "Pasal 232-240 (Kepegawaian ASN Daerah & SDM)", "BAB X", "KEPEGAWAIAN DAERAH", "Kepegawaian ASN Daerah", ["kepegawaian", "asn", "pns", "pppk", "mutasi", "promosi", "bkn", "jpt", "manajemen sdm"]),
        ("pasal-251", "Pasal 251 (Pembatalan Perda & Putusan MK)", "BAB XI", "PRODUK HUKUM DAERAH", "Pembatalan Perda & Putusan MK", ["perda", "perkada", "evaluasi perda", "pembatalan perda", "putusan mk", "produk hukum"]),
        ("pasal-285", "Pasal 285-300 (Keuangan Daerah & DBH SDA)", "BAB XII", "KEUANGAN DAERAH", "Keuangan Daerah & DBH SDA", ["keuangan daerah", "apbd", "dbh", "dana bagi hasil", "dau", "dak", "pajak daerah", "retribusi", "fiskal", "anggaran"]),
        ("pasal-331", "Pasal 331-343 (BUMD, BLUD & Pengelolaan Aset)", "BAB XIII", "BUMD DAN ASET DAERAH", "BUMD, BLUD & Aset Daerah", ["bumd", "blud", "barang milik daerah", "bmd", "aset daerah", "penyertaan modal", "divestasi"]),
        ("pasal-348", "Pasal 348-358 (Perizinan Berusaha & Pelayanan Publik)", "BAB XIV", "PERIZINAN DAN PELAYANAN PUBLIK", "Perizinan & Sinkronisasi Cipta Kerja", ["perizinan", "oss", "kbli", "cipta kerja", "pelayanan publik", "izin berusaha"]),
        ("pasal-359", "Pasal 359-372 (Kerja Sama Daerah & Batas Wilayah)", "BAB XV", "KERJA SAMA DAERAH", "Kerja Sama & Kawasan Khusus", ["kerja sama daerah", "ksdd", "ksdp", "batas daerah", "perbatasan negara", "bppd", "kawasan khusus"]),
        ("pasal-373", "Pasal 373-385 (Pembinaan, Pengawasan & APIP)", "BAB XVI", "PEMBINAAN DAN PENGAWASAN", "Pembinaan & Pengawasan (Binwas)", ["pengawasan", "pembinaan", "inspektorat", "apip", "bpk", "bpkp", "sanksi", "binwas"]),
        ("pasal-386", "Pasal 386-392 (Inovasi Daerah & Perlindungan Hukum)", "BAB XVII", "INOVASI DAERAH", "Inovasi & Perlindungan Hukum", ["inovasi daerah", "inovasi", "brida", "litbang", "perlindungan hukum inovasi"])
    ]

    # Map Bidang Lampiran Keywords
    bidang_mapping = {
        "A": ("Pendidikan", ["pendidikan", "sekolah", "guru", "kurikulum", "dikdas", "dikmen", "paud", "kemendikdasmen"]),
        "B": ("Kesehatan", ["kesehatan", "rumah sakit", "puskesmas", "obat", "farmasi", "tenaga kesehatan", "bpom", "alkes", "spp-irt", "makanan dan minuman"]),
        "C": ("Pekerjaan Umum dan Penataan Ruang", ["pekerjaan umum", "penataan ruang", "jalan", "jembatan", "irigasi", "sungai", "drainase", "tata ruang", "rdtr", "rtrw", "bws"]),
        "D": ("Perumahan Rakyat dan Kawasan Permukiman", ["perumahan", "kawasan permukiman", "rusun", "psu", "kumuh", "sanitasi", "air minum", "kementerian perumahan"]),
        "E": ("Ketenteraman, Ketertiban Umum, dan Perlindungan Masyarakat", ["satpol pp", "damkar", "bencana", "trantibum", "kebakaran", "linmas", "kementerian pertahanan"]),
        "F": ("Sosial", ["sosial", "pks", "dtks", "bansos", "disabilitas", "panti asuhan", "rehabilitasi sosial"]),
        "G": ("Tenaga Kerja", ["tenaga kerja", "naker", "upah", "umr", "umk", "pelatihan kerja", "blk", "hi", "phi", "kemenaker", "p2mi", "kementerian p2mi"]),
        "H": ("Pemberdayaan Perempuan dan Perlindungan Anak", ["perempuan", "anak", "kekerasan anak", "kppa", "gender"]),
        "I": ("Pangan", ["pangan", "cadangan pangan", "ketahanan pangan", "kerawanan pangan", "badan pangan"]),
        "J": ("Pertanahan", ["pertanahan", "tanah kas desa", "ganti rugi", "sengketa tanah", "redistribusi", "agraria", "hpl", "kementerian agraria"]),
        "K": ("Lingkungan Hidup", ["lingkungan hidup", "amdal", "sampah", "tpa", "pencemaran", "b3", "keanekaragaman hayati"]),
        "L": ("Administrasi Kependudukan dan Pencatatan Sipil", ["kependudukan", "dukcapil", "ktp", "akta", "nik", "siapp", "kemendukbangga"]),
        "M": ("Pemberdayaan Masyarakat dan Desa", ["masyarakat dan desa", "bumdes", "masyarakat desa", "aparatur desa", "dana desa"]),
        "N": ("Pengendalian Penduduk dan Keluarga Berencana", ["keluarga berencana", "kb", "kontrasepsi", "bkkbn"]),
        "O": ("Perhubungan", ["perhubungan", "dishub", "terminal", "pelabuhan", "bandara", "lalu lintas", "trayek", "transportasi", "kementerian perhubungan"]),
        "P": ("Komunikasi dan Informatika", ["komunikasi", "informatika", "menara telekomunikasi", "internet", "spbe", "fiber optik", "kementerian komunikasi"]),
        "Q": ("Koperasi, Usaha Kecil, dan Menengah", ["koperasi", "umkm", "usaha mikro", "kukm"]),
        "R": ("Penanaman Modal", ["penanaman modal", "investasi", "dpmptsp", "bkpm"]),
        "S": ("Kepemudaan dan Olahraga", ["pemuda", "olahraga", "stadion", "atlet", "dispora", "kementerian pemuda"]),
        "T": ("Statistik", ["statistik", "satu data", "bps"]),
        "U": ("Persandian", ["persandian", "keamanan informasi", "csirt", "bssn"]),
        "V": ("Kebudayaan", ["kebudayaan", "cagar budaya", "museum", "adat", "kesenian"]),
        "W": ("Perpustakaan", ["perpustakaan", "koleksi buku", "literasi"]),
        "X": ("Kearsipan", ["kearsipan", "arsip daerah", "anri"]),
        "Y": ("Kelautan dan Perikanan", ["kelautan", "perikanan", "nelayan", "tpi", "budidaya ikan", "zona 0-12 mil", "tangkap", "kementerian kelautan"]),
        "Z": ("Pariwisata", ["pariwisata", "destinasi wisata", "hotel", "ekonomi kreatif", "kementerian ekonomi kreatif"]),
        "AA": ("Pertanian", ["pertanian", "tanaman pangan", "hortikultura", "perkebunan", "peternakan", "pupuk", "alsintan"]),
        "BB": ("Kehutanan", ["kehutanan", "hutan lindung", "hutan produksi", "tahura", "hasil hutan"]),
        "CC": ("Energi dan Sumber Daya Mineral", ["energi dan sumber daya mineral", "esdm", "energi", "tambang", "minerba", "galian c", "listrik", "plts", "migas", "biofuel", "air tanah"]),
        "DD": ("Perdagangan", ["perdagangan", "pasar", "metrologi", "tera", "ekspor", "impor", "distribusi barang", "kementerian perdagangan"]),
        "EE": ("Perindustrian", ["perindustrian", "kawasan industri", "ikm", "pabrik"]),
        "FF": ("Transmigrasi", ["transmigrasi", "kawasan transmigrasi", "permukiman transmigrasi"])
    }

    # Build lookup dictionary for pasal in bt_data
    bt_pasal_dict = {p["id"]: p for p in bt_data.get("data_komparasi_pasal", [])}

    # Ensure all defined pasal rules exist in bt_pasal_dict
    for p_id, p_label, bab_no, bab_title, kluster_name, _ in pasal_mapping_rules:
        if p_id not in bt_pasal_dict:
            new_p = {
                "id": p_id,
                "bab_nomor": bab_no,
                "bab_judul": bab_title,
                "pasal_nomor": int(p_id.split("-")[1]),
                "pasal_label": p_label,
                "kluster_isu": kluster_name,
                "teks_eksisting": f"Ketentuan dalam {p_label} UU No. 23 Tahun 2014.",
                "usulan_kl_mk": [],
                "usulan_daerah": []
            }
            bt_data.setdefault("data_komparasi_pasal", []).append(new_p)
            bt_pasal_dict[p_id] = new_p

    # Build lookup for lampiran bidang
    lp_bidang_dict = {b.get("kode", ""): b for b in lp_data.get("data_komparasi", [])}

    def match_pasal(text):
        t_low = text.lower()
        for p_id, p_label, _, _, _, kw_list in pasal_mapping_rules:
            for kw in kw_list:
                if kw in t_low:
                    return p_id
        return None

    def match_lampiran(text):
        t_low = text.lower()
        for kode, (nama, kw_list) in bidang_mapping.items():
            for kw in kw_list:
                if kw in t_low:
                    return kode, nama
        return None, None

    total_added_bt = 0
    total_added_lp = 0

    all_manual = []
    for d in data_daerah:
        d["kategori_jenis"] = "Pemerintah Daerah"
        all_manual.append(d)
    for k in data_kl:
        k["kategori_jenis"] = "Kementerian / Lembaga"
        all_manual.append(k)

    for item in all_manual:
        instansi = item.get("instansi_atau_daerah") or item.get("kementerian_lembaga") or "Instansi Terkait"
        bidang = item.get("bidang", "")
        sub_bidang = item.get("sub_bidang", "")
        kategori = item.get("kategori_jenis", "Pemerintah Daerah")

        man_pusat = item.get("manajerial", {}).get("pusat", "")
        man_prov = item.get("manajerial", {}).get("provinsi", "")
        man_kab = item.get("manajerial", {}).get("kab_kota", "")

        sub_pusat = item.get("substansi", {}).get("pusat", "")
        sub_prov = item.get("substansi", {}).get("provinsi", "")
        sub_kab = item.get("substansi", {}).get("kab_kota", "")

        masalah_parts = [p for p in [man_pusat, man_prov, man_kab] if p]
        usulan_parts = [p for p in [sub_pusat, sub_prov, sub_kab] if p]

        masalah = clean_text(" | ".join(masalah_parts))
        usulan = clean_text(" | ".join(usulan_parts))

        if not usulan and not masalah:
            continue
        if not masalah:
            masalah = f"Isu implementasi pada bidang {bidang} ({sub_bidang}) terkait regulasi dan pembagian kewenangan."
        if not usulan:
            usulan = f"Usulan penataan kewenangan manajerial pada bidang {bidang} ({sub_bidang})."

        full_text = f"{bidang} {sub_bidang} {masalah} {usulan}"

        # 1. Check Batang Tubuh
        # If bidang is Kelembagaan, Kepegawaian, Keuangan, Inovasi, etc., or matches pasal rules
        is_bt_theme = any(k in bidang.lower() for k in ["kelembagaan", "kecamatan", "kepegawaian", "keuangan", "perda", "pengawasan", "inovasi", "bumd", "perizinan", "wilayah"])
        p_id = match_pasal(full_text)
        
        if (is_bt_theme or p_id) and p_id in bt_pasal_dict:
            target_pasal = bt_pasal_dict[p_id]
            if kategori == "Kementerian / Lembaga":
                list_target = target_pasal.setdefault("usulan_kl_mk", [])
                exists = any(instansi.lower() in u.get("instansi", "").lower() and usulan[:30] in u.get("uraian", "") for u in list_target)
                if not exists:
                    list_target.append({
                        "instansi": f"{instansi} ({sub_bidang})" if sub_bidang else instansi,
                        "kategori": "KEMENTERIAN_LEMBAGA",
                        "substansi": clean_text(sub_bidang or bidang or "Usulan Penataan Norma"),
                        "uraian": f"{masalah} -> {usulan}" if masalah != usulan else usulan,
                        "status_norma": "🟡 REFORMULASI NORMA"
                    })
                    total_added_bt += 1
            else:
                list_target = target_pasal.setdefault("usulan_daerah", [])
                exists = any(instansi.lower() in u.get("daerah", "").lower() and usulan[:30] in u.get("rekomendasi", "") for u in list_target)
                if not exists:
                    list_target.append({
                        "daerah": f"{instansi} ({sub_bidang})" if sub_bidang else instansi,
                        "tipe_daerah": "KABUPATEN" if "kab" in instansi.lower() else ("KOTA" if "kota" in instansi.lower() else "PROVINSI"),
                        "substansi": clean_text(sub_bidang or bidang or "Usulan Daerah"),
                        "rekomendasi": f"{masalah} -> {usulan}" if masalah != usulan else usulan,
                        "status_norma": "🟢 USULAN DAERAH",
                        "source_metadata": {
                            "daerah": instansi,
                            "filename": "Dataset SarMak Tugas Magang 2 (Manual)",
                            "file_id": "1Me3rq8ofC9ft5YcGCKQTv7Sn4-aZ3GCm",
                            "gdrive_url": "https://drive.google.com/drive/folders/1Me3rq8ofC9ft5YcGCKQTv7Sn4-aZ3GCm"
                        }
                    })
                    total_added_bt += 1

        # 2. Check Lampiran
        kode_b, nama_b = match_lampiran(full_text)
        if kode_b and kode_b in lp_bidang_dict:
            b_obj = lp_bidang_dict[kode_b]
            sub_list = b_obj.setdefault("sub_urusan_list", [])
            target_sub = None
            if sub_list:
                for s in sub_list:
                    if s.get("nama_sub_urusan", "").lower() in sub_bidang.lower() or sub_bidang.lower() in s.get("nama_sub_urusan", "").lower():
                        target_sub = s
                        break
                if not target_sub:
                    target_sub = sub_list[0]
            else:
                target_sub = {
                    "nomor": 1,
                    "nama_sub_urusan": sub_bidang or f"Sub Urusan Terkait {nama_b}",
                    "matriks_komparasi": [],
                    "usulan_perubahan_kewenangan": []
                }
                sub_list.append(target_sub)

            usulan_list = target_sub.setdefault("usulan_perubahan_kewenangan", [])
            exists = any(instansi.lower() in u.get("pengusul", "").lower() and (usulan[:30] in u.get("usulan_revisi", "") or sub_bidang.lower() in u.get("catatan_masalah", "").lower()) for u in usulan_list)
            if not exists:
                usulan_list.append({
                    "id": f"LP-MNL-{instansi[:4].upper()}-{len(usulan_list)+1}",
                    "pengusul": f"{instansi} ({sub_bidang})" if sub_bidang else instansi,
                    "kategori": kategori,
                    "status_usulan": "USULAN_BARU" if "baru" in usulan.lower() or "tambah" in usulan.lower() else "PENYESUAIAN_PEMBAGIAN",
                    "tingkat_kewenangan_usulan": "Daerah Kabupaten/Kota" if ("kab" in instansi.lower() or "kota" in instansi.lower()) else ("Daerah Provinsi" if "prov" in instansi.lower() else "Pemerintah Pusat"),
                    "catatan_masalah": masalah,
                    "usulan_revisi": usulan,
                    "sumber_dokumen": f"Dataset SarMak {kategori} (Tugas Magang 2 / GDrive)",
                    "url_dokumen": "https://drive.google.com/drive/folders/1Me3rq8ofC9ft5YcGCKQTv7Sn4-aZ3GCm"
                })
                total_added_lp += 1

    # 6. Parse and Map OCR Files Specifically
    ocr_targets = [
        ("Kab. Natuna", "/home/aseps/MCP/storage/reports/gdrive_materi_uu23/Sarmak Pemerintah Daerah/Kab. Natuna/hasil_ocr_lengkap_natuna.md", "1ofUHT-L53PMsp-GJnNRU8OmRHmiKpspm"),
        ("Kab. Gunung Kidul", "/home/aseps/MCP/storage/reports/gdrive_materi_uu23/Sarmak Pemerintah Daerah/Kab. Gunung Kidul/hasil_ocr_lengkap_gunungkidul.md", "14ZXnZpoo0oXjX8-BdtKlpA8YDb0GRdK4"),
        ("Kota Samarinda", "/home/aseps/MCP/storage/reports/gdrive_materi_uu23/Sarmak Pemerintah Daerah/Kota Samarinda/hasil_ocr_lengkap_samarinda.md", "1dIqPyzxGftJiULFdhNnQAZoULA2v3J8b"),
        ("Prov. Kalimantan Utara", "/home/aseps/MCP/storage/reports/gdrive_materi_uu23/Sarmak Pemerintah Daerah/Prov Kalimantan Utara/hasil_ocr_lengkap_kaltara.md", "1YDE7eZBuAuYMoGrxgGERrRpFRzaBHpOA")
    ]

    for daerah_name, ocr_file, file_id in ocr_targets:
        if not os.path.exists(ocr_file):
            continue
        with open(ocr_file, "r", encoding="utf-8") as f:
            ocr_text = f.read()

        gdrive_url = f"https://drive.google.com/file/d/{file_id}/view?usp=sharing"

        pages = ocr_text.split("## HALAMAN")
        for p_idx, page in enumerate(pages[1:], 1):
            p_lines = [l.strip() for l in page.splitlines() if l.strip() and not l.startswith("#")]
            p_content = " ".join(p_lines)
            if len(p_content) < 40:
                continue

            p_id = match_pasal(p_content)
            if p_id and p_id in bt_pasal_dict:
                target_pasal = bt_pasal_dict[p_id]
                list_target = target_pasal.setdefault("usulan_daerah", [])
                list_target.append({
                    "daerah": f"{daerah_name} (Hal. {p_idx})",
                    "tipe_daerah": "KABUPATEN" if "kab" in daerah_name.lower() else ("KOTA" if "kota" in daerah_name.lower() else "PROVINSI"),
                    "substansi": f"Ekstraksi OCR Hal. {p_idx}",
                    "rekomendasi": clean_text(p_content[:500]),
                    "status_norma": "🟢 OCR TERCATAT",
                    "source_metadata": {
                        "daerah": daerah_name,
                        "filename": os.path.basename(ocr_file),
                        "file_id": file_id,
                        "gdrive_url": gdrive_url
                    }
                })
                total_added_bt += 1

            kode_b, nama_b = match_lampiran(p_content)
            if kode_b and kode_b in lp_bidang_dict:
                b_obj = lp_bidang_dict[kode_b]
                sub_list = b_obj.setdefault("sub_urusan_list", [])
                if not sub_list:
                    sub_list.append({
                        "nomor": 1,
                        "nama_sub_urusan": f"Sub Urusan Terkait {nama_b}",
                        "matriks_komparasi": [],
                        "usulan_perubahan_kewenangan": []
                    })
                target_sub = sub_list[0]
                target_sub.setdefault("usulan_perubahan_kewenangan", []).append({
                    "id": f"LP-OCR-{daerah_name[:4].upper()}-P{p_idx}",
                    "pengusul": f"{daerah_name} (Hal. {p_idx})",
                    "kategori": "Pemerintah Daerah",
                    "status_usulan": "USULAN_BARU" if "baru" in p_content.lower() else "PENYESUAIAN_PEMBAGIAN",
                    "tingkat_kewenangan_usulan": "Daerah Kabupaten/Kota" if "kab" in daerah_name.lower() or "kota" in daerah_name.lower() else "Daerah Provinsi",
                    "catatan_masalah": clean_text(p_content[:350]),
                    "usulan_revisi": clean_text(p_content[350:800]) if len(p_content) > 350 else clean_text(p_content),
                    "sumber_dokumen": f"Berkas Asli GDrive ({daerah_name})",
                    "url_dokumen": gdrive_url
                })
                total_added_lp += 1

    # Update metadata in BT
    bt_data["metadata"]["total_pasal_dikompilasi"] = len(bt_data.get("data_komparasi_pasal", []))
    total_ud = sum(len(p.get("usulan_daerah", [])) for p in bt_data.get("data_komparasi_pasal", []))
    total_ukl = sum(len(p.get("usulan_kl_mk", [])) for p in bt_data.get("data_komparasi_pasal", []))
    bt_data["metadata"]["total_usulan_daerah"] = total_ud
    bt_data["metadata"]["total_usulan_kl_mk"] = total_ukl

    # Save enriched JSONs
    with open(bt_path, "w", encoding="utf-8") as f:
        json.dump(bt_data, f, indent=2, ensure_ascii=False)
    with open(lp_path, "w", encoding="utf-8") as f:
        json.dump(lp_data, f, indent=2, ensure_ascii=False)

    print(f"Pemetaan Selesai!")
    print(f"-> Total Entri Ditambahkan ke Batang Tubuh: {total_added_bt}")
    print(f"-> Total Entri Ditambahkan ke Lampiran: {total_added_lp}")
    print(f"-> Total Akumulasi Batang Tubuh: {total_ud} Daerah + {total_ukl} K/L/MK")

    # 7. Upsert ke PostgreSQL Database (mcp_knowledge)
    try:
        conn = psycopg2.connect("postgresql://mcp_user:mcp_secure_pass_2026@localhost:5433/mcp_knowledge")
        cur = conn.cursor()

        # Table 1: Batang Tubuh
        cur.execute("""
        CREATE TABLE IF NOT EXISTS uu23_batang_tubuh_komparasi (
            id SERIAL PRIMARY KEY,
            pasal_id VARCHAR(50),
            bab_nomor VARCHAR(50),
            bab_judul VARCHAR(255),
            pasal_label VARCHAR(255),
            kluster_isu VARCHAR(255),
            pengusul VARCHAR(255),
            kategori VARCHAR(50),
            substansi TEXT,
            rekomendasi TEXT,
            status_norma VARCHAR(100),
            sumber_dokumen TEXT,
            url_dokumen TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """)

        cur.execute("TRUNCATE TABLE uu23_batang_tubuh_komparasi;")

        total_db_bt = 0
        for p in bt_data.get("data_komparasi_pasal", []):
            p_id = p.get("id", "")
            bab_no = p.get("bab_nomor", "")
            bab_j = p.get("bab_judul", "")
            p_lbl = p.get("pasal_label", "")
            kluster = p.get("kluster_isu", "")

            for ud in p.get("usulan_daerah", []):
                src = ud.get("source_metadata", {})
                cur.execute("""
                    INSERT INTO uu23_batang_tubuh_komparasi 
                    (pasal_id, bab_nomor, bab_judul, pasal_label, kluster_isu, pengusul, kategori, substansi, rekomendasi, status_norma, sumber_dokumen, url_dokumen)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    p_id, bab_no, bab_j, p_lbl, kluster,
                    ud.get("daerah", ""),
                    "Pemerintah Daerah",
                    ud.get("substansi", ""),
                    ud.get("rekomendasi", ""),
                    ud.get("status_norma", "🟢 USULAN DAERAH"),
                    src.get("filename", "Berkas Usulan Pemda"),
                    src.get("gdrive_url", "")
                ))
                total_db_bt += 1

            for ukl in p.get("usulan_kl_mk", []):
                cur.execute("""
                    INSERT INTO uu23_batang_tubuh_komparasi 
                    (pasal_id, bab_nomor, bab_judul, pasal_label, kluster_isu, pengusul, kategori, substansi, rekomendasi, status_norma, sumber_dokumen, url_dokumen)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    p_id, bab_no, bab_j, p_lbl, kluster,
                    ukl.get("instansi", ""),
                    ukl.get("kategori", "KEMENTERIAN_LEMBAGA"),
                    ukl.get("substansi", ""),
                    ukl.get("uraian", ""),
                    ukl.get("status_norma", "🟡 REFORMULASI NORMA"),
                    "Kajian K/L / Putusan MK",
                    "https://drive.google.com/drive/folders/1Me3rq8ofC9ft5YcGCKQTv7Sn4-aZ3GCm"
                ))
                total_db_bt += 1

        # Table 2: Lampiran
        cur.execute("""
        CREATE TABLE IF NOT EXISTS uu23_lampiran_usulan (
            id SERIAL PRIMARY KEY,
            kode_bidang VARCHAR(10),
            nama_bidang VARCHAR(255),
            sub_urusan VARCHAR(255),
            pengusul VARCHAR(255),
            kategori VARCHAR(50),
            status_usulan VARCHAR(100),
            tingkat_kewenangan VARCHAR(100),
            catatan_masalah TEXT,
            usulan_revisi TEXT,
            sumber_dokumen TEXT,
            url_dokumen TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """)

        cur.execute("TRUNCATE TABLE uu23_lampiran_usulan;")

        total_db_lp = 0
        for b in lp_data.get("data_komparasi", []):
            k_b = b.get("kode", "")
            n_b = b.get("nama_bidang", "")
            for s in b.get("sub_urusan_list", []):
                s_nama = s.get("nama_sub_urusan", "")
                for u in s.get("usulan_perubahan_kewenangan", []):
                    cur.execute("""
                        INSERT INTO uu23_lampiran_usulan
                        (kode_bidang, nama_bidang, sub_urusan, pengusul, kategori, status_usulan, tingkat_kewenangan, catatan_masalah, usulan_revisi, sumber_dokumen, url_dokumen)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """, (
                        k_b,
                        n_b,
                        s_nama,
                        u.get("pengusul", ""),
                        u.get("kategori", "Pemerintah Daerah"),
                        u.get("status_usulan", "PENYESUAIAN_PEMBAGIAN"),
                        u.get("tingkat_kewenangan_usulan", "Daerah"),
                        u.get("catatan_masalah", ""),
                        u.get("usulan_revisi", ""),
                        u.get("sumber_dokumen", ""),
                        u.get("url_dokumen", "")
                    ))
                    total_db_lp += 1

        conn.commit()
        print(f"-> PostgreSQL: Berhasil memasukkan {total_db_bt} baris ke `uu23_batang_tubuh_komparasi`")
        print(f"-> PostgreSQL: Berhasil memasukkan {total_db_lp} baris ke `uu23_lampiran_usulan`")
        cur.close()
        conn.close()
    except Exception as e:
        print(f"Database sync warning: {e}")

if __name__ == "__main__":
    main()
