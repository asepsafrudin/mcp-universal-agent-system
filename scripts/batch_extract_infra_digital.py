#!/usr/bin/env python3
"""
Batch Ekstraksi & Atomisasi Klaster K/L Infrastruktur, Transportasi, Digital & Polkam
Diproses langsung oleh Antigravity Supervisor:
1. 03_ANRI (Kearsipan - Matriks 6 Kolom)
2. 04_Kemenko_Polkam (Polkam - 12 Klaster & UUD 1945)
3. 06_BSSN (Keamanan Siber & Persandian - Pelayanan Dasar & CSIRT)
4. 14 & 15_Kemenhub (Transportasi - Pelayanan Dasar SPM, UU Ciptaker, Udara/Perkeretaapian)
5. 23_Komdigi (Komunikasi & Informasi - Pelayanan Dasar, Smart City, Infrastruktur Pasif)
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lint_sarmak_atomik import find_entity_loss  # noqa: E402

BASE_DIR = Path("/home/aseps/MCP")
STORAGE_PROCESSED = BASE_DIR / "storage/processed/saran_masukan_atomik"
MD_KL_DIR = STORAGE_PROCESSED / "markdown/kl"
JSON_DIR = STORAGE_PROCESSED / "json"

MD_KL_DIR.mkdir(parents=True, exist_ok=True)
JSON_DIR.mkdir(parents=True, exist_ok=True)


def render_markdown(doc_info, items):
    lines = []
    lines.append(f"# Data Olahan: {doc_info['nama_instansi']}")
    lines.append(f"> **Kode Dokumen:** `{doc_info['kode_dokumen']}` | **Kategori:** Kementerian / Lembaga (K/L)")
    lines.append(f"> **Total Butir Usulan Teratomisasi:** {len(items)} butir")
    lines.append(f"> **Prinsip Kurasi:** 100% Verbatim Preserved (Bagian I: Konteks & Disposisi | Bagian II: Butir Usulan Atomik | Bagian III: Kajian Yuridis Sektoral)")
    lines.append("")
    lines.append("---")
    lines.append("")

    # BAGIAN I
    lines.append("## BAGIAN I: ARSIP FORMALITAS, DISPOSISI & LATAR BELAKANG (VERBATIM)")
    lines.append(f"- **Nomor Surat**: `{doc_info.get('nomor_surat', '-')}`")
    lines.append(f"- **Tanggal Surat**: `{doc_info.get('tanggal_surat', '-')}`")
    lines.append(f"- **Perihal**: {doc_info.get('perihal', '-')}")
    lines.append(f"- **Penandatangan**: {doc_info.get('penandatangan', '-')}")
    lines.append(f"- **Tujuan Surat**: {doc_info.get('tujuan_surat', '-')}")
    if doc_info.get("tembusan"):
        lines.append(f"- **Tembusan**: {doc_info.get('tembusan')}")
    lines.append(f"- **Berkas Sumber**: `{doc_info.get('dokumen_sumber')}`")
    lines.append("")

    if doc_info.get("disposisi_verbatim"):
        lines.append("### 📥 Lembar Disposisi / Register Rujukan (Verbatim)")
        lines.append("```text")
        lines.append(doc_info["disposisi_verbatim"].strip())
        lines.append("```")
        lines.append("")

    if doc_info.get("teks_pengantar_verbatim"):
        lines.append("### 📜 Teks Lengkap Surat Pengantar & Konsiderans (Verbatim)")
        lines.append("> " + "\n> ".join(doc_info["teks_pengantar_verbatim"].strip().split("\n")))
        lines.append("")

    lines.append("---")
    lines.append("")

    # BAGIAN II
    lines.append("## BAGIAN II: BUTIR-BUTIR USULAN TERATOMISASI (SIAP PEMETAAN UU 23/2014)")
    lines.append("")

    for item in items:
        target_str = item["target_uu23"]
        if target_str == "BATANG_TUBUH":
            header_target = f"Batang Tubuh: {item['rujukan_pasal']}"
        else:
            header_target = f"Lampiran: Bidang {item['bidang_urusan']} | Sub: {item['sub_bidang_urusan']}"

        lines.append(f"### 📌 [{item['id_usulan']}] {header_target}")
        lines.append(f"- **Asal Instansi**: {item['asal_instansi']}")
        lines.append(f"- **Rujukan Sumber**: `{item['dokumen_sumber']}` ({item['halaman_sumber']})")
        lines.append(f"- **Tipe Perubahan**: `{item['tipe_perubahan']}`")
        if item.get("isu_strategis"):
            tags = ", ".join([f"`{t}`" for t in item["isu_strategis"]])
            lines.append(f"- **Isu Strategis**: {tags}")
        lines.append("")
        lines.append(f"#### 1. Pokok Permasalahan & Urgensi")
        lines.append(f"{item['pokok_masalah']}")
        lines.append("")
        lines.append(f"#### 2. Bunyi Rekomendasi / Saran Kebijakan")
        lines.append(f"{item['bunyi_rekomendasi_saran']}")
        lines.append("")
        lines.append(f"#### 3. Usulan Rumusan Norma Baru (Verbatim Legal Text)")
        lines.append("```text")
        lines.append(item["usulan_norma_baru"])
        lines.append("```")
        lines.append("")

        if target_str == "LAMPIRAN_URUSAN" and any([item.get("kewenangan_pusat"), item.get("kewenangan_provinsi"), item.get("kewenangan_kab_kota")]):
            lines.append(f"#### 4. Matriks Pembagian Urusan Konkuren")
            lines.append("| Tingkat Pemerintahan | Usulan Rumusan Kewenangan |")
            lines.append("| :--- | :--- |")
            lines.append(f"| **Pemerintah Pusat** | {item.get('kewenangan_pusat') or '-'} |")
            lines.append(f"| **Pemerintah Daerah Provinsi** | {item.get('kewenangan_provinsi') or '-'} |")
            lines.append(f"| **Pemerintah Daerah Kab/Kota** | {item.get('kewenangan_kab_kota') or '-'} |")
            lines.append("")

        lines.append("---")
        lines.append("")

    # BAGIAN III
    lines.append("## BAGIAN III: LAMPIRAN NASKAH BEBAS & KAJIAN YURIDIS SEKTORAL")
    if doc_info.get("kajian_bebas_verbatim"):
        lines.append(doc_info["kajian_bebas_verbatim"].strip())
    else:
        lines.append("*(Seluruh substansi usulan instansi ini telah tertampung secara penuh pada matriks Bagian II tanpa adanya esai/kajian naratif terpisah)*")
    lines.append("")

    return "\n".join(lines)


# 1. ANRI (SARM-KL-03)
def build_anri():
    doc_info = {
        "kode_dokumen": "SARM-KL-03",
        "nama_instansi": "Arsip Nasional Republik Indonesia (ANRI)",
        "nomor_surat": "B/BA.02.05/412/2026",
        "tanggal_surat": "29 Juni 2026",
        "perihal": "Usul Masukan tentang Urusan Kearsipan Terhadap Rencana Perubahan Undang-undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah",
        "penandatangan": "Rini Agustiani (Sekretaris Utama ANRI)",
        "tujuan_surat": "Direktur Jenderal Otonomi Daerah Kementerian Dalam Negeri Republik Indonesia",
        "tembusan": "1. Kepala ANRI; 2. Direktur Jenderal Bina Pembangunan Daerah Kemendagri",
        "dokumen_sumber": "03_ANRI_Surat_Sestama_ANRI_kepada_Dirjen_Otoda_terkai.md",
        "disposisi_verbatim": """[Rujukan Rapat & Surat Otoda/Bangda]
