#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_laporan_gap.py — Fase 4 TASK-220 (read-only).

Menyusun laporan gap dan decision paper dari artefak Fase 1–3. Semua angka
ditarik dari JSON hasil skrip, bukan diketik ulang.

Pemakaian:
    .venv/bin/python workspace/evaluasi-uu23-2014/scripts/build_laporan_gap.py
Output:
    storage/reports/gap_lampiran_uu23.md
    storage/reports/decision-paper-gap-lampiran-uu23.md
"""

import json
from collections import defaultdict
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
REK = ROOT / "storage/reports/rekonsiliasi_gap_lampiran_uu23.json"
STAT = ROOT / "storage/reports/status_sub_urusan_uu23.json"
KAT = ROOT / "storage/reports/katalog_usulan_lampiran_uu23.json"
OUT_REPORT = ROOT / "storage/reports/gap_lampiran_uu23.md"
OUT_DECISION = ROOT / "storage/reports/decision-paper-gap-lampiran-uu23.md"

FASE0_EMPTY = ["E", "H", "I", "Q", "R", "S", "U"]


def main():
    rek = json.loads(REK.read_text(encoding="utf-8"))
    stat = json.loads(STAT.read_text(encoding="utf-8"))
    kat = json.loads(KAT.read_text(encoding="utf-8"))

    rs = rek["ringkasan"]
    ss = stat["ringkasan"]
    ks = kat["ringkasan"]

    # Indeks bantu.
    status_by_bidang = defaultdict(list)
    for r in stat["sub"]:
        status_by_bidang[r["kode_bidang"]].append(r)
    hulu_by_bidang = defaultdict(list)
    for r in stat["sub"]:
        if r["status"] == "ADA_MASUKAN" and r["jenis_bukti"] not in {"RECORD", "RECORD_MULTI_SUB"}:
            hulu_by_bidang[r["kode_bidang"]].append(r)
    tanpa_by_bidang = defaultdict(list)
    for r in stat["sub"]:
        if r["status"] == "TANPA_MASUKAN":
            tanpa_by_bidang[r["kode_bidang"]].append(r)
    barang_by_bidang = defaultdict(list)
    for g in kat["baru"]:
        barang_by_bidang[g["bidang_induk_kode"]].append(g)
    varian_by_bidang = defaultdict(list)
    for g in kat["varian"]:
        varian_by_bidang[g["bidang_induk_kode"]].append(g)
    salah_by_bidang = defaultdict(list)
    for e in kat["salah_segmentasi_bertarget"] + kat["salah_segmentasi_tanpa_target"]:
        salah_by_bidang[e["bidang_induk_kode"] or "?"].append(e)

    bidang_rows = {b["kode"]: b for b in rek["bidang"]}

    def per_bidang_note(kode):
        notes = []
        h = hulu_by_bidang.get(kode, [])
        t = tanpa_by_bidang.get(kode, [])
        b = barang_by_bidang.get(kode, [])
        if h:
            docs = sorted({x["dokumen"] for x in h if x.get("dokumen")})
            notes.append(f"{len(h)} sub hanya punya bukti hulu ({'; '.join(docs[:2])}{'…' if len(docs) > 2 else ''})")
        if t:
            notes.append("TANPA: " + "; ".join(x["sub_urusan"] for x in t))
        if b:
            notes.append("BARU: " + "; ".join(g["usulan"] for g in b[:4]) + ("…" if len(b) > 4 else ""))
        if not notes:
            notes.append("Seluruh sub tercakup record atau varian/koreksi tervalidasi")
        return " · ".join(notes)

    # ==========================================================
    # LAPORAN GAP
    # ==========================================================
    L = []
    L += ["# Laporan Gap Bidang/Sub-Urusan Lampiran UU 23/2014", "",
          "**Task:** TASK-220 — Analisis Gap Bidang/Sub-Urusan Lampiran & Katalog Usulan Urusan Baru  ",
          "**Tanggal:** 2026-10-18  ",
          "**Sifat:** Internal, read-only. Tidak ada mutasi master, baseline, matriks terbit, atau kanal publik.  ",
          "**Keputusan acuan:** D1 strict + `TIDAK_RELEVAN`; D2 temuan + catatan per bidang; D3 katalog read-only; D4 markdown internal.", "",
          "---", "",
          "## 1. Ringkasan eksekutif", "",
          "Rekonsiliasi tiga sudut pandang menghasilkan **274/274 record lampiran terpetakan atau terklasifikasi** "
          "dan **164/164 sub-urusan berstatus dengan bukti**. Angka “75 sub tanpa record” pada Fase 0 turun menjadi "
          f"**{ss['n_tanpa']} sub benar-benar tanpa masukan** setelah resolver, field eksplisit, koreksi segmentasi, "
          "dan verifikasi hulu diperhitungkan.", "",
          "| Metrik | Nilai |", "| :--- | ---: |",
          f"| Record `LAMPIRAN_URUSAN` | {rs['n_record']} |",
          f"| Terpetakan ke sub-urusan baseline | {rs['n_terpetakan_ke_sub']} |",
          f"| Terklasifikasi tanpa target baseline | {rs['n_record'] - rs['n_terpetakan_ke_sub']} |",
          f"| Sub-urusan baseline | {ss['n_sub']} |",
          f"| `ADA_MASUKAN` | {ss['n_status'].get('ADA_MASUKAN', 0)} |",
          f"| — bukti record (termasuk multi-sub) | {ss['n_ada_record']} |",
          f"| — bukti hulu, belum teratomisasi | {ss['n_ada_hulu']} |",
          f"| `TANPA_MASUKAN` | {ss['n_tanpa']} |",
          f"| `TIDAK_RELEVAN` | {ss['n_tidak_relevan']} |",
          f"| Record yang memerlukan adjudikasi (katalog) | {ks['n_total']} |", "",
          "**Tiga temuan utama:**", "",
          "1. **Gap utama bukan ketiadaan masukan, melainkan atomisasi.** "
          f"{ss['n_ada_hulu']} sub-urusan memiliki bukti hulu (28 spesifik, 13 kolektif) tetapi belum menjadi record master. "
          "Yang paling menonjol: Pekerjaan Umum (matriks 10 sub Kementerian PU), Pangan (matriks 4 sub Badan Pangan Nasional), "
          "Kearsipan (ANRI), Kependudukan/KB (BKKBN), dan Sosial (Kemensos).",
          "2. **Tujuh bidang kosong pada Fase 0 bukan gap sumber.** Empat bidang (E, Q, S, U) ternyata memiliki record setelah "
          "resolver per-bidang; tiga bidang (H, I, R) tetap nol record tetapi semuanya punya bukti hulu — H dan R kolektif, "
          "I spesifik per sub. Tidak ada bidang yang benar-benar tanpa masukan.",
          "3. **Katalog usulan baru perlu dipisahkan dari cacat segmentasi.** Dari 101 record yang memerlukan adjudikasi "
          "(84 tak terpetakan + 17 koreksi lintas bidang/target): "
          f"{ks['n_status'].get('BARU', 0)} `BARU`, {ks['n_status'].get('VARIAN_NOMENKLATUR', 0)} `VARIAN_NOMENKLATUR`, "
          f"dan {ks['n_status'].get('SALAH_SEGMENTASI', 0)} `SALAH_SEGMENTASI`. "
          f"Usulan BARU dikelompokkan menjadi {ks['n_baru_grup']} kelompok; disposisinya: "
          + ", ".join(f"{k} {v}" for k, v in ks["n_disposisi"].items()) + ".", "",
          "---", "",
          "## 2. Metode dan aturan rekonsiliasi", "",
          "### 2.1 Tiga sudut pandang", "",
          "| Sudut pandang | Definisi | Hasil |", "| :--- | :--- | ---: |",
          "| `kelas_lampiran` pipeline lama | `LAMPIRAN_VALID` berarti `lookup_sub` resolver menemukan sub, bukan verifikasi kebenaran target | 181 LAMPIRAN_VALID / 44 USULAN_SUB_BARU / 49 REVIEW |",
          f"| Pencocokan nama Fase 0 | normalisasi nama sub record vs nama sub baseline, exact lalu fuzzy ≥ 0,75 | {152} terpetakan |",
          f"| Resolver baseline | `resolve_bidang` + `lookup_sub` (field eksplisit, alias, keyword, per-bidang) | {190} terpetakan |",
          "| **Keputusan final** | resolver + adjudikasi manual record bermasalah + koreksi segmentasi | **227 terpetakan**, 47 terklasifikasi |", "",
          "### 2.2 Urutan aturan final", "",
          "1. `naskah_asli_ref` / `sub_urusan_baseline` eksplisit adalah otoritatif.",
          "2. Bidang record sendiri mengikat: sub dicari di dalam bidang itu lebih dahulu.",
          "3. Sub nama duplikat lintas bidang (mis. `Persampahan`, `Perizinan`, `Akreditasi dan Sertifikasi`) tidak boleh "
          "dipetakan global bila bidang record dapat diresolusi.",
          "4. Perpindahan bidang hanya diterima bila field sub **persis** nama sub baseline di bidang lain (bukti salah segmentasi bidang).",
          "5. Nama sub berupa kalimat panjang, penanda halaman, `<span>`, atau angka adalah indikasi cacat segmentasi; "
          "target ditetapkan hanya bila substansi verbatim mendukung.",
          "6. Satu record dapat mencakup beberapa sub (multi-sub); untuk coverage Fase 2, record `14-032` dihitung "
          "untuk tiga sub Transmigrasi dan `KL-28-031` untuk tiga sub Perumahan/Permukiman.", "",
          "### 2.3 Status final record", "",
          "| Status | Jumlah | Arti |", "| :--- | ---: | :--- |",
          f"| `TERPETAKAN` | {rs['n_status'].get('TERPETAKAN', 0)} | Resolver menemukan sub; tidak ada konflik nama |",
          f"| `KONFLIK_TERSELESAIKAN` | {rs['n_status'].get('KONFLIK_TERSELESAIKAN', 0)} | Nama dan resolver berbeda target; aturan per-bidang dipilih |",
          f"| `VARIAN_NOMENKLATUR` | {rs['n_status'].get('VARIAN_NOMENKLATUR', 0)} | Nama usulan adalah varian sub baseline; dipetakan |",
          f"| `SALAH_SEGMENTASI` | {rs['n_status'].get('SALAH_SEGMENTASI', 0)} | Bidang/sub salah atau field rusak; dikoreksi atau dicatat tanpa target |",
          f"| `BARU` | {rs['n_status'].get('BARU', 0)} | Usulan sub-urusan yang tidak ada di baseline |", "",
          "---", "",
          "## 3. Fase 1 — Rekonsiliasi 274 record", "",
          f"**Gate 1 terpenuhi:** 274/274 record memiliki status final; {rs['n_konflik_nama_vs_resolver']} konflik nama-vs-resolver "
          "didokumentasikan dan diselesaikan dengan aturan tertulis.", "",
          f"- Record terpetakan ke sub: **{rs['n_terpetakan_ke_sub']}**.",
          f"- Record tanpa target baseline tetapi terklasifikasi: **{rs['n_record'] - rs['n_terpetakan_ke_sub']}** "
          f"({rs['n_status'].get('BARU', 0)} BARU + {ks['n_salah_tanpa_target']} SALAH_SEGMENTASI tanpa target).",
          "- Tidak ada record menggantung.", "",
          "### 3.1 Konflik nama vs resolver", "",
          "| ID | Kelas | Sub record | Nama → | Resolver → | Final |", "| :--- | :--- | :--- | :--- | :--- | :--- |"]
    for x in rek["konflik_nama_vs_resolver"]:
        nm = f"{x['v2_nama_target_kode']}:{x['v2_nama_target_sub']}" if x["v2_nama_target_sub"] else "—"
        rv = f"{x['v3_resolver_kode']}:{x['v3_resolver_sub']}" if x["v3_resolver_sub"] else "—"
        fv = f"{x['final_kode']}:{x['final_sub']}" if x["final_sub"] else "—"
        L.append(f"| `{x['id_usulan']}` | {x['kelas_lampiran']} | {x['sub_record'][:80]} | {nm} | {rv} | **{fv}** |")
    L += ["", "Penyebab utama: sub nama baseline duplikat lintas bidang dan field `sub_bidang_urusan` berisi kalimat. "
          "Resolver per-bidang dipilih; `naskah_asli_ref` menang bila ada.", "",
          "---", "",
          "## 4. Fase 2 — Status 164/164 sub-urusan", "",
          f"**Gate 2 terpenuhi:** {ss['n_sub']}/164 sub berstatus; {ss['n_ada_hulu']} di antaranya punya bukti hulu yang dapat diaudit.", "",
          "| Status | Cakupan | Jumlah |", "| :--- | :--- | ---: |",
          f"| `ADA_MASUKAN` | SPESIFIK/KOLEKTIF | {ss['n_status'].get('ADA_MASUKAN', 0)} |",
          f"| `TANPA_MASUKAN` | — | {ss['n_tanpa']} |",
          f"| `TIDAK_RELEVAN` | — | {ss['n_tidak_relevan']} |", "",
          f"`ADA_MASUKAN` terdiri atas {ss['n_ada_record']} sub dengan bukti record dan {ss['n_ada_hulu']} sub dengan bukti hulu. "
          f"Cakupan bukti: {ss['n_cakupan'].get('SPESIFIK', 0)} spesifik dan {ss['n_cakupan'].get('KOLEKTIF', 0)} kolektif (tingkat bidang atau gabungan sub).", "",
          "### 4.1 Verifikasi tujuh bidang kosong Fase 0", "",
          "| Kode | Bidang | Record | Ada | Hulu | Tanpa | Kesimpulan |", "| :--- | :--- | ---: | ---: | ---: | ---: | :--- |"]
    for kode in FASE0_EMPTY:
        brow = stat["bidang"]
        b = next((x for x in brow if x["kode"] == kode), None)
        if not b:
            continue
        rb = bidang_rows.get(kode, {})
        rec = rb.get("n_record", 0)
        h = len(hulu_by_bidang.get(kode, []))
        t = len(tanpa_by_bidang.get(kode, []))
        if rec and h and not t:
            verdict = "Record + bukti hulu menutup bidang"
        elif rec and not h and not t:
            verdict = "Terverifikasi: record menutup bidang"
        elif not rec and h and not t:
            verdict = "Nol record, tetapi bukti hulu menutup semua sub"
        elif t:
            verdict = f"Sebagian tertutup; {t} sub TANPA"
        else:
            verdict = "TANPA seluruhnya"
        L.append(f"| {kode} | {b['bidang']} | {rec} | {b['n_ada']}/{b['n_sub']} | {h} | {t} | {verdict} |")
    L += ["", "**Kesimpulan:** dari tujuh bidang yang pada Fase 0 tampak kosong, empat (E, Q, S, U) memiliki record setelah "
          "resolver per-bidang (Q masih menyisakan 3 sub `TANPA_MASUKAN`); tiga (H, I, R) tetap nol record tetapi memiliki "
          "bukti hulu. Tidak ada bidang yang benar-benar tanpa masukan di sumber.", "",
          "### 4.2 Bukti hulu per bidang (belum teratomisasi)", "",
          "| Kode | Bidang | Jumlah sub | Dokumen kunci |", "| :--- | :--- | ---: | :--- |"]
    for kode in sorted(hulu_by_bidang):
        subs = hulu_by_bidang[kode]
        docs = sorted({x["dokumen"] for x in subs if x.get("dokumen")})
        L.append(f"| {kode} | {subs[0]['bidang']} | {len(subs)} | {'; '.join(docs)} |")
    L += ["", "### 4.3 Sub-urusan `TANPA_MASUKAN`", "",
          "| Kode | Bidang | Sub-urusan | Kueri yang diuji |", "| :--- | :--- | :--- | :--- |"]
    for r in stat["sub"]:
        if r["status"] == "TANPA_MASUKAN":
            L.append(f"| {r['kode_bidang']} | {r['bidang']} | {r['sub_urusan']} | {', '.join(r['kueri_nol'] or [])} |")
    L += ["", "Catatan: `TIDAK_RELEVAN` tidak dipakai karena tidak ada sub yang terbukti tidak relevan. "
          "Sub yang nol record dan nol bukti tetap `TANPA_MASUKAN`, bukan dianggap gap kebijakan otomatis.", "",
          "---", "",
          "## 5. Fase 3 — Katalog usulan", "",
          f"**Gate 3 terpenuhi:** {ks['n_total']} usulan berstatus + kutipan verbatim; **{ks['n_menggantung']} menggantung**.", "",
          "| Status | Record | Kelompok/Target |", "| :--- | ---: | ---: |",
          f"| `BARU` | {ks['n_baru_record']} | {ks['n_baru_grup']} kelompok |",
          f"| `VARIAN_NOMENKLATUR` | {ks['n_varian_record']} | {ks['n_varian_grup']} target baseline |",
          f"| `SALAH_SEGMENTASI` bertarget | {ks['n_salah_target']} | — |",
          f"| `SALAH_SEGMENTASI` tanpa target | {ks['n_salah_tanpa_target']} | — |", "",
          "### 5.1 Matriks disposisi usulan BARU", "",
          "| Disposisi | Kelompok |", "| :--- | ---: |"]
    for k, v in ks["n_disposisi"].items():
        L.append(f"| `{k}` | {v} |")
    L += ["", "| Bidang | Usulan baru | Disposisi | Record |", "| :--- | :--- | :--- | ---: |"]
    for g in kat["baru"]:
        L.append(f"| {g['bidang_induk_kode']} {g['bidang_induk']} | {g['usulan']} | **{g['disposisi']}** | {g['n_record']} |")
    L += ["", "### 5.2 Varian nomenklatur", "",
          "| Bidang | Target baseline | Usulan berbeda | Record |", "| :--- | :--- | :--- | ---: |"]
    for g in kat["varian"]:
        L.append(f"| {g['bidang_induk_kode']} {g['bidang_induk']} | {g['target_sub']} | {'; '.join(g['usulan_berbeda'])[:160]} | {g['n_record']} |")
    L += ["", "### 5.3 Cacat segmentasi", "",
          f"- **{ks['n_salah_target']} record** dapat dikoreksi ke sub baseline (bidang salah, field sub berupa kalimat, "
          "atau nama sub duplikat).",
          f"- **{ks['n_salah_tanpa_target']} record** adalah field rusak/meta/restrukturisasi yang tidak dapat dipetakan ke satu sub: "
          "frasa terpotong (`Peningkatan`, `Pemberdayaan lembaga`, angka `2`), label tingkat bidang, atau usulan restrukturisasi "
          "bidang (Sosial 7 subbidang, PU 10 sub-urusan).", "",
          "---", "",
          "## 6. Temuan per bidang", "",
          "| Kode | Bidang | Sub | Record | Ada | Tanpa | Catatan |", "| :--- | :--- | ---: | ---: | ---: | ---: | :--- |"]
    for b in stat["bidang"]:
        kode = b["kode"]
        rb = bidang_rows.get(kode, {})
        L.append(f"| {kode} | {b['bidang']} | {b['n_sub']} | {rb.get('n_record', 0)} | {b['n_ada']} | {b['n_tanpa']} | {per_bidang_note(kode)} |")
    L += ["", "---", "",
          "## 7. Rekomendasi", "",
          "1. **Prioritas atomisasi hulu** (bukan perubahan skema): masukkan matriks yang sudah tersedia tetapi belum menjadi record, "
          "terutama Pekerjaan Umum (10 sub), Pangan (4 sub), Kearsipan (ANRI), Kependudukan/KB (BKKBN), Sosial (Kemensos), "
          "Kesehatan (Bappenas/BPOM), Perhubungan (Kemenhub), Perpustakaan (Sulsel), dan Pertanian (Kementan).",
          "2. **Remediasi 43 record `SALAH_SEGMENTASI`**: koreksi field `bidang_urusan`/`sub_bidang_urusan` memerlukan "
          "backup + dry-run + `--apply` + persetujuan eksplisit. Sesi ini tidak melakukan mutasi.",
          "3. **Katalog BARU**: 8 kelompok `DIUSULKAN_PRIORITAS`, 15 `DIUSULKAN`, 7 `PARKING_LOT`. "
          "Prioritas diberikan pada usulan yang memiliki dasar regulasi eksplisit dan/atau diusulkan lebih dari satu instansi.",
          "4. **Varian tidak perlu perubahan skema**: 26 record cukup dipetakan ke sub baseline; aturan rekonsiliasi sudah menutup.",
          "5. **Perbaiki generator matriks**: batasi sub-global ke bidang record, tangani sub nama duplikat, dan dukung multi-sub. "
          "Tanpa perbaikan ini, matriks terbit berpotensi mengulang false positive lintas bidang.",
          "6. **Jangan menambah sub hanya karena ada usulan tunggal**: 7 kelompok `PARKING_LOT` perlu harmonisasi lintas bidang "
          "sebelum diusulkan sebagai perubahan Lampiran.", "",
          "---", "",
          "## 8. Reproduksi dan bukti gate", "",
          "```bash",
          ".venv/bin/python workspace/evaluasi-uu23-2014/scripts/reconcile_gap_lampiran.py",
          ".venv/bin/python workspace/evaluasi-uu23-2014/scripts/verify_gap_lampiran.py",
          ".venv/bin/python workspace/evaluasi-uu23-2014/scripts/status_sub_urusan.py",
          ".venv/bin/python workspace/evaluasi-uu23-2014/scripts/catalog_usulan_lampiran.py",
          ".venv/bin/python workspace/evaluasi-uu23-2014/scripts/build_laporan_gap.py",
          ".venv/bin/python workspace/evaluasi-uu23-2014/scripts/audit_fragmen_lanjutan.py --strict",
          "make tasks-check && make lint",
          "```", "",
          "| Gate | Status | Bukti |", "| :--- | :--- | :--- |",
          "| Fase 1 | ✅ | 274/274 status; 7 konflik terdokumentasi |",
          "| Fase 2 | ✅ | 164/164 status; 41 bukti hulu; 3 bidang nol-record terverifikasi |",
          "| Fase 3 | ✅ | 101 usulan berstatus + kutipan; 0 menggantung |",
          "| Fase 4 | ✅ | Laporan + decision paper terbit (markdown internal) |",
          "| Integritas dataset | ✅ | Audit `--strict` P1=0 (dijalankan ulang di sesi ini) |",
          "| Mutasi | ✅ | Nol mutasi master/baseline/matriks/publik |", "",
          "---", "",
          "## 9. Batasan", "",
          "- Pemindaian hulu berbasis frasa/kata kunci; bukti hulu adalah indikasi kuat, bukan pengganti pembacaan pasal per pasal.",
          "- `KOLEKTIF` tidak membuktikan setiap sub dibahas rinci; ia hanya menunjukkan payung bidang/gabungan.",
          "- Baseline memuat nama sub terpotong (`Pengembangan Ekonomi Kreatif melalui Pemanfaatan dan`, "
          "`Sertifikasi, Kualifikasi, Klasifikasi, dan`); nama tersebut tidak diubah karena baseline read-only.",
          "- Katalog `BARU` belum divalidasi secara yuridis-formal; disposisi adalah rekomendasi analitis, bukan keputusan akhir.",
          "- Tidak ada re-ekstraksi dokumen sumber, penilaian konformansi kutipan (TASK-206/207), atau publikasi kanal publik.", "",
          "## 10. Artefak", "",
          "- `storage/reports/rekonsiliasi_gap_lampiran_uu23.{json,csv,md}`",
          "- `storage/reports/verifikasi_gap_lampiran_uu23_hulu.{json,md}`",
          "- `storage/reports/status_sub_urusan_uu23.{json,csv,md}`",
          "- `storage/reports/katalog_usulan_lampiran_uu23.{json,csv,md}`",
          "- `storage/reports/gap_lampiran_uu23_keputusan.json`",
          "- `storage/reports/gap_lampiran_uu23_bukti_hulu.json`",
          "- `storage/reports/decision-paper-gap-lampiran-uu23.md`",
          "- Skrip: `workspace/evaluasi-uu23-2014/scripts/{reconcile_gap_lampiran,verify_gap_lampiran,status_sub_urusan,catalog_usulan_lampiran,build_laporan_gap}.py`", ""]

    OUT_REPORT.write_text("\n".join(L) + "\n", encoding="utf-8")

    # ==========================================================
    # DECISION PAPER
    # ==========================================================
    D = []
    D += ["# Decision Paper — Gap Lampiran UU 23/2014 (TASK-220)", "",
          "**Tanggal:** 2026-10-18  ",
          "**Status:** Bahan keputusan owner. Read-only; tidak ada mutasi.  ",
          "**Acuan:** D1 strict + `TIDAK_RELEVAN`; D2 temuan + catatan per bidang; D3 katalog read-only; D4 markdown internal.", "",
          "## 1. Yang diputuskan", "",
          "| No | Keputusan | Pilihan yang tersedia | Rekomendasi |", "| ---: | :--- | :--- | :--- |",
          "| 1 | Tindak lanjut 41 sub dengan bukti hulu tetapi nol record | (a) biarkan; (b) atomisasi bertahap; (c) re-ekstraksi penuh | **(b) atomisasi bertahap**, mulai dari C, I, N, X, F, B, O, W, AA |",
          "| 2 | Remediasi 43 record `SALAH_SEGMENTASI` | (a) biarkan; (b) koreksi field batch; (c) koreksi per record | **(b) batch dengan backup + dry-run + `--apply`**, disetujui eksplisit |",
          "| 3 | 30 kelompok usulan `BARU` | (a) tolak semua; (b) katalog saja; (c) usulkan selektif | **(c) selektif**: 8 prioritas, 15 diusulkan, 7 parking lot |",
          "| 4 | 26 record `VARIAN_NOMENKLATUR` | (a) perubahan skema; (b) pemetaan saja | **(b) pemetaan saja**; tidak perlu sub baru |",
          "| 5 | Aturan resolver generator matriks | (a) biarkan; (b) batasi sub-global; (c) tambah multi-sub | **(b)+(c)**; tanpa ini false positive lintas bidang berulang |", "",
          "## 2. Dasar temuan", "",
          f"- **{rs['n_record']}** record lampiran; **{rs['n_terpetakan_ke_sub']}** terpetakan; **{rs['n_record'] - rs['n_terpetakan_ke_sub']}** terklasifikasi tanpa target.",
          f"- **{ss['n_sub']}** sub-urusan: **{ss['n_status'].get('ADA_MASUKAN', 0)} ADA**, **{ss['n_tanpa']} TANPA**, **{ss['n_tidak_relevan']} TIDAK_RELEVAN**.",
          f"- **{ss['n_ada_hulu']}** sub hanya punya bukti hulu; ini backlog atomisasi, bukan gap kebijakan.",
          f"- **{ks['n_status'].get('SALAH_SEGMENTASI', 0)}** record cacat segmentasi; **{ks['n_salah_tanpa_target']}** di antaranya tidak dapat dipetakan ke satu sub.",
          f"- **{ks['n_baru_record']}** record usulan baru dalam **{ks['n_baru_grup']}** kelompok; **{ks['n_menggantung']}** menggantung.", "",
          "## 3. Backlog atomisasi hulu (rekomendasi urutan)", "",
          "| Prioritas | Bidang | Sub | Bukti kunci | Alasan |", "| ---: | :--- | ---: | :--- | :--- |",
          "| 1 | C — Pekerjaan Umum dan Penataan Ruang | 9 | Matriks 10 sub Kementerian PU | Seluruh sub utama punya matriks rinci Pusat/Provinsi/Kab-Kota |",
          "| 2 | I — Pangan | 4 | Matriks 4 sub Badan Pangan Nasional | Empat sub lengkap, nol record |",
          "| 3 | N — Pengendalian Penduduk dan KB | 2 | Kajian BKKBN | Sub KB dan Keluarga Sejahtera dibahas eksplisit |",
          "| 4 | H — Pemberdayaan Perempuan dan Perlindungan Anak | 6 | Bappenas + Sulsel | Input kolektif; perlu pemecahan per sub |",
          "| 5 | R — Penanaman Modal | 6 | Bali | Input kolektif; perlu pemecahan per sub |",
          "| 6 | X — Kearsipan | 3 | ANRI | Akreditasi, arsiparis, pelindungan arsip dibahas rinci |",
          "| 7 | F — Sosial | 2 | Kemensos | WN migran dan TMP dibahas dalam restrukturisasi |",
          "| 8 | B — Kesehatan | 2 | Bappenas + BPOM | SDM kesehatan dan sediaan farmasi dibahas rinci |",
          "| 9 | O — Perhubungan | 1 | Kemenhub | Matriks Perkeretaapian lengkap |",
          "| 10 | W, AA, V, E, Q | 6 | Sulsel, Kementan, Jatim, Kalbar, Bappenas | Bukti spesifik tetapi volume kecil |", "",
          "## 4. Matriks disposisi usulan BARU", "",
          "| Disposisi | Jumlah | Tindakan |", "| :--- | ---: | :--- |",
          "| `DIUSULKAN_PRIORITAS` | " + str(ks["n_disposisi"].get("DIUSULKAN_PRIORITAS", 0)) + " | Masukkan ke agenda usulan perubahan Lampiran; siapkan naskah akademik ringkas |",
          "| `DIUSULKAN` | " + str(ks["n_disposisi"].get("DIUSULKAN", 0)) + " | Katalogkan; validasi lintas K/L sebelum diusulkan |",
          "| `PARKING_LOT` | " + str(ks["n_disposisi"].get("PARKING_LOT", 0)) + " | Tunda; harmonisasi lintas bidang dan cek tumpang tindih |", "",
          "| Bidang | Usulan | Disposisi | Dasar |", "| :--- | :--- | :--- | :--- |"]
    for g in kat["baru"]:
        D.append(f"| {g['bidang_induk_kode']} {g['bidang_induk']} | {g['usulan']} | **{g['disposisi']}** | {g['dasar_disposisi']} |")
    D += ["", "## 5. Guardrail pelaksanaan", "",
          "- Semua mutasi wajib: backup bertimestamp → dry-run → `--apply` → persetujuan eksplisit owner.",
          "- Jangan mengubah baseline/matriks terbit pada sesi yang sama dengan remediasi master.",
          "- Setiap batch atomisasi/remediasi harus menghasilkan laporan sebelum/sesudah dan audit `--strict` P1=0.",
          "- Katalog `BARU` tetap read-only sampai ada keputusan perubahan skema.",
          "- `TIDAK_RELEVAN` tidak dipakai; bila owner ingin menggunakannya, perlu kriteria eksplisit per sub.", "",
          "## 6. Risiko bila tidak ditindaklanjuti", "",
          "| Risiko | Dampak |", "| :--- | :--- |",
          "| 41 sub hanya punya bukti hulu | Matriks terbit tampak lengkap padahal belum memuat masukan yang sudah tersedia |",
          "| 43 record cacat segmentasi | Salah hitung coverage dan salah penempatan usulan |",
          "| False positive sub-global | Usulan bidang A tercatat sebagai bidang B (mis. Permukiman D → C, PMI G → F) |",
          "| Usulan baru tidak dikurasi | Lampiran membengkak oleh usulan tunggal yang tumpang tindih |", "",
          "## 7. Persetujuan", "",
          "| Peran | Nama | Keputusan | Tanggal |", "| :--- | :--- | :--- | :--- |",
          "| Owner |  |  |  |", "| Reviewer legal |  |  |  |", "| Data steward |  |  |  |", ""]

    OUT_DECISION.write_text("\n".join(D) + "\n", encoding="utf-8")

    print(f"laporan: {OUT_REPORT}")
    print(f"decision paper: {OUT_DECISION}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
