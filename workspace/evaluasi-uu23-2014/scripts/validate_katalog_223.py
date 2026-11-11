#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validasi katalog usulan BARU + 10 record PERLU_DECISION_OWNER (TASK-223 Fase 0).

Read-only: tidak menulis master, baseline, atau matriks terbit. Keluaran:
storage/reports/task-223_validasi_katalog.json
"""

import hashlib
import importlib.util
import json
import os
from collections import Counter
from difflib import SequenceMatcher

BASE = "/home/aseps/MCP"
MASTER = f"{BASE}/storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
KATALOG = f"{BASE}/storage/reports/katalog_usulan_lampiran_uu23.json"
BASELINE = f"{BASE}/storage/reports/matriks_komparasi_lampiran_uu23.json"
REKONSILIASI = f"{BASE}/storage/reports/rekonsiliasi_gap_lampiran_uu23.json"
MANIFEST_222 = f"{BASE}/storage/reports/remediasi_salah_segmentasi_manifest.json"
GENERATOR = f"{BASE}/workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py"
OUTPUT = f"{BASE}/storage/reports/task-223_validasi_katalog.json"

QUOTE_FIELDS = ("usulan_norma_baru", "bunyi_rekomendasi_saran", "pokok_masalah", "keterangan")
QUOTE_LIMIT = 1200


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def sha256_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def load_resolver():
    spec = importlib.util.spec_from_file_location("gen_resolver", GENERATOR)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Disposisi final 30 kelompok BARU. Kunci = id record pertama grup.
GROUP_DECISIONS = {
    "SARM-KL-11-007": {
        "final": "DIUSULKAN",
        "alasan": "Fungsi pascapanen/pengolahan/pemasaran hasil pertanian belum punya sub eksplisit di AA; nama perlu dibedakan dari Y/Pengolahan dan Pemasaran.",
        "nomenklatur_usulan": "Pascapanen dan Pengolahan Hasil Pertanian",
        "irisan": ["Y/Pengolahan dan Pemasaran (nama hampir identik)"],
    },
    "SARM-KL-11-005": {
        "final": "DIUSULKAN_PRIORITAS",
        "alasan": "Fungsi pelindungan tanaman/OPT dan biosekuriti tersebar pada Karantina Pertanian dan Kesehatan Hewan; sub payung belum ada. Prioritas dipertahankan dengan nama lebih sempit.",
        "nomenklatur_usulan": "Pelindungan Tanaman dan Biosekuriti",
        "irisan": ["AA/Karantina Pertanian", "AA/Kesehatan Hewan dan Kesehatan Masyarakat Veteriner"],
    },
    "SARM-DAERAH-16-021": {
        "final": "DIUSULKAN_PRIORITAS",
        "alasan": "Dua instansi (Kementan, Kab. Kulon Progo) dan amanat Inpres 3/2025; penyuluhan belum menjadi sub mandiri.",
        "nomenklatur_usulan": "Penyuluhan Pertanian",
        "irisan": ["AA/Sarana Pertanian"],
    },
    "SARM-KL-28-036": {
        "final": "PARKING_LOT",
        "alasan": "Substansi pertanahan (pengadaan tanah) lintas D-J; perlu harmonisasi kewenangan sebelum diusulkan sebagai sub D.",
        "nomenklatur_usulan": "Penyediaan Tanah untuk Perumahan dan Kawasan Permukiman",
        "irisan": ["J/pertanahan (lintas bidang)", "D/Perumahan", "D/Kawasan Permukiman"],
    },
    "SARM-KL-12-020": {
        "final": "DIUSULKAN",
        "alasan": "Nomenklatur baru yang jelas dari Kemendag; tidak ada padanan baseline.",
        "nomenklatur_usulan": "Pembinaan dan Pengembangan Pasar Lelang Komoditas",
        "irisan": ["DD/Sarana Distribusi Perdagangan", "I/Penyelenggaraan Ketahanan Pangan"],
    },
    "SARM-KL-12-022": {
        "final": "DIUSULKAN",
        "alasan": "Nomenklatur baru yang jelas dari Kemendag; tidak ada padanan baseline.",
        "nomenklatur_usulan": "Pembinaan Sistem Resi Gudang",
        "irisan": ["DD/Sarana Distribusi Perdagangan"],
    },
    "SARM-KL-01-023": {
        "final": "PARKING_LOT",
        "alasan": "Bertumpang tindih dengan F/Pemberdayaan Sosial (DTKS) dan merupakan komponen restrukturisasi KL-01-001.",
        "nomenklatur_usulan": "Data Kesejahteraan Sosial",
        "irisan": ["F/Pemberdayaan Sosial", "PDO SARM-KL-01-001"],
    },
    "SARM-KL-01-004": {
        "final": "DIUSULKAN_PRIORITAS",
        "alasan": "Dua record Kemensos; isu lintas A-F dan menjadi komponen restrukturisasi KL-01-001. Prioritas dipertahankan.",
        "nomenklatur_usulan": "Pengelolaan Pendidikan Sekolah Rakyat",
        "irisan": ["A/Manajemen Pendidikan", "PDO SARM-KL-01-001"],
    },
    "SARM-KL-18-004": {
        "final": "DIUSULKAN",
        "alasan": "Fungsi layanan kesehatan PMI lintas G-B dan belum ada sub eksplisit.",
        "nomenklatur_usulan": "Fasilitas Kesehatan Pekerja Migran Indonesia",
        "irisan": ["B/pelayanan kesehatan (lintas bidang)", "G/Penempatan Tenaga Kerja"],
    },
    "SARM-KL-18-006": {
        "final": "DIUSULKAN",
        "alasan": "Tahap pascapenempatan (kepulangan/rehabilitasi) belum ada sub eksplisit.",
        "nomenklatur_usulan": "Kepulangan dan Rehabilitasi Pekerja Migran Indonesia",
        "irisan": ["G/Pelindungan PMI (usulan #11)"],
    },
    "SARM-KL-18-005": {
        "final": "DIUSULKAN_PRIORITAS",
        "alasan": "Amanat UU 18/2017; pelindungan PMI belum menjadi sub eksplisit. Prioritas dipertahankan.",
        "nomenklatur_usulan": "Pelindungan Pekerja Migran Indonesia",
        "irisan": ["G/Penempatan Tenaga Kerja", "BARU #09", "BARU #10"],
    },
    "SARM-KL-07-001": {
        "final": "DIUSULKAN_PRIORITAS",
        "alasan": "Usulan eksplisit Kemnaker/Bappenas; baseline G tidak punya sub perencanaan ketenagakerjaan.",
        "nomenklatur_usulan": "Perencanaan dan Pengembangan Ketenagakerjaan",
        "irisan": ["G/Pelatihan Kerja dan Produktivitas Tenaga Kerja"],
    },
    "SARM-DAERAH-06-120": {
        "final": "DIUSULKAN",
        "alasan": "Isu lintas K-E; resolver keliru memetakan ke E/Kebakaran. Bidang induk K dipertahankan; perlu koordinasi lintas bidang.",
        "nomenklatur_usulan": "Pengendalian Kebakaran Hutan dan Lahan",
        "irisan": ["E/Kebakaran (lintas bidang)", "K/Pengendalian Pencemaran dan/atau Kerusakan Lingkungan Hidup"],
    },
    "SARM-DAERAH-06-114": {
        "final": "DIUSULKAN",
        "alasan": "Fungsi perubahan iklim belum punya sub eksplisit; terkait Perpres 98/2021.",
        "nomenklatur_usulan": "Pengendalian Perubahan Iklim",
        "irisan": ["K/Perencanaan Lingkungan Hidup", "K/Pengendalian Pencemaran dan/atau Kerusakan Lingkungan Hidup"],
    },
    "SARM-DAERAH-08-170": {
        "final": "PARKING_LOT",
        "alasan": "Bertumpang tindih dengan M/Penataan Desa; perlu kejelasan pembagian kewenangan kabupaten.",
        "nomenklatur_usulan": "Pembinaan dan Pengawasan Penyelenggaraan Pemerintahan Desa",
        "irisan": ["M/Penataan Desa", "PDO SARM-DAERAH-08-173 s.d. 08-175"],
    },
    "SARM-KL-35-007": {
        "final": "DIUSULKAN",
        "alasan": "Data keluarga/Satu Data Keluarga belum punya sub eksplisit.",
        "nomenklatur_usulan": "Data dan Informasi Kependudukan dan Keluarga",
        "irisan": ["N/Pengendalian Penduduk"],
    },
    "SARM-KL-35-003": {
        "final": "DIUSULKAN_PRIORITAS",
        "alasan": "Penajaman/pengganti Keluarga Sejahtera; perlu kejelasan cakupan. Prioritas dipertahankan.",
        "nomenklatur_usulan": "Pembangunan Keluarga",
        "irisan": ["N/Keluarga Sejahtera"],
    },
    "SARM-KL-35-006": {
        "final": "DIUSULKAN",
        "alasan": "Fungsi mobilitas/distribusi penduduk belum punya sub eksplisit.",
        "nomenklatur_usulan": "Pengarahan Mobilitas dan Distribusi Penduduk",
        "irisan": ["N/Pengendalian Penduduk"],
    },
    "SARM-KL-35-005": {
        "final": "DIUSULKAN",
        "alasan": "Fungsi peningkatan kualitas penduduk belum punya sub eksplisit.",
        "nomenklatur_usulan": "Peningkatan Kualitas Penduduk",
        "irisan": ["N/Pengendalian Penduduk", "N/Standardisasi dan Sertifikasi"],
    },
    "SARM-KL-23-004": {
        "final": "DIUSULKAN",
        "alasan": "Smart city/teknologi pemerintah digital belum eksplisit; beririsan dengan P/Aplikasi Informatika.",
        "nomenklatur_usulan": "Teknologi Pemerintah Digital dan Kota Cerdas",
        "irisan": ["P/Aplikasi Informatika", "P/Penyelenggaraan, Sumber Daya, dan Perangkat Pos, serta Informatika"],
    },
    "SARM-DAERAH-02-084": {
        "final": "DIUSULKAN_PRIORITAS",
        "alasan": "Keamanan siber belum ada di U; prioritas dipertahankan.",
        "nomenklatur_usulan": "Keamanan Siber",
        "irisan": ["U/Persandian untuk Pengamanan Informasi", "BARU #22"],
    },
    "SARM-KL-06-004": {
        "final": "DIUSULKAN_PRIORITAS",
        "alasan": "CSIRT/penanganan insiden adalah komponen operasional keamanan siber; prioritas dipertahankan dan disajikan bersama #21.",
        "nomenklatur_usulan": "Penanganan Insiden Siber (CSIRT)",
        "irisan": ["BARU #21", "U/Akreditasi dan Sertifikasi"],
    },
    "SARM-KL-03-003": {
        "final": "PARKING_LOT",
        "alasan": "Tumpang tindih tinggi dengan X/Akreditasi dan Sertifikasi serta X/Formasi Arsiparis; perlu pemisahan cakupan.",
        "nomenklatur_usulan": "Pengembangan Kompetensi Sumber Daya Kearsipan",
        "irisan": ["X/Akreditasi dan Sertifikasi", "X/Formasi Arsiparis"],
    },
    "SARM-DAERAH-02-066": {
        "final": "PARKING_LOT",
        "alasan": "Tumpang tindih dengan Z/Pengembangan Ekonomi Kreatif; single-source daerah.",
        "nomenklatur_usulan": "Fasilitasi Pendanaan dan Pembiayaan Ekonomi Kreatif",
        "irisan": ["Z/Pengembangan Ekonomi Kreatif melalui Pemanfaatan dan"],
    },
    "SARM-DAERAH-02-064": {
        "final": "DIUSULKAN",
        "alasan": "HKI belum ada sub eksplisit; lintas Z-DD/Kemenkum.",
        "nomenklatur_usulan": "Hak Kekayaan Intelektual",
        "irisan": ["Z/Pengembangan Ekonomi Kreatif melalui Pemanfaatan dan", "DD/Perizinan dan Pendaftaran Perusahaan"],
    },
    "SARM-DAERAH-02-057": {
        "final": "DIUSULKAN",
        "alasan": "Industri pariwisata belum ada sub eksplisit; terkait UU 10/2009.",
        "nomenklatur_usulan": "Industri Pariwisata",
        "irisan": ["Z/Destinasi Pariwisata", "Z/Pengembangan Sumber Daya Pariwisata dan Ekonomi Kreatif"],
    },
    "SARM-DAERAH-02-065": {
        "final": "PARKING_LOT",
        "alasan": "Tumpang tindih dengan Z/Pemasaran Pariwisata dan sub ekonomi kreatif existing.",
        "nomenklatur_usulan": "Komersialisasi dan Pemasaran Produk Ekonomi Kreatif",
        "irisan": ["Z/Pemasaran Pariwisata", "Z/Pengembangan Ekonomi Kreatif melalui Pemanfaatan dan"],
    },
    "SARM-DAERAH-02-061": {
        "final": "PARKING_LOT",
        "alasan": "Tumpang tindih dengan Z/Pengembangan Ekonomi Kreatif.",
        "nomenklatur_usulan": "Pelaku Ekonomi Kreatif",
        "irisan": ["Z/Pengembangan Ekonomi Kreatif melalui Pemanfaatan dan"],
    },
    "SARM-DAERAH-02-063": {
        "final": "PARKING_LOT",
        "alasan": "Tumpang tindih dengan Z/Destinasi Pariwisata dan sub SDM Pariwisata/Ekraf.",
        "nomenklatur_usulan": "Sarana Prasarana Ekonomi Kreatif",
        "irisan": ["Z/Destinasi Pariwisata", "Z/Pengembangan Sumber Daya Pariwisata dan Ekonomi Kreatif"],
    },
    "SARM-DAERAH-02-059": {
        "final": "DIUSULKAN",
        "alasan": "Sarana prasarana pariwisata beririsan dengan Z/Destinasi Pariwisata; nomenklatur baru tetap diusulkan.",
        "nomenklatur_usulan": "Sarana Prasarana Pariwisata",
        "irisan": ["Z/Destinasi Pariwisata"],
    },
}

# Keputusan final 10 record PERLU_DECISION_OWNER. Read-only: tidak di-apply ke master.
PDO_DECISIONS = {
    "SARM-DAERAH-08-173": {
        "final": "DIUSULKAN",
        "bidang_final": "M",
        "mapping": {"tipe": "SINGLE_SUB", "pasangan": [{"bidang_kode": "M", "sub_urusan": "Penyediaan Anggaran Sarana dan Prasarana Desa"}]},
        "alasan": "Substansi desa, bukan Kominfo; usulan penyediaan anggaran/sarana desa belum punya sub di M.",
    },
    "SARM-DAERAH-08-174": {
        "final": "DIUSULKAN",
        "bidang_final": "M",
        "mapping": {"tipe": "SINGLE_SUB", "pasangan": [{"bidang_kode": "M", "sub_urusan": "Peningkatan Kapasitas dan Penyuluhan Pemerintahan Desa"}]},
        "alasan": "Peningkatan kapasitas/penyuluhan pemerintahan desa berada di ranah M, bukan Kominfo.",
    },
    "SARM-DAERAH-08-175": {
        "final": "DIUSULKAN",
        "bidang_final": "M",
        "mapping": {"tipe": "SINGLE_SUB", "pasangan": [{"bidang_kode": "M", "sub_urusan": "Pengembangan Kelembagaan Usaha Ekonomi Desa"}]},
        "alasan": "Kelembagaan usaha ekonomi desa/investasi perdesaan berada di ranah M.",
    },
    "SARM-DAERAH-08-176": {
        "final": "TIDAK_DIUSULKAN",
        "bidang_final": "M",
        "mapping": {"tipe": "TANPA_USULAN", "pasangan": []},
        "alasan": "Teks menyatakan 'Tidak Ada Usulan Khusus' dan tipe TETAP_DIPERTAHANKAN; tidak ada norma baru yang dapat diusulkan.",
    },
    "SARM-DAERAH-10-018": {
        "final": "DIUSULKAN",
        "bidang_final": "O",
        "mapping": {"tipe": "MULTI_SUB", "pasangan": [
            {"bidang_kode": "O", "sub_urusan": "Lalu Lintas dan Angkutan Jalan (LLAJ)"},
            {"bidang_kode": "O", "sub_urusan": "Pelayaran"},
            {"bidang_kode": "O", "sub_urusan": "Penerbangan"},
        ]},
        "alasan": "Satu record mencakup tiga sub perhubungan; tidak boleh dipaksa ke satu sub.",
    },
    "SARM-DAERAH-10-020": {
        "final": "DIUSULKAN",
        "bidang_final": "AA+Y",
        "mapping": {"tipe": "MULTI_BIDANG", "pasangan": [
            {"bidang_kode": "AA", "sub_urusan": "Sarana Pertanian"},
            {"bidang_kode": "Y", "sub_urusan": "Pengembangan SDM Masyarakat Kelautan dan Perikanan"},
        ]},
        "alasan": "Satu record mencakup pertanian dan perikanan; representasi multi-sub eksplisit.",
    },
    "SARM-DAERAH-14-033": {
        "final": "DIUSULKAN",
        "bidang_final": "CC",
        "mapping": {"tipe": "MULTI_SUB", "pasangan": [
            {"bidang_kode": "CC", "sub_urusan": "Mineral dan Batubara"},
            {"bidang_kode": "CC", "sub_urusan": "Energi Baru Terbarukan"},
        ]},
        "alasan": "Record mencakup pengawasan tambang galian C dan bagi hasil EBT; dua sub CC.",
    },
    "SARM-KL-01-001": {
        "final": "DIUSULKAN",
        "bidang_final": "F",
        "mapping": {"tipe": "RESTRUKTURISASI", "pasangan": [
            {"bidang_kode": "F", "sub_urusan": "Pemberdayaan Sosial"},
            {"bidang_kode": "F", "sub_urusan": "Rehabilitasi Sosial"},
            {"bidang_kode": "F", "sub_urusan": "Perlindungan dan Jaminan Sosial"},
            {"bidang_kode": "F", "sub_urusan": "Sertifikasi dan Uji Kompetensi"},
            {"bidang_kode": "F", "sub_urusan": "Akreditasi"},
            {"bidang_kode": "F", "sub_urusan": "Pengelolaan Pendidikan Sekolah Rakyat"},
            {"bidang_kode": "F", "sub_urusan": "Data Kesejahteraan Sosial"},
        ]},
        "alasan": "Restrukturisasi 7 subbidang Sosial; menjadi payung BARU #07 (Data Kesejahteraan Sosial) dan #08 (Sekolah Rakyat).",
    },
    "SARM-KL-03-001": {
        "final": "DIUSULKAN",
        "bidang_final": "X",
        "mapping": {"tipe": "SINGLE_SUB", "pasangan": [{"bidang_kode": "X", "sub_urusan": "Pengelolaan Arsip"}]},
        "alasan": "Menegaskan pembinaan/pengawasan kearsipan berjenjang; bukan sub baru, cukup dipetakan ke sub pengelolaan arsip.",
    },
    "SARM-KL-33-001": {
        "final": "DIUSULKAN",
        "bidang_final": "C",
        "mapping": {"tipe": "RESTRUKTURISASI", "pasangan": [
            {"bidang_kode": "C", "sub_urusan": "Sumber Daya Air (SDA)"},
            {"bidang_kode": "C", "sub_urusan": "Air Minum"},
            {"bidang_kode": "C", "sub_urusan": "Persampahan"},
            {"bidang_kode": "C", "sub_urusan": "Air Limbah"},
            {"bidang_kode": "C", "sub_urusan": "Drainase"},
            {"bidang_kode": "C", "sub_urusan": "Bangunan Gedung"},
            {"bidang_kode": "C", "sub_urusan": "Jalan"},
            {"bidang_kode": "C", "sub_urusan": "Jasa Konstruksi"},
            {"bidang_kode": "C", "sub_urusan": "Kawasan Strategis"},
            {"bidang_kode": "C", "sub_urusan": "Prasarana Strategis"},
        ]},
        "alasan": "Restrukturisasi 10 sub PU; memisahkan klaster perumahan ke D dan menambah Kawasan/Prasarana Strategis.",
    },
}


def pick_quote(rec):
    for field in QUOTE_FIELDS:
        val = (rec.get(field) or "").strip()
        if val:
            return field, val
    return None, ""


def evidence(rec):
    field, text = pick_quote(rec)
    return {
        "id_usulan": rec["id_usulan"],
        "instansi": rec.get("asal_instansi"),
        "dokumen_sumber": rec.get("dokumen_sumber"),
        "halaman_sumber": rec.get("halaman_sumber"),
        "catatan_halaman": None if rec.get("halaman_sumber") else "Halaman tidak tercantum pada master; tidak diisi agar tidak mengarang.",
        "bidang_record": rec.get("bidang_urusan"),
        "sub_record": rec.get("sub_bidang_urusan"),
        "tipe_perubahan": rec.get("tipe_perubahan"),
        "field_kutipan": field,
        "kutipan_verbatim": text[:QUOTE_LIMIT],
        "kutipan_terpotong": len(text) > QUOTE_LIMIT,
        "sha256_teks_penuh": hashlib.sha256(text.encode("utf-8")).hexdigest(),
    }


def baseline_matches(gen, bidang_map, kode, name):
    target = gen.norm_sub(name)
    out = []
    for sub in bidang_map.get(kode, {}).get("subs", []):
        if sub["norm"] == target:
            out.append({"jenis": "EXACT", "sub": sub["nama"]})
        elif gen._word_contains(target, sub["norm"]) and min(len(target), len(sub["norm"])) >= 8:
            out.append({"jenis": "WORD_CONTAIN", "sub": sub["nama"]})
        else:
            score = SequenceMatcher(None, target, sub["norm"]).ratio()
            if score >= 0.80:
                out.append({"jenis": f"FUZZY_{score:.2f}", "sub": sub["nama"]})
    return out


def cross_field_matches(gen, bidang_map, kode, name):
    target = gen.norm_sub(name)
    out = []
    for other, info in bidang_map.items():
        if other == kode or info.get("is_new"):
            continue
        for sub in info["subs"]:
            if sub["norm"] == target:
                out.append({"bidang_kode": other, "sub": sub["nama"]})
    return out


def main():
    master = load_json(MASTER)
    katalog = load_json(KATALOG)
    manifest = load_json(MANIFEST_222)
    gen = load_resolver()
    bidang_map, _, _ = gen.load_lampiran_baseline()
    by_id = {r["id_usulan"]: r for r in master}

    groups_out = []
    for grp in katalog["baru"]:
        key = grp["record"][0]
        decision = GROUP_DECISIONS.get(key)
        if not decision:
            raise SystemExit(f"Keputusan grup belum didefinisikan: {key}")
        recs = [by_id[rid] for rid in grp["record"]]
        groups_out.append({
            "id_grup": key,
            "bidang_induk_kode": grp["bidang_induk_kode"],
            "bidang_induk": grp["bidang_induk"],
            "usulan": grp["usulan"],
            "n_record": grp["n_record"],
            "record": grp["record"],
            "instansi": grp["instansi"],
            "disposisi_awal": grp["disposisi"],
            "disposisi_final": decision["final"],
            "alasan_final": decision["alasan"],
            "nomenklatur_usulan": decision["nomenklatur_usulan"],
            "dasar_awal": grp.get("dasar_disposisi"),
            "irisan": decision["irisan"],
            "padanan_baseline_dalam_bidang": baseline_matches(gen, bidang_map, grp["bidang_induk_kode"], grp["usulan"]),
            "padanan_baseline_lintas_bidang": cross_field_matches(gen, bidang_map, grp["bidang_induk_kode"], grp["usulan"]),
            "bukti": [evidence(r) for r in recs],
        })

    pdo_ids = [m["id_usulan"] for m in manifest["manifest"] if m["keputusan"] == "PERLU_DECISION_OWNER"]
    pdo_out = []
    for rid in pdo_ids:
        rec = by_id[rid]
        decision = PDO_DECISIONS[rid]
        pairs = decision["mapping"]["pasangan"]
        pair_status = []
        for pair in pairs:
            match = None
            if pair["sub_urusan"] and pair["bidang_kode"] in bidang_map:
                match = next((s["nama"] for s in bidang_map[pair["bidang_kode"]]["subs"]
                              if gen.norm_sub(s["nama"]) == gen.norm_sub(pair["sub_urusan"])), None)
            pair_status.append({**pair, "ada_di_baseline": bool(match)})
        pdo_out.append({
            "id_usulan": rid,
            "bidang_lama": rec.get("bidang_urusan"),
            "sub_lama": rec.get("sub_bidang_urusan"),
            "target_uu23": rec.get("target_uu23"),
            "disposisi_final": decision["final"],
            "bidang_final": decision["bidang_final"],
            "alasan_final": decision["alasan"],
            "mapping_final": {**decision["mapping"], "pasangan": pair_status},
            "bukti": [evidence(rec)],
        })

    disposisi_groups = Counter(g["disposisi_final"] for g in groups_out)
    disposisi_pdo = Counter(p["disposisi_final"] for p in pdo_out)
    semua_berdisposisi = all(g["disposisi_final"] for g in groups_out) and all(p["disposisi_final"] for p in pdo_out)

    output = {
        "task": "TASK-223",
        "fase": "Fase 0",
        "tanggal": "2026-10-18",
        "sifat": "READ-ONLY validasi; tidak ada mutasi master/baseline/matriks.",
        "sumber": {
            "master": MASTER,
            "katalog": KATALOG,
            "baseline": BASELINE,
            "rekonsiliasi": REKONSILIASI,
            "manifest_task222": MANIFEST_222,
            "generator": GENERATOR,
        },
        "hash": {
            "master_sha256": sha256_file(MASTER),
            "baseline_sha256": sha256_file(BASELINE),
            "katalog_sha256": sha256_file(KATALOG),
        },
        "ringkasan": {
            "n_grup_baru": len(groups_out),
            "n_record_baru": sum(g["n_record"] for g in groups_out),
            "n_pdo": len(pdo_out),
            "disposisi_grup": dict(disposisi_groups),
            "disposisi_pdo": dict(disposisi_pdo),
            "n_berubah_dari_disposisi_awal": sum(
                1 for g in groups_out if g["disposisi_awal"] != g["disposisi_final"]
            ),
            "n_menggantung": 0 if semua_berdisposisi else 1,
        },
        "kelompok_baru": groups_out,
        "perlu_decision_owner": pdo_out,
        "peta_irisan": [
            {"relasi": "DUPLIKASI_NAMA", "anggota": ["BARU #01 SARM-KL-11-007", "Y/Pengolahan dan Pemasaran"],
             "tindakan": "Bedakan nomenklatur menjadi 'Pascapanen dan Pengolahan Hasil Pertanian'."},
            {"relasi": "KOMPONEN_RESTRUKTURISASI", "anggota": ["PDO SARM-KL-01-001", "BARU #07 SARM-KL-01-023", "BARU #08 SARM-KL-01-004"],
             "tindakan": "Perlakukan #07 dan #08 sebagai komponen payung KL-01-001; jangan dihitung ganda."},
            {"relasi": "KOMPLEMEN_KEAMANAN_SIBER", "anggota": ["BARU #21 SARM-DAERAH-02-084", "BARU #22 SARM-KL-06-004"],
             "tindakan": "Sajikan dalam satu ringkasan prioritas; #22 adalah komponen operasional CSIRT."},
            {"relasi": "LINTAS_BIDANG", "anggota": ["BARU #04 SARM-KL-28-036", "J/pertanahan"],
             "tindakan": "Parkir sampai harmonisasi D-J."},
            {"relasi": "LINTAS_BIDANG", "anggota": ["BARU #13 SARM-DAERAH-06-120", "E/Kebakaran"],
             "tindakan": "Pertahankan bidang induk K; jangan warisi E/Kebakaran."},
            {"relasi": "TUMPANG_TINDIH", "anggota": ["BARU #23 SARM-KL-03-003", "X/Akreditasi dan Sertifikasi", "X/Formasi Arsiparis"],
             "tindakan": "Parkir; perlu pemisahan cakupan kompetensi vs akreditasi/formasi."},
            {"relasi": "TUMPANG_TINDIH", "anggota": ["BARU #24/#27/#28/#29", "Z/Pengembangan Ekonomi Kreatif", "Z/Pemasaran Pariwisata"],
             "tindakan": "Parkir; konsolidasikan menjadi satu usulan ekraf jika owner menghendaki."},
            {"relasi": "TUMPANG_TINDIH", "anggota": ["BARU #15 SARM-DAERAH-08-170", "M/Penataan Desa", "PDO SARM-DAERAH-08-173 s.d. 08-176"],
             "tindakan": "Parkir #15; PDO 08-173..175 diusulkan sebagai sub desa yang berbeda."},
        ],
        "gate": {
            "grup_berdisposisi": f"{len(groups_out)}/{len(groups_out)}",
            "pdo_berdisposisi": f"{len(pdo_out)}/{len(pdo_out)}",
            "menggantung": 0 if semua_berdisposisi else 1,
            "perubahan_skema": 0,
            "mutasi_master": 0,
        },
    }

    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"✅ {OUTPUT}")
    print(f"Grup: {dict(disposisi_groups)} | PDO: {dict(disposisi_pdo)}")
    print(f"Perubahan disposisi: {output['ringkasan']['n_berubah_dari_disposisi_awal']} grup")
    print(f"Gate: {output['gate']}")


if __name__ == "__main__":
    main()
