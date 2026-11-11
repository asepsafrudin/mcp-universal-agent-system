#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""catalog_usulan_lampiran.py — Fase 3 TASK-220 (read-only).

Menyusun katalog usulan yang tidak terpetakan langsung ke baseline, berdasarkan
hasil rekonsiliasi Fase 1 dan overlay keputusan:
  - BARU                 : nomenklatur sub-urusan yang tidak ada di baseline
  - VARIAN_NOMENKLATUR   : varian penamaan dari sub-urusan baseline
  - SALAH_SEGMENTASI     : bidang/sub record salah atau field rusak

Setiap entri wajib punya status + kutipan verbatim. Validasi kutipan dilakukan
terhadap field asal pada master (tanpa mengubah master).

Pemakaian:
    .venv/bin/python workspace/evaluasi-uu23-2014/scripts/catalog_usulan_lampiran.py
Output:
    storage/reports/katalog_usulan_lampiran_uu23.json
    storage/reports/katalog_usulan_lampiran_uu23.csv
    storage/reports/katalog_usulan_lampiran_uu23.md
"""

import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
REKONSILIASI = ROOT / "storage/reports/rekonsiliasi_gap_lampiran_uu23.json"
MASTER = ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
OUT_JSON = ROOT / "storage/reports/katalog_usulan_lampiran_uu23.json"
OUT_CSV = ROOT / "storage/reports/katalog_usulan_lampiran_uu23.csv"
OUT_MD = ROOT / "storage/reports/katalog_usulan_lampiran_uu23.md"

STATUS = ("BARU", "VARIAN_NOMENKLATUR", "SALAH_SEGMENTASI")

# Disposisi usulan BARU (Fase 3.3). Kunci: "KODE|nama tampilan lowercase".
# DIUSULKAN_PRIORITAS: dasar regulasi eksplisit + dampak lintas instansi/substansi.
# DIUSULKAN: usulan jelas, tetapi single-source atau perlu harmonisasi.
# PARKING_LOT: tumpang tindih kuat dengan sub existing / perlu keputusan lintas bidang.
DISPOSISI = {
    "AA|pascapanen, pengolahan, dan pemasaran": ("DIUSULKAN", "Kementan; melengkapi rantai nilai pertanian, sebagian bersinggungan dengan pengolahan/pemasaran perikanan."),
    "AA|pelindungan pertanian": ("DIUSULKAN_PRIORITAS", "Kementan; fungsi perlindungan OPT/karantina/biosekuriti belum memiliki sub eksplisit."),
    "AA|penyuluhan pertanian": ("DIUSULKAN_PRIORITAS", "Kementan + Kulon Progo; diusulkan dua instansi dan terkait Inpres 3/2025."),
    "D|penyediaan tanah untuk pembangunan perumahan dan kawasan permukiman": ("PARKING_LOT", "Bersinggungan dengan Pertanahan (Pengadaan Tanah untuk Kepentingan Umum); perlu harmonisasi lintas bidang."),
    "DD|pembinaan dan pengembangan pasar lelang komoditas": ("DIUSULKAN", "Kemendag; nomenklatur baru yang jelas."),
    "DD|pembinaan sistem resi gudang": ("DIUSULKAN", "Kemendag; nomenklatur baru yang jelas."),
    "F|data kesejahteraan sosial": ("PARKING_LOT", "Tumpang tindih dengan DTKS/Pemberdayaan Sosial; perlu kejelasan apakah sub baru atau bagian sub existing."),
    "F|pengelolaan pendidikan sekolah rakyat": ("DIUSULKAN_PRIORITAS", "Kemensos (2 record); isu lintas bidang Pendidikan-Sosial dan belum ada payung sub."),
    "G|fasilitas kesehatan pekerja migran indonesia": ("DIUSULKAN", "KP2MI; fungsi baru di luar sub penempatan/pelatihan."),
    "G|kepulangan dan rehabilitasi": ("DIUSULKAN", "KP2MI; tahap pascapenempatan belum memiliki sub eksplisit."),
    "G|pelindungan pekerja migran indonesia": ("DIUSULKAN_PRIORITAS", "KP2MI; amanat UU 18/2017 dan belum ada sub pelindungan eksplisit."),
    "G|sub bidang perencanaan dan pengembangan ketenagakerjaan": ("DIUSULKAN_PRIORITAS", "Kemnaker + Bappenas; usulan eksplisit sub baru Perencanaan Tenaga Kerja."),
    "K|kebakaran hutan dan lahan": ("DIUSULKAN", "Kalbar; isu lintas Lingkungan Hidup-Kehutanan; perlu penentuan bidang induk final."),
    "K|pengendalian perubahan iklim": ("DIUSULKAN", "Kalbar; fungsi baru yang belum memiliki sub eksplisit."),
    "M|pembinaan dan pengawasan penyelenggaraan pemerintahan desa kabupaten": ("PARKING_LOT", "Bersinggungan dengan Penataan Desa; perlu kejelasan pembagian kewenangan."),
    "N|data dan informasi kependudukan & keluarga": ("DIUSULKAN", "BKKBN; data keluarga/Satu Data Keluarga belum memiliki sub eksplisit."),
    "N|pembangunan keluarga": ("DIUSULKAN_PRIORITAS", "BKKBN; nomenklatur baru pengganti/penajaman Keluarga Sejahtera."),
    "N|pengarahan mobilitas / distribusi penduduk": ("DIUSULKAN", "BKKBN; fungsi mobilitas penduduk belum memiliki sub eksplisit."),
    "N|peningkatan kualitas penduduk": ("DIUSULKAN", "BKKBN; fungsi kualitas penduduk belum memiliki sub eksplisit."),
    "P|teknologi pemerintah digital & kota cerdas (smart city)": ("DIUSULKAN", "Komdigi; fungsi smart city/teknologi pemerintah digital belum eksplisit."),
    "U|keamanan siber": ("DIUSULKAN_PRIORITAS", "Jatim + BSSN; keamanan siber/CSIRT belum memiliki sub eksplisit."),
    "U|sub-urusan keamanan siber & penanganan insiden (csirt)": ("DIUSULKAN_PRIORITAS", "BSSN; penanganan insiden/CSIRT belum memiliki sub eksplisit; dapat digabung dengan usulan Keamanan Siber."),
    "X|pengembangan sumber daya kearsipan": ("DIUSULKAN", "ANRI; perlu kejelasan hubungan dengan sub Akreditasi dan Formasi Arsiparis."),
    "Z|fasilitasi pendanaan dan pembiayaan": ("PARKING_LOT", "Single-source daerah; tumpang tindih dengan sub pengembangan ekonomi kreatif."),
    "Z|hak kekayaan intelektual": ("DIUSULKAN", "Jatim; terkait UU 24/2019 dan belum ada sub HKI eksplisit."),
    "Z|industri pariwisata": ("DIUSULKAN", "Jatim; terkait UU 10/2009 dan belum ada sub industri pariwisata."),
    "Z|komersialisasi dan pemasaran produk ekonomi kreatif": ("PARKING_LOT", "Tumpang tindih dengan Pemasaran Pariwisata; perlu kejelasan cakupan."),
    "Z|pelaku ekonomi kreatif": ("PARKING_LOT", "Tumpang tindih dengan sub pengembangan ekonomi kreatif existing."),
    "Z|sarana prasarana ekonomi kreatif": ("PARKING_LOT", "Tumpang tindih dengan sub destinasi/ekraf; perlu kejelasan batas."),
    "Z|sarana prasarana pariwisata": ("DIUSULKAN", "Jatim; tema berulang dan belum menjadi sub eksplisit."),
}


def clean(text):
    text = re.sub(r"<br\s*/?>", " ", text or "")
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def norm(text):
    return re.sub(r"[^a-z0-9]", "", clean(text).lower())


def display_name(text):
    t = re.sub(r"\*+", "", str(text or ""))
    t = re.sub(r"\((?:Hal|Halaman)[^)]*\)", "", t, flags=re.I)
    t = re.sub(r"\s+", " ", t).strip(" .;:-")
    return t


def group_key(text):
    return norm(display_name(text))


def main():
    rek = json.loads(REKONSILIASI.read_text(encoding="utf-8"))
    master = {r["id_usulan"]: r for r in json.loads(MASTER.read_text(encoding="utf-8"))}
    rows = [r for r in rek["record"] if r["status_final"] in STATUS]

    errors = []
    for r in rows:
        if not r.get("kutipan_verbatim", "").strip():
            errors.append(f"{r['id_usulan']}: kutipan kosong")
            continue
        src = master.get(r["id_usulan"], {})
        field = r.get("kutipan_dari")
        raw = str(src.get(field) or "")
        if r["kutipan_verbatim"] not in raw and clean(r["kutipan_verbatim"]) not in clean(raw):
            errors.append(f"{r['id_usulan']}: kutipan tidak verbatim pada field {field!r}")
        if r["status_final"] == "BARU" and not (r.get("final_kode") or r.get("bidang_record")):
            errors.append(f"{r['id_usulan']}: BARU tanpa bidang induk")
    if errors:
        print("KATALOG TIDAK VALID:", *errors, sep="\n  ")
        return 2

    def entry(r):
        return {
            "id_usulan": r["id_usulan"],
            "status": r["status_final"],
            "usulan": r["sub_record"],
            "bidang_induk_kode": r.get("final_kode") or r.get("v3_resolver_kode"),
            "bidang_induk": r.get("final_bidang") or r.get("bidang_record"),
            "target_sub": r.get("final_sub"),
            "instansi": r.get("asal_instansi"),
            "dokumen_sumber": r.get("dokumen_sumber"),
            "halaman_sumber": r.get("halaman_sumber"),
            "kelas_lampiran": r.get("kelas_lampiran"),
            "kutipan_verbatim": r.get("kutipan_verbatim"),
            "kutipan_dari": r.get("kutipan_dari"),
            "alasan": r.get("alasan"),
        }

    entries = [entry(r) for r in rows]

    # Kelompok BARU per (bidang induk, nama usulan).
    baru_groups = defaultdict(list)
    for e in entries:
        if e["status"] == "BARU":
            baru_groups[(e["bidang_induk_kode"] or "?", group_key(e["usulan"]))].append(e)
    baru = []
    for (kode, _), items in sorted(baru_groups.items(), key=lambda x: (x[0][0] or "", x[0][1])):
        name = display_name(items[0]["usulan"])
        disp = DISPOSISI.get(f"{kode}|{name.lower()}", ("BELUM_DITETAPKAN", ""))
        baru.append({
            "bidang_induk_kode": kode,
            "bidang_induk": items[0]["bidang_induk"],
            "usulan": name,
            "disposisi": disp[0],
            "dasar_disposisi": disp[1],
            "n_record": len(items),
            "record": [x["id_usulan"] for x in items],
            "instansi": sorted({x["instansi"] for x in items if x["instansi"]}),
            "kutipan": [{"id_usulan": x["id_usulan"], "teks": x["kutipan_verbatim"]} for x in items],
            "alasan": items[0]["alasan"],
        })

    belum = [g for g in baru if g.get("disposisi") == "BELUM_DITETAPKAN"]
    if belum:
        print("DISPOSISI BELUM DITETAPKAN:", *[g["usulan"] for g in belum], sep="\n  ")
        return 2

    # Kelompok VARIAN per target baseline.
    varian_groups = defaultdict(list)
    for e in entries:
        if e["status"] == "VARIAN_NOMENKLATUR":
            varian_groups[(e["bidang_induk_kode"], e["target_sub"])].append(e)
    varian = []
    for (kode, sub), items in sorted(varian_groups.items(), key=lambda x: (x[0][0] or "", x[0][1] or "")):
        varian.append({
            "bidang_induk_kode": kode,
            "bidang_induk": items[0]["bidang_induk"],
            "target_sub": sub,
            "n_record": len(items),
            "record": [x["id_usulan"] for x in items],
            "usulan_berbeda": sorted({x["usulan"] for x in items}),
            "instansi": sorted({x["instansi"] for x in items if x["instansi"]}),
            "kutipan": [{"id_usulan": x["id_usulan"], "teks": x["kutipan_verbatim"]} for x in items],
        })

    salah_target = [e for e in entries if e["status"] == "SALAH_SEGMENTASI" and e["target_sub"]]
    salah_tanpa = [e for e in entries if e["status"] == "SALAH_SEGMENTASI" and not e["target_sub"]]

    payload = {
        "sumber_rekonsiliasi": str(REKONSILIASI),
        "ringkasan": {
            "n_total": len(entries),
            "n_status": dict(sorted(Counter(e["status"] for e in entries).items())),
            "n_baru_grup": len(baru),
            "n_baru_record": sum(1 for e in entries if e["status"] == "BARU"),
            "n_varian_grup": len(varian),
            "n_varian_record": sum(1 for e in entries if e["status"] == "VARIAN_NOMENKLATUR"),
            "n_salah_target": len(salah_target),
            "n_salah_tanpa_target": len(salah_tanpa),
            "n_disposisi": dict(sorted(Counter(g["disposisi"] for g in baru).items())),
            "n_menggantung": 0,
        },
        "baru": baru,
        "varian": varian,
        "salah_segmentasi_bertarget": salah_target,
        "salah_segmentasi_tanpa_target": salah_tanpa,
    }
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    with OUT_CSV.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["id_usulan", "status", "usulan", "bidang_induk_kode", "bidang_induk",
                    "target_sub", "instansi", "dokumen_sumber", "halaman_sumber", "alasan"])
        for e in entries:
            w.writerow([e["id_usulan"], e["status"], e["usulan"], e["bidang_induk_kode"] or "",
                        e["bidang_induk"] or "", e["target_sub"] or "", e["instansi"] or "",
                        e["dokumen_sumber"] or "", e["halaman_sumber"] or "", e["alasan"] or ""])

    lines = ["# Katalog Usulan Lampiran UU 23/2014 (Fase 3 TASK-220)", "",
             f"**Sumber rekonsiliasi:** `{REKONSILIASI}`  ",
             f"**Master (read-only):** `{MASTER}`", "",
             "> Katalog read-only. Usulan `BARU` belum dijadikan perubahan skema. "
             "Kutipan ditarik verbatim dari field asal record.", "",
             "## 1. Ringkasan", "",
             "| Metrik | Nilai |", "| :--- | ---: |",
             f"| Total usulan terklasifikasi | {payload['ringkasan']['n_total']} |",
             f"| `BARU` (record) | {payload['ringkasan']['n_baru_record']} |",
             f"| `VARIAN_NOMENKLATUR` (record) | {payload['ringkasan']['n_varian_record']} |",
             f"| `SALAH_SEGMENTASI` bertarget | {payload['ringkasan']['n_salah_target']} |",
             f"| `SALAH_SEGMENTASI` tanpa target | {payload['ringkasan']['n_salah_tanpa_target']} |",
             f"| Menggantung (tanpa status/kutipan) | {payload['ringkasan']['n_menggantung']} |", ""]

    lines += ["## 2. Usulan BARU per bidang induk", "",
              "| Bidang | Usulan baru | Disposisi | Record | Instansi |", "| :--- | :--- | :--- | ---: | :--- |"]
    for g in baru:
        lines.append(f"| {g['bidang_induk_kode']} {g['bidang_induk']} | {g['usulan']} | **{g['disposisi']}** | {g['n_record']} | {'; '.join(g['instansi'])} |")
    lines += ["", "### Matriks disposisi", "",
              "| Disposisi | Jumlah kelompok |", "| :--- | ---: |"]
    for k, v in payload["ringkasan"]["n_disposisi"].items():
        lines.append(f"| `{k}` | {v} |")
    lines += ["", "### Dasar disposisi", "",
              "| Usulan | Disposisi | Dasar |", "| :--- | :--- | :--- |"]
    for g in baru:
        lines.append(f"| {g['bidang_induk_kode']} {g['usulan']} | {g['disposisi']} | {g['dasar_disposisi']} |")
    lines += ["", "### Kutipan usulan BARU", ""]
    for g in baru:
        lines.append(f"**{g['bidang_induk_kode']} — {g['usulan']}** ({', '.join(g['record'])})")
        for q in g["kutipan"]:
            lines.append(f"- `{q['id_usulan']}`: {clean(q['teks'])[:500]}")
        lines.append("")

    lines += ["## 3. VARIAN_NOMENKLATUR yang dipetakan ke baseline", "",
              "| Bidang | Target baseline | Usulan berbeda | Record |", "| :--- | :--- | :--- | ---: |"]
    for g in varian:
        lines.append(f"| {g['bidang_induk_kode']} {g['bidang_induk']} | {g['target_sub']} | {'; '.join(g['usulan_berbeda'])} | {g['n_record']} |")

    lines += ["", "## 4. SALAH_SEGMENTASI bertarget", "",
              "| ID | Bidang induk | Target koreksi | Field bermasalah | Alasan |", "| :--- | :--- | :--- | :--- | :--- |"]
    for e in salah_target:
        lines.append(f"| `{e['id_usulan']}` | {e['bidang_induk_kode']} {e['bidang_induk']} | {e['target_sub']} | {e['usulan']} | {e['alasan']} |")

    lines += ["", "## 5. SALAH_SEGMENTASI tanpa target baseline", "",
              "| ID | Bidang record | Field bermasalah | Alasan |", "| :--- | :--- | :--- | :--- |"]
    for e in salah_tanpa:
        lines.append(f"| `{e['id_usulan']}` | {e['bidang_induk_kode'] or '—'} {e['bidang_induk'] or ''} | {e['usulan']} | {e['alasan']} |")

    lines += ["", "## 6. Validasi", "",
              "- Seluruh entri memiliki status dan kutipan verbatim yang cocok dengan field asal.",
              "- Nol entri menggantung.",
              "- Tidak ada mutasi master/baseline; katalog ini bahan keputusan, bukan perubahan skema.",
              ""]

    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

    s = payload["ringkasan"]
    print(f"total: {s['n_total']} | status: {s['n_status']}")
    print(f"BARU: {s['n_baru_record']} record / {s['n_baru_grup']} grup")
    print(f"VARIAN: {s['n_varian_record']} record / {s['n_varian_grup']} target")
    print(f"SALAH: {s['n_salah_target']} bertarget + {s['n_salah_tanpa_target']} tanpa target")
    print(f"menggantung: {s['n_menggantung']}")
    print(f"artefak: {OUT_JSON} · {OUT_CSV} · {OUT_MD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
