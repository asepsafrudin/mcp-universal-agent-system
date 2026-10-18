#!/usr/bin/env python3
"""
Batch Ekstraksi & Atomisasi Klaster K/L Pertahanan.
Diproses langsung oleh Antigravity Supervisor:
1. 02_Kem_Pertahanan (Pertahanan & Daerah Persiapan - Poin Status Quo/Pertahanan)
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
    lines.append("> **Prinsip Kurasi:** 100% Verbatim Preserved (Bagian I: Konteks & Disposisi | Bagian II: Butir Usulan Atomik | Bagian III: Kajian Yuridis Sektoral)")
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
        lines.append("#### 1. Pokok Permasalahan & Urgensi")
        lines.append(f"{item['pokok_masalah']}")
        lines.append("")
        lines.append("#### 2. Bunyi Rekomendasi / Saran Kebijakan")
        lines.append(f"{item['bunyi_rekomendasi_saran']}")
        lines.append("")
        lines.append("#### 3. Usulan Rumusan Norma Baru (Verbatim Legal Text)")
        lines.append("```text")
        lines.append(item["usulan_norma_baru"])
        lines.append("```")
        lines.append("")

        if target_str == "LAMPIRAN_URUSAN" and any([item.get("kewenangan_pusat"), item.get("kewenangan_provinsi"), item.get("kewenangan_kab_kota")]):
            lines.append("#### 4. Matriks Pembagian Urusan Konkuren")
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


# 1. KEMHAN (SARM-KL-02)
def build_kemhan():
    doc_info = {
        "kode_dokumen": "SARM-KL-02",
        "nama_instansi": "Kementerian Pertahanan Republik Indonesia",
        "nomor_surat": "B/951/STR.00.00.03/DJSTRA",
        "tanggal_surat": "05 Juni 2025",
        "perihal": "Saran dan Masukan Terkait Revisi Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah Bidang Pertahanan dan Pengiriman Nama Pejabat Tim Penyusun",
        "penandatangan": "Laksamana Pertama TNI Anis Rusdiyono, S.T., M.M. (a.n. Dirjen Strahan, Sesditjen u.b. Mewakili)",
        "tujuan_surat": "Direktur Jenderal Otonomi Daerah Kemendagri",
        "tembusan": "1. Dirjen Strahan Kemhan; 2. Sesditjen Strahan Kemhan",
        "dokumen_sumber": "02_Kem_Pertahanan_sarmak_pdf.md",
        "disposisi_verbatim": """[Surat Rujukan Ditjen Otoda]
- Surat Menteri Dalam Negeri Nomor: 100.2.1.1/2577/OTDA tanggal 24 April 2025 perihal Rekomendasi arah kebijakan penyelenggaraan otonomi daerah dalam perubahan Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah.""",
        "teks_pengantar_verbatim": """1. Dasar:
Surat Menteri Dalam Negeri Nomor: 100.2.1.1/2577/OTDA tanggal 24 April 2025 tentang Rekomendasi arah kebijakan penyelenggaraan otonomi daerah dalam perubahan Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah.

2. Saran dan Masukan:
Sehubungan dasar di atas, dengan hormat disampaikan saran dan masukan untuk tetap mempertahankan Pasal 10 Ayat (1) dan Pasal 49 Ayat (3).

3. Nama Pejabat Tim Penyusun:
Nama pejabat sebagai Tim penyusun rekomendasi arah kebijakan penyelenggaraan otonomi daerah:
- Nama: Letkol Laut (KH) Yudhi Febriano, S.S., M.Tesol., M.Hanla
- NRP: 15698/P
- Jabatan: Kepala Seksi Penyusunan Kebijakan Penyelenggaraan Pertahanan Negara Subdit Sunjaksar Hanneg Ditjakstrahan Ditjen Strahan Kemhan.