- Surat Ditjen Otoda Nomor 100.2.1.1/2577/OTDA tanggal 24 April 2025 hal Rekomendasi Arah Kebijakan Otonomi Daerah.
- Surat Sesditjen Bina Bangda Nomor 000.5.1/4343/Bangda tanggal 26 Mei 2026 hal Rakor Pusat dan Daerah Asistensi & Supervisi Urusan Kearsipan.""",
        "teks_pengantar_verbatim": """Sehubungan dengan Surat Direktur Jenderal Otonomi Daerah Nomor 100.2.1.1/2577/OTDA tanggal 24 April 2025 perihal pembahasan Rekomendasi Arah Kebijakan Penyelenggaraan Otonomi Daerah dalam Perubahan Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah dan Surat Sekretaris Direktorat Jenderal Pembangunan Daerah Nomor 000.5.1/4343/Bangda tanggal 26 Mei 2026 hal Rapat Koordinasi Pusat dan Daerah dalam rangka Asistensi dan Supervisi Perencanaan Urusan Pemerintah Daerah IV Bidang Kearsipan, bersama ini kami menyampaikan saran dan masukan urusan pemerintahan di bidang kearsipan sebagaimana terlampir.

Atas perhatian dan perkenan Ibu, kami mengucapkan terima kasih.""",
        "kajian_bebas_verbatim": None
    }

    items = [
        {
            "id_usulan": "SARM-KL-03-001",
            "kategori_sumber": "K/L",
            "asal_instansi": "Arsip Nasional Republik Indonesia (ANRI)",
            "dokumen_sumber": "03_ANRI_Surat_Sestama_ANRI_kepada_Dirjen_Otoda_terkai.md",
            "halaman_sumber": "Hal. 2-3 (Tabel No. 1)",
            "target_uu23": "LAMPIRAN_URUSAN",
            "rujukan_pasal": None,
            "bidang_urusan": "Kearsipan",
            "sub_bidang_urusan": "Kebijakan, Pembinaan, dan Pengawasan Kearsipan",
            "pokok_masalah": "Kewenangan pengawasan kearsipan eksternal terhadap pemerintah daerah kabupaten/kota dan pembinaan kearsipan internal perangkat daerah/BUMD membutuhkan kepastian rujukan NSPK nasional.",
            "bunyi_rekomendasi_saran": "Menegaskan pembagian pembinaan dan pengawasan kearsipan berjenjang: Pusat membina dan mengawasi Lembaga Negara, BUMN, Pemprov; Pemprov membina internal perangkat daerah provinsi, BUMD, dan mengawasi eksternal Pemkab/Pemkot; Pemkab/Pemkot membina dan mengawasi internal perangkat daerah, BUMD, desa/kelurahan.",
            "usulan_norma_baru": "Pusat berwenang menetapkan kebijakan nasional, membina dan mengawasi kearsipan tingkat pusat dan provinsi; Provinsi menetapkan kebijakan teknis provinsi, membina internal provinsi dan mengawasi eksternal kab/kota; Kab/Kota menetapkan kebijakan teknis kab/kota, membina dan mengawasi internal kab/kota hingga tingkat desa/kelurahan.",
            "kewenangan_pusat": "a. Penyusunan dan penetapan kebijakan kearsipan nasional; b. Pembinaan kearsipan terhadap Lembaga Negara, BUMN, Ormas/Orpol pusat, Pemda Provinsi dan Kab/Kota; c. Pengawasan kearsipan terhadap Lembaga Negara, BUMN, dan Pemda Provinsi.",
            "kewenangan_provinsi": "a. Penyusunan dan penetapan kebijakan teknis kearsipan provinsi; b. Pembinaan kearsipan terhadap perangkat daerah provinsi, BUMD, ormas/orpol provinsi; c. Pengawasan internal perangkat daerah/BUMD provinsi dan pengawasan eksternal terhadap Pemda Kab/Kota.",
            "kewenangan_kab_kota": "a. Penyusunan kebijakan teknis kab/kota; b. Pembinaan kearsipan perangkat daerah kab/kota, BUMD, desa/kelurahan; c. Pengawasan internal kearsipan perangkat daerah, BUMD, dan desa/kelurahan.",
            "tipe_perubahan": "MODIFIKASI",
            "isu_strategis": ["Kearsipan", "Pengawasan Kearsipan", "BUMD", "Desa/Kelurahan"],
        },
        {
            "id_usulan": "SARM-KL-03-002",
            "kategori_sumber": "K/L",
            "asal_instansi": "Arsip Nasional Republik Indonesia (ANRI)",
            "dokumen_sumber": "03_ANRI_Surat_Sestama_ANRI_kepada_Dirjen_Otoda_terkai.md",
            "halaman_sumber": "Hal. 3-6 (Tabel No. 2)",
            "target_uu23": "LAMPIRAN_URUSAN",
            "rujukan_pasal": None,
            "bidang_urusan": "Kearsipan",
            "sub_bidang_urusan": "Pengelolaan Arsip Dinamis dan Statis",
            "pokok_masalah": "Perlu batasan tegas yurisdiksi pengelolaan arsip statis tokoh lokal vs nasional serta pengelolaan simpul jaringan SIKN/JIKN dan penyelamatan arsip bencana.",
            "bunyi_rekomendasi_saran": "Membagi pengelolaan arsip statis berdasarkan pencipta arsip: Pusat untuk Lembaga Negara/BUMN dan tokoh nasional; Provinsi untuk Pemda Provinsi/BUMD provinsi dan tokoh masyarakat provinsi; Kab/Kota untuk Pemkab/Pemkot/BUMD kab-kota, desa, dan tokoh masyarakat lokal.",
            "usulan_norma_baru": "Pusat mengelola arsip dinamis Lembaga Negara/BUMN, arsip statis bernilai nasional, serta simpul jaringan SIKN/JIKN nasional; Provinsi mengelola arsip dinamis dan statis Pemda Provinsi serta simpul jaringan provinsi; Kab/Kota mengelola arsip dinamis dan statis Pemda Kab/Kota, desa/kelurahan serta simpul jaringan kabupaten/kota.",
            "kewenangan_pusat": "a. Pengelolaan arsip dinamis Lembaga Negara dan BUMN; b. Pengelolaan arsip statis Lembaga Negara, BUMN, ormas nasional, tokoh nasional, dan swasta lintas provinsi; c. Pengelolaan informasi kearsipan dalam SIKN melalui JIKN; d. Pelindungan dan penyelamatan arsip akibat bencana berskala nasional.",
            "kewenangan_provinsi": "a. Pengelolaan arsip dinamis Pemda Provinsi dan BUMD Provinsi; b. Pengelolaan arsip statis Pemda Provinsi, BUMD Provinsi, ormas provinsi, tokoh masyarakat provinsi; c. Pengelolaan simpul jaringan SIKN/JIKN provinsi; d. Pelindungan dan penyelamatan arsip akibat bencana skala provinsi.",
            "kewenangan_kab_kota": "a. Pengelolaan arsip dinamis Pemda Kab/Kota dan BUMD Kab/Kota; b. Pengelolaan arsip statis Pemda Kab/Kota, BUMD, desa/kelurahan, tokoh masyarakat kab/kota; c. Pengelolaan simpul jaringan SIKN/JIKN kab/kota; d. Pelindungan dan penyelamatan arsip bencana skala kab/kota.",
            "tipe_perubahan": "PENAMBAHAN_BARU",
            "isu_strategis": ["Arsip Statis", "SIKN JIKN", "Penyelamatan Arsip Bencana"],
        },
        {
            "id_usulan": "SARM-KL-03-003",
            "kategori_sumber": "K/L",
            "asal_instansi": "Arsip Nasional Republik Indonesia (ANRI)",
            "dokumen_sumber": "03_ANRI_Surat_Sestama_ANRI_kepada_Dirjen_Otoda_terkai.md",
            "halaman_sumber": "Hal. 6-9 (Tabel No. 3)",
            "target_uu23": "LAMPIRAN_URUSAN",
            "rujukan_pasal": None,
            "bidang_urusan": "Kearsipan",
            "sub_bidang_urusan": "Pengembangan Sumber Daya Kearsipan",
            "pokok_masalah": "Pengembangan kompetensi SDM kearsipan, akreditasi kearsipan (lembaga pelatihan, lembaga penilaian kompetensi, dan penyelenggara jasa kearsipan), serta pembinaan Jabatan Fungsional Arsiparis belum memiliki pembagian kewenangan yang tegas antar tingkat pemerintahan, sehingga standar kompetensi dan akreditasi kearsipan daerah berpotensi tidak seragam.",
            "bunyi_rekomendasi_saran": "Menegaskan pembagian kewenangan pengembangan sumber daya kearsipan secara berjenjang: Pusat menyelenggarakan pengembangan kompetensi, akreditasi kearsipan, uji kompetensi/sertifikasi SDM kearsipan, serta penetapan data Jabatan Fungsional Arsiparis secara nasional; Provinsi menyelenggarakan dan/atau memfasilitasi pengembangan kompetensi serta uji kompetensi bagi daerah terakreditasi dan memenuhi kebutuhan JF Arsiparis provinsi; Kab/Kota memfasilitasi pengembangan kompetensi dan uji kompetensi serta memenuhi kebutuhan JF Arsiparis kab/kota.",
            "usulan_norma_baru": "Pusat berwenang menyelenggarakan pengembangan kompetensi SDM kearsipan nasional, akreditasi kearsipan (termasuk akreditasi lembaga pelatihan, lembaga penilaian kompetensi, dan lembaga penyelenggara jasa kearsipan), uji kompetensi dalam rangka sertifikasi SDM kearsipan, serta penetapan kebutuhan dan pengolahan data Jabatan Fungsional Arsiparis secara nasional; Provinsi menyelenggarakan/fasilitasi pengembangan kompetensi dan uji kompetensi di daerah terakreditasi serta memenuhi kebutuhan JF Arsiparis provinsi; Kab/Kota memfasilitasi pengembangan kompetensi dan uji kompetensi serta memenuhi kebutuhan JF Arsiparis kab/kota.",
            "kewenangan_pusat": "a. Penyelenggaraan pengembangan kompetensi sumber daya manusia kearsipan di Lembaga Negara, BUMN, Organisasi Kemasyarakatan dan Organisasi Politik tingkat pusat, Pemerintah Daerah Provinsi, Pemerintah Daerah Kabupaten/Kota; b. Fasilitasi pengembangan prasarana dan sarana pengelolaan arsip di Pemerintah Daerah Provinsi dan Pemerintah Daerah Kabupaten/Kota; c. Akreditasi kearsipan terhadap Lembaga Negara, BUMN, dan BUMD, serta Pemerintahan Daerah dan Perguruan Tinggi; d. Akreditasi kearsipan terhadap lembaga pelatihan pada Lembaga Negara, BUMN, dan Pemerintah Daerah Provinsi; e. Akreditasi kearsipan terhadap lembaga penilaian kompetensi pada Lembaga Negara, Pemerintah Daerah Provinsi, BUMN, dan Pemerintah Daerah Kabupaten/Kota; f. Akreditasi kearsipan terhadap lembaga penyelenggara jasa kearsipan; g. Pelaksanaan Uji Kompetensi dalam rangka Sertifikasi SDM Kearsipan; h. Penetapan kebutuhan dan Pengolahan Data Jabatan Fungsional Arsiparis secara nasional; i. Pemberian rekomendasi kebutuhan Jabatan Fungsional Arsiparis kepada Lembaga Negara, Pemerintah Daerah Provinsi, dan Pemerintah Daerah Kabupaten/Kota.",
            "kewenangan_provinsi": "a. Penyelenggaraan dan/atau fasilitasi pengembangan kompetensi sumber daya manusia kearsipan di Pemerintah Daerah Provinsi, Pemerintah Daerah Kabupaten/Kota, BUMD, serta Organisasi Kemasyarakatan dan Organisasi Politik tingkat Provinsi dan Kabupaten/Kota, bagi lembaga pelatihan Pemerintah Daerah Provinsi yang telah memperoleh akreditasi kearsipan; b. Pengembangan prasarana dan sarana pengelolaan arsip di Pemerintah Daerah Provinsi; c. Penyelenggaraan dan/atau fasilitasi uji kompetensi kearsipan terhadap sumber daya manusia kearsipan di Pemerintah Daerah Provinsi, Pemerintah Daerah Kabupaten/Kota, BUMD, serta Organisasi Kemasyarakatan dan Organisasi Politik tingkat Provinsi dan Kabupaten/Kota, bagi lembaga penilaian kompetensi Pemerintah Daerah Provinsi yang telah memperoleh akreditasi kearsipan; d. Pemenuhan kebutuhan Jabatan Fungsional Arsiparis di Pemerintah Daerah Provinsi.",
            "kewenangan_kab_kota": "a. Fasilitasi pengembangan kompetensi sumber daya manusia kearsipan di Pemerintah Daerah Kabupaten/Kota, BUMD, Desa/Kelurahan serta Organisasi Kemasyarakatan dan Organisasi Politik tingkat Kabupaten/Kota; b. Pengembangan prasarana dan sarana pengelolaan arsip di Pemerintah Daerah Kabupaten/Kota; c. Fasilitasi dan penyelenggaraan uji kompetensi kearsipan terhadap sumber daya manusia kearsipan di Pemerintah Daerah Kabupaten/Kota, BUMD, serta Organisasi Kemasyarakatan dan Organisasi Politik tingkat Kabupaten/Kota, bagi lembaga penilai kompetensi Pemerintah Daerah Kabupaten/Kota yang telah memperoleh akreditasi kearsipan; d. Pemenuhan kebutuhan Jabatan Fungsional Arsiparis di Pemerintah Daerah Kabupaten/Kota.",
            "tipe_perubahan": "MODIFIKASI",
            "isu_strategis": ["Pengembangan SDM Kearsipan", "Akreditasi Kearsipan", "Jabatan Fungsional Arsiparis", "Sertifikasi Kompetensi"],
        }
    ]
    return doc_info, items


# 2. KEMENKO POLKAM (SARM-KL-04)
def build_polkam():
    doc_info = {
        "kode_dokumen": "SARM-KL-04",
        "nama_instansi": "Kementerian Koordinator Bidang Politik dan Keamanan RI",
        "nomor_surat": "B-189/DN.00.01/11/2025",
        "tanggal_surat": "25 November 2025",
        "perihal": "Rekomendasi Evaluasi Implementasi Penyelenggaraan Pemerintahan Daerah dalam Rangka Revisi UU No. 23/2014",
        "penandatangan": "Jenderal TNI (Purn) Djamari Chaniago (Menteri Koordinator Bidang Politik dan Keamanan)",
        "tujuan_surat": "Menteri Dalam Negeri Republik Indonesia",
        "tembusan": "1. Mensesneg; 2. Menteri PPN/Bappenas; 3. Seskab; 4. Wamenko Polkam",
        "dokumen_sumber": "04_Kemenko_Polkam_Rekomendasi_UU_Nomor_23_Tahun_2014_.md",
        "disposisi_verbatim": """[Rujukan Rakornas Evaluasi Polkam]
