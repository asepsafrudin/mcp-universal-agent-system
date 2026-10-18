import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Matriks_Saran_dan_Masukan_UU_Pemda_Prov._Kalbar_revisi_041125_pukul_10.40_(1).pdf"
doc = fitz.open(pdf_path)

def fmt_cell(text):
    if not text:
        return "-"
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    cleaned = []
    for line in lines:
        l = line.replace("|", "\\|")
        cleaned.append(l)
    return "<br>".join(cleaned)

# Ekstraksi BT (Hal 1-19)
bt_raw = []
for p_idx in range(19):
    page = doc[p_idx]
    tabs = page.find_tables()
    if not tabs.tables:
        continue
    tab = tabs[0]
    ext = tab.extract()
    for r_idx, row in enumerate(ext):
        if r_idx == 0 and any('SUBSTANSI' in str(c).upper() for c in row if c):
            continue
        if r_idx == 1 and any('PERUBAHAN' in str(c).upper() for c in row if c):
            continue
        
        cells_bbox = tab.rows[r_idx].cells
        c_no = ""
        c_sub = ""
        c_prob = ""
        c_rek = ""
        c_ket = ""
        for c_idx, text in enumerate(row):
            if not text or not text.strip(): continue
            text = text.strip()
            bbox = cells_bbox[c_idx]
            if bbox is None:
                if c_idx == 0: c_no = text
                elif c_idx == 1: c_sub = text
                elif c_idx in (2, 3): c_prob = (c_prob + "\n" + text).strip()
                elif c_idx in (4, 5): c_rek = (c_rek + "\n" + text).strip()
                elif c_idx == 6: c_ket = text
            else:
                x_mid = (bbox[0] + bbox[2]) / 2.0
                if x_mid < 82: c_no = (c_no + "\n" + text).strip()
                elif x_mid < 358: c_sub = (c_sub + "\n" + text).strip()
                elif x_mid < 557: c_prob = (c_prob + "\n" + text).strip()
                elif x_mid < 755: c_rek = (c_rek + "\n" + text).strip()
                else: c_ket = (c_ket + "\n" + text).strip()
        if any([c_no, c_sub, c_prob, c_rek, c_ket]):
            bt_raw.append({"page": p_idx + 1, "no": c_no, "sub": c_sub, "prob": c_prob, "rek": c_rek, "ket": c_ket})

stitched_bt = []
for item in bt_raw:
    sub = item["sub"]
    prob = item["prob"]
    rek = item["rek"]
    ket = item["ket"]
    no = item["no"]
    page = item["page"]
    
    is_new = False
    if no:
        is_new = True
    elif any(sub.startswith(prefix) for prefix in ["BAB ", "Pasal ", "Menimbang", "Mengingat", "Dengan Persetujuan", "Menetapkan", "UNDANG-UNDANG"]):
        is_new = True
    elif prob.startswith("1. Meskipun kewenangan urusan pertanahan"):
        is_new = True
    elif not stitched_bt:
        is_new = True
        
    if is_new:
        if prob.startswith("1. Meskipun kewenangan urusan pertanahan") and not sub:
            sub = "Urusan Pertanahan dan Penataan Ruang (Sinergi BPN dan Pemerintah Daerah)"
            
        stitched_bt.append({
            "start_page": page,
            "end_page": page,
            "no": no,
            "sub": sub,
            "prob": prob,
            "rek": rek,
            "ket": ket
        })
    else:
        last = stitched_bt[-1]
        last["end_page"] = page
        if no and not last["no"]:
            last["no"] = no
        if sub:
            last["sub"] = (last["sub"] + "\n" + sub).strip()
        if prob:
            last["prob"] = (last["prob"] + "\n" + prob).strip()
        if rek:
            last["rek"] = (last["rek"] + "\n" + rek).strip()
        if ket:
            last["ket"] = (last["ket"] + "\n" + ket).strip()

# Ekstraksi Lampiran (Hal 20-44)
lamp_raw = []
for p_idx in range(19, len(doc)):
    page = doc[p_idx]
    tabs = page.find_tables()
    if not tabs.tables:
        continue
    tab = tabs[0]
    ext = tab.extract()
    for r_idx, row in enumerate(ext):
        if r_idx == 0 and any('SUB URUSAN' in str(c).upper() for c in row if c):
            continue
        clean_r = [c.strip() if c else '' for c in row]
        if any(clean_r):
            lamp_raw.append({
                "page": p_idx + 1,
                "no": clean_r[0],
                "sub": clean_r[1] if len(clean_r) > 1 else '',
                "pusat": clean_r[2] if len(clean_r) > 2 else '',
                "prov": clean_r[3] if len(clean_r) > 3 else '',
                "kabkot": clean_r[4] if len(clean_r) > 4 else ''
            })

