#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Susun ringkasan 1 halaman untuk 8 usulan DIUSULKAN_PRIORITAS (TASK-223 Fase 1).

Membaca storage/reports/task-223_validasi_katalog.json dan menulis
storage/reports/task-223_ringkasan_prioritas.md tanpa mengubah data apa pun.
"""

import json

BASE = "/home/aseps/MCP"
VALIDASI = f"{BASE}/storage/reports/task-223_validasi_katalog.json"
OUTPUT = f"{BASE}/storage/reports/task-223_ringkasan_prioritas.md"
QUOTE_LIMIT = 700

META = {
    "SARM-KL-11-005": {
        "dasar_regulasi": [
            "UU 23/2014 Lampiran AA (Pertanian) — bidang induk.",
            "UU 12/1992 jo. UU 22/2019 tentang Sistem Budidaya Tanaman — pelindungan tanaman/OPT.",
            "UU 16/2006 tentang Sistem Penyuluhan Pertanian, Perikanan, dan Kehutanan — rujukan fungsi pendukung.",
        ],
        "urgensi": "Usulan Kementan menyebut eksplisit pengendalian OPT, dampak perubahan iklim, dan kebakaran lahan perkebunan; baseline AA hanya memiliki Karantina Pertanian dan Kesehatan Hewan.",
        "rekomendasi": "Tetapkan sub 'Pelindungan Tanaman dan Biosekuriti' dengan cakupan OPT, dampak perubahan iklim, dan kebakaran lahan; koordinasikan batas dengan Karantina Pertanian.",
        "risiko": "Tumpang tindih dengan AA/Karantina Pertanian dan AA/Kesehatan Hewan; nama 'Pelindungan Pertanian' terlalu luas bila tidak dipersempit.",
    },
    "SARM-DAERAH-16-021": {
        "dasar_regulasi": [
            "UU 23/2014 Lampiran AA (Pertanian) — bidang induk.",
            "UU 16/2006 tentang Sistem Penyuluhan Pertanian, Perikanan, dan Kehutanan.",
            "Inpres Nomor 3 Tahun 2025 — dikutip langsung oleh sumber usulan.",
        ],
        "urgensi": "Dua instansi mengusulkan (Kementan dan Pemerintah Kabupaten Kulon Progo); sumber menyebut pengalihan status kepegawaian penyuluh sebagai implementasi Inpres 3/2025.",
        "rekomendasi": "Tetapkan sub mandiri 'Penyuluhan Pertanian'; cantumkan pembagian kewenangan pusat/provinsi/kab-kota secara eksplisit.",
        "risiko": "Beririsan dengan AA/Sarana Pertanian; perlu pemisahan cakupan sarana versus kelembagaan penyuluh.",
    },
    "SARM-KL-01-004": {
        "dasar_regulasi": [
            "UU 23/2014 Lampiran F (Sosial) — bidang induk usulan.",
            "UU 23/2014 Lampiran A (Pendidikan) — lintas bidang yang harus dikoordinasikan.",
            "Usulan restrukturisasi KL-01-001 (7 subbidang Sosial) — payung nomenklatur.",
        ],
        "urgensi": "Dua record Kemensos mengusulkan pengelolaan pendidikan sekolah rakyat; belum ada payung sub di F maupun A.",
        "rekomendasi": "Tetapkan payung bidang F dengan koordinasi A; jadikan komponen resmi restrukturisasi KL-01-001 agar tidak dihitung ganda.",
        "risiko": "Potensi duplikasi dengan A/Manajemen Pendidikan dan dengan komponen KL-01-001; perlu satu keputusan owner.",
    },
    "SARM-KL-18-005": {
        "dasar_regulasi": [
            "UU 18/2017 tentang Pelindungan Pekerja Migran Indonesia — amanat pelindungan.",
            "UU 23/2014 Lampiran G (Tenaga Kerja) — bidang induk.",
        ],
        "urgensi": "Amanat UU 18/2017 belum memiliki sub pelindungan eksplisit; baseline G hanya memuat pelatihan, penempatan, hubungan industrial, dan pengawasan.",
        "rekomendasi": "Tetapkan sub 'Pelindungan Pekerja Migran Indonesia'; posisikan usulan fasilitas kesehatan (#09) dan kepulangan/rehabilitasi (#10) sebagai komponen di bawahnya.",
        "risiko": "Beririsan dengan G/Penempatan Tenaga Kerja; tiga usulan PMI (#09, #10, #11) berpotensi terfragmentasi bila tidak disatukan.",
    },
    "SARM-KL-07-001": {
        "dasar_regulasi": [
            "UU 13/2003 tentang Ketenagakerjaan — perencanaan tenaga kerja.",
            "UU 23/2014 Lampiran G (Tenaga Kerja) — bidang induk.",
        ],
        "urgensi": "Usulan eksplisit Kemnaker/Bappenas; baseline G tidak memiliki sub perencanaan dan pengembangan ketenagakerjaan.",
        "rekomendasi": "Tetapkan sub 'Perencanaan dan Pengembangan Ketenagakerjaan' dengan pembagian kewenangan pusat/provinsi/kab-kota.",
        "risiko": "Beririsan dengan G/Pelatihan Kerja dan Produktivitas Tenaga Kerja; perlu batas cakupan perencanaan versus pelaksanaan pelatihan.",
    },
    "SARM-KL-35-003": {
        "dasar_regulasi": [
            "UU 52/2009 tentang Perkembangan Kependudukan dan Pembangunan Keluarga.",
            "UU 23/2014 Lampiran N (Pengendalian Penduduk dan KB) — bidang induk.",
        ],
        "urgensi": "Usulan BKKBN menajamkan/menggantikan nomenklatur Keluarga Sejahtera; baseline N belum memiliki sub pembangunan keluarga.",
        "rekomendasi": "Tetapkan sub 'Pembangunan Keluarga' dengan pemetaan eksplisit dari N/Keluarga Sejahtera agar tidak terjadi duplikasi.",
        "risiko": "Tumpang tindih langsung dengan N/Keluarga Sejahtera; perlu keputusan apakah rename atau sub baru.",
    },
    "SARM-DAERAH-02-084": {
        "dasar_regulasi": [
            "UU 23/2014 Lampiran U (Persandian) — bidang induk.",
            "Mandat BSSN yang dirujuk sumber dan usulan KL-06-004.",
        ],
        "urgensi": "Baseline U hanya memuat persandian, akreditasi/sertifikasi, dan analisis sinyal; keamanan siber pemerintah daerah belum memiliki sub eksplisit.",
        "rekomendasi": "Tetapkan sub 'Keamanan Siber' dengan komponen CSIRT (#22); hindari dua sub terpisah bila owner memilih konsolidasi.",
        "risiko": "Beririsan dengan U/Persandian untuk Pengamanan Informasi dan U/Akreditasi dan Sertifikasi; rujukan hukum siber perlu verifikasi lanjutan.",
    },
    "SARM-KL-06-004": {
        "dasar_regulasi": [
            "UU 23/2014 Lampiran U (Persandian) — bidang induk.",
            "Mandat BSSN — penanganan insiden dan CSIRT.",
        ],
        "urgensi": "Penanganan insiden/CSIRT bersifat operasional dan belum memiliki sub eksplisit; sumber menyatakan dapat digabung dengan usulan Keamanan Siber.",
        "rekomendasi": "Posisikan sebagai komponen CSIRT di bawah sub Keamanan Siber; sajikan bersama #21 dalam satu paket keputusan.",
        "risiko": "Duplikasi dengan #21 bila dijadikan sub terpisah; perlu satu nomenklatur final.",
    },
}


def main():
    with open(VALIDASI, "r", encoding="utf-8") as f:
        data = json.load(f)
    priorities = [g for g in data["kelompok_baru"] if g["disposisi_final"] == "DIUSULKAN_PRIORITAS"]
    if len(priorities) != 8:
        raise SystemExit(f"Jumlah prioritas {len(priorities)} != 8")

    lines = [
        "# TASK-223 — Ringkasan 8 Usulan Prioritas",
        "",
        "**Tanggal:** 2026-10-18  ",
        "**Sifat:** bahan keputusan READ-ONLY; tidak ada perubahan skema Lampiran.  ",
        f"**Sumber:** `{VALIDASI}`  ",
        "**Baseline acuan:** 32 bidang eksisting + 164 sub-urusan (LINTAS_BIDANG dikecualikan).",
        "",
        "> Setiap ringkasan memuat dasar regulasi, instansi, kutipan verbatim, dan risiko tumpang tindih.",
        "> Kutipan dipotong pada batas tampilan; teks penuh dan hash tersedia di artefak validasi.",
        "",
        "---",
        "",
    ]

    for idx, grp in enumerate(priorities, 1):
        key = grp["id_grup"]
        meta = META[key]
        ev = grp["bukti"][0]
        quote = ev["kutipan_verbatim"]
        truncated = len(quote) > QUOTE_LIMIT
        quote = quote[:QUOTE_LIMIT] + (" … *(dipotong)*" if truncated else "")
        quote = quote.replace("\n", " ")

        lines += [
            f"## {idx}. {grp['bidang_induk_kode']} — {grp['nomenklatur_usulan']}",
            "",
            f"- **Grup katalog:** `{key}` · **Record:** {', '.join(f'`{r}`' for r in grp['record'])}",
            f"- **Bidang induk:** {grp['bidang_induk']} ({grp['bidang_induk_kode']})",
            f"- **Instansi:** {'; '.join(grp['instansi'])}",
            f"- **Disposisi awal → final:** {grp['disposisi_awal']} → {grp['disposisi_final']}",
            "",
            "**Dasar regulasi**",
            "",
        ]
        lines += [f"- {x}" for x in meta["dasar_regulasi"]]
        lines += [
            "",
            f"**Urgensi.** {meta['urgensi']}",
            "",
            "**Kutipan verbatim**",
            "",
            f"> {quote}",
            "",
            f"*Sumber: {ev['dokumen_sumber']} · {ev['halaman_sumber'] or 'halaman tidak tercantum di master'} · {ev['instansi']} · field `{ev['field_kutipan']}` · SHA256 `{ev['sha256_teks_penuh'][:16]}…`*",
            "",
            f"**Risiko tumpang tindih.** {meta['risiko']}",
            "",
            f"**Rekomendasi.** {meta['rekomendasi']}",
            "",
            "---",
            "",
        ]

    lines += [
        "## Rekapitulasi",
        "",
        "| # | Bidang | Usulan | Instansi utama | Risiko utama |",
        "| :--: | :--- | :--- | :--- | :--- |",
    ]
    for idx, grp in enumerate(priorities, 1):
        meta = META[grp["id_grup"]]
        lines.append(
            f"| {idx} | {grp['bidang_induk_kode']} | {grp['nomenklatur_usulan']} | "
            f"{grp['instansi'][0]} | {meta['risiko'].split(';')[0]} |"
        )
    lines += [
        "",
        "> Catatan: #21 dan #22 (Keamanan Siber/CSIRT) disarankan diputuskan sebagai satu paket. "
        "#07 dan #08 (Data Kesejahteraan Sosial/Sekolah Rakyat) merupakan komponen payung KL-01-001.",
        "",
    ]

    with open(OUTPUT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"✅ {OUTPUT} ({len(priorities)}/8 ringkasan)")


if __name__ == "__main__":
    main()
