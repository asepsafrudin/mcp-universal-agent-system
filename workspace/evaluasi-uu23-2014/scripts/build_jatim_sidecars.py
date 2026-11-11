#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_jatim_sidecars.py — sidecar Zona I + enrichment/anomali Jatim 02.

Menulis:
  1. Baris metadata `SARM-DAERAH-02` ke
     storage/processed/saran_masukan_atomik/metadata/sarmak_dokumen_metadata.jsonl
     (upsert per id_dokumen; baris dokumen lain tidak disentuh).
  2. storage/reports/task-237-sidecar-anomali.json + .md
     (enrichment per record, relasi atom→record, proposisi 073, narasi 100/101).

Read-only terhadap master atomik.
"""

import json
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
PROJECT = ROOT / "workspace/evaluasi-uu23-2014"
BATCH_DIR = PROJECT / "storage/reports/jatim_vision_batches"
METADATA = ROOT / "storage/processed/saran_masukan_atomik/metadata/sarmak_dokumen_metadata.jsonl"
OUT_JSON = PROJECT / "storage/reports/task-237-sidecar-anomali.json"
OUT_MD = PROJECT / "storage/reports/task-237-sidecar-anomali.md"

DOC_ID = "SARM-DAERAH-02"
DOC_SUMBER = "02_Provinsi_Jawa_Timur_Matriks_Saran_dan_Masukan_UU_23_2014.md"
BERKAS_BERSIH = "inputs/markdown/daerah/SARM_DAERAH_02_Jatim_Matriks_clean.md"
PDF_SUMBER = ("storage/reports/gdrive_materi_uu23/Sarmak Pemerintah Daerah/"
              "Provinsi Jawa Timur/Matriks Saran dan Masukan UU 23 2014 Tentang Pemda (Prov Jatim).pdf")

# Flag sumber per record (kode ringkas, dijelaskan di note).
FLAGS = {
    "001": ["ANOMALI_REGULASI_PEMBANDING"],
    "010": ["SUBSTANSI_PERLU_VERIFIKASI"],
    "016": ["FRAGMEN_KANDIDAT"],
    "017": ["FRAGMEN_KANDIDAT"],
    "018": ["DUPLIKAT_SUBSTANSI"],
    "020": ["TYPO_SOURCE"],
    "021": ["DUPLIKAT_SUBSTANSI"],
    "024": ["ANOMALI_RUJUKAN_AYAT"],
    "031": ["DUPLIKASI_SUMBER_DEDUP"],
    "047": ["INLINE_COMMENTARY"],
    "048": ["INLINE_COMMENTARY"],
    "049": ["INLINE_COMMENTARY"],
    "052": ["ORPHAN_BULLET"],
    "054": ["SEQUENCE_GAP"],
    "055": ["LABEL_DUPLIKAT_RESOLVED"],
    "064": ["DUPLICATE_NUMBERING"],
    "065": ["DUPLICATE_NUMBERING"],
    "066": ["ORPHAN_BULLET", "TYPO_SOURCE"],
    "067": ["INLINE_COMMENTARY"],
    "072": ["SALAH_TARGET"],
    "073": ["SALAH_TARGET", "MERGED_PROPOSALS"],
    "077": ["MERGED_SUB_URUSAN", "NUMBER_VS_WORDS", "NUMBERING_IRREGULAR"],
    "090": ["DUPLIKAT_SUBSTANSI"],
    "091": ["DUPLIKAT_SUBSTANSI"],
    "092": ["LABEL_MISMATCH"],
}

FLAG_NOTE = {
    "ANOMALI_REGULASI_PEMBANDING": "pokok_masalah/keterangan memakai UU 10/2011; bunyi/usulan memakai UU 11/2010.",
    "SUBSTANSI_PERLU_VERIFIKASI": "Substansi 'Pasal 25' tidak disebut atom B1-014; perlu verifikasi halaman.",
    "FRAGMEN_KANDIDAT": "Fragmen sumber dari usulan PKKPRL yang sama dengan 012.",
    "DUPLIKAT_SUBSTANSI": "Substansi tercetak ganda pada sumber (target pasal berbeda).",
    "TYPO_SOURCE": "Typo verbatim dari sumber dipertahankan.",
    "ANOMALI_RUJUKAN_AYAT": "Pasal 156 ayat (5) tidak merujuk ayat (4); anomali sumber, bukan ekstraksi.",
    "DUPLIKASI_SUMBER_DEDUP": "Paragraf penyelarasan APBD tercetak dua kali di sumber; kanonik sudah dedup.",
    "INLINE_COMMENTARY": "Blok PERMASALAHAN DAN MASUKAN tercetak di kolom kewenangan.",
    "ORPHAN_BULLET": "Huruf butir kosong tanpa teks pada sumber.",
    "SEQUENCE_GAP": "Nomor urut sub-urusan melompat; nomor 5 tidak tercetak.",
    "DUPLICATE_NUMBERING": "Nomor urut 5 dipakai dua kali pada sumber.",
    "LABEL_DUPLIKAT_RESOLVED": "Label Kesenian Tradisional tetap di sini; 092 dikoreksi ke Seni dan Budaya.",
    "SALAH_TARGET": "Target kanonik BATANG_TUBUH padahal isi Lampiran.",
    "MERGED_PROPOSALS": "Satu record memuat empat proposisi usulan.",
    "MERGED_SUB_URUSAN": "Record menggabungkan EBT dan Mineral/Batubara.",
    "NUMBER_VS_WORDS": "Angka 150.000 bertentangan dengan bilangan 'sepuluh ribu' pada sumber.",
    "NUMBERING_IRREGULAR": "Penomoran ESDM tidak konsisten dan tidak tersimpan di kanonik.",
    "LABEL_MISMATCH": "Label/bidang kanonik tidak cocok dengan sumber.",
}

NARRATIVE_RECORDS = {
    "JATIM-B5-002": "SARM-DAERAH-02-100",
    "JATIM-B5-006": "SARM-DAERAH-02-101",
}

PROPOSAL_073_ATOMS = ["JATIM-B4-004", "JATIM-B4-005", "JATIM-B4-006", "JATIM-B4-007"]

PROVENANCE = {
    "mode": "verbatim_visual",
    "sumber": "PDF hlm. 1 crop header 3x; OCR RunPod sync-6d211d02-68c1-46df-ae9e-89f362381674",
    "keyakinan": 0.99,
}


def load_atoms():
    atoms = {}
    for path in sorted(BATCH_DIR.glob("jatim02_batch0*_pages*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                atom = json.loads(line)
                atoms[atom["atom_id"]] = atom
    return atoms


def load_mapping():
    mapping = []
    for path in sorted(BATCH_DIR.glob("jatim02_batch0*_mapping.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        for entry in doc["mapping"]:
            entry["batch_id"] = doc["batch_id"]
            mapping.append(entry)
    return mapping


def metadata_row():
    related = [f"{DOC_ID}-{i:03d}" for i in range(1, 102)]
    return {
        "id_dokumen": DOC_ID,
        "kategori": "DAERAH",
        "dokumen_sumber": DOC_SUMBER,
        "berkas_bersih": BERKAS_BERSIH,
        "id_usulan_terkait": related,
        "metadata_dokumen": {
            "nomor_surat": {
                "nilai_terbaca_visual": "100.1.4.2/34024/011.2/2025",
                "nilai_ternormalisasi": "100.1.4.2/34024/011.2/2025",
                "komponen": {
                    "kode_klasifikasi": "100.1.4.2",
                    "nomor_urut": "34024",
                    "kode_pengolah": "011.2",
                },
                "varian_ocr": [
                    {
                        "halaman": 1,
                        "baris_ocr": 1,
                        "teks": "100.1.4.2/Y\\-01,t'.j/011.2/2025",
                        "mode": "verbatim_ocr",
                    }
                ],
                "provenance": PROVENANCE,
                "catatan": ("Layer teks PDF hlm. 1 rusak pada segmen nomor urut; ekstraksi hulu "
                            "menulis 7401. Nilai 34024 terverifikasi visual + OCR."),
            },
            "tanggal": {
                "iso_8601": "2025-09-24",
                "teks_terbaca_visual": "Surabaya, 24 September 2025",
                "varian_ocr": [],
                "provenance": {
                    "mode": "verbatim_visual",
                    "sumber": "PDF hlm. 1; layer teks + OCR RunPod",
                    "keyakinan": 0.99,
                },
            },
            "sifat": {
                "nilai": "Terbuka",
                "provenance": PROVENANCE,
            },
            "lampiran": {
                "nilai": "1 (satu) berkas",
                "provenance": PROVENANCE,
            },
            "lokasi_penetapan": {
                "teks_visual": "Surabaya",
                "alamat": ("Jalan Pahlawan Nomor 110, Alun-Alun Contong, Bubutan, "
                           "Surabaya, Jawa Timur 60174"),
                "kelurahan": "Alun-Alun Contong",
                "kecamatan": "Bubutan",
                "provinsi": "Jawa Timur",
                "kode_pos": "60174",
                "provenance": {
                    "mode": "verbatim_ocr",
                    "sumber": "Layer teks + OCR RunPod hlm. 1 (kop surat)",
                    "keyakinan": 0.98,
                },
            },
        },
        "aktor": {
            "pengirim": {
                "instansi_induk": "Pemerintah Provinsi Jawa Timur",
                "unit_kerja": "Sekretariat Daerah",
                "telepon": "(031) 3524001-3524011",
                "laman": None,
                "email": None,
                "provenance": {
                    "mode": "verbatim_visual",
                    "sumber": "PDF hlm. 1 kop surat; OCR RunPod",
                    "keyakinan": 0.98,
                },
                "pii": {"telepon": True},
            },
            "penandatangan": {
                "nama_tanpa_gelar": "Imam Hidayat",
                "gelar_depan": [],
                "gelar_belakang": ["S.Sos.", "M.M."],
                "jabatan_struktural": "Plt. Asisten Pemerintahan dan Kesejahteraan Rakyat",
                "wewenang_penandatanganan": "a.n.",
                "pemberi_wewenang": "Sekretaris Daerah",
                "pangkat": "Pembina Utama Muda",
                "golongan": "IV",
                "ruang": "c",
                "nip": {
                    "raw": "19700805 199703 1 004",
                    "tanggal_lahir": "1970-08-05",
                    "tmt_cpns": "1997-03",
                    "kode_jenis_kelamin": "1",
                    "nomor_urut": "004",
                    "provenance": {
                        "mode": "derived",
                        "metode": "dekomposisi NIP 18 digit (8 lahir + 6 TMT + 1 kode + 3 urut)",
                        "sumber": "Crop tanda tangan hlm. 1 6x; OCR RunPod",
                        "keyakinan": 0.99,
                    },
                    "pii": True,
                },
                "provenance": {
                    "mode": "verbatim_visual",
                    "sumber": "Crop tanda tangan hlm. 1 (6x) + OCR RunPod; stempel menutupi sebagian teks",
                    "keyakinan": 0.98,
                },
            },
            "penandatangan_akhir": {
                "nama_tanpa_gelar": "Adhy Karyono",
                "gelar_belakang": ["A.KS.", "M.AP."],
                "jabatan_struktural": "Sekretaris Daerah",
                "wewenang_penandatanganan": "An.",
                "pemberi_wewenang": "Gubernur Jawa Timur",
                "provenance": {
                    "mode": "verbatim_ocr",
                    "sumber": "PDF hlm. 70 (penutup); OCR RunPod sync-3f4a2b0f",
                    "keyakinan": 0.90,
                },
                "catatan": "Gelar diambil dari ekstraksi hulu; OCR hlm. 70 hanya membaca nama.",
            },
            "penerima": {
                "jabatan_utama": "Menteri Dalam Negeri Republik Indonesia",
                "pejabat_cq": "Direktur Jenderal Otonomi Daerah",
                "kota": "Jakarta",
                "provenance": PROVENANCE,
            },
            "tembusan": [
                {
                    "urutan": 1,
                    "jabatan": "Sekretaris Daerah Provinsi Jawa Timur",
                    "status_jabatan": None,
                    "provenance": PROVENANCE,
                }
            ],
        },
        "entitas_regulasi": [
            {
                "id_reg": "REG-01",
                "jenis": "UU",
                "nomor": "23",
                "tahun": 2014,
                "tentang": "Pemerintahan Daerah",
                "status_prolegnas": "Prioritas 2025",
                "peran_dalam_dokumen": "Objek Revisi",
                "provenance": PROVENANCE,
            },
            {
                "id_reg": "REG-02",
                "jenis": "UU",
                "nomor": "1",
                "tahun": 2022,
                "tentang": "Hubungan Keuangan antara Pemerintah Pusat dan Pemerintahan Daerah",
                "peran_dalam_dokumen": "Pembanding",
                "provenance": {
                    "mode": "verbatim_ocr",
                    "sumber": "Matriks batang tubuh (kanonik 026); OCR batch vision B02",
                    "keyakinan": 0.95,
                },
            },
            {
                "id_reg": "REG-03",
                "jenis": "UU",
                "nomor": "5",
                "tahun": 2017,
                "tentang": "Pemajuan Kebudayaan",
                "peran_dalam_dokumen": "Pembanding",
                "provenance": {
                    "mode": "verbatim_ocr",
                    "sumber": "Naskah justifikasi Seni Budaya hlm. 56-57; atom JATIM-B5-002",
                    "keyakinan": 0.95,
                },
            },
            {
                "id_reg": "REG-04",
                "jenis": "UU",
                "nomor": "1",
                "tahun": 2009,
                "tentang": "Penerbangan",
                "peran_dalam_dokumen": "Pembanding",
                "provenance": {
                    "mode": "verbatim_ocr",
                    "sumber": "Naskah justifikasi Penerbangan hlm. 62-68; atom JATIM-B5-006",
                    "keyakinan": 0.95,
                },
            },
        ],
        "pemetaan_wilayah": [
            {
                "tingkat_wilayah": "Provinsi",
                "rezim_uu_saat_ini": "UU 23/2014",
                "regulasi_teknis_saat_ini": None,
                "status_hukum": "Matriks usulan perubahan; bukan penetapan wilayah",
                "provenance": {
                    "mode": "derived",
                    "metode": "klasifikasi tingkat pengusul dari frontmatter",
                    "sumber": "Frontmatter dokumen (tingkat_daerah: Provinsi)",
                    "keyakinan": 0.99,
                },
            }
        ],
        "provenance_global": {
            "pdf_sumber": PDF_SUMBER,
            "layer_teks_pdf": ("Berlapis teks (bukan scan murni); segmen nomor surat dan "
                               "blok tanda tangan rusak"),
            "ocr_sumber": "RunPod OCR crop hlm. 1 (header, jabatan, tanda tangan) dan hlm. 70 (penutup)",
            "metode_verifikasi": ("Render 3x/6x via PyMuPDF + OCR RunPod; pembacaan visual crop "
                                  "nomor surat dan blok tanda tangan"),
            "catatan": "Nilai inferred tidak diisi ke kanonik; null berarti tidak tercetak.",
        },
        "catatan_audit": [
            "Nomor surat: ekstraksi hulu 7401; cetak 34024; varian register pada layer teks rusak.",
            "Ekstraksi hulu menulis '[Nama Pejabat]' dan 'NIP. 197...'; dilengkapi dari visual.",
            "Dua penandatangan: Imam Hidayat (hlm. 1, a.n. Sekda) dan Adhy Karyono (hlm. 70, An. Gubernur).",
            "Skema hanya menyediakan satu slot penandatangan; penandatangan akhir dicatat sebagai field ekstensi.",
            "Layer teks hlm. 70 memuat tabel UMKM sebelum blok tanda tangan.",
        ],
        "pii": {
            "mengandung_pii": True,
            "field_pii": [
                "aktor.pengirim.telepon",
                "aktor.penandatangan.nama_tanpa_gelar",
                "aktor.penandatangan.nip.raw",
                "aktor.penandatangan.nip.tanggal_lahir",
                "aktor.penandatangan.nip.tmt_cpns",
                "aktor.penandatangan_akhir.nama_tanpa_gelar",
            ],
            "kebijakan": "Redaksi wajib pada kanal publik; sidecar hanya untuk inputs internal.",
        },
    }


def enrichment(atoms, mapping):
    records = {}
    relations = []
    for entry in mapping:
        atom = atoms[entry["atom_id"]]
        payload = atom.get("atomic_payload") or {}
        conf = atom.get("extraction_confidence") or {}
        anomaly_note = conf.get("source_anomaly_note")
        for rid in entry.get("candidate_ids") or []:
            suffix = rid.split("-")[-1]
            item = records.setdefault(rid, {
                "atom_ids": [],
                "page_pdf": atom.get("page_pdf"),
                "matrix_page": atom.get("matrix_page"),
                "skema_zona": atom.get("section"),
                "block_type": atom.get("block_type"),
                "sub_urusan_sumber": atom.get("sub_urusan"),
                "relations": [],
                "anomali_sumber": [],
                "atomic_payload": payload,
            })
            item["atom_ids"].append(entry["atom_id"])
            item["relations"].append(entry["relation"])
            if anomaly_note and anomaly_note not in item["anomali_sumber"]:
                item["anomali_sumber"].append(anomaly_note)
            for code in FLAGS.get(suffix, []):
                if code not in item.setdefault("flag_kode", []):
                    item["flag_kode"] = sorted(set(item.get("flag_kode", []) + [code]))
        relations.append({
            "atom_id": entry["atom_id"],
            "page_pdf": atom.get("page_pdf"),
            "relation": entry["relation"],
            "candidate_ids": entry.get("candidate_ids") or [],
        })

    for rid, item in records.items():
        suffix = rid.split("-")[-1]
        item["flag_kode"] = sorted(set(item.get("flag_kode", [])))
        item["flag_note"] = [FLAG_NOTE[c] for c in item["flag_kode"] if c in FLAG_NOTE]
        if suffix in ("047", "048", "049"):
            item["masalah_atomik_terpisah"] = {
                "sumber": "Blok PERMASALAHAN DAN MASUKAN di kolom Daerah Provinsi",
                "tindakan": "Dipindah ke pokok_masalah; field kewenangan dibersihkan.",
            }
        if suffix == "067":
            item["masalah_atomik_terpisah"] = {
                "sumber": "Narasi analisa Kemenkumham Kanwil Jatim di kolom Daerah Provinsi",
                "tindakan": "Dipindah ke pokok_masalah; kewenangan_provinsi dikosongkan.",
            }
        if suffix in ("072", "073"):
            item["koreksi_target"] = {
                "dari": "BATANG_TUBUH",
                "ke": "LAMPIRAN_URUSAN",
                "bidang_urusan": "Kelautan dan Perikanan",
            }
        if suffix == "092":
            item["koreksi_label"] = {
                "dari": {"bidang_urusan": "KEBUDAYAAN", "sub_bidang_urusan": "Kesenian Tradisional"},
                "ke": {"bidang_urusan": "Pendidikan", "sub_bidang_urusan": "Seni dan Budaya"},
            }
    return records, relations


def proposal_073(atoms):
    items = []
    for atom_id in PROPOSAL_073_ATOMS:
        atom = atoms[atom_id]
        payload = atom.get("atomic_payload") or {}
        items.append({
            "atom_id": atom_id,
            "page_pdf": atom.get("page_pdf"),
            "no_urut": atom.get("no_urut"),
            "substansi_uu": payload.get("substansi_uu"),
            "permasalahan": payload.get("permasalahan"),
            "rekomendasi": payload.get("rekomendasi"),
            "keterangan": payload.get("keterangan"),
            "regulasi_terkait": payload.get("regulasi_terkait") or [],
        })
    return {
        "record": "SARM-DAERAH-02-073",
        "kebijakan": "sidecar (tanpa split record)",
        "jumlah_proposisi": len(items),
        "proposisi": items,
    }


def narratives(atoms):
    out = []
    for atom_id, rid in NARRATIVE_RECORDS.items():
        atom = atoms[atom_id]
        out.append({
            "atom_id": atom_id,
            "record_baru": rid,
            "page_pdf": atom.get("page_pdf"),
            "section": atom.get("section"),
            "block_type": atom.get("block_type"),
            "atomic_payload": atom.get("atomic_payload"),
        })
    return out


def upsert_metadata(row):
    rows = []
    if METADATA.exists():
        for line in METADATA.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
    rows = [r for r in rows if r.get("id_dokumen") != row["id_dokumen"]]
    rows.append(row)
    rows.sort(key=lambda r: r["id_dokumen"])
    METADATA.parent.mkdir(parents=True, exist_ok=True)
    METADATA.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
                        encoding="utf-8")
    return len(rows)


def render_md(payload):
    out = [
        "# Sidecar Enrichment & Anomali — Jatim 02 (TASK-237)",
        "",
        "> Read-only terhadap master atomik. Semua flag dan proposisi di sini tidak mengubah teks verbatim.",
        "",
        "## 1. Rekap",
        "",
        f"- Record tercakup: **{len(payload['record_enrichment'])}**",
        f"- Relasi atom→record: **{len(payload['relasi_atom'])}**",
        f"- Proposisi 073: **{payload['merged_073']['jumlah_proposisi']}**",
        f"- Narasi baru: **{len(payload['narasi'])}**",
        "",
        "## 2. Flag per record",
        "",
        "| Record | Flag | Catatan |",
        "| :--- | :--- | :--- |",
    ]
    for rid, item in sorted(payload["record_enrichment"].items()):
        codes = item.get("flag_kode") or []
        if not codes:
            continue
        notes = " ".join(item.get("flag_note") or [])
        out.append(f"| `{rid.split('-')[-1]}` | {', '.join('`%s`' % c for c in codes)} | {notes} |")

    out += [
        "",
        "## 3. Proposisi 073 (sidecar)",
        "",
        "| Atom | Hal. PDF | Substansi | Rekomendasi |",
        "| :--- | :---: | :--- | :--- |",
    ]
    for prop in payload["merged_073"]["proposisi"]:
        pages = ", ".join(str(p) for p in prop["page_pdf"] or [])
        subst = (prop["substansi_uu"] or "—").replace("|", "\\|")[:90]
        rek = (prop["rekomendasi"] or "—").replace("|", "\\|")[:120]
        out.append(f"| `{prop['atom_id']}` | {pages} | {subst} | {rek} |")

    out += [
        "",
        "## 4. Narasi → record baru",
        "",
        "| Atom | Record | Hal. PDF | Judul |",
        "| :--- | :--- | :---: | :--- |",
    ]
    for nar in payload["narasi"]:
        pages = ", ".join(str(p) for p in nar["page_pdf"] or [])
        title = ((nar["atomic_payload"] or {}).get("judul_kajian") or "").replace("|", "\\|")
        out.append(f"| `{nar['atom_id']}` | `{nar['record_baru']}` | {pages} | {title} |")

    out += ["", "*Dihasilkan oleh `scripts/build_jatim_sidecars.py`.*", ""]
    return "\n".join(out)


def main():
    atoms = load_atoms()
    mapping = load_mapping()
    records, relations = enrichment(atoms, mapping)
    payload = {
        "id_dokumen": DOC_ID,
        "dokumen_sumber": DOC_SUMBER,
        "relasi_atom": relations,
        "record_enrichment": records,
        "merged_073": proposal_073(atoms),
        "narasi": narratives(atoms),
    }
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    OUT_MD.write_text(render_md(payload), encoding="utf-8")
    total = upsert_metadata(metadata_row())
    print(f"✅ {OUT_JSON} ({len(records)} record)")
    print(f"✅ {OUT_MD}")
    print(f"✅ metadata sidecar: {total} baris total ({METADATA})")


if __name__ == "__main__":
    main()
