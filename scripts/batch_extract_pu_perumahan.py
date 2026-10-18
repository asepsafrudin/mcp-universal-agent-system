#!/usr/bin/env python3
"""
Batch Ekstraksi & Atomisasi Klaster K/L Pekerjaan Umum & Perumahan Rakyat (KPKP)
Diproses langsung oleh Antigravity Supervisor:
1. 33_Kementerian_PU (Pekerjaan Umum - Pemisahan 10 Sub-Urusan & Pemisahan Kelembagaan)
2. 27_Kementerian_Perumahan (Perumahan dan Kawasan Permukiman - Hasil Kesepakatan Final, SPM MBR, SKBG Sarusun, Retribusi BPHTB/PBG)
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


# 1. KEMENTERIAN PU (SARM-KL-33)
def build_pu():
    doc_info = {
        "kode_dokumen": "SARM-KL-33",
        "nama_instansi": "Kementerian Pekerjaan Umum Republik Indonesia",
        "nomor_surat": "HK 0101-Sj/558",
        "tanggal_surat": "14 Mei 2025",
        "perihal": "Penyampaian Masukan dan Tim Penyusun Arah Kebijakan Penyelenggaraan Otonomi Daerah dalam Perubahan Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah",
        "penandatangan": "Mohammad Zainal Fatah (Sekretaris Jenderal Kementerian Pekerjaan Umum)",
        "tujuan_surat": "Direktur Jenderal Otonomi Daerah, Kementerian Dalam Negeri",
        "tembusan": "Menteri Pekerjaan Umum, Menteri Dalam Negeri",
        "dokumen_sumber": "33_Kementerian_PU_Penyampaian_Masukan_dan_Tim_Penyusu.md",
        "disposisi_verbatim": """[Rujukan Surat Otoda]
- Surat Ditjen Otoda a.n. Mendagri Nomor 100.2.1.1/2577/OTDA hal Rekomendasi Arah Kebijakan Otonomi Daerah.""",
        "teks_pengantar_verbatim": """Sehubungan dengan pergantian nomenklatur/pemisahan tugas dan fungsi Kementerian/Lembaga berdasarkan Perpres 139/2024 dan Perpres 170/2024, semula Kementerian Pekerjaan Umum dan Perumahan Rakyat dipisah menjadi Kementerian Pekerjaan Umum; berdasarkan hal tersebut pembagian urusan bidang Pekerjaan Umum diusulkan menjadi 10 Sub Urusan: 1) Sumber Daya Air; 2) Air Minum; 3) Persampahan; 4) Air Limbah Domestik; 5) Drainase; 6) Kawasan Strategis; 7) Bangunan Gedung; 8) Jalan; 9) Prasarana Strategis; 10) Jasa Konstruksi.""",
        "kajian_bebas_verbatim": None
    }

    items = [
        {
            "id_usulan": "SARM-KL-33-001",
            "kategori_sumber": "K/L",
            "asal_instansi": "Kementerian Pekerjaan Umum RI",
            "dokumen_sumber": "33_Kementerian_PU_Penyampaian_Masukan_dan_Tim_Penyusu.md",
            "halaman_sumber": "Hal. 1-2 (Poin 1)",
            "target_uu23": "LAMPIRAN_URUSAN",
            "rujukan_pasal": None,
            "bidang_urusan": "Pekerjaan Umum dan Penataan Ruang",
            "sub_bidang_urusan": "Pemisahan Kelembagaan & 10 Sub Urusan PU",
            "pokok_masalah": "Pemisahan kelembagaan Kementerian PUPR menjadi Kementerian PU dan Kementerian PKP (Perpres 139/2024) menuntut restrukturisasi pembagian urusan konkuren agar klaster perumahan tidak lagi tumpang tindih dengan pekerjaan umum.",
            "bunyi_rekomendasi_saran": "Menetapkan 10 Sub Urusan Pekerjaan Umum secara mandiri: Sumber Daya Air, Air Minum, Persampahan, Air Limbah Domestik, Drainase, Kawasan Strategis, Bangunan Gedung, Jalan, Prasarana Strategis, serta Jasa Konstruksi.",
            "usulan_norma_baru": "Sub Urusan Pemerintahan Bidang Pekerjaan Umum terdiri atas: a. Sumber Daya Air; b. Air Minum; c. Persampahan; d. Air Limbah Domestik; e. Drainase; f. Kawasan Strategis; g. Bangunan Gedung; h. Jalan; i. Prasarana Strategis; dan j. Jasa Konstruksi.",
            "kewenangan_pusat": "Pengelolaan sistem nasional pada 10 sub urusan pekerjaan umum, NSPK, dan infrastruktur strategis lintas provinsi/skala nasional.",
            "kewenangan_provinsi": "Pengelolaan sistem skala provinsi, lintas kabupaten/kota, dan fasilitasi teknis.",
            "kewenangan_kab_kota": "Pengelolaan sistem skala kabupaten/kota dan pelayanan dasar lokal (air limbah domestik, drainase, persampahan, dan jalan kabupaten/kota).",
            "tipe_perubahan": "RESTRUKTURISASI_SUBBIDANG",
            "isu_strategis": ["Pemisahan PUPR", "10 Sub Urusan PU", "Air Bersih & Sanitasi", "Jalan Daerah"],
        }
    ]
    return doc_info, items


# 2. KEMENTERIAN PERUMAHAN & KAWASAN PERMUKIMAN (SARM-KL-27)
def build_perumahan():
    doc_info = {
        "kode_dokumen": "SARM-KL-27",
        "nama_instansi": "Kementerian Perumahan dan Kawasan Permukiman Republik Indonesia",
        "nomor_surat": "HK.01.01-Sj/1285",
        "tanggal_surat": "02 Desember 2025",
        "perihal": "Penyampaian Hasil Kesepakatan Revisi UU 23/2014 tentang Pemerintahan Daerah Bidang Perumahan dan Kawasan Permukiman",
        "penandatangan": "Didyk Choiroel (Sekretaris Jenderal Kementerian PKP)",
        "tujuan_surat": "Direktur Jenderal Otonomi Daerah, Kementerian Dalam Negeri",
        "tembusan": "Direktur Jenderal Bina Pembangunan Daerah Kemendagri",
        "dokumen_sumber": "27_Kementerian_Perumahan_Bagi_Surat_Penyampaian_Hasil.md",
        "disposisi_verbatim": """[Disposisi Ditjen Otoda Kemendagri]