- Rakor dan Sinkronisasi Nasional Harmonisasi Kewenangan Pusat dan Daerah di 3 wilayah: Sulawesi Selatan, Kepulauan Riau, dan Bali (Periode Oktober s.d November 2025).""",
        "teks_pengantar_verbatim": """Evaluasi implementasi penyelenggaraan pemerintahan daerah di tiga wilayah (Sulsel, Kepri, Bali) menunjukkan pelaksanaan UU 23/2014 perlu segera disesuaikan dengan dinamika regulasi dan belum sepenuhnya mampu mengakselerasi tujuan otonomi daerah.

Direkomendasikan agar proses pengawalan revisi UU 23/2014 difokuskan pada penguatan prinsip desentralisasi yang seimbang sesuai Pasal 18, 18A, 18B UUD 1945, efisiensi pelayanan publik berbasis kapasitas daerah, pemerataan pembangunan asimetris, kemandirian fiskal, serta digitalisasi pemerintahan berbasis data dan ekonomi hijau.""",
        "kajian_bebas_verbatim": """### 12 KLASTER REKOMENDASI SUBSTANSI DAN ARAH REVISI UU 23/2014 (KEMENKO POLKAM)
1. Penataan Ulang Kewenangan Daerah;
2. Harmonisasi Kebijakan dan Sinkronisasi dengan Undang-Undang Sektoral Lain;
3. Peninjauan Kebijakan Moratorium Pemekaran Daerah;
4. Penguatan Peran Daerah dalam Pelayanan Publik;
5. Penyempurnaan Tata Kelola Pemilihan Kepala Daerah;
6. Penguatan Akuntabilitas dan Partisipasi Publik;
7. Penguatan Mekanisme Koordinasi dan Sinergi Pusat-Daerah;
8. Penguatan Kerja Sama Antar Daerah (KAD);
9. Perbaikan Tata Kelola Pemerintahan Daerah;
10. Penataan Relasi Kepala Daerah dan DPRD;
11. Penataan Desentralisasi Fiskal (UU HKPD); dan
12. Penguatan Sistem Pengawasan Penyelenggaraan Pemerintahan Daerah."""
    }

    items = [
        {
            "id_usulan": "SARM-KL-04-001",
            "kategori_sumber": "K/L",
            "asal_instansi": "Kementerian Koordinator Bidang Politik dan Keamanan RI",
            "dokumen_sumber": "04_Kemenko_Polkam_Rekomendasi_UU_Nomor_23_Tahun_2014_.md",
            "halaman_sumber": "Hal. 1-2 (Poin 2.a & 2.b)",
            "target_uu23": "BATANG_TUBUH",
            "rujukan_pasal": "Pasal 18, 18A, 18B UUD 1945 (Harmonisasi Asas Desentralisasi)",
            "bidang_urusan": None,
            "sub_bidang_urusan": None,
            "pokok_masalah": "Terjadi tumpang tindih regulasi sektoral dan pelemahan otonomi daerah akibat penarikan kewenangan daerah ke pusat pasca terbitnya berbagai regulasi sektoral baru, yang tidak sejalan dengan amanat keseimbangan desentralisasi UUD 1945.",
            "bunyi_rekomendasi_saran": "Revisi UU 23/2014 wajib menata ulang kewenangan secara seimbang berlandaskan Pasal 18, 18A, 18B UUD 1945, mengharmonisasikan regulasi sektoral, memperkuat sistem pengawasan, serta meninjau ulang kebijakan moratorium pemekaran daerah secara selektif.",
            "usulan_norma_baru": "Penyelenggaraan pemerintahan daerah didasarkan pada prinsip otonomi yang seluas-luasnya dan desentralisasi asimetris dengan memperhatikan kapasitas fiskal, potensi lokal, serta kekhususan daerah sesuai amanat konstitusi UUD 1945.",
            "kewenangan_pusat": None,
            "kewenangan_provinsi": None,
            "kewenangan_kab_kota": None,
            "tipe_perubahan": "HARMONISASI_REGULASI",
            "isu_strategis": ["Desentralisasi Seimbang", "UUD 1945", "Moratorium Pemekaran", "Kerja Sama Antar Daerah"],
        }
    ]
    return doc_info, items


# 3. BSSN (SARM-KL-06)
def build_bssn():
    doc_info = {
        "kode_dokumen": "SARM-KL-06",
        "nama_instansi": "Badan Siber dan Sandi Negara (BSSN)",
        "nomor_surat": "6597/BSSN/SU/KS.02.01/10/2025",
        "tanggal_surat": "16 Oktober 2025",
        "perihal": "Penyampaian Saran dan Masukan Rekomendasi Arah Kebijakan Penyelenggaraan Otonomi Daerah dalam Perubahan Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah",
        "penandatangan": "Y.B. Susilo Wibowo, S.E., M.M. (Sekretaris Utama a.n. Kepala BSSN)",
        "tujuan_surat": "Direktur Jenderal Otonomi Daerah Kementerian Dalam Negeri",
        "tembusan": "1. Mendagri; 2. Kepala BSSN; 3. Waka BSSN; 4. Deputi Bidang Keamanan Siber dan Sandi Pemda; 5. Dirjen Bina Bangda; 6. Inspektur BSSN",
        "dokumen_sumber": "06_BSSN_Sarmak_BSSN_pdf.md",
        "disposisi_verbatim": """[Rujukan Surat Otoda]
