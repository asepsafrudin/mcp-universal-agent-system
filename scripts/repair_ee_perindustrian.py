#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TASK-231 — rekonstruksi EE Perindustrian + rekonsiliasi catatan DD.

Sumber:
- Proposal Sulawesi Selatan PDF halaman 106–117 (baris 5–8, Infrastruktur).
- Naskah asli UU 23/2014 PDF halaman 454–456 (baseline baris 1–3).
- Catatan DD Perdagangan PDF halaman 106 (note 1–2).

Perubahan:
- 08-116/117/118: lanjutkan teks proposal yang terpotong.
- 08-179: record baru Infrastruktur Industri.
- 08-178: catatan DD lengkap, DIGABUNG ke 08-110; note 2 -> 08-111.
- Baseline EE baris 1–3: rekonstruksi teks asli.
- Source markdown: baris EE 5–8 + catatan DD.

Default `--dry-run`; `--apply` wajib `--approval`.
"""

import argparse
import copy
import hashlib
import importlib.util
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
MASTER_JSON = BASE / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
MASTER_JSONL = BASE / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl"
BASELINE_JSON = BASE / "storage/reports/matriks_komparasi_lampiran_uu23.json"
SOURCE_MD = BASE / "storage/reports/saran_masukan_daerah_extracted/08_Prov_Sulawesi_Selatan_Surat_Penyampaian_Usulan_UU_Pemda.md"
SNAPSHOT_JSON = BASE / "workspace/evaluasi-uu23-2014/inputs/master/sarmak_master_atomik.json"
SNAPSHOT_JSONL = BASE / "workspace/evaluasi-uu23-2014/inputs/master/sarmak_master_atomik.jsonl"
BACKUP_ROOT = BASE / "storage/backups"
DRYRUN_REPORT = BASE / "storage/reports/task-231_dryrun.json"
MANIFEST_REPORT = BASE / "storage/reports/task-231_apply_manifest.json"
NOOP_REPORT = BASE / "storage/reports/task-231_noop.json"
LINTER = BASE / "scripts/lint_sarmak_atomik.py"
MERGE = BASE / "scripts/merge_matriks_catatan.py"

TARGET_IDS = ["SARM-DAERAH-08-116", "SARM-DAERAH-08-117", "SARM-DAERAH-08-118"]
MATRIX_RECLASSIFY = [f"SARM-DAERAH-08-{i:03d}" for i in range(115, 121)]
FIELD_FIXES = {
    "SARM-DAERAH-08-113": {
        "bidang_urusan": "PERINDUSTRIAN",
        "isu_strategis": ["PERINDUSTRIAN", "Perizinan"],
    },
}
NEW_ID = "SARM-DAERAH-08-179"
DD_NOTE_ID = "SARM-DAERAH-08-178"
DD_MATRIX_1 = "SARM-DAERAH-08-110"
DD_MATRIX_2 = "SARM-DAERAH-08-111"
EXPECTED_TOTAL_BEFORE = 787
EXPECTED_TOTAL_AFTER = 788
EXPECTED_ACTIVE_AFTER = 776
EXPECTED_DIGABUNG_AFTER = 4
EXPECTED_FRAGMEN_AFTER = 8

CONT_116 = (
    "<br>· Pembina industri; dan<br>· Konsultan industri.<br>b. Pemanfaatan Sumber Daya Alam meliputi:"
    "<br>· Pengolahan dan pemanfaatan Sumber Daya Alam secara efisien, ramah lingkungan dan berkelanjutan."
    "<br>· Penjaminan dan pengaturan ketersediaan Sumber Daya Alam untuk industri."
    "<br>c. Pengembangan dan pemanfaatan teknologi industri meliputi:"
    "<br>· Melakukan pengembangan, peningkatan penguasaan, dan pengoptimalan pemanfaatan Teknologi Industri "
    "untuk meningkatkan efisiensi, produktivitas, nilai tambah, daya saing, dan kemandirian bidang Industri."
    "<br>· Fasilitas kerja sama penelitian dan pengembangan ilmu pengetahuan dan teknologi di bidang Industri "
    "antara Perusahaan Industri dan perguruan tinggi atau lembaga penelitian dan pengembangan Industri dalam "
    "negeri dan luar negeri;<br>· Promosi alih teknologi dari Industri besar, lembaga penelitian dan pengembangan, "
    "perguruan tinggi, dan/atau lembaga lainnya ke Industri kecil dan Industri menengah."
    "<br>d. Pengembangan dan pemanfaatan kreatifitas dan inovasi melalui fasilitasi pengembangan dan pemanfaatan "
    "kreativitas dan inovasi masyarakat dalam pembangunan Industri dengan memberdayakan budaya Industri dan/atau "
    "kearifan lokal yang tumbuh di masyarakat meliputi:<br>· Penyediaan ruang dan wilayah untuk masyarakat dalam "
    "berkreativitas dan berinovasi;<br>· Pengembangan sentra Industri kreatif;<br>· Pelatihan teknologi dan desain, "
    "konsultasi, bimbingan, advokasi, dan fasilitasi perlindungan Hak Kekayaan Intelektual khususnya bagi Industri "
    "kecil; dan<br>· Fasilitasi promosi dan pemasaran produk Industri kreatif di dalam dan luar negeri."
)
CONT_117 = (
    "<br>yang memperkuat kapasitas kelembagaan dan fasilitasi akses ke sumber daya industri."
    "<br>b. Penguatan kapasitas kelembagaan, diantaranya:<br>· Peningkatan kemampuan sentra, unit pelayanan teknis, "
    "tenaga penyuluh lapangan, serta konsultan Industri kecil dan Industri menengah."
    "<br>· Kerja sama dengan lembaga pendidikan, lembaga penelitian dan pengembangan, serta asosiasi Industri dan "
    "asosiasi profesi terkait.<br>c. Pemberian fasilitas, dapat melalui:<br>· Peningkatan kompetensi sumber daya "
    "manusia dan sertifikasi kompetensi.<br>· Bantuan dan bimbingan teknis.<br>· Bantuan Bahan Baku dan bahan "
    "penolong.<br>· Bantuan mesin atau peralatan.<br>· Pengembangan produk.<br>· Bantuan pencegahan pencemaran "
    "lingkungan hidup untuk mewujudkan Industri Hijau.<br>· Bantuan informasi pasar, promosi, dan pemasaran."
    "<br>· Akses pembiayaan, termasuk mengusahakan penyediaan modal awal bagi wirausaha baru."
    "<br>· Penyediaan Kawasan Industri untuk Industri kecil dan Industri menengah yang berpotensi mencemari "
    "lingkungan.<br>· Pengembangan, penguatan keterkaitan, dan hubungan kemitraan antara Industri kecil dengan "
    "Industri menengah, Industri kecil dengan Industri besar, dan Industri menengah dengan Industri besar, serta "
    "Industri kecil dan Industri menengah dengan sektor ekonomi lainnya dengan prinsip saling menguntungkan"
)
CONT_118 = "<br>peningkatan daya saing Industri."

INFRA_TEXT = (
    "Menetapkan kebijakan dan pelaksanaan pembangunan dan/atau pengembangan Infrastruktur Industri meliputi:"
    "<br>a. Menjamin tersedianya infrastruktur Industri, diantaranya:<br>· Lahan Industri berupa Kawasan Industri "
    "dan/atau kawasan peruntukan Industri.<br>· Fasilitas jaringan energi dan kelistrikan.<br>· Fasilitas jaringan "
    "telekomunikasi;<br>· Fasilitas jaringan sumber daya air.<br>· Fasilitas sanitasi.<br>· fasilitas jaringan "
    "transportasi.<br>b. Penyediaan infrastruktur Industri dapat dilakukan melalui:<br>· Pengadaan oleh Pemerintah "
    "Daerah yang pembiayaannya bersumber dari anggaran pendapatan dan belanja negara atau anggaran pendapatan dan "
    "belanja daerah;<br>· Pola kerja sama antara Pemerintah Daerah dengan swasta, badan usaha milik negara atau "
    "badan usaha milik daerah dan swasta."
)

DD_NOTE_1 = (
    "Pada Lampiran, Pembagian Urusan Pemerintahan Konkuren antara Pemerintah Pusat dan Daerah Provinsi dan "
    "Kabupaten/Kota, pada halaman 133 DD Pembagian Urusan Pemerintahan Bidang Perdagangan, Sub Urusan Perizinan "
    "Pendaftaran Perusahaan, pada kolom 4 (Daerah Provinsi) bagian e. Yang tertera: e. Penerbitan Angka Pengenal "
    "Impor. Berdasarkan Peraturan Menteri Perdagangan Nomor 36 Tahun 2023 tentang Kebijakan dan Pengaturan Impor "
    "pada BAB II Pasal 2 ayat 1 bahwa Nomor Induk Berusaha (NIB) berlaku sebagai Angka Pengenal Impor (API), maka: "
    "Usulan: Perubahan pada UU No.23 th 2024: e. Penerbitan Angka Pengenal Impor diubah menjadi: "
    "e. Monitoring dan Evaluasi barang dan pelaku Impor"
)
DD_NOTE_2 = (
    "Pada Lampiran, Pembagian Urusan Pemerintahan Konkuren antara Pemerintah Pusat dan Daerah Provinsi dan "
    "Kabupaten/Kota, pada halaman 133 DD Pembagian Urusan Pemerintahan Bidang Perdagangan, Sub Urusan Pengembangan "
    "Ekspor, pada kolom 4 (Daerah Provinsi): Usulan: Menambahkan point c: Penyelenggaraan Edukasi Pemanfaatan "
    "Kerjasama Perjanjian Perdagangan Internasional"
)
DD_COMBINED = f"1. {DD_NOTE_1}\n\n2. {DD_NOTE_2}"

BASELINE_EE = {
    "Perencanaan Pembangunan Industri": {
        "pusat": [("a", "Penetapan rencana induk pembangunan industri nasional.")],
        "provinsi": [("a", "Penetapan rencana pembangunan industri provinsi.")],
        "kab_kota": [("a", "Penetapan rencana pembangunan industri kabupaten/kota.")],
    },
    "Perizinan": {
        "pusat": [
            ("a", "Penerbitan IUI Kecil, IUI Menengah dan IUI Besar untuk: 1) industri yang berdampak besar pada lingkungan; 2) industri minuman beralkohol; dan 3) industri strategis."),
            ("b", "Penerbitan IPUI bagi: 1) industri yang berdampak besar pada lingkungan; 2) industri minuman beralkohol; dan 3) industri strategis;"),
            ("c", "Penerbitan IUKI dan IPKI yang lokasinya lintas provinsi."),
            ("d", "Penerbitan IUI/IUKI dan IPUI/IPKI yang merupakan penanaman modal asing dan penanam modal yang menggunakan modal asing, yang berasal dari pemerintah negara lain, yang didasarkan perjanjian yang dibuat oleh Pemerintah Pusat dan pemerintah negara lain."),
        ],
        "provinsi": [
            ("a", "Penerbitan IUI Besar."),
            ("b", "Penerbitan IPUI bagi industri besar."),
            ("c", "Penerbitan IUKI dan IPKI yang lokasinya lintas Daerah kabupaten/kota dalam 1 (satu) Daerah provinsi."),
        ],
        "kab_kota": [
            ("a", "Penerbitan IUI kecil dan IUI Menengah."),
            ("b", "Penerbitan IPUI bagi industri kecil dan menengah."),
            ("c", "Penerbitan IUKI dan IPKI yang lokasinya di Daerah kabupaten/kota."),
        ],
    },
    "Sistem Informasi Industri Nasional": {
        "pusat": [("a", "Pembangunan dan pengembangan sistem informasi industri nasional.")],
        "provinsi": [("a", "Penyampaian laporan informasi industri untuk: - IUI Besar dan Izin perluasannya; dan - IUKI dan IPKI yang lokasinya lintas Daerah kabupaten/kota.")],
        "kab_kota": [("a", "Penyampaian laporan informasi industri untuk: - IUI Kecil dan Izin Perluasannya; - IUI Menengah dan Izin Perluasannya; dan - IUKI dan IPKI yang lokasinya di Daerah kabupaten/kota.")],
    },
}


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha256_text(value):
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def is_active(rec):
    return (rec.get("status_record") or "AKTIF").upper() not in ("DIGABUNG", "FRAGMEN")


def build_norma(rec):
    parts = []
    if rec.get("kewenangan_pusat"):
        parts.append(f"Pusat: {rec['kewenangan_pusat']}")
    if rec.get("kewenangan_provinsi"):
        parts.append(f"Provinsi: {rec['kewenangan_provinsi']}")
    if rec.get("kewenangan_kab_kota"):
        parts.append(f"Kabupaten/Kota: {rec['kewenangan_kab_kota']}")
    return "<br>".join(parts)


def _butir(pairs):
    return [{"huruf": h, "teks": t} for h, t in pairs]


def _baseline_ee_subs(baseline):
    for bidang in baseline.get("data_komparasi", []):
        if str(bidang.get("nama_bidang", "")).upper() == "PERINDUSTRIAN":
            return {str(s.get("nama_sub_urusan", "")).strip(): s for s in bidang.get("sub_urusan_list", [])}
    return {}


def _source_section(lines, start_prefix, end_prefix):
    start = next((i for i, ln in enumerate(lines) if ln.startswith(start_prefix)), None)
    if start is None:
        return None, None
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith(end_prefix)), len(lines))
    return start, end


def _replace_row(lines, start, end, marker, new_line):
    for i in range(start, end):
        if lines[i].startswith(marker):
            old = lines[i]
            lines[i] = new_line
            return old, new_line
    return None, None


def plan_source():
    lines = SOURCE_MD.read_text(encoding="utf-8").splitlines()
    changes = []
    ee_start, ee_end = _source_section(lines, "### EE. PEMBAGIAN URUSAN", "### FF. PEMBAGIAN URUSAN")
    if ee_start is None:
        return lines, changes, ["section EE tidak ditemukan"], None
    # Full row builders use the complete proposal text, not only continuation.
    full_116 = CONT_116_FULL
    full_117 = CONT_117_FULL
    full_118 = CONT_118_FULL
    replacements = {
        "| 5 |": f"| 5 | Pengembangan Sumber Daya<br>Industri | - | {full_116} | {full_116} |",
        "| 6 |": f"| 6 | Infrastruktur Industri | {INFRA_TEXT} | {INFRA_TEXT} | - |",
        "| 7 |": f"| 7 | Pemberdayaan Industri | - | {full_117} | {full_117} |",
        "| 8 |": f"| 8 | Penanaman Modal Bidang<br>Industri | - | {full_118} | {full_118} |",
    }
    for marker, new_line in replacements.items():
        old, new = _replace_row(lines, ee_start, ee_end, marker, new_line)
        if old is None:
            return lines, changes, [f"baris {marker} EE tidak ditemukan"], None
        if old != new:
            changes.append({"section": "EE", "marker": marker, "old": old[:500], "new": new[:500]})
    # Remove truncated DD note from EE and insert full notes in DD.
    dd_start, dd_end = _source_section(lines, "### DD. PEMBAGIAN URUSAN", "### EE. PEMBAGIAN URUSAN")
    if dd_start is None:
        return lines, changes, ["section DD tidak ditemukan"], None
    notes = [
        "#### Catatan Permasalahan & Kajian Sektoral:",
        "",
        "**Catatan Umum Permasalahan:**",
        "",
        f"1. {DD_NOTE_1}",
        "",
        f"2. {DD_NOTE_2}",
        "",
    ]
    # Insert notes before the closing '---' of DD if not already present.
    insert_at = next((i for i in range(dd_start, dd_end) if lines[i].strip() == "---"), dd_end)
    if "Catatan Umum Permasalahan" not in "\n".join(lines[dd_start:dd_end]):
        for offset, line in enumerate(notes):
            lines.insert(insert_at + offset, line)
        changes.append({"section": "DD", "action": "insert_notes", "lines": len(notes)})
    # Remove the truncated EE note line.
    for i in range(ee_start, len(lines)):
        if lines[i].startswith("- 1. Pada Lampiran"):
            old = lines[i]
            lines[i] = "<!-- Catatan DD dipindahkan ke section DD (TASK-231). -->"
            changes.append({"section": "EE", "action": "remove_truncated_note", "old": old[:300]})
            break
    return lines, changes, [], None


def plan(records, baseline):
    by_id = {r.get("id_usulan"): r for r in records}
    conflicts = []
    master_changes = {}

    for rid, cont in zip(TARGET_IDS, (CONT_116, CONT_117, CONT_118)):
        rec = by_id.get(rid)
        if rec is None:
            conflicts.append(f"{rid} tidak ditemukan")
            continue
        old_prov = str(rec.get("kewenangan_provinsi") or "")
        old_kab = str(rec.get("kewenangan_kab_kota") or "")
        key = cont.split("<br>")[1] if "<br>" in cont else cont[:30]
        if key and key in old_prov:
            continue
        new_prov = old_prov + cont
        new_kab = (old_kab + cont) if old_kab else None
        fields = {}
        if new_prov != old_prov:
            fields["kewenangan_provinsi"] = {"old": old_prov, "new": new_prov}
        if new_kab and new_kab != old_kab:
            fields["kewenangan_kab_kota"] = {"old": old_kab, "new": new_kab}
        if fields:
            temp = dict(rec)
            temp.update({k: v["new"] for k, v in fields.items()})
            norma = build_norma(temp)
            if norma != rec.get("usulan_norma_baru"):
                fields["usulan_norma_baru"] = {"old": rec.get("usulan_norma_baru"), "new": norma}
            if norma != rec.get("bunyi_rekomendasi_saran"):
                fields["bunyi_rekomendasi_saran"] = {"old": rec.get("bunyi_rekomendasi_saran"), "new": norma}
            master_changes[rid] = fields

    # New Infrastruktur record
    if NEW_ID not in by_id:
        new_rec = {
            "id_usulan": NEW_ID,
            "kategori_sumber": "DAERAH",
            "asal_instansi": "Pemerintah Provinsi Sulawesi Selatan",
            "dokumen_sumber": SOURCE_MD.name,
            "halaman_sumber": "EE. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PERINDUSTRIAN (Halaman 106–116)",
            "target_uu23": "LAMPIRAN_URUSAN",
            "rujukan_pasal": None,
            "bidang_urusan": "PERINDUSTRIAN",
            "sub_bidang_urusan": "Infrastruktur Industri",
            "substansi_sumber": None,
            "pokok_masalah": None,
            "bunyi_rekomendasi_saran": None,
            "usulan_norma_baru": None,
            "kewenangan_pusat": INFRA_TEXT,
            "kewenangan_provinsi": INFRA_TEXT,
            "kewenangan_kab_kota": None,
            "keterangan": None,
            "tipe_perubahan": "PENAMBAHAN_BARU",
            "isu_strategis": ["PERINDUSTRIAN", "Infrastruktur Industri"],
            "kolom_tambahan": None,
            "kelas_lampiran": "USULAN_SUB_BARU",
        }
        new_rec["usulan_norma_baru"] = build_norma(new_rec)
        new_rec["bunyi_rekomendasi_saran"] = new_rec["usulan_norma_baru"]
        master_changes[NEW_ID] = {"__new__": {"old": None, "new": new_rec}}

    # Baris 4–10 adalah baris matriks EE (bukan kajian naratif).
    for rid in MATRIX_RECLASSIFY:
        rec = by_id.get(rid)
        if rec is None:
            conflicts.append(f"{rid} tidak ditemukan")
            continue
        fields = {}
        if (rec.get("target_uu23") or "").upper() != "LAMPIRAN_URUSAN":
            fields["target_uu23"] = {"old": rec.get("target_uu23"), "new": "LAMPIRAN_URUSAN"}
        if rec.get("kelas_lampiran") != "USULAN_SUB_BARU":
            fields["kelas_lampiran"] = {"old": rec.get("kelas_lampiran"), "new": "USULAN_SUB_BARU"}
        if fields:
            master_changes[rid] = fields

    # Koreksi bidang 08-113 (Perizinan EE yang salah masuk Kearsipan).
    for rid, expected in FIELD_FIXES.items():
        rec = by_id.get(rid)
        if rec is None:
            conflicts.append(f"{rid} tidak ditemukan")
            continue
        fields = {}
        for field, value in expected.items():
            if rec.get(field) != value:
                fields[field] = {"old": rec.get(field), "new": value}
        if fields:
            master_changes[rid] = fields
    note = by_id.get(DD_NOTE_ID)
    if note is None:
        conflicts.append(f"{DD_NOTE_ID} tidak ditemukan")
    else:
        dd_fields = {}
        expected = {
            "bidang_urusan": "Perdagangan",
            "sub_bidang_urusan": "Catatan Umum Permasalahan DD Perdagangan",
            "halaman_sumber": "DD. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PERDAGANGAN (Halaman 105–106)",
            "pokok_masalah": DD_COMBINED,
            "bunyi_rekomendasi_saran": DD_COMBINED,
            "usulan_norma_baru": DD_COMBINED,
            "status_record": "DIGABUNG",
            "digabung_ke": DD_MATRIX_1,
            "catatan_butir": "1-2",
            "isu_strategis": ["Perdagangan", "Perizinan", "Pengembangan Ekspor"],
        }
        for field, value in expected.items():
            if note.get(field) != value:
                dd_fields[field] = {"old": note.get(field), "new": value}
        if dd_fields:
            master_changes[DD_NOTE_ID] = dd_fields
    for rid, text, butir in ((DD_MATRIX_1, DD_NOTE_1, "1"), (DD_MATRIX_2, DD_NOTE_2, "2")):
        rec = by_id.get(rid)
        if rec is None:
            conflicts.append(f"{rid} tidak ditemukan")
            continue
        fields = {}
        if rec.get("pokok_masalah") != text:
            fields["pokok_masalah"] = {"old": rec.get("pokok_masalah"), "new": text}
        if rec.get("pokok_masalah_sumber") != DD_NOTE_ID:
            fields["pokok_masalah_sumber"] = {"old": rec.get("pokok_masalah_sumber"), "new": DD_NOTE_ID}
        if rec.get("catatan_butir") != butir:
            fields["catatan_butir"] = {"old": rec.get("catatan_butir"), "new": butir}
        if fields:
            master_changes[rid] = fields

    # Baseline EE rows 1–3
    subs = _baseline_ee_subs(baseline)
    baseline_changes = {}
    for name, levels in BASELINE_EE.items():
        sub = subs.get(name)
        if sub is None:
            conflicts.append(f"baseline EE sub '{name}' tidak ditemukan")
            continue
        new_eks = {
            "pusat": {"teks_umum": "", "butir": _butir(levels["pusat"])},
            "provinsi": {"teks_umum": "", "butir": _butir(levels["provinsi"])},
            "kab_kota": {"teks_umum": "", "butir": _butir(levels["kab_kota"])},
        }
        if sub.get("kewenangan_eksisting") != new_eks:
            baseline_changes[name] = {"old": sub.get("kewenangan_eksisting"), "new": new_eks}

    source_lines, source_changes, source_conflicts, _ = plan_source()
    conflicts.extend(source_conflicts)
    return {
        "master": master_changes,
        "baseline": baseline_changes,
        "source": source_changes,
        "source_lines": source_lines,
        "conflicts": conflicts,
    }


# Full proposal texts for source rows use the current master text + continuation.
def _full_from_master(records, rid, cont):
    rec = next(r for r in records if r.get("id_usulan") == rid)
    prov = str(rec.get("kewenangan_provinsi") or "")
    if cont.split("<br>")[1] in prov:
        return prov
    return prov + cont


def main():
    ap = argparse.ArgumentParser(description="Rekonstruksi EE Perindustrian + DD notes (TASK-231).")
    ap.add_argument("--dry-run", action="store_true", help="Hitung rencana tanpa menulis (default).")
    ap.add_argument("--apply", action="store_true", help="Terapkan; wajib --approval.")
    ap.add_argument("--approval", default="", help="Teks persetujuan owner.")
    args = ap.parse_args()
    if args.apply and args.dry_run:
        ap.error("--apply dan --dry-run tidak boleh bersamaan")

    # Late-bound full source texts from current master.
    global CONT_116_FULL, CONT_117_FULL, CONT_118_FULL
    merge = _load(MERGE, "merge_matriks_catatan_task231")
    lint = _load(LINTER, "lint_sarmak_atomik_task231")
    records = merge.read_json(MASTER_JSON)
    jsonl = merge.read_jsonl(MASTER_JSONL)
    baseline = json.loads(BASELINE_JSON.read_text(encoding="utf-8"))
    if len(records) not in (EXPECTED_TOTAL_BEFORE, EXPECTED_TOTAL_AFTER):
        ap.error(f"master harus 787 (pra) atau 788 (pasca), sekarang {len(records)}")
    CONT_116_FULL = _full_from_master(records, "SARM-DAERAH-08-116", CONT_116)
    CONT_117_FULL = _full_from_master(records, "SARM-DAERAH-08-117", CONT_117)
    CONT_118_FULL = _full_from_master(records, "SARM-DAERAH-08-118", CONT_118)

    plan_data = plan(records, baseline)
    simulated = copy.deepcopy(records)
    sim_by = {r["id_usulan"]: r for r in simulated}
    for rid, fields in plan_data["master"].items():
        if "__new__" in fields:
            sim_by[rid] = copy.deepcopy(fields["__new__"]["new"])
        else:
            for field, diff in fields.items():
                sim_by[rid][field] = diff["new"]
    sim_records = sorted(sim_by.values(), key=lambda r: r["id_usulan"])
    counts_after = {
        "total": len(sim_records),
        "active": sum(1 for r in sim_records if is_active(r)),
        "digabung": sum(1 for r in sim_records if (r.get("status_record") or "AKTIF") == "DIGABUNG"),
        "fragmen": sum(1 for r in sim_records if (r.get("status_record") or "AKTIF") == "FRAGMEN"),
    }
    verification = {
        "infrastruktur_record": NEW_ID in sim_by,
        "infrastruktur_text": "Infrastruktur Industri" in str(sim_by.get(NEW_ID, {}).get("kewenangan_pusat") or ""),
        "ee116_full": "Pembina industri" in str(sim_by["SARM-DAERAH-08-116"].get("kewenangan_provinsi") or ""),
        "ee117_full": "Penguatan kapasitas" in str(sim_by["SARM-DAERAH-08-117"].get("kewenangan_provinsi") or ""),
        "ee118_full": "peningkatan daya saing Industri" in str(sim_by["SARM-DAERAH-08-118"].get("kewenangan_provinsi") or ""),
        "dd_178_digabung": sim_by[DD_NOTE_ID].get("status_record") == "DIGABUNG",
        "dd_110_pokok": sim_by[DD_MATRIX_1].get("pokok_masalah") == DD_NOTE_1,
        "dd_111_pokok": sim_by[DD_MATRIX_2].get("pokok_masalah") == DD_NOTE_2,
        "source_ee_row6": any("Infrastruktur Industri" in ln for ln in plan_data["source_lines"]),
        "ee_matrix_10": all(sim_by[f"SARM-DAERAH-08-{i:03d}"].get("target_uu23") == "LAMPIRAN_URUSAN"
                            for i in range(112, 121)) and sim_by[NEW_ID].get("target_uu23") == "LAMPIRAN_URUSAN",
        "ee113_bidang": sim_by["SARM-DAERAH-08-113"].get("bidang_urusan") == "PERINDUSTRIAN",
        "counts_788_776_4_8": counts_after == {"total": 788, "active": 776, "digabung": 4, "fragmen": 8},
    }

    before_counts = {
        "total": len(records),
        "active": sum(1 for r in records if is_active(r)),
        "digabung": sum(1 for r in records if (r.get("status_record") or "AKTIF") == "DIGABUNG"),
        "fragmen": sum(1 for r in records if (r.get("status_record") or "AKTIF") == "FRAGMEN"),
    }
    payload = {
        "task": "TASK-231",
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "changes": {
            "master": {k: list(v.keys()) for k, v in plan_data["master"].items()},
            "baseline": list(plan_data["baseline"].keys()),
            "source": plan_data["source"],
        },
        "conflicts": plan_data["conflicts"],
        "counts_before": before_counts,
        "counts_after": counts_after,
        "verification": verification,
        "before": {"master_sha256": sha256_file(MASTER_JSON), "jsonl_sha256": sha256_file(MASTER_JSONL),
                   "baseline_sha256": sha256_file(BASELINE_JSON), "source_sha256": sha256_file(SOURCE_MD)},
        "approval": {"literal": args.approval.strip(),
                     "sha256": sha256_text(args.approval.strip())} if args.approval.strip() else None,
    }

    if not args.apply:
        payload["mode"] = "DRY_RUN"
        payload["status"] = "OK" if not plan_data["conflicts"] else "CONFLICT"
        _write(DRYRUN_REPORT, payload)
        print(f"→ DRY-RUN TASK-231: master={len(plan_data['master'])} record; "
              f"baseline={len(plan_data['baseline'])} sub; source={len(plan_data['source'])} perubahan; "
              f"konflik={len(plan_data['conflicts'])}")
        print(f"  Counts: {before_counts} → {counts_after}")
        print(f"  Verifikasi: {verification}")
        print(f"  Laporan: {DRYRUN_REPORT}")
        for c in plan_data["conflicts"]:
            print("  ❌", c)
        return 0 if not plan_data["conflicts"] and all(verification.values()) else 1

    approval = args.approval.strip()
    if not approval:
        ap.error("--apply membutuhkan --approval '<persetujuan owner>'")
    if plan_data["conflicts"]:
        print("❌ Apply dibatalkan: konflik.")
        return 1
    if not all(verification.values()):
        print(f"❌ Apply dibatalkan: verifikasi gagal: {verification}")
        return 1
    if not any(plan_data["master"].values()) and not plan_data["baseline"] and not plan_data["source"]:
        payload.update(mode="NOOP", status="ALREADY_APPLIED")
        _write(NOOP_REPORT, payload)
        print("→ NOOP: EE/DD sudah direkonstruksi.")
        return 0

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_dir, backups = _backup(timestamp)
    records_before = copy.deepcopy(records)
    baseline_before = copy.deepcopy(baseline)
    source_before = SOURCE_MD.read_text(encoding="utf-8")

    # Apply master
    by_id = {r["id_usulan"]: r for r in records}
    for rid, fields in plan_data["master"].items():
        if "__new__" in fields:
            by_id[rid] = copy.deepcopy(fields["__new__"]["new"])
        else:
            for field, diff in fields.items():
                by_id[rid][field] = diff["new"]
    merge.write_master(sorted(by_id.values(), key=lambda r: r["id_usulan"]))
    # Apply baseline
    subs = _baseline_ee_subs(baseline)
    for name, diff in plan_data["baseline"].items():
        subs[name]["kewenangan_eksisting"] = copy.deepcopy(diff["new"])
    _atomic_json(BASELINE_JSON, baseline)
    # Apply source
    _atomic_text(SOURCE_MD, "\n".join(plan_data["source_lines"]) + "\n")

    after_records = merge.read_json(MASTER_JSON)
    after_by = {r["id_usulan"]: r for r in after_records}
    other_changed = []
    for rec in after_records:
        if rec.get("id_usulan") in set(plan_data["master"]):
            continue
        if rec != next((r for r in records_before if r.get("id_usulan") == rec.get("id_usulan")), None):
            other_changed.append(rec.get("id_usulan"))
    after_counts = {
        "total": len(after_records),
        "active": sum(1 for r in after_records if is_active(r)),
        "digabung": sum(1 for r in after_records if (r.get("status_record") or "AKTIF") == "DIGABUNG"),
        "fragmen": sum(1 for r in after_records if (r.get("status_record") or "AKTIF") == "FRAGMEN"),
    }
    checks = {
        "total_788": after_counts["total"] == 788,
        "active_776": after_counts["active"] == 776,
        "digabung_4": after_counts["digabung"] == 4,
        "fragmen_8": after_counts["fragmen"] == 8,
        "no_other_record_changed": not other_changed,
        "infrastruktur_record": NEW_ID in after_by,
        "ee116_full": "Pembina industri" in str(after_by["SARM-DAERAH-08-116"].get("kewenangan_provinsi") or ""),
        "ee117_full": "Penguatan kapasitas" in str(after_by["SARM-DAERAH-08-117"].get("kewenangan_provinsi") or ""),
        "ee118_full": "peningkatan daya saing Industri" in str(after_by["SARM-DAERAH-08-118"].get("kewenangan_provinsi") or ""),
        "dd_178_digabung": after_by[DD_NOTE_ID].get("status_record") == "DIGABUNG",
        "dd_110_pokok": after_by[DD_MATRIX_1].get("pokok_masalah") == DD_NOTE_1,
        "dd_111_pokok": after_by[DD_MATRIX_2].get("pokok_masalah") == DD_NOTE_2,
        "ee_matrix_10": all(after_by[f"SARM-DAERAH-08-{i:03d}"].get("target_uu23") == "LAMPIRAN_URUSAN"
                            for i in range(112, 121)) and after_by[NEW_ID].get("target_uu23") == "LAMPIRAN_URUSAN",
        "ee113_bidang": after_by["SARM-DAERAH-08-113"].get("bidang_urusan") == "PERINDUSTRIAN",
    }
    manifest = dict(payload, mode="APPLY",
                    status="APPLIED" if all(checks.values()) else "CHECK_FAILED",
                    approval={"literal": approval, "sha256": sha256_text(approval)},
                    backup={"dir": str(backup_dir), "files": backups},
                    after={"master_sha256": sha256_file(MASTER_JSON),
                           "jsonl_sha256": sha256_file(MASTER_JSONL),
                           "baseline_sha256": sha256_file(BASELINE_JSON),
                           "source_sha256": sha256_file(SOURCE_MD)},
                    counts_after=after_counts, checks=checks, other_changed=other_changed)
    _write(MANIFEST_REPORT, manifest)
    print(f"✅ APPLY TASK-231: master={len(plan_data['master'])} record; "
          f"baseline={len(plan_data['baseline'])} sub; source={len(plan_data['source'])} perubahan.")
    print(f"  Counts: {after_counts}")
    print(f"  Checks: {checks}")
    print(f"  Backup: {backup_dir}")
    return 0 if all(checks.values()) else 1


def _atomic_text(path, text):
    tmp = Path(str(path) + ".task231.tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def _atomic_json(path, obj):
    tmp = Path(str(path) + ".task231.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")
    tmp.replace(path)


def _backup(timestamp):
    dest = BACKUP_ROOT / f"task-231-ee-{timestamp}"
    dest.mkdir(parents=True, exist_ok=True)
    copied = []
    for role, src in (("master", MASTER_JSON), ("master", MASTER_JSONL),
                      ("baseline", BASELINE_JSON), ("source", SOURCE_MD),
                      ("snapshot", SNAPSHOT_JSON), ("snapshot", SNAPSHOT_JSONL)):
        if Path(src).exists():
            dst = dest / f"{role}_{Path(src).name}"
            shutil.copy2(src, dst)
            copied.append({"role": role, "source": str(src), "backup": str(dst),
                           "sha256": sha256_file(dst)})
    (dest / "backup_manifest.json").write_text(
        json.dumps({"created": datetime.now().astimezone().isoformat(timespec="seconds"),
                    "files": copied}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return dest, copied


def _write(path, payload):
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# These are filled after loading the master (full current text + continuation).
CONT_116_FULL = ""
CONT_117_FULL = ""
CONT_118_FULL = ""


if __name__ == "__main__":
    sys.exit(main())