- Nomor Agenda: 6 Mei 2026 / 8w (5xs) | Diterima: Pukul 11.00 WIB
- Disposisi Dirjen OTDA: Proses Sesuai Ketentuan, Tanggapan dan Saran, Laporkan Kepada Saya, Sebagai Masukan.""",
        "teks_pengantar_verbatim": """Kementerian Perumahan dan Kawasan Permukiman menyampaikan matriks hasil kesepakatan final pembahasan bersama Ditjen Bina Pembangunan Daerah Kemendagri tanggal 25-26 September 2025 mengenai draf revisi Lampiran Bidang Perumahan dan Kawasan Permukiman UU 23/2014.""",
        "kajian_bebas_verbatim": None
    }

    items = [
        {
            "id_usulan": "SARM-KL-27-001",
            "kategori_sumber": "K/L",
            "asal_instansi": "Kementerian Perumahan dan Kawasan Permukiman RI",
            "dokumen_sumber": "27_Kementerian_Perumahan_Bagi_Surat_Penyampaian_Hasil.md",
            "halaman_sumber": "Hal. 4 (Matriks No. 1 & 2)",
            "target_uu23": "LAMPIRAN_URUSAN",
            "rujukan_pasal": None,
            "bidang_urusan": "Perumahan Rakyat dan Kawasan Permukiman",
            "sub_bidang_urusan": "Penyediaan Rumah Layak Huni bagi MBR & SPM Perumahan",
            "pokok_masalah": "Program penyediaan rumah bagi Masyarakat Berpenghasilan Rendah (MBR) sering tumpang tindih antar tingkatan pemerintahan dan belum terikat Standar Pelayanan Minimal (SPM) yang tegas di daerah.",
            "bunyi_rekomendasi_saran": "Menyepakati pembagian program penyediaan rumah bagi MBR secara berjenjang (Program Nasional, Program Provinsi, Program Kab/Kota) yang digabungkan ke dalam Standar Pelayanan Minimal (SPM) Perumahan.",
            "usulan_norma_baru": "Pusat menyelenggarakan Program Nasional penyediaan rumah bagi MBR; Provinsi menyelenggarakan Program Provinsi penyediaan rumah bagi MBR; Kab/Kota menyelenggarakan Program Kabupaten/Kota penyediaan rumah bagi MBR sesuai SPM Perumahan.",
            "kewenangan_pusat": "Penyelenggaraan Program Nasional penyediaan rumah layak huni bagi MBR dan perumahan strategis nasional.",
            "kewenangan_provinsi": "Penyelenggaraan Program Provinsi penyediaan rumah layak huni bagi MBR lingkup daerah provinsi.",
            "kewenangan_kab_kota": "Penyelenggaraan Program Kabupaten/Kota penyediaan rumah layak huni bagi MBR lingkup daerah kabupaten/kota.",
            "tipe_perubahan": "MODIFIKASI",
            "isu_strategis": ["Rumah Layak Huni", "MBR", "SPM Perumahan", "Program 3 Juta Rumah"],
        },
        {
            "id_usulan": "SARM-KL-27-002",
            "kategori_sumber": "K/L",
            "asal_instansi": "Kementerian Perumahan dan Kawasan Permukiman RI",
            "dokumen_sumber": "27_Kementerian_Perumahan_Bagi_Surat_Penyampaian_Hasil.md",
            "halaman_sumber": "Hal. 5 (Matriks No. 5)",
            "target_uu23": "LAMPIRAN_URUSAN",
            "rujukan_pasal": None,
            "bidang_urusan": "Perumahan Rakyat dan Kawasan Permukiman",
            "sub_bidang_urusan": "Perizinan, SKBG Sarusun & Insentif Retribusi Rumah Subsidi",
            "pokok_masalah": "Penerbitan Sertifikat Kepemilikan Bangunan Gedung (SKBG) Sarusun dan pembebasan retribusi PBG/BPHTB untuk rumah subsidi MBR membutuhkan kepastian mandat operasional di daerah kabupaten/kota.",
            "bunyi_rekomendasi_saran": "Menyepakati kewenangan penerbitan SKBG Sarusun dan pembebasan retribusi PBG/BPHTB bagi rumah subsidi MBR berada pada Pemerintah Daerah Kabupaten/Kota, didukung konsolidasi data oleh Provinsi dan Pusat.",
            "usulan_norma_baru": "Pemerintah Daerah Kabupaten/Kota berwenang melaksanakan penerbitan dan penatausahaan Sertifikat Kepemilikan Bangunan Gedung (SKBG) Sarusun serta pemberian insentif pembebasan retribusi PBG dan BPHTB bagi perumahan subsidi MBR.",
            "kewenangan_pusat": "Konsolidasi data nasional dan kebijakan fasilitasi pembiayaan perumahan MBR.",
            "kewenangan_provinsi": "Konsolidasi data provinsi, monitoring, dan fasilitasi kebijakan perumahan lintas kab/kota.",
            "kewenangan_kab_kota": "Penerbitan perizinan PBG, penatausahaan SKBG Sarusun, dan insentif retribusi daerah bagi rumah subsidi MBR.",
            "tipe_perubahan": "PENAMBAHAN_BARU",
            "isu_strategis": ["SKBG Sarusun", "Insentif BPHTB", "PBG Rumah Subsidi", "Kemudahan Perizinan MBR"],
        }
    ]
    return doc_info, items


def main():
    generators = [
        ("Kementerian PU", build_pu, "SARM_KL_33_PU_clean.md"),
        ("Kementerian PKP (Perumahan)", build_perumahan, "SARM_KL_27_Perumahan_clean.md"),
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
    print("RUNNING BATCH EKSTRAKSI: KLASTER PEKERJAAN UMUM & PERUMAHAN (ANTIGRAVITY)")
    print("================================================================\n")

    for name, doc_info, items, md_filename in built:
        out_path = MD_KL_DIR / md_filename
        out_path.write_text(render_markdown(doc_info, items), encoding="utf-8")
        print(f"✅ {name}: {len(items)} butir atomik -> {out_path}")

    # Simpan JSONL batch
    batch_jsonl_path = JSON_DIR / "batch_kl_pu_perumahan.jsonl"
    with open(batch_jsonl_path, "w", encoding="utf-8") as f:
        for item in all_batch_items:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    print("\n================================================================")
    print(f"SUKSES EKSEKUSI BATCH PU & PERUMAHAN:")
    print(f"- Total Butir Teratomisasi: {len(all_batch_items)} butir")
    print(f"- File JSONL Batch: {batch_jsonl_path}")
    print("================================================================")


if __name__ == "__main__":
    main()