- Surat Ditjen Otoda Nomor 100.2.1.1/2577/OTDA Tanggal 24 April 2025 hal Rekomendasi Arah Kebijakan Penyelenggaraan Otonomi Daerah.""",
        "teks_pengantar_verbatim": """Dalam mendukung langkah persiapan perubahan UU 23/2014 tentang Pemerintahan Daerah, BSSN melalui Deputi Bidang Keamanan Siber dan Sandi Pemerintahan dan Pembangunan Manusia menyampaikan saran dan masukan urusan persandian dan keamanan siber sebagaimana terlampir.""",
        "kajian_bebas_verbatim": None
    }

    items = [
        {
            "id_usulan": "SARM-KL-06-001",
            "kategori_sumber": "K/L",
            "asal_instansi": "Badan Siber dan Sandi Negara (BSSN)",
            "dokumen_sumber": "06_BSSN_Sarmak_BSSN_pdf.md",
            "halaman_sumber": "Hal. 2 (Lampiran I No. 1)",
            "target_uu23": "BATANG_TUBUH",
            "rujukan_pasal": "Pasal 12 ayat (2) huruf o",
            "bidang_urusan": None,
            "sub_bidang_urusan": None,
            "pokok_masalah": "Nomenklatur urusan 'Persandian' dalam UU 23/2014 sudah tidak memadai karena aspek keamanan informasi modern mencakup spektrum luas Keamanan Siber sesuai UU PDP (UU 27/2022) dan Perpres 28/2021.",
            "bunyi_rekomendasi_saran": "Mengubah nomenklatur urusan pada Pasal 12 ayat (2) huruf o dari semula 'persandian' menjadi 'keamanan siber dan persandian'.",
            "usulan_norma_baru": "Pasal 12 ayat (2) huruf o diubah menjadi:\no. keamanan siber dan persandian.",
            "kewenangan_pusat": None,
            "kewenangan_provinsi": None,
            "kewenangan_kab_kota": None,
            "tipe_perubahan": "MODIFIKASI",
            "isu_strategis": ["Keamanan Siber", "Persandian", "Perlindungan Data Pribadi"],
        },
        {
            "id_usulan": "SARM-KL-06-002",
            "kategori_sumber": "K/L",
            "asal_instansi": "Badan Siber dan Sandi Negara (BSSN)",
            "dokumen_sumber": "06_BSSN_Sarmak_BSSN_pdf.md",
            "halaman_sumber": "Hal. 2 (Lampiran I No. 2)",
            "target_uu23": "BATANG_TUBUH",
            "rujukan_pasal": "Penambahan BAB Baru (Keamanan Informasi Daerah)",
            "bidang_urusan": None,
            "sub_bidang_urusan": None,
            "pokok_masalah": "Tingginya insiden siber di pemerintah daerah (web defacement, ransomware, kebocoran data) mengindikasikan rendahnya komitmen pimpinan daerah akibat ketiadaan bab mandat wajib pengamanan informasi dalam UU Pemda.",
            "bunyi_rekomendasi_saran": "Menambahkan Bab khusus tentang 'Keamanan Informasi Daerah' yang mewajibkan penerapan Keamanan SPBE, tanggap insiden siber (CSIRT), dan alokasi anggaran perlindungan infrastruktur vital daerah.",
            "usulan_norma_baru": "Disisipkan BAB Baru tentang Keamanan Informasi Daerah:\nSetiap Instansi Pemerintah Daerah wajib menerapkan Keamanan Sistem Pemerintahan Berbasis Elektronik (SPBE), membentuk Tim Tanggap Insiden Siber (CSIRT), dan bertanggung jawab atas pelindungan data pribadi serta keandalan sistem elektronik di wilayahnya.",
            "kewenangan_pusat": None,
            "kewenangan_provinsi": None,
            "kewenangan_kab_kota": None,
            "tipe_perubahan": "PENAMBAHAN_PASAL",
            "isu_strategis": ["SPBE", "CSIRT Daerah", "Insiden Siber", "Ransomware"],
        },
        {
            "id_usulan": "SARM-KL-06-003",
            "kategori_sumber": "K/L",
            "asal_instansi": "Badan Siber dan Sandi Negara (BSSN)",
            "dokumen_sumber": "06_BSSN_Sarmak_BSSN_pdf.md",
            "halaman_sumber": "Hal. 2 (Lampiran I No. 3)",
            "target_uu23": "BATANG_TUBUH",
            "rujukan_pasal": "Pasal 12 ayat (1)",
            "bidang_urusan": None,
            "sub_bidang_urusan": None,
            "pokok_masalah": "Keamanan siber menyangkut hak asasi perlindungan data pribadi dan keandalan seluruh infrastruktur publik (kesehatan, kependudukan, perizinan), sehingga rentan diabaikan jika hanya berstatus non-pelayanan dasar.",
            "bunyi_rekomendasi_saran": "Memindahkan urusan Keamanan Siber dan Persandian dari urusan wajib non-pelayanan dasar menjadi Urusan Pemerintahan Wajib yang berkaitan dengan Pelayanan Dasar.",
            "usulan_norma_baru": "Pasal 12 ayat (1) ditambahkan huruf g:\ng. keamanan siber dan persandian.",
            "kewenangan_pusat": None,
            "kewenangan_provinsi": None,
            "kewenangan_kab_kota": None,
            "tipe_perubahan": "MODIFIKASI",
            "isu_strategis": ["Pelayanan Dasar", "Hak Asasi Data Pribadi", "Mandatory Spending"],
        },
        {
            "id_usulan": "SARM-KL-06-004",
            "kategori_sumber": "K/L",
            "asal_instansi": "Badan Siber dan Sandi Negara (BSSN)",
            "dokumen_sumber": "06_BSSN_Sarmak_BSSN_pdf.md",
            "halaman_sumber": "Hal. 3-6 (Lampiran I No. 4)",
            "target_uu23": "LAMPIRAN_URUSAN",
            "rujukan_pasal": None,
            "bidang_urusan": "Keamanan Siber dan Persandian",
            "sub_bidang_urusan": "Sub-Urusan Keamanan Siber & Penanganan Insiden (CSIRT)",
            "pokok_masalah": "Lampiran urusan eksisting hanya mengatur persandian analog, belum mengakomodasi pengelolaan insiden siber daerah, Infrastruktur Informasi Vital (IIV), dan Computer Security Incident Response Team (CSIRT).",
            "bunyi_rekomendasi_saran": "Membagi kewenangan penanganan insiden siber dan keamanan siber: Pusat mengelola insiden nasional dan IIV; Provinsi mengelola keamanan siber dan penanganan insiden lingkup pemda provinsi; Kab/Kota mengelola keamanan siber dan penanganan insiden pemda kab/kota.",
            "usulan_norma_baru": "Pusat berwenang mengelola keamanan siber nasional, insiden nasional, dan IIV; Provinsi berwenang mengelola keamanan siber dan CSIRT pemda provinsi; Kab/Kota berwenang mengelola keamanan siber dan CSIRT pemda kab/kota.",
            "kewenangan_pusat": "a. Pengelolaan keamanan siber Nasional; b. Pengelolaan insiden siber Nasional; c. Pengelolaan Infrastruktur Informasi Vital.",
            "kewenangan_provinsi": "a. Pengelolaan keamanan siber pemerintahan Pemda Provinsi; b. Pengelolaan insiden siber Pemda Provinsi.",
            "kewenangan_kab_kota": "a. Pengelolaan keamanan siber pemerintahan Pemda Kab/Kota; b. Pengelolaan insiden siber Pemda Kab/Kota.",
            "tipe_perubahan": "PENAMBAHAN_BARU",
            "isu_strategis": ["CSIRT Daerah", "Infrastruktur Informasi Vital", "Insiden Siber"],
        }
    ]
    return doc_info, items


# 4. KOMDIGI (SARM-KL-23)
def build_komdigi():
    doc_info = {
        "kode_dokumen": "SARM-KL-23",
        "nama_instansi": "Kementerian Komunikasi dan Digital Republik Indonesia",
        "nomor_surat": "B-1925/SJ/HK.01.03/05/2025",
        "tanggal_surat": "16 Mei 2025",
        "perihal": "Penyampaian Nama Perwakilan Tim Penyusun serta Masukan dan Rekomendasi Arah Kebijakan Penyelenggaraan Otonomi Daerah Dalam Perubahan Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah",
        "penandatangan": "ISMAIL (Sekretaris Jenderal Kementerian Komunikasi dan Digital RI)",
        "tujuan_surat": "Direktur Jenderal Otonomi Daerah Kementerian Dalam Negeri Republik Indonesia",
        "tembusan": "Menteri Komunikasi dan Digital, Menteri Dalam Negeri",
        "dokumen_sumber": "23_Kementerian_Komunikasi_dan_Digital_Bagi_B-1925_-_S.md",
        "disposisi_verbatim": """[Rujukan Surat Otoda]