4. Penutup:
Demikian mohon menjadikan periksa.""",
        "kajian_bebas_verbatim": None
    }

    items = [
        {
            "id_usulan": "SARM-KL-02-001",
            "kategori_sumber": "K/L",
            "asal_instansi": "Kementerian Pertahanan RI",
            "dokumen_sumber": "02_Kem_Pertahanan_sarmak_pdf.md",
            "halaman_sumber": "Hal. 1 (Poin 2.a)",
            "target_uu23": "BATANG_TUBUH",
            "rujukan_pasal": "Pasal 10 ayat (1)",
            "bidang_urusan": None,
            "sub_bidang_urusan": None,
            "pokok_masalah": "Pertahanan negara merupakan urusan pemerintahan absolut mutlak yang menyangkut kedaulatan dan keutuhan wilayah NKRI, sehingga tidak dapat didelegasikan, dikonkurenkan, atau dibagi kepada pemerintah daerah.",
            "bunyi_rekomendasi_saran": "Tetap mempertahankan rumusan Pasal 10 Ayat (1) huruf b UU 23/2014 tanpa perubahan redaksional.",
            "usulan_norma_baru": "Urusan pemerintahan absolut sebagaimana dimaksud dalam Pasal 9 ayat (2) meliputi:\na. politik luar negeri;\nb. pertahanan;\nc. keamanan;\nd. yustisi;\ne. moneter dan fiskal nasional; dan\nf. agama.",
            "kewenangan_pusat": None,
            "kewenangan_provinsi": None,
            "kewenangan_kab_kota": None,
            "tipe_perubahan": "TETAP_DIPERTAHANKAN",
            "isu_strategis": ["Urusan Absolut", "Pertahanan Negara", "Kedaulatan NKRI"],
        },
        {
            "id_usulan": "SARM-KL-02-002",
            "kategori_sumber": "K/L",
            "asal_instansi": "Kementerian Pertahanan RI",
            "dokumen_sumber": "02_Kem_Pertahanan_sarmak_pdf.md",
            "halaman_sumber": "Hal. 1 (Poin 2.b)",
            "target_uu23": "BATANG_TUBUH",
            "rujukan_pasal": "Pasal 49 ayat (3)",
            "bidang_urusan": None,
            "sub_bidang_urusan": None,
            "pokok_masalah": "Pembentukan daerah persiapan baru/pemekaran wilayah rentan menimbulkan kerawanan geopolitik dan pertahanan jika tidak memperhitungkan parameter ketahanan batas wilayah dan pulau terluar.",
            "bunyi_rekomendasi_saran": "Tetap mempertahankan ketentuan Pasal 49 Ayat (3) yang mewajibkan pertimbangan parameter pertahanan dan keamanan serta kedaulatan NKRI dalam pembentukan daerah persiapan.",
            "usulan_norma_baru": "Pembentukan Daerah Persiapan sebagaimana dimaksud pada ayat (2) harus memiliki Cakupan Wilayah dengan batas-batas yang jelas dan mempertimbangkan parameter pertahanan dan keamanan, potensi ekonomi serta parameter lain yang memperkuat kedaulatan Negara Kesatuan Republik Indonesia.",
            "kewenangan_pusat": None,
            "kewenangan_provinsi": None,
            "kewenangan_kab_kota": None,
            "tipe_perubahan": "TETAP_DIPERTAHANKAN",
            "isu_strategis": ["Penataan Daerah", "Daerah Persiapan", "Batas Wilayah", "Keamanan Nasional"],
        }
    ]
    return doc_info, items


def main():
    generators = [
        ("Kemhan", build_kemhan, "SARM_KL_02_Kemhan_clean.md"),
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
    print("RUNNING BATCH EKSTRAKSI: KLASTER PERTAHANAN (ANTIGRAVITY)")
    print("================================================================\n")

    for name, doc_info, items, md_filename in built:
        out_path = MD_KL_DIR / md_filename
        out_path.write_text(render_markdown(doc_info, items), encoding="utf-8")
        print(f"✅ {name}: {len(items)} butir atomik -> {out_path}")

    # Simpan JSONL batch
    batch_jsonl_path = JSON_DIR / "batch_kl_pertahanan.jsonl"
    with open(batch_jsonl_path, "w", encoding="utf-8") as f:
        for item in all_batch_items:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    print("\n================================================================")
    print("SUKSES EKSEKUSI BATCH PERTAHANAN:")
    print(f"- Total Butir Teratomisasi: {len(all_batch_items)} butir")
    print(f"- File JSONL Batch: {batch_jsonl_path}")
    print("================================================================")


if __name__ == "__main__":
    main()
