#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_metadata_sarm_07.py — sidecar metadata Zona I untuk SARM-DAERAH-07.

Menghasilkan satu baris `sarmak_dokumen_metadata.jsonl` dengan provenance per nilai:
  verbatim_visual | verbatim_ocr | derived | inferred

Nilai yang tidak tercetak di dokumen tidak diisi (null) dan diberi catatan; tidak ada
inferensi yang dipromosikan menjadi fakta kanonik.

Pemakaian:
    .venv/bin/python workspace/evaluasi-uu23-2014/scripts/build_metadata_sarm_07.py
    ... --apply
"""

import argparse
import json
from pathlib import Path

BASE = Path("/home/aseps/MCP")
PROJECT = BASE / "workspace/evaluasi-uu23-2014"
SCHEMA = BASE / "config/schemas/sarmak_dokumen_metadata.schema.json"
OUT = BASE / "storage/processed/saran_masukan_atomik/metadata/sarmak_dokumen_metadata.jsonl"

PDF = ("storage/reports/gdrive_materi_uu23/Sarmak Pemerintah Daerah/Prov Kalimantan Utara/"
       "Usulan Perubahan UU No 23 T 2014 Tentang Pemerintahan Daerah.pdf")
OCR = ("storage/reports/gdrive_materi_uu23/Sarmak Pemerintah Daerah/Prov Kalimantan Utara/"
       "hasil_ocr_lengkap_kaltara.md")

ROW = {
    "id_dokumen": "SARM-DAERAH-07",
    "kategori": "DAERAH",
    "dokumen_sumber": "07_Prov_Kalimantan_Utara_Usulan_Perubahan_UU_Pemda.md",
    "berkas_bersih": "inputs/markdown/daerah/SARM_DAERAH_07_Kaltara_clean.md",
    "id_usulan_terkait": ["SARM-DAERAH-07-001"],
    "metadata_dokumen": {
        "nomor_surat": {
            "nilai_terbaca_visual": "100.1-3/5255/SETDA-I",
            "nilai_ternormalisasi": "100.1-3/5255/SETDA-I",
            "komponen": {
                "kode_klasifikasi": "100.1-3",
                "nomor_urut": "5255",
                "kode_pengolah": "SETDA-I",
            },
            "varian_ocr": [
                {"halaman": 1, "baris_ocr": 18,
                 "teks": "Nomor: (00.|-3/ 5295 /SETDAT", "mode": "verbatim_ocr"},
                {"halaman": 2, "baris_ocr": 80,
                 "teks": "Nomor 1 100-113 / 5255 / SETOA-T", "mode": "verbatim_ocr"},
            ],
            "provenance": {
                "mode": "verbatim_visual",
                "sumber": "PDF scan hlm. 1, crop header 360 dpi (tanpa layer teks)",
                "keyakinan": 0.99,
            },
            "catatan": ("Ekstraksi hulu sebelumnya menulis 100.1.3/5255/Setda; dikoreksi TASK-236. "
                        "Varian OCR hlm. 2 bukan inkonsistensi dokumen: nomor tercetak sama."),
        },
        "tanggal": {
            "iso_8601": "2025-12-01",
            "teks_terbaca_visual": "01 DESEMBER 2025",
            "varian_ocr": [
                {"halaman": 1, "baris_ocr": 16,
                 "teks": "Tanjung Selor, 0! Desemser avas", "mode": "verbatim_ocr"},
                {"halaman": 2, "baris_ocr": 81,
                 "teks": "Tanggal =: ot peremper 20295", "mode": "verbatim_ocr"},
            ],
            "provenance": {
                "mode": "derived",
                "metode": "normalisasi ISO-8601 dari teks visual",
                "sumber": "PDF scan hlm. 1",
                "keyakinan": 0.99,
            },
            "catatan": "OCR hulu menghasilkan '0! Desemser avas'.",
        },
        "sifat": {
            "nilai": "Penting",
            "provenance": {
                "mode": "verbatim_visual",
                "sumber": "PDF scan hlm. 1; OCR baris 20",
                "keyakinan": 0.99,
            },
        },
        "lampiran": {
            "nilai": "-",
            "provenance": {
                "mode": "verbatim_visual",
                "sumber": "PDF scan hlm. 1; OCR baris 22",
                "keyakinan": 0.99,
            },
            "catatan": ("Ekstraksi hulu sebelumnya menulis '1 (satu) Berkas Matriks' "
                        "(fabrikasi editorial); dikoreksi TASK-236."),
        },
        "lokasi_penetapan": {
            "teks_visual": "Tanjung Selor",
            "alamat": ("Jalan Kolonel H. Soetadji Nomor 1 Tanjung Selor Hilir, "
                       "Tanjung Selor, Kaltara 77212"),
            "kelurahan": "Tanjung Selor Hilir",
            "kecamatan": "Tanjung Selor",
            "provinsi": "Kalimantan Utara",
            "kode_pos": "77212",
            "provenance": {
                "mode": "verbatim_ocr",
                "sumber": "OCR baris 13; dikonfirmasi visual hlm. 1",
                "keyakinan": 0.95,
            },
        },
    },
    "aktor": {
        "pengirim": {
            "instansi_induk": "Pemerintah Provinsi Kalimantan Utara",
            "unit_kerja": "Sekretariat Daerah",
            "telepon": "(0552) 22454",
            "laman": "www.kaltaraprov.go.id",
            "email": "kaltaraprov@gmail.com",
            "provenance": {
                "mode": "verbatim_ocr",
                "sumber": "OCR baris 10-14; visual hlm. 1",
                "keyakinan": 0.98,
            },
            "pii": {"telepon": True, "email": True},
        },
        "penandatangan": {
            "nama_tanpa_gelar": "Iqro Ramadhan",
            "gelar_depan": ["H.", "Dt."],
            "gelar_belakang": ["S.Sos.", "M.Si."],
            "jabatan_struktural": "Asisten Pemerintahan dan Kesra",
            "wewenang_penandatanganan": "a.n.",
            "pemberi_wewenang": "Sekretaris Daerah",
            "pangkat": "Pembina Utama Madya",
            "golongan": "IV",
            "ruang": "d",
            "nip": {
                "raw": "196812191990031011",
                "tanggal_lahir": "1968-12-19",
                "tmt_cpns": "1990-03",
                "kode_jenis_kelamin": "1",
                "nomor_urut": "011",
                "provenance": {
                    "mode": "derived",
                    "metode": "dekomposisi NIP 18 digit (8 lahir + 6 TMT + 1 kode + 3 urut)",
                    "sumber": "NIP visual hlm. 1; OCR baris 61",
                    "keyakinan": 0.99,
                },
                "pii": True,
            },
            "provenance": {
                "mode": "verbatim_visual",
                "sumber": ("PDF scan hlm. 1; OCR baris 56-61 rusak "
                           "(mis. 'H. DANA RAMADHAN', 'ina Utama Madya')"),
                "keyakinan": 0.99,
            },
        },
        "penerima": {
            "jabatan_utama": "Menteri Dalam Negeri Republik Indonesia",
            "pejabat_cq": "Direktur Jenderal Otonomi Daerah",
            "kota": "Jakarta",
            "provenance": {
                "mode": "verbatim_visual",
                "sumber": "PDF scan hlm. 1; OCR baris 28-31",
                "keyakinan": 0.99,
            },
        },
        "tembusan": [
            {
                "urutan": 1,
                "jabatan": "Gubernur Kalimantan Utara",
                "status_jabatan": None,
                "provenance": {
                    "mode": "verbatim_visual",
                    "sumber": "PDF scan hlm. 1; OCR baris 65",
                    "keyakinan": 0.99,
                },
                "catatan": "Status jabatan tidak tercetak; tidak diisi 'Definitif' secara inferensial.",
            },
            {
                "urutan": 2,
                "jabatan": "Wakil Gubernur Kalimantan Utara",
                "status_jabatan": None,
                "provenance": {
                    "mode": "verbatim_visual",
                    "sumber": "PDF scan hlm. 1; OCR baris 67",
                    "keyakinan": 0.99,
                },
                "catatan": "Status jabatan tidak tercetak.",
            },
            {
                "urutan": 3,
                "jabatan": "Sekretaris Daerah Provinsi Kalimantan Utara",
                "status_jabatan": "Pj.",
                "provenance": {
                    "mode": "verbatim_visual",
                    "sumber": "PDF scan hlm. 1; OCR baris 69",
                    "keyakinan": 0.99,
                },
            },
        ],
    },
    "entitas_regulasi": [
        {
            "id_reg": "REG-01", "jenis": "UU", "nomor": "23", "tahun": 2014,
            "tentang": "Pemerintahan Daerah", "status_prolegnas": "Prioritas 2025",
            "peran_dalam_dokumen": "Objek Revisi", "peran_mode": "derived",
            "provenance": {
                "mode": "verbatim_visual",
                "sumber": "PDF hlm. 1 (Hal + butir 1); status prolegnas dari butir menimbang",
                "keyakinan": 0.99,
            },
        },
        {
            "id_reg": "REG-02", "jenis": "UU", "nomor": "6", "tahun": 2014,
            "tentang": "Desa", "peran_dalam_dokumen": "Pembanding Dualisme",
            "peran_mode": "derived",
            "provenance": {
                "mode": "verbatim_visual",
                "sumber": "Matriks hlm. 2, kolom Inventarisasi (M1)",
                "keyakinan": 0.98,
            },
        },
        {
            "id_reg": "REG-03", "jenis": "Permendagri", "nomor": "141", "tahun": 2017,
            "subjek": "Batas Daerah", "induk_regulasi": "REG-01",
            "induk_regulasi_mode": "derived",
            "peran_dalam_dokumen": "Regulasi Teknis Batas Daerah", "peran_mode": "derived",
            "provenance": {
                "mode": "verbatim_visual",
                "sumber": "Matriks hlm. 2, kolom Inventarisasi (M2)",
                "keyakinan": 0.98,
            },
        },
        {
            "id_reg": "REG-04", "jenis": "Permendagri", "nomor": "45", "tahun": 2016,
            "subjek": "Batas Desa", "induk_regulasi": "REG-02",
            "induk_regulasi_mode": "derived",
            "peran_dalam_dokumen": "Regulasi Teknis Batas Desa", "peran_mode": "derived",
            "provenance": {
                "mode": "verbatim_visual",
                "sumber": "Matriks hlm. 2, kolom Inventarisasi (M2)",
                "keyakinan": 0.98,
            },
        },
    ],
    "pemetaan_wilayah": [
        {
            "tingkat_wilayah": "Provinsi", "rezim_uu_saat_ini": "UU 23/2014",
            "regulasi_teknis_saat_ini": "Permendagri 141/2017",
            "status_hukum": "Tersedia (terpisah rezim)",
            "provenance": {
                "mode": "derived",
                "metode": "dekomposisi M1 dan M2",
                "sumber": "Matriks hlm. 2",
                "keyakinan": 0.95,
            },
        },
        {
            "tingkat_wilayah": "Kabupaten/Kota", "rezim_uu_saat_ini": "UU 23/2014",
            "regulasi_teknis_saat_ini": "Permendagri 141/2017",
            "status_hukum": "Tersedia (terpisah rezim)",
            "provenance": {
                "mode": "derived", "metode": "dekomposisi M1 dan M2",
                "sumber": "Matriks hlm. 2", "keyakinan": 0.95,
            },
        },
        {
            "tingkat_wilayah": "Kecamatan", "rezim_uu_saat_ini": "UU 23/2014",
            "regulasi_teknis_saat_ini": None, "status_hukum": "Kekosongan hukum",
            "provenance": {
                "mode": "derived", "metode": "dekomposisi M3",
                "sumber": "Matriks hlm. 2", "keyakinan": 0.95,
            },
        },
        {
            "tingkat_wilayah": "Kelurahan", "rezim_uu_saat_ini": "UU 23/2014",
            "regulasi_teknis_saat_ini": None, "status_hukum": "Kekosongan hukum",
            "provenance": {
                "mode": "derived", "metode": "dekomposisi M3",
                "sumber": "Matriks hlm. 2", "keyakinan": 0.95,
            },
        },
        {
            "tingkat_wilayah": "Desa", "rezim_uu_saat_ini": "UU 6/2014",
            "regulasi_teknis_saat_ini": "Permendagri 45/2016",
            "status_hukum": "Tersedia (terpisah rezim)",
            "provenance": {
                "mode": "derived", "metode": "dekomposisi M1 dan M2",
                "sumber": "Matriks hlm. 2", "keyakinan": 0.95,
            },
        },
    ],
    "usulan_atomik": {
        "id_usulan": "SARM-DAERAH-07-001",
        "target_regulasi": "REG-01",
        "target_bab": [
            {"bab": "II", "judul": "Pembagian Wilayah Negara"},
            {"bab": "VI", "judul": "Penataan Daerah"},
        ],
        "isu_pokok": "Integrasi dan Sinkronisasi Pengaturan Batas Wilayah Administrasi",
        "masalah_atomik": [
            {
                "kode": "M1", "jenis": "Dualisme Payung Hukum",
                "objek": ["REG-01", "REG-02"],
                "provenance": {
                    "mode": "derived", "metode": "dekomposisi butir 1 kolom Inventarisasi",
                    "sumber": "Matriks hlm. 2", "keyakinan": 0.98,
                },
            },
            {
                "kode": "M2", "jenis": "Fragmentasi Regulasi Turunan",
                "objek": ["REG-03", "REG-04"],
                "provenance": {
                    "mode": "derived", "metode": "dekomposisi butir 2 kolom Inventarisasi",
                    "sumber": "Matriks hlm. 2", "keyakinan": 0.98,
                },
            },
            {
                "kode": "M3", "jenis": "Kekosongan Hukum",
                "objek": ["Kecamatan", "Kelurahan"],
                "provenance": {
                    "mode": "derived", "metode": "dekomposisi butir 3 kolom Inventarisasi",
                    "sumber": "Matriks hlm. 2", "keyakinan": 0.98,
                },
            },
        ],
        "opsi_tindakan": [
            {
                "opsi": 1, "mekanisme": "Revisi Undang-Undang",
                "target": "REG-01", "target_teks": "UU No. 23 Tahun 2014",
                "teks_verbatim": "yakni melalui Revisi UU No. 23 Tahun 2014",
                "cakupan": ["Provinsi", "Kabupaten/Kota", "Kecamatan", "Kelurahan", "Desa"],
                "provenance": {
                    "mode": "derived",
                    "metode": "dekomposisi opsi dari satu kalimat rekomendasi",
                    "sumber": "Matriks hlm. 2, kolom Rekomendasi",
                    "keyakinan": 0.96,
                },
            },
            {
                "opsi": 2, "mekanisme": "Mandat peraturan turunan tunggal",
                "target": "Peraturan Pemerintah/Permendagri turunan",
                "target_teks": "satu Peraturan Pemerintah/Permendagri turunan yang komprehensif",
                "teks_verbatim": ("atau dimandatkan dalam satu Peraturan Pemerintah/Permendagri "
                                   "turunan yang komprehensif"),
                "cakupan": ["Provinsi", "Kabupaten/Kota", "Kecamatan", "Kelurahan", "Desa"],
                "provenance": {
                    "mode": "derived",
                    "metode": "dekomposisi opsi dari satu kalimat rekomendasi",
                    "sumber": "Matriks hlm. 2, kolom Rekomendasi",
                    "keyakinan": 0.96,
                },
            },
        ],
        "tujuan_hukum": [
            "Menghilangkan dualisme regulasi",
            "Menciptakan sinkronisasi kebijakan tata ruang dan batas wilayah",
            ("Memberikan kepastian hukum terpadu bagi daerah perbatasan dan pemekaran "
             "wilayah di Kalimantan Utara"),
        ],
        "provenance": {
            "mode": "verbatim_visual",
            "sumber": "Matriks hlm. 2 (5 kolom)",
            "keyakinan": 0.99,
        },
    },
    "provenance_global": {
        "pdf_sumber": PDF,
        "layer_teks_pdf": "0 karakter per halaman (scan raster); OCR diperlukan",
        "ocr_sumber": OCR,
        "metode_verifikasi": ("render hlm. 1 220 dpi + crop header 360 dpi; "
                              "hlm. 2 crop 300 dpi; pembacaan visual"),
        "catatan": "Nilai inferred tidak diisi ke kanonik; null berarti tidak tercetak.",
    },
    "catatan_audit": [
        "Nomor surat: ekstraksi hulu 100.1.3/5255/Setda; cetak 100.1-3/5255/SETDA-I; dikoreksi.",
        "Lampiran: ekstraksi hulu '1 (satu) Berkas Matriks'; cetak '-'; dikoreksi.",
        "Klaim inkonsistensi_lampiran model adalah false positive: hlm. 2 memuat nomor yang sama.",
        "Status jabatan Gubernur/Wagub tidak tercetak; diisi null, bukan 'Definitif'.",
        "Mekanisme opsi 2 dikembalikan ke frasa verbatim 'Peraturan Pemerintah/Permendagri turunan'.",
    ],
    "pii": {
        "mengandung_pii": True,
        "field_pii": [
            "aktor.pengirim.telepon",
            "aktor.pengirim.email",
            "aktor.penandatangan.nama_tanpa_gelar",
            "aktor.penandatangan.nip.raw",
            "aktor.penandatangan.nip.tanggal_lahir",
            "aktor.penandatangan.nip.tmt_cpns",
        ],
        "kebijakan": ("Redaksi wajib saat publikasi HTML/portal; sidecar ini hanya untuk "
                      "inputs internal."),
    },
}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true", help="tulis sidecar (default dry-run)")
    args = ap.parse_args()

    import jsonschema
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    jsonschema.validate(ROW, schema)
    print("Skema: OK")

    line = json.dumps(ROW, ensure_ascii=False)
    print(f"Ukuran baris: {len(line)} char")
    print(f"Record terkait: {ROW['id_usulan_terkait']}")
    print(f"Nomor: {ROW['metadata_dokumen']['nomor_surat']['nilai_terbaca_visual']}")
    print(f"Lampiran: {ROW['metadata_dokumen']['lampiran']['nilai']}")
    if not args.apply:
        print(f"DRY-RUN selesai; target: {OUT}")
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(line + "\n", encoding="utf-8")
    print("Ditulis:", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