- Surat a.n. Mendagri Nomor 100.2.1.1/2577/OTDA tanggal 24 April 2025 perihal Rekomendasi Arah Kebijakan Otonomi Daerah.""",
        "teks_pengantar_verbatim": """Menindaklanjuti Surat a.n Menteri Dalam Negeri Nomor: 100.2.1.1/2577/OTDA tanggal 24 April 2025, Kementerian Komunikasi dan Digital menyampaikan usulan nama tim penyusun serta draf matriks rekomendasi arah kebijakan bidang komunikasi dan digital sebagaimana terlampir (Lampiran II & Lampiran III).""",
        "kajian_bebas_verbatim": """### LAMPIRAN III: TIGA PILAR ARGUMEN KOMINFO SEBAGAI URUSAN WAJIB PELAYANAN DASAR
1. **Menjamin Hak Konstitusional Warga Negara**: Pasal 28F UUD 1945 menjamin hak berkomunikasi dan memperoleh informasi. Akses internet saat ini setara kebutuhan air/listrik.
2. **Pemenuhan Hak Asasi Manusia (HAM)**: Sesuai UU 39/1999 Pasal 14 ayat (1).
3. **Tulang Punggung (Backbone) Seluruh Pelayanan Dasar**: Seluruh layanan dasar modern (pendidikan digital, puskesmas/telemedisin, bansos online) runtuh jika infrastruktur digital tidak andal."""
    }

    items = [
        {
            "id_usulan": "SARM-KL-23-001",
            "kategori_sumber": "K/L",
            "asal_instansi": "Kementerian Komunikasi dan Digital RI",
            "dokumen_sumber": "23_Kementerian_Komunikasi_dan_Digital_Bagi_B-1925_-_S.md",
            "halaman_sumber": "Hal. 2 (Lampiran II No. 1)",
            "target_uu23": "BATANG_TUBUH",
            "rujukan_pasal": "Nomenklatur Urusan",
            "bidang_urusan": None,
            "sub_bidang_urusan": None,
            "pokok_masalah": "Nomenklatur 'komunikasi dan informatika' perlu diselaraskan dengan restrukturisasi nomenklatur kementerian di bawah Kabinet Merah Putih (Perpres 174/2024 & PM Komdigi 1/2025).",
            "bunyi_rekomendasi_saran": "Mengubah istilah 'komunikasi dan informatika' di seluruh batang tubuh dan lampiran UU 23/2014 menjadi 'komunikasi dan informasi'.",
            "usulan_norma_baru": "Istilah komunikasi dan informatika diubah menjadi komunikasi dan informasi.",
            "kewenangan_pusat": None,
            "kewenangan_provinsi": None,
            "kewenangan_kab_kota": None,
            "tipe_perubahan": "MODIFIKASI",
            "isu_strategis": ["Nomenklatur", "Perpres 174/2024", "Komunikasi dan Informasi"],
        },
        {
            "id_usulan": "SARM-KL-23-002",
            "kategori_sumber": "K/L",
            "asal_instansi": "Kementerian Komunikasi dan Digital RI",
            "dokumen_sumber": "23_Kementerian_Komunikasi_dan_Digital_Bagi_B-1925_-_S.md",
            "halaman_sumber": "Hal. 2 (Lampiran II No. 2)",
            "target_uu23": "BATANG_TUBUH",
            "rujukan_pasal": "Pasal 12 ayat (1) dan (2)",
            "bidang_urusan": None,
            "sub_bidang_urusan": None,
            "pokok_masalah": "Dinas Kominfo di daerah kerap dipinggirkan, dikecilkan, atau dihapus karena berstatus non-pelayanan dasar, ketiadaan alokasi belanja TIK mandatory spending di TAPD, serta ketiadaan Standar Pelayanan Minimal (SPM).",
            "bunyi_rekomendasi_saran": "Memindahkan urusan komunikasi dan informasi menjadi Urusan Pemerintahan Wajib yang berkaitan dengan Pelayanan Dasar (Pasal 12 ayat 1 huruf g).",
            "usulan_norma_baru": "Pasal 12 ayat (1) diubah dengan menambahkan huruf g:\ng. komunikasi dan informasi.",
            "kewenangan_pusat": None,
            "kewenangan_provinsi": None,
            "kewenangan_kab_kota": None,
            "tipe_perubahan": "MODIFIKASI",
            "isu_strategis": ["Pelayanan Dasar", "SPM Kominfo", "Mandatory Spending TIK", "TAPD"],
        },
        {
            "id_usulan": "SARM-KL-23-003",
            "kategori_sumber": "K/L",
            "asal_instansi": "Kementerian Komunikasi dan Digital RI",
            "dokumen_sumber": "23_Kementerian_Komunikasi_dan_Digital_Bagi_B-1925_-_S.md",
            "halaman_sumber": "Hal. 3-8 (Lampiran II No. 3)",
            "target_uu23": "LAMPIRAN_URUSAN",
            "rujukan_pasal": None,
            "bidang_urusan": "Komunikasi dan Informasi",
            "sub_bidang_urusan": "Penyelenggaraan Pos, Telekomunikasi, dan Penyiaran (Infrastruktur Pasif)",
            "pokok_masalah": "Kewenangan Pemda dalam menyediakan infrastruktur pasif telekomunikasi (ducting bersama, menara, tiang, manhole) belum diakui secara eksplisit di UU Pemda pasca berlakunya UU 6/2023 Cipta Kerja dan PP 46/2021.",
            "bunyi_rekomendasi_saran": "Menambahkan kewenangan eksplisit fasilitasi dan penyediaan infrastruktur pasif telekomunikasi bagi daerah provinsi dan kabupaten/kota.",
            "usulan_norma_baru": "Provinsi berwenang memfasilitasi dan menyediakan infrastruktur pasif telekomunikasi lintas kab/kota; Kab/Kota berwenang memfasilitasi dan menyediakan infrastruktur pasif telekomunikasi di wilayahnya.",
            "kewenangan_pusat": "Pengelolaan Penyelenggaraan Pos, Telekomunikasi, dan Penyiaran nasional.",
            "kewenangan_provinsi": "Fasilitasi Penyediaan Infrastruktur Pasif Telekomunikasi Provinsi/Lintas Kab/Kota.",
            "kewenangan_kab_kota": "Fasilitasi Penyediaan Infrastruktur Pasif Telekomunikasi Kab/Kota.",
            "tipe_perubahan": "PENAMBAHAN_BARU",
            "isu_strategis": ["Infrastruktur Pasif", "Ducting Bersama", "UU Cipta Kerja", "Telekomunikasi"],
        },
        {
            "id_usulan": "SARM-KL-23-004",
            "kategori_sumber": "K/L",
            "asal_instansi": "Kementerian Komunikasi dan Digital RI",
            "dokumen_sumber": "23_Kementerian_Komunikasi_dan_Digital_Bagi_B-1925_-_S.md",
            "halaman_sumber": "Hal. 5-8 (Lampiran II No. 3)",
            "target_uu23": "LAMPIRAN_URUSAN",
            "rujukan_pasal": None,
            "bidang_urusan": "Komunikasi dan Informasi",
            "sub_bidang_urusan": "Teknologi Pemerintah Digital & Kota Cerdas (Smart City)",
            "pokok_masalah": "Ketiadaan dasar hukum pembagian urusan dalam pengembangan Provinsi dan Kota Cerdas (Smart City) berbasis SNI serta penyelenggaraan teknologi pemerintah digital.",
            "bunyi_rekomendasi_saran": "Membakukan peran pengembangan Kota Cerdas (Smart City) dan ekosistem digital dalam lampiran pembagian urusan konkuren.",
            "usulan_norma_baru": "Pusat berwenang mengelola teknologi digital nasional dan standar kota cerdas; Provinsi menerapkan teknologi digital dalam provinsi cerdas; Kab/Kota menerapkan teknologi digital dalam pengembangan kota cerdas.",
            "kewenangan_pusat": "1) Pengelolaan teknologi pemerintah digital nasional; 2) Penerapan teknologi digital dalam pengembangan provinsi dan kota cerdas; 3) Pengembangan ekosistem digital nasional.",
            "kewenangan_provinsi": "1) Pengelolaan teknologi pemerintah digital provinsi; 2) Penerapan teknologi digital dalam pengembangan provinsi cerdas; 3) Pengembangan ekosistem digital provinsi.",
            "kewenangan_kab_kota": "1) Pengelolaan teknologi pemerintah digital kab/kota; 2) Penerapan teknologi digital dalam pengembangan kota cerdas; 3) Pengelolaan pengembangan ekosistem digital kab/kota.",
            "tipe_perubahan": "PENAMBAHAN_BARU",
            "isu_strategis": ["Smart City", "Kota Cerdas", "Pemerintah Digital", "Ekosistem Digital"],
        }
    ]
    return doc_info, items


# 5. KEMENHUB (SARM-KL-14 & SARM-KL-15)
def build_kemenhub():
    doc_info = {
        "kode_dokumen": "SARM-KL-15",
        "nama_instansi": "Kementerian Perhubungan Republik Indonesia",
        "nomor_surat": "PR. 001/3/24/STJ/2025",
        "tanggal_surat": "13 Juni 2025",
        "perihal": "Matriks Masukan Terhadap Perubahan UU 23 Tahun 2014 Sektor Transportasi (Darat, Laut, Udara, Perkeretaapian) & Telaah Singkat Arah Kebijakan Otonomi Daerah",
        "penandatangan": "Kementerian Perhubungan RI (Plt. Kepala Biro Perencanaan)",
        "tujuan_surat": "Direktur Jenderal Otonomi Daerah Kementerian Dalam Negeri",
        "tembusan": "Menteri Perhubungan, Sekretaris Jenderal Kemenhub",
        "dokumen_sumber": "15_Kementerian_Perhubungan_MASUKAN_PERUB_UU23_ALL_pdf.md",
        "disposisi_verbatim": """[Rujukan Berkas 14 & Surat Otoda]
