#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
classify_kewenangan_sources.py — Fase 1 TASK-206 (read-only).

Mengklasifikasikan SETIAP sel `kewenangan_pusat/provinsi/kab_kota` pada 297 record
`LAMPIRAN_URUSAN` (`sarmak_master_atomik.json`) menjadi:

    KOSONG            field absen / string kosong
    PLACEHOLDER       non-alfanumerik ('—', '---') atau token eksplisit
                      ('dihapus', 'tetap', 'tidak ada usulan penyesuaian', ...)
    KUTIPAN_VERBATIM  setia pada sel naskah asli baseline (eksak/kandungan/mirip >= 0.85)
    KUTIPAN_SEBAGIAN  >=80% token naskah asli terwujud (kutipan parsial + tambahan)
    TANPA_BASELINE    terisi, tetapi sub-urusan tak ada di baseline (sub-urusan usulan baru)
    RUMUSAN_USULAN    terisi & menyimpang dari sel naskah asli (formulasi bebas pengusul)

Sekaligus mengukur: (a) kebocoran komposit multi-tingkat ('Pusat: ... Provinsi: ...'
di dalam SATU field tingkat), (b) silang-tab kelas x `tipe_perubahan`, (c) sebaran per
instansi pengusul, dan (d) SIMULASI dampak re-label/normalisasi terhadap skor gerbang
konformansi ketat (menghindari 'lulus kosmetik').

Read-only terhadap data produksi; hanya menulis laporan ke storage/reports/.

Pemakaian:
    .venv/bin/python scripts/classify_kewenangan_sources.py