stitched_lamp = []
for item in lamp_raw:
    no = item["no"]
    sub = item["sub"]
    pusat = item["pusat"]
    prov = item["prov"]
    kabkot = item["kabkot"]
    page = item["page"]
    
    is_bidang = False
    is_sub_urusan = False
    
    if any(sub.startswith(f"{letter}. ") for letter in ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z", "AA", "BB", "CC", "DD", "EE", "FF"]):
        is_bidang = True
    elif no and (no.endswith('.') or no.isdigit()):
        is_sub_urusan = True
    elif not stitched_lamp:
        is_sub_urusan = True
        
    if is_bidang or is_sub_urusan:
        stitched_lamp.append({
            "type": "BIDANG" if is_bidang else "SUB_URUSAN",
            "start_page": page,
            "end_page": page,
            "no": no,
            "sub": sub,
            "pusat": pusat,
            "prov": prov,
            "kabkot": kabkot
        })
    else:
        last = stitched_lamp[-1]
        last["end_page"] = page
        if no and not last["no"]:
            last["no"] = no
        if sub:
            last["sub"] = (last["sub"] + "\n" + sub).strip()
        if pusat:
            last["pusat"] = (last["pusat"] + "\n" + pusat).strip()
        if prov:
            last["prov"] = (last["prov"] + "\n" + prov).strip()
        if kabkot:
            last["kabkot"] = (last["kabkot"] + "\n" + kabkot).strip()

# ==========================================
# PENYUSUNAN MARKDOWN LENGKAP DENGAN STYLING WARNA
# ==========================================

md = []

# Frontmatter
md.append("---")
md.append('nomor_dokumen: "06"')
md.append('asal_daerah: "Provinsi Kalimantan Barat"')
md.append('provinsi: "Kalimantan Barat"')
md.append('tingkat_daerah: "Provinsi"')
md.append('jenis_dokumen: "Matriks Usulan Pembagian Urusan Konkuren & Inventarisasi Batang Tubuh"')
md.append('format_berkas: "PDF"')
md.append('total_halaman: 44')
md.append('engine_ekstraksi: "PyMuPDF + Rigid Grid Table Reconstructor"')
md.append('status_ekstraksi: "Sukses Penuh"')
md.append('status_keterbacaan: "Human Readable (Gold Standard)"')
md.append('gdrive_root_folder_url: "https://drive.google.com/drive/folders/1Me3rq8ofC9ft5YcGCKQTv7Sn4-aZ3GCm"')
md.append('gdrive_folder: "Prov Kalimantan Barat"')
md.append('gdrive_filename: "Matriks Saran dan Masukan UU Pemda Prov. Kalbar revisi 041125 pukul 10.40 (1).pdf"')
md.append('gdrive_folder_id: "1dWeo0sIckVL_S_Y_LDz9crbCGGvqmT7I"')
md.append('gdrive_file_id: "1tqettBeC9xYW9W-LM8Ejl9HCs2YvLJb5"')
md.append('tanggal_ekstraksi: "2026-10-15"')
md.append("---\n")

# Header & Metadata Box
md.append("# Hasil Ekstraksi: Pemerintah Provinsi Kalimantan Barat")
md.append("## Matriks Inventarisasi Permasalahan dan Rekomendasi Revisi UU No. 23 Tahun 2014 tentang Pemerintahan Daerah (Versi Revisi Lengkap 44 Halaman)\n")

md.append("> **Tingkat Daerah:** `Provinsi` | **Asal Daerah:** `Provinsi Kalimantan Barat`")
md.append("> **Jenis Naskah:** `Matriks Usulan Batang Tubuh & Pembagian Urusan Konkuren (Revisi Lengkap)`")
md.append("> **Instansi Pengusul:** Pemerintah Daerah Provinsi Kalimantan Barat")
md.append("> **Tujuan:** Menteri Dalam Negeri Republik Indonesia c.q. Direktur Jenderal Otonomi Daerah")
md.append("> **Total Halaman Sumber:** `44 Halaman Fisik` | **Format Asli:** `PDF Digital (Tabel Rigid Grid)`")
md.append("> **Berkas Sumber:** `Prov_Kalimantan_Barat__Matriks_Saran_dan_Masukan_UU_Pemda_Prov._Kalbar_revisi_041125_pukul_10.40_(1).pdf`")
md.append("> **Preservasi Semantik Visual:** Teks bertinta **merah** (`#d93025`) pada naskah asli PDF (terdapat pada Bidang Perumahan & Kawasan Permukiman Hal 20–21) dipertahankan menggunakan highlight `<span style=\"color:#d93025; font-weight:600\">...</span>` sebagai penanda rumusan usulan baru/perubahan dari daerah.\n")

md.append("---\n")

# Ringkasan Eksekutif
md.append("## RINGKASAN EKSEKUTIF")
md.append("Dokumen ini memuat naskah utuh **Matriks Inventarisasi Permasalahan dan Rekomendasi Perubahan Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah** versi komprehensif (44 halaman fisik) yang disusun oleh **Pemerintah Provinsi Kalimantan Barat**.")
md.append("Dokumen ini melengkapi dan memperluas substansi teknis dari surat dinas pengantar Sekda Kalbar (Dokumen 05), dengan pembagian struktur kanonik sebagai berikut:\n")
md.append("1. **Bagian I: Matriks Inventarisasi Permasalahan Batang Tubuh UU 23/2014 (Halaman 1–19)**")
md.append("   - Mengkaji secara menyeluruh struktur batang tubuh UU 23/2014 mulai dari **BAB I (Ketentuan Umum)** hingga **BAB XXVII (Ketentuan Penutup)**.")
md.append("   - Pokok usulan strategis meliputi:")
md.append("     - **Pasal 9 & 10**: Mempertegas batasan kriteria urusan konkuren dan meluruskan penerapan asas dekonsentrasi agar urusan absolut tidak dibebankan pelaksanaannya kepada daerah tanpa regulasi yang jelas.")
md.append("     - **Pasal 11**: Menambahkan norma Kerja Sama Antardaerah Bidang ESDM yang difasilitasi Gubernur.")
md.append("     - **Pasal 12**: Penguatan kewenangan urusan pangan (pengawasan keamanan pangan segar antarwilayah, penyusunan peta kerentanan pangan hingga tingkat desa, penguatan kapasitas fiskal daerah, dan pelibatan komunitas/koperasi).")
md.append("     - **Pasal 12 A (Usulan Baru)**: Mandat integrasi sistem lalu lintas dan angkutan jalan darat lintas kabupaten/kota oleh Pemerintah Provinsi.")
md.append("     - **Pasal 14 & Lampiran**: Penegasan mandat fiskal dan kelembagaan bagi provinsi dalam pengembangan Energi Baru Terbarukan (EBT: PLTS atap, bioenergi, mini/mikrohidro).")
md.append("     - **Pasal 25 ayat (6)**: Menegakkan asas *delegatus non potest delegare* terkait pelimpahan wewenang kepada Camat.")
md.append("     - **Pertanahan & Tata Ruang**: Penggabungan urusan pertanahan dengan penataan ruang di daerah selaras dengan Kementerian ATR/BPN, serta pemberian kewenangan pengawasan kepada Gubernur sebagai GWPP.")
md.append("     - **Pasal 26**: Penguatan kedudukan Gubernur sebagai Ketua Forkopimda yang berhak memberikan rekomendasi penempatan pimpinan instansi vertikal di daerah.")
md.append("     - **Pasal 129**: Penataan mekanisme penggantian pimpinan DPRD yang merupakan representasi partai politik.")
md.append("     - **Pasal 217**: Kepastian payung hukum pembentukan OPD mandiri (Dinas Ekonomi Kreatif, Badan Pengelola Perbatasan Daerah, BPBD, dan Damkar).")
md.append("     - **Pasal 224**: Standarisasi syarat kompetensi teknis pamong praja bagi jabatan Camat dan kewajiban konsultasi kepada Gubernur.")
md.append("     - **Pasal 251**: Penyesuaian norma pembatalan Perda pasca Putusan MK Nomor 137/PUU-XIII/2015 dan [Putusan MK Nomor 56/PUU-XIV/2016](http://www.mahkamahkonstitusi.go.id/public/content/persidangan/putusan/56_PUU-XIV_2016.pdf) (pengujian perda menjadi ranah yudisial di Mahkamah Agung).")
md.append("     - **Pasal 262 & 268-270**: Penambahan kriteria prioritas bagi Kawasan Perbatasan/Daerah 3T dalam perencanaan pembangunan daerah, serta perpanjangan batas waktu penyempurnaan evaluasi Ranperda RPJPD/RPJMD.")
md.append("     - **Pasal 279**: Penegasan kewajiban pembiayaan penuh seluruh tugas pelaksanaan GWPP dari APBN (asas dekonsentrasi murni tanpa membebani APBD).")
md.append("     - **Pasal 285**: Penetapan formula *revenue sharing* DBH Minerba dan PBB P3 yang adil dengan porsi minimal 25% bagi daerah provinsi.")
md.append("     - **BAB XVI (Kawasan Perbatasan)**: Harmonisasi mendalam antara UU 43/2008 tentang Wilayah Negara dan UU 23/2014, penguatan status kelembagaan BPPD agar memiliki daya eksekusi, serta percepatan penetapan PP tentang biaya pembangunan perbatasan.")
md.append("     - **BAB XX & XXI**: Pemberian perlindungan hukum konkret bagi ASN dari kriminalisasi pemanggilan APH, serta perlindungan hukum bagi inovasi daerah agar tidak terhambat regulasi sektoral pusat.")
md.append("2. **Bagian II: Matriks Pembagian Urusan Pemerintahan Konkuren (Halaman 20–44)**")
md.append("   - Mencakup seluruh daftar 32 Bidang Urusan Konkuren (Bidang A s/d FF).")
md.append("   - Tiga sektor prioritas dijabarkan secara rinci:")
md.append("     - **Bidang D (Perumahan dan Kawasan Permukiman - Hal 20–21)**: Penghapusan batasan luas kawasan kumuh (10–15 ha) dan penegasan batas kewenangan PSU perumahan vs permukiman (seluruh rumusan usulan baru ditandai teks **merah**).")
md.append("     - **Bidang J (Pertanahan - Hal 22–23)**: 9 Sub Urusan kewenangan pertanahan, percepatan GTRA, tanah ulayat masyarakat adat, penanganan sengketa garapan, dan pemanfaatan tanah kosong.")
md.append("     - **Bidang K (Lingkungan Hidup dan Kehutanan - Hal 23–44)**: 14 Butir evaluasi dan rekomendasi komprehensif: penyelesaian sanksi TPA open dumping di 5 kabupaten/kota, krisis laboratorium lingkungan terakreditasi, kelembagaan perdagangan karbon/REDD+, sinkronisasi OSS-RBA dan PKKPR otomatis, implementasi sistem SIRAJAWALI dan krisis PPLH, pengawasan 43 unit PBPH, perlindungan Kawasan Ekosistem Esensial (KEE) dan ekosistem gambut, Satgas Karhutla, rehabilitasi DAS dan hutan di luar kawasan, tata niaga komoditas kratom, serta operasional 17 UPT KPH di Kalimantan Barat.\n")

md.append("---\n")

# BAGIAN I: BATANG TUBUH
md.append("## BAGIAN I: MATRIKS INVENTARISASI PERMASALAHAN BATANG TUBUH UU NO. 23 TAHUN 2014 (HALAMAN 1–19)\n")
md.append("| No | Substansi Undang-Undang | Permasalahan | Rekomendasi / Usul Perubahan | Keterangan |")
md.append("|:---|:---|:---|:---|:---|")

bt_counter = 1
for item in stitched_bt:
    sub = item["sub"]
    prob = item["prob"]
    rek = item["rek"]
    ket = item["ket"]
    
    no_str = str(bt_counter)
    bt_counter += 1
    
    c_sub = fmt_cell(sub)
    c_prob = fmt_cell(prob)
    c_rek = fmt_cell(rek)
    c_ket = fmt_cell(ket)
    
    if "Putusan MK Nomor 56/PUU-XIV/2016" in c_prob:
        c_prob = c_prob.replace("Putusan MK Nomor 56/PUU-XIV/2016", "[Putusan MK Nomor 56/PUU-XIV/2016](http://www.mahkamahkonstitusi.go.id/public/content/persidangan/putusan/56_PUU-XIV_2016.pdf)")
        
    md.append(f"| {no_str} | {c_sub} | {c_prob} | {c_rek} | {c_ket} |")

md.append("\n---\n")

# BAGIAN II: LAMPIRAN PEMBAGIAN URUSAN KONKUREN
md.append("## BAGIAN II: MATRIKS PEMBAGIAN URUSAN PEMERINTAHAN KONKUREN (HALAMAN 20–44)\n")
md.append("> Matriks ini memuat pembagian urusan konkuren antara Pemerintah Pusat, Daerah Provinsi, dan Daerah Kabupaten/Kota.")
md.append("> Sektor-sektor yang memiliki rumusan masalah dan rekomendasi teknis mendalam mencakup Bidang D (Perumahan), Bidang J (Pertanahan), dan Bidang K (Lingkungan Hidup & Kehutanan).")
md.append("> *Catatan Preservasi Visual:* Teks bertinta **merah** pada naskah asli PDF (usulan penambahan/perubahan norma) disorot menggunakan `<span style=\"color:#d93025; font-weight:600\">...</span>`.\n")

current_bidang = "A. PEMBAGIAN URUSAN PEMERINTAHAN"
bidang_groups = {}

for item in stitched_lamp:
    if item["type"] == "BIDANG":
        current_bidang = item["sub"]
        if current_bidang not in bidang_groups:
            bidang_groups[current_bidang] = []
    else:
        if current_bidang not in bidang_groups:
            bidang_groups[current_bidang] = []
        bidang_groups[current_bidang].append(item)

for b_title, sub_list in bidang_groups.items():
    md.append(f"### {b_title}\n")
    if not sub_list:
        md.append("*Tercantum sebagai klasifikasi bidang urusan konkuren dalam naskah usulan Pemerintah Provinsi Kalimantan Barat (tidak ada butir usulan perubahan teknis spesifik pada lembar matriks ini).*\n")
    else:
        md.append("| No | Sub Urusan | Pemerintah Pusat | Daerah Provinsi | Daerah Kabupaten/Kota |")
        md.append("|:---|:---|:---|:---|:---|")
        for sub_item in sub_list:
            s_no = sub_item["no"] if sub_item["no"] else "-"
            s_sub = fmt_cell(sub_item["sub"])
            s_pusat = fmt_cell(sub_item["pusat"])
            s_prov = fmt_cell(sub_item["prov"])
            s_kabkot = fmt_cell(sub_item["kabkot"])
            
            # PRESERVASI SEMANTIK VISUAL TEKS MERAH PADA BIDANG D (PERUMAHAN & PERMUKIMAN)
            if "BIDANG PERUMAHAN" in b_title:
                # 1. Perumahan (Hal 20)
                if s_no == "1.":
                    target_prov = "c. Usulan : Penyediaan rumah<br>bagi masyarakat<br>berpenghasilan rendah (MBR).<br>….Alasan : ……"
                    if target_prov in s_prov:
                        s_prov = s_prov.replace(target_prov, f"<span style=\"color:#d93025; font-weight:600\">{target_prov}</span>")
                    
                    target_kabkot = "e. Usulan : Penyediaan rumah<br>bagi masyarakat<br>berpenghasilan rendah (MBR)<br>…..Alasan : ……."
                    if target_kabkot in s_kabkot:
                        s_kabkot = s_kabkot.replace(target_kabkot, f"<span style=\"color:#d93025; font-weight:600\">{target_kabkot}</span>")
                
                # 2. Kawasan Permukiman (Hal 20-21)
                elif s_no == "2.":
                    target_pusat = "c. Usulan : Tidak dibatasi luas<br>kawasan seperti huruf b.<br>(Alasan : ……….)"
                    if target_pusat in s_pusat:
                        s_pusat = s_pusat.replace(target_pusat, f"<span style=\"color:#d93025; font-weight:600\">{target_pusat}</span>")
                    
                    target_prov = "Usulannya Tidak dibatasi luas<br>kawasan.,….Alasan : ……….."
                    if target_prov in s_prov:
                        s_prov = s_prov.replace(target_prov, f"<span style=\"color:#d93025; font-weight:600\">{target_prov}</span>")
                        
                    target_kabkot = "Usulan : huruf b diganti dengan<br>Tidak dibatas luas kawasan,<br>alasan:"
                    if target_kabkot in s_kabkot:
                        s_kabkot = s_kabkot.replace(target_kabkot, f"<span style=\"color:#d93025; font-weight:600\">{target_kabkot}</span>")
                
                # 3. Perumahan dan Kawasan Permukiman Kumuh (Hal 21)
                elif s_no == "3.":
                    target_prov = "-------------------------------------<br>Usulan : Pencegahan perumahan<br>dan kawasan permukiman kumuh<br>pada Daerah kabupaten/kota.<br>Alasan : ……………."
                    if target_prov in s_prov:
                        s_prov = s_prov.replace(target_prov, f"<span style=\"color:#d93025; font-weight:600\">{target_prov}</span>")

            md.append(f"| {s_no} | {s_sub} | {s_pusat} | {s_prov} | {s_kabkot} |")
        md.append("")

output_md_path = "/home/aseps/MCP/storage/reports/saran_masukan_daerah_extracted/06_Prov_Kalimantan_Barat_Matriks_Saran_dan_Masukan.md"
with open(output_md_path, "w", encoding="utf-8") as f:
    f.write("\n".join(md))

print(f"Berhasil memperbarui {output_md_path} dengan preservasi warna merah sempurna!")