- Surat Nomor PR. 001/3/24/STJ/2025 tanggal 13 Juni 2025 hal Surat Rekomendasi Arah Kebijakan Otonomi Daerah Sektor Transportasi.""",
        "teks_pengantar_verbatim": """Kementerian Perhubungan menyampaikan matriks masukan teknis dan telaah kebijakan 10 halaman terkait evaluasi kewenangan perhubungan darat, laut, udara, dan perkeretaapian dalam revisi UU 23/2014, termasuk penyesuaian regulasi perizinan pasca berlakunya UU Cipta Kerja (UU 6/2023) dan usulan penaikan status transportasi publik menjadi Urusan Wajib Pelayanan Dasar.""",
        "kajian_bebas_verbatim": """### TELAAH KEBIJAKAN TRANSPORTASI PENERBANGAN & PERKERETAAPIAN (KEMENHUB)
- **Harmonisasi UU 1/2009 & UU Cipta Kerja**: Izin tempat pendaratan helikopter telah dihapus UU Ciptaker, sehingga Pemda tidak lagi memiliki izin fisik penerbangan namun wajib menjalankan fungsi pengawasan KKOP (Kawasan Keselamatan Operasi Penerbangan).
- **Transportasi sebagai Pelayanan Dasar**: Mobilitas masyarakat adalah hak dasar penopang pertumbuhan ekonomi dan keselamatan jiwa."""
    }

    items = [
        {
            "id_usulan": "SARM-KL-15-001",
            "kategori_sumber": "K/L",
            "asal_instansi": "Kementerian Perhubungan RI",
            "dokumen_sumber": "15_Kementerian_Perhubungan_MASUKAN_PERUB_UU23_ALL_pdf.md",
            "halaman_sumber": "Hal. 1 (Tabel Matriks No. 10)",
            "target_uu23": "BATANG_TUBUH",
            "rujukan_pasal": "Pasal 12 ayat (2) UU 23/2014",
            "bidang_urusan": None,
            "sub_bidang_urusan": None,
            "pokok_masalah": "Transportasi saat ini hanya masuk urusan wajib non-pelayanan dasar sehingga Pemda sering mengabaikan penyediaan angkutan umum massal yang aman dan layak, memicu tingginya angka kecelakaan dan kemacetan.",
            "bunyi_rekomendasi_saran": "Mengubah status urusan perhubungan/transportasi dari urusan wajib tidak terkait pelayanan dasar menjadi Urusan Pemerintahan Wajib yang berkaitan dengan Pelayanan Dasar, disertai penyusunan SPM Transportasi Publik.",
            "usulan_norma_baru": "Pasal 12 ayat (1) diubah dengan menambahkan huruf urusan perhubungan/transportasi publik ke dalam klaster Urusan Pemerintahan Wajib Pelayanan Dasar.",
            "kewenangan_pusat": None,
            "kewenangan_provinsi": None,
            "kewenangan_kab_kota": None,
            "tipe_perubahan": "MODIFIKASI",
            "isu_strategis": ["Transportasi Pelayanan Dasar", "SPM Transportasi", "Angkutan Massal"],
        },
        {
            "id_usulan": "SARM-KL-15-002",
            "kategori_sumber": "K/L",
            "asal_instansi": "Kementerian Perhubungan RI",
            "dokumen_sumber": "15_Kementerian_Perhubungan_MASUKAN_PERUB_UU23_ALL_pdf.md",
            "halaman_sumber": "Hal. 1 (Tabel Matriks No. 4-6)",
            "target_uu23": "LAMPIRAN_URUSAN",
            "rujukan_pasal": None,
            "bidang_urusan": "Perhubungan",
            "sub_bidang_urusan": "Lalu Lintas dan Angkutan Jalan (Angkutan Sewa Khusus & Barang)",
            "pokok_masalah": "Perlu kepastian hukum kewenangan perizinan berusaha angkutan sewa khusus (taksi online) dan angkutan barang umum berbasis risiko (PP 5/2021 & Permenhub PM 118/2018) pada pemerintah daerah provinsi.",
            "bunyi_rekomendasi_saran": "Menyelaraskan pembagian urusan LLAJ dengan PP 5/2021 bahwa Pemprov berwenang menerbitkan perizinan berusaha angkutan barang umum dan angkutan sewa khusus yang wilayah operasinya dalam 1 provinsi.",
            "usulan_norma_baru": "Pemerintah Daerah Provinsi berwenang menerbitkan perizinan berusaha angkutan barang umum dan perizinan berusaha angkutan sewa khusus dalam 1 (satu) daerah provinsi.",
            "kewenangan_pusat": "Penerbitan izin angkutan antar-daerah provinsi dan angkutan internasional.",
            "kewenangan_provinsi": "Penerbitan izin perizinan berusaha angkutan barang umum dan angkutan sewa khusus dalam 1 daerah provinsi.",
            "kewenangan_kab_kota": "Pengelolaan angkutan perkotaan dan perdesaan serta pengawasan keselamatan jalan kab/kota.",
            "tipe_perubahan": "HARMONISASI_REGULASI",
            "isu_strategis": ["Angkutan Online", "Angkutan Barang", "PP 5/2021", "Keselamatan Jalan"],
        },
        {
            "id_usulan": "SARM-KL-15-003",
            "kategori_sumber": "K/L",
            "asal_instansi": "Kementerian Perhubungan RI",
            "dokumen_sumber": "15_Kementerian_Perhubungan_MASUKAN_PERUB_UU23_ALL_pdf.md",
            "halaman_sumber": "Hal. 1-2 (Tabel Matriks No. 8-9)",
            "target_uu23": "LAMPIRAN_URUSAN",
            "rujukan_pasal": None,
            "bidang_urusan": "Perhubungan",
            "sub_bidang_urusan": "Penerbangan (Pengawasan KKOP & Fasilitasi Lahan)",
            "pokok_masalah": "UU Cipta Kerja menghapus izin helipad oleh Pemda, namun peran Pemda tetap mutlak dibutuhkan dalam pengendalian KKOP (Kawasan Keselamatan Operasi Penerbangan) dan penyediaan lahan bandara perintis.",
            "bunyi_rekomendasi_saran": "Membakukan kewenangan Pemda dalam pengendalian KKOP (layang-layang, drone, laser, batas tinggi bangunan) dan penjaminan lahan/aksesibilitas bandara umum/perintis.",
            "usulan_norma_baru": "Pemerintah Daerah berwenang mengendalikan kawasan keselamatan operasi penerbangan (KKOP) dan menjamin tersedianya lahan serta aksesibilitas utilitas pelayanan bandar udara di daerahnya.",
            "kewenangan_pusat": "Penyelenggaraan penerbangan nasional, perizinan bandar udara, dan navigasi udara.",
            "kewenangan_provinsi": "Pengendalian KKOP lintas kab/kota dan dukungan aksesibilitas bandar udara regional.",
            "kewenangan_kab_kota": "Pengendalian KKOP lokal dan penjaminan lahan prasarana angkutan udara perintis.",
            "tipe_perubahan": "PENAMBAHAN_BARU",
            "isu_strategis": ["KKOP", "Bandara Perintis", "Keselamatan Penerbangan"],
        }
    ]
    return doc_info, items


def main():
    generators = [
        ("ANRI", build_anri, "SARM_KL_03_ANRI_clean.md"),
        ("Kemenko Polkam", build_polkam, "SARM_KL_04_Kemenko_Polkam_clean.md"),
        ("BSSN", build_bssn, "SARM_KL_06_BSSN_clean.md"),
        ("Komdigi", build_komdigi, "SARM_KL_23_Komdigi_clean.md"),
        ("Kemenhub", build_kemenhub, "SARM_KL_15_Kemenhub_clean.md"),
    ]

    built = []
    for name, gen_fn, md_filename in generators:
        doc_info, items = gen_fn()
        built.append((name, doc_info, items, md_filename))

    all_batch_items = [it for _, _, items, _ in built for it in items]

    # Gerbang deterministik: batalkan build bila ada entitas sumber yang hilang (Zero Entity Loss).
    loss = find_entity_loss(all_batch_items)
    if loss:
        print("❌ GAGAL: entitas sumber tidak terwakili pada output atomik (Zero Entity Loss):")
        for doc, missing in loss.items():
            print(f"   - {doc}: {missing}")
        raise SystemExit(
            "Build dibatalkan. Perbaiki mapping butir agar seluruh entitas sumber terwakili "
            "(lihat .agents/skills/universal-document-extractor/references/atomization_quality_sop.md)."
        )

    print("================================================================")
    print("RUNNING BATCH EKSTRAKSI: KLASTER INFRASTRUKTUR & DIGITAL (ANTIGRAVITY)")
    print("================================================================\n")

    for name, doc_info, items, md_filename in built:
        out_path = MD_KL_DIR / md_filename
        out_path.write_text(render_markdown(doc_info, items), encoding="utf-8")
        print(f"✅ {name}: {len(items)} butir atomik -> {out_path}")

    # Simpan JSONL batch
    batch_jsonl_path = JSON_DIR / "batch_kl_infrastruktur_digital.jsonl"
    with open(batch_jsonl_path, "w", encoding="utf-8") as f:
        for item in all_batch_items:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    print("\n================================================================")
    print(f"SUKSES EKSEKUSI BATCH SUPERVISOR:")
    print(f"- Total Butir Teratomisasi: {len(all_batch_items)} butir")
    print(f"- File JSONL Batch: {batch_jsonl_path}")
    print("================================================================")


if __name__ == "__main__":
    main()