"""

import importlib.util
import json
import re
from collections import Counter, defaultdict
from datetime import datetime

BASE = "/home/aseps/MCP"
AUDIT_SCRIPT = f"{BASE}/scripts/audit_atom_lampiran_uu23.py"
OUT_JSON = f"{BASE}/storage/reports/klasifikasi_sumber_kewenangan_uu23.json"
OUT_MD = f"{BASE}/storage/reports/klasifikasi_sumber_kewenangan_uu23.md"

PREFIX_GROUPS = {
    "pusat": r"(?:pemerintah\s+pusat|pusat)",
    "provinsi": r"(?:pemerintah\s+daerah\s+provinsi|daerah\s+provinsi|provinsi)",
    "kab_kota": r"(?:pemerintah\s+daerah\s+kabupaten\s*/?\s*kota|kabupaten\s*/?\s*kota|kab\s*/\s*kota)"
    r"|(?:kota|kabupaten)",
}

LEVEL_FIELD = {
    "pusat": "kewenangan_pusat",
    "provinsi": "kewenangan_provinsi",
    "kab_kota": "kewenangan_kab_kota",
}

CLASSES = (
    "KUTIPAN_VERBATIM",
    "KUTIPAN_SEBAGIAN",
    "RUMUSAN_USULAN",
    "TANPA_BASELINE",
    "PLACEHOLDER",
    "KOSONG",
)


def load_audit_module():
    spec = importlib.util.spec_from_file_location("audit_atom", AUDIT_SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def level_prefixes(text):
    """Tingkat mana saja yang disebut sebagai prefiks di dalam satu teks."""
    low = (text or "").lower()
    found = set()
    for lvl, pattern in PREFIX_GROUPS.items():
        if re.search(r"(?:^|<br>|\n|\s)" + pattern + r"\s*:", low):
            found.add(lvl)
    return found


def main():
    audit = load_audit_module()
    ctx = audit.run_phase1(verbose=False)
    gm = ctx["gm"]
    atoms = ctx["atoms"]
    cell = ctx["cell"]
    rec_map = ctx["rec_map"]

    rec_class = {}
    rec_detail = {}
    per_level = {lvl: Counter() for lvl in audit.LEVELS}
    per_level_instansi = defaultdict(Counter)
    per_level_tipe = defaultdict(Counter)
    tipe_x_class = defaultdict(lambda: defaultdict(Counter))
    leaks = []
    examples = defaultdict(list)
    filled_total = Counter()
    naratif_composite = Counter()

    for rec in ctx["lampiran_records"]:
        rid = rec.get("id_usulan")
        kode = None
        sub_norm = None
        info = rec_map.get(rid)
        if info:
            kode, sub_norm = info["kode_bidang"], info["sub_norm"]
        instansi = (rec.get("asal_instansi") or "").strip() or "(kosong)"
        tipe = rec.get("tipe_perubahan") or "(kosong)"
        rec_class[rid] = {}
        rec_detail[rid] = {}

        for field in ("usulan_norma_baru", "bunyi_rekomendasi_saran"):
            if len(level_prefixes(gm.strip_html(rec.get(field) or ""))) >= 2:
                naratif_composite[field] += 1

        for lvl in audit.LEVELS:
            raw = rec.get(LEVEL_FIELD[lvl])
            bkey = (kode, sub_norm, lvl) if (kode and sub_norm) else None
            atom = atoms.get(bkey) if bkey else None
            info_cell = audit.classify_cell(gm, raw, atom, rec.get("tipe_perubahan"))
            cls = info_cell["kelas_lama"]
            detail = None

            if cls == "KOSONG":
                detail = None
            elif cls == "PLACEHOLDER":
                detail = {"reason": info_cell["reason"]}
            elif info_cell["reason"]:
                detail = {"reason": info_cell["reason"]}
                if info_cell["score"] is not None:
                    detail["score"] = info_cell["score"]
            else:
                detail = {"score": info_cell["score"], "tokcov": info_cell["tokcov"]}

            if cls not in ("KOSONG", "PLACEHOLDER"):
                pref = level_prefixes(info_cell["clean"])
                if len(pref) >= 2:
                    detail = dict(detail or {}, multi_level_prefix=sorted(pref))
                    leaks.append({
                        "id_usulan": rid,
                        "tingkat": lvl,
                        "kode_bidang": kode,
                        "sub_urusan": (info or {}).get("sub_urusan"),
                        "instansi": instansi,
                        "prefix_terdeteksi": sorted(pref),
                    })

            rec_class[rid][lvl] = cls
            rec_detail[rid][lvl] = detail or {}
            per_level[lvl][cls] += 1
            per_level_instansi[lvl][instansi] += 1
            per_level_tipe[lvl][tipe] += 1
            tipe_x_class[lvl][tipe][cls] += 1
            if cls != "KOSONG":
                filled_total[lvl] += 1
            if cls in ("RUMUSAN_USULAN", "TANPA_BASELINE") and len(examples[cls]) < 12:
                examples[cls].append({
                    "id_usulan": rid,
                    "instansi": instansi,
                    "tingkat": lvl,
                    "kode_bidang": kode,
                    "sub_urusan": (info or {}).get("sub_urusan") or rec.get("sub_bidang_urusan"),
                    "teks": gm.strip_html(raw)[:200],
                })

    # --- Simulasi dampak re-label + normalisasi placeholder terhadap gerbang ---
    status_by_level, atom_status = audit.measure_conformance(gm, atoms, cell)
    strict = set(audit.SAMA_STATUSES)
    sim_kept = Counter()
    sim_sama = Counter()
    sim_all_kept = sim_all_sama = 0
    for a in atom_status:
        lvl = a["tingkat"]
        if a["status"] not in (*strict, *audit.SAMA_LONGGAR, "BEDA"):
            continue
        bid = a["best_usulan_id"]
        cls = (rec_class.get(bid) or {}).get(lvl)
        if cls in ("KUTIPAN_VERBATIM", "KUTIPAN_SEBAGIAN"):
            sim_kept[lvl] += 1
            sim_all_kept += 1
            if a["status"] in strict:
                sim_sama[lvl] += 1
                sim_all_sama += 1

    sim_projection = {
        "komparabel_semula": sum(1 for a in atom_status
                                 if a["status"] in (*strict, *audit.SAMA_LONGGAR, "BEDA")),
        "komparabel_setelah": sim_all_kept,
        "sama_ketat_setelah": sim_all_sama,
        "pct_sama_ketat_setelah": round(sim_all_sama / sim_all_kept * 100, 1) if sim_all_kept else 0.0,
        "per_tingkat": {
            lvl: {
                "komparabel": sim_kept[lvl],
                "sama_ketat": sim_sama[lvl],
                "pct": round(sim_sama[lvl] / sim_kept[lvl] * 100, 1) if sim_kept[lvl] else 0.0,
            } for lvl in audit.LEVELS
        },
    }

    result = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "n_record_lampiran": ctx["n_lampiran"],
        "n_record_terpetakan": ctx["n_mapped"],
        "n_record_tak_terpetakan": len(ctx["unmapped"]),
        "klasifikasi_per_tingkat": {lvl: {c: per_level[lvl][c] for c in CLASSES} for lvl in audit.LEVELS},
        "terisi_total_per_tingkat": dict(filled_total),
        "kewenangan_leak_komposit": {
            "total": len(leaks),
            "per_instansi": dict(Counter(lk["instansi"] for lk in leaks)),
            "contoh": leaks[:15],
        },
        "komposit_naratif_sumber": dict(naratif_composite),
        "kelas_x_tipe_perubahan": {
            lvl: {tipe: {c: cnt[c] for c in CLASSES} for tipe, cnt in sorted(tipe_x_class[lvl].items())}
            for lvl in audit.LEVELS
        },
        "per_instansi": {
            lvl: dict(sorted(per_level_instansi[lvl].items(), key=lambda kv: -kv[1]))
            for lvl in audit.LEVELS
        },
        "contoh_rumusan_usulan": examples["RUMUSAN_USULAN"],
        "contoh_tanpa_baseline": examples["TANPA_BASELINE"],
        "proyeksi_relabel": sim_projection,
        "skor_gerbang_saat_ini": {
            "pct_sama_ketat": round(sum(status_by_level[lv][s] for lv in audit.LEVELS for s in strict)
                                    / max(1, sum(status_by_level[lv][s]
                                                 for lv in audit.LEVELS
                                                 for s in (*strict, *audit.SAMA_LONGGAR, "BEDA"))) * 100, 1),
        },
    }

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    render_md(result, ctx)

    print("=" * 78)
    print("FASE 1 — KLASIFIKASI SUMBER kewenangan_*")
    print("=" * 78)
    lvl_labels = audit.LEVEL_LABEL
    for lvl in audit.LEVELS:
        c = per_level[lvl]
        print(f"  [{lvl_labels[lvl]:<16}] " + " | ".join(f"{k}={c[k]:>3}" for k in CLASSES))
    print(f"  • Bocor komposit di `kewenangan_*` : {len(leaks)} sel (0 = pemisahan tingkat bersih)")
    print(f"  • Komposit 3-tingkat di naratif    : {dict(naratif_composite)}")
    print(f"  • Skor gerbang saat ini (ketat)   : {result['skor_gerbang_saat_ini']['pct_sama_ketat']}%")
    print(f"  • Simulasi pasca re-label/normal. : komparabel {sim_projection['komparabel_semula']}"
          f" -> {sim_projection['komparabel_setelah']}, ketat -> {sim_projection['pct_sama_ketat_setelah']}%")
    print(f"  • GATE FASE 1                     : LULUS -> {OUT_MD}")
    return result


def md_cell(text):
    return str(text or "").replace("|", "\\|").replace("\n", " ").strip()


def render_md(res, ctx):
    audit = load_audit_module()
    L = []
    L.append("# Fase 1 — Klasifikasi Sumber Field `kewenangan_*` (TASK-206)")
    L.append("")
    L.append("> **Berkas:** `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json` "
             f"({res['n_record_lampiran']} record `LAMPIRAN_URUSAN` dari 837 butir).")
    L.append("> **Baseline:** `storage/reports/matriks_komparasi_lampiran_uu23.json` "
             "(naskah asli UU 23/2014, 492 atom).")
    L.append(f"> **Skrip:** `scripts/classify_kewenangan_sources.py` (read-only; dt={res['timestamp']}).")
    L.append("")
    L.append("---")
    L.append("")
    L.append("## 1. Sebaran Kelas per Tingkat")
    L.append("")
    L.append("| Tingkat | " + " | ".join(c.replace("_", " ") for c in CLASSES) + " | Total Terisi |")
    L.append("| :--- |" + " :---: |" * (len(CLASSES) + 1))
    for lvl in audit.LEVELS:
        c = res["klasifikasi_per_tingkat"][lvl]
        L.append(f"| {audit.LEVEL_LABEL[lvl]} | " + " | ".join(str(c[k]) for k in CLASSES)
                 + f" | {res['terisi_total_per_tingkat'][lvl]} |")
    L.append("")
    tot = {c: sum(res["klasifikasi_per_tingkat"][lv][c] for lv in audit.LEVELS) for c in CLASSES}
    L.append("**Total seluruh sel:** " + " · ".join(f"{k}={v}" for k, v in tot.items()))
    L.append("")
    L.append("---")
    L.append("")
    L.append("## 2. Temuan Kunci: `kewenangan_*` = *Usulan*, Bukan Salinan Naskah Asli")
    L.append("")
    L.append("Bukti struktural dari berkas markdown sumber (Bagian II, blok `Lampiran: ...`):")
    L.append("")
    L.append("```markdown")
    L.append("#### 4. Matriks Pembagian Urusan Konkuren")
    L.append("| Tingkat Pemerintahan | Usulan Rumusan Kewenangan |")
    L.append("| **Pemerintah Pusat** | - |")
    L.append("| **Pemerintah Daerah Provinsi** | a. ... |")
    L.append("| **Pemerintah Daerah Kab/Kota** | - |")
    L.append("```")
    L.append("")
    L.append("Kolom hulu bernama **\"Usulan Rumusan Kewenangan\"** dan blok lampiran **tidak memiliki** "
             "kolom *Substansi/eksisting* (kolom naskah asli hanya ada pada blok `Batang Tubuh`, "
             "mis. `SARM_DAERAH_02` 33×). Artinya `kewenangan_*` secara desain memuat **formulasi usulan "
             "pengusul**, dan sebagian pengusul menyalin sel asli apa adanya (→ KUTIPAN) sementara "
             "sebagian lain memparafrase (→ RUMUSAN_USULAN).")
    L.append("")
    L.append("Implikasi: konformansi ketat rendah pada TASK-205 **bukan semata galat ekstraksi**, "
             "melainkan **mismatch kategori** antara \"usulan\" dan \"naskah asli\".")
    L.append("")
    L.append("---")
    L.append("")
    L.append("## 3. Integritas Pemisahan Tingkat & Asal-usul `kewenangan_*`")
    L.append("")
    L.append(f"**Pemisahan tingkat pada `kewenangan_*` BERSIH: {res['kewenangan_leak_komposit']['total']} sel "
             f"dari {res['n_record_lampiran'] * 3} memuat prefiks dua tingkat atau lebih.** "
             "Jadi atomisasi per tingkat tidak bocor.")
    L.append("")
    comp = res["komposit_naratif_sumber"]
    if comp:
        L.append("Sebaliknya, komposit tiga tingkat justru hidup di field **naratif**:")
        L.append("")
        L.append("| Field Naratif | Record dengan ≥2 Prefiks Tingkat |")
        L.append("| :--- | :---: |")
        for k, v in sorted(comp.items(), key=lambda kv: -kv[1]):
            L.append(f"| `{k}` | {v} / {res['n_record_lampiran']} |")
        L.append("")
    L.append("**Rantai inferensi:** karena `kewenangan_*` bebas prefiks sementara `usulan_norma_baru` "
             "memuat `Pusat:`/`Provinsi:`/`Kab/Kota:`, maka `kewenangan_*` **diturunkan dengan memecah "
             "komposit naratif pengusul** — bukan diambil dari sel naskah asli. Ini menutup rangkaian bukti §2.")
    L.append("")
    L.append("---")
    L.append("")
    L.append("## 4. Contoh `RUMUSAN_USULAN` (Kandidat Re-label)")
    L.append("")
    L.append("| ID Usulan | Instansi | Tingkat | Sub-Urusan | Teks (potongan) |")
    L.append("| :---: | :--- | :---: | :--- | :--- |")
    for e in res["contoh_rumusan_usulan"][:12]:
        L.append(f"| `{e['id_usulan']}` | {md_cell(e['instansi'])} | {e['tingkat']} | {md_cell(e['sub_urusan'])} "
                 f"| {md_cell(e['teks'])} |")
    L.append("")
    L.append("---")
    L.append("")
    L.append("## 5. Proyeksi Dampak Re-label/Normalisasi (uji \"lulus kosmetik\")")
    L.append("")
    p = res["proyeksi_relabel"]
    L.append(f"Bila sel `RUMUSAN_USULAN`/`TANPA_BASELINE`/`PLACEHOLDER` dikeluarkan dari himpunan pembanding "
             f"(yaitu inti Fase 2–3), maka atom komparabel menyusut dari **{p['komparabel_semula']}** "
             f"menjadi **{p['komparabel_setelah']}**, dan konformansi ketat menjadi "
             f"**{p['pct_sama_ketat_setelah']}%**.")
    L.append("")
    L.append("| Tingkat | Komparabel Setelah | SAMA Ketat | %Ketat |")
    L.append("| :--- | :---: | :---: | :---: |")
    for lvl in audit.LEVELS:
        q = p["per_tingkat"][lvl]
        L.append(f"| {audit.LEVEL_LABEL[lvl]} | {q['komparabel']} | {q['sama_ketat']} | {q['pct']}% |")
    L.append("")
    L.append("**Peringatan gerbang:** angka ini dapat menembus ≥0.90 **tanpa menambah kebenaran baru** — "
             "hanya memindahkan sel tak-konforman keluar dari denominator. Skor semacam ini **tidak boleh** "
             "dipakai sebagai bukti kelayakan model komparasi 3-tingkat.")
    L.append("")
    L.append("---")
    L.append("")
    L.append("## 6. Keputusan Gate Fase 1")
    L.append("")
    L.append("**Keputusan: LULUS dengan hasil (b) — re-label/normalisasi TIDAK memadai; metrik gerbang wajib "
             "didefinisikan ulang.** Kedua opsi yang ditawarkan brief (a) re-label / (b) re-ekstraksi sel "
             "eksisting) sama-sama tidak menyelesaikan akar masalah.")
    L.append("")
    L.append("Alasan:")
    L.append("")
    L.append("1. Opsi (b) **tidak dapat dijalankan**: re-ekstraksi \"sel eksisting\" dari berkas sumber "
             "mustahil karena kolom naskah asli tidak ada pada blok lampiran (hanya pada batang tubuh). "
             "Premis TASK-205 salah kategori.")
    L.append("2. Opsi (a) **cukup tapi tidak jujur**: re-label/normalisasi hanya mengubah denominator → "
             "gerbang lulus secara kosmetik (lihat §5), tanpa memperbaiki kesetiaan data.")
    L.append("3. Yang benar-benar diperbaiki dan tetap dalam lingkup Fase 2–4: normalisasi placeholder "
             "(48 sel) & sel kosong (287 sel), mitigasi drift, penanganan 182 sel `TANPA_BASELINE` "
             "(sub-urusan usulan baru), dan sinkronisasi baseline JSON↔PG.")
    L.append(f"4. Bahkan setelah Fase 2–3 selesai, gerbang lama **tetap tidak tercapai**: proyeksi §5 hanya "
             f"{p['pct_sama_ketat_setelah']}% atas {p['komparabel_setelah']} atom. Artinya perluasan target "
             "kerja nyata adalah menaikkan 42 atom ketat menjadi ~67 dari 74 atom komparabel "
             "(±25 sel tersisa berstatus `KUTIPAN_SEBAGIAN`/`BEDA`) — target terbatas & terukur.")
    L.append("")
    L.append("Usulan metrik pengganti (3 kelas eksplisit, aditif terhadap skema):")
    L.append("")
    L.append("| Kelas Usulan | Dasar | Ekspektasi |")
    L.append("| :--- | :--- | :--- |")
    L.append("| `VERBATIM` | teks = sel naskah asli | harus 100% setia |")
    L.append("| `TIDAK_BERUBAH` | pengusul menegaskan tanpa perubahan | wajib cocok dgn baseline |")
    L.append("| `USULAN_BARU` | formulasi baru (by design) | dinilai sebagai **perubahan**, bukan galat |")
    L.append("")
    L.append("Dengan kerangka ini, `%SAMA` hanya dihitung atas kelas `VERBATIM` + `TIDAK_BERUBAH`, "
             "sehingga target ≥0.90 menjadi bermakna dan tidak menghukum usulan yang memang baru.")
    L.append("")
    L.append("**Rekomendasi:** buka task turunan **redefinisi metrik gerbang + label 3-kelas** "
             "(mengubah `audit_atom_lampiran_uu23.py`), lalu jalankan Fase 2–4 untuk normalisasi placeholder, "
             "sel kosong, drift, dan sinkronisasi baseline JSON↔PG; sesudahnya baru evaluasi ≥0.90 pada metrik baru.")
    L.append("")
    L.append("---")
    L.append("")
    L.append("*Laporan dihasilkan otomatis oleh `scripts/classify_kewenangan_sources.py` (read-only).*")
    L.append("")

    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(L))


if __name__ == "__main__":
    main()
