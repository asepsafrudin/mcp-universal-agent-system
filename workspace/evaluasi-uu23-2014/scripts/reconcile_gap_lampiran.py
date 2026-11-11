#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""reconcile_gap_lampiran.py — Fase 1 TASK-220 (read-only).

Merekonsiliasi tiga sudut pandang atas 274 record LAMPIRAN_URUSAN:
  1. kelas_lampiran pipeline lama (LAMPIRAN_VALID/USULAN_SUB_BARU/REVIEW)
  2. pencocokan nama (exact + fuzzy >= 0.75) seperti inventory Fase 0
  3. resolver baseline asli (generate_matriks_komparasi_redline_v4.py:
     resolve_bidang + lookup_sub)

Keputusan manual (adjudikasi record tak terpetakan / salah segmentasi) dibaca
dari storage/reports/gap_lampiran_uu23_keputusan.json. Tidak ada mutasi pada
master, baseline, maupun matriks terbit.

Pemakaian:
    .venv/bin/python workspace/evaluasi-uu23-2014/scripts/reconcile_gap_lampiran.py
Output:
    storage/reports/rekonsiliasi_gap_lampiran_uu23.json
    storage/reports/rekonsiliasi_gap_lampiran_uu23.csv
    storage/reports/rekonsiliasi_gap_lampiran_uu23.md
"""

import csv
import difflib
import importlib.util
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
BASELINE = ROOT / "storage/reports/matriks_komparasi_lampiran_uu23.json"
MASTER = ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
KEPUTUSAN = ROOT / "storage/reports/gap_lampiran_uu23_keputusan.json"
RESOLVER = ROOT / "workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py"
OUT_JSON = ROOT / "storage/reports/rekonsiliasi_gap_lampiran_uu23.json"
OUT_CSV = ROOT / "storage/reports/rekonsiliasi_gap_lampiran_uu23.csv"
OUT_MD = ROOT / "storage/reports/rekonsiliasi_gap_lampiran_uu23.md"
FUZZY_MIN = 0.75

STATUS_FINAL = {
    "TERPETAKAN",
    "KONFLIK_TERSELESAIKAN",
    "VARIAN_NOMENKLATUR",
    "SALAH_SEGMENTASI",
    "BARU",
}


def load_resolver():
    spec = importlib.util.spec_from_file_location("gm", RESOLVER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def clean(text):
    text = re.sub(r"<br\s*/?>", " ", text or "")
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def norm(text):
    return re.sub(r"[^a-z0-9]", "", clean(text).lower())


def best_name_match(name_norm, candidates):
    if name_norm in candidates:
        return name_norm, 1.0, "EXACT"
    scored = [(difflib.SequenceMatcher(None, name_norm, c).ratio(), c) for c in candidates]
    score, key = max(scored, default=(0.0, None))
    return key, round(score, 3), ("FUZZY" if score >= FUZZY_MIN else "TIDAK_COCOK")


def main():
    gm = load_resolver()
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    gm_map, gm_canon, _ = gm.load_lampiran_baseline()
    records = [r for r in json.loads(MASTER.read_text(encoding="utf-8"))
               if r.get("target_uu23") == "LAMPIRAN_URUSAN"]
    keputusan = json.loads(KEPUTUSAN.read_text(encoding="utf-8"))["keputusan"]

    bidang_info, sub_valid = {}, {}
    name_index = {}
    for b in baseline["data_komparasi"]:
        kode = (b.get("kode") or "").upper().strip()
        bidang_info[kode] = {
            "nama": b.get("nama_bidang"),
            "is_new": bool(b.get("is_new_bidang")),
            "subs": [s.get("nama_sub_urusan") for s in (b.get("sub_urusan_list") or [])],
        }
        for s in (b.get("sub_urusan_list") or []):
            sub_valid[(kode, s.get("nama_sub_urusan"))] = True
            name_index.setdefault(norm(s.get("nama_sub_urusan")),
                                  (kode, s.get("nama_sub_urusan")))

    # Validasi overlay: target harus persis ada di baseline.
    errors = []
    for rid, k in keputusan.items():
        if k.get("status") not in {"BARU", "VARIAN_NOMENKLATUR", "SALAH_SEGMENTASI"}:
            errors.append(f"{rid}: status overlay tidak dikenal {k.get('status')!r}")
        if k.get("kode") is not None and k["kode"] not in bidang_info:
            errors.append(f"{rid}: kode {k['kode']!r} tidak ada di baseline")
        if k.get("sub") is not None and (k.get("kode"), k.get("sub")) not in sub_valid:
            errors.append(f"{rid}: sub {k.get('sub')!r} tidak ada pada bidang {k.get('kode')!r}")
    if errors:
        print("OVERLAY TIDAK VALID:", *errors, sep="\n  ")
        return 2

    rows = []
    for r in records:
        rid = r.get("id_usulan")
        kelas = r.get("kelas_lampiran")

        # Sudut pandang 2: pencocokan nama (persis inventory Fase 0).
        nkey, nscore, nmethod = best_name_match(norm(r.get("sub_bidang_urusan")), name_index)
        name_kode, name_sub = name_index.get(nkey, (None, None))
        if nmethod == "TIDAK_COCOK":
            name_kode, name_sub = None, None

        # Sudut pandang 3: resolver asli.
        rkode, rmethod = gm.resolve_bidang(r, gm_canon, gm_map)
        rsub = gm.lookup_sub(r, rkode or "", gm_map)
        rsub_name = rsub["nama"] if rsub else None

        # Sudut pandang 4: keputusan final.
        if rid in keputusan:
            k = keputusan[rid]
            status = k["status"]
            fkode, fsub = k.get("kode"), k.get("sub")
            alasan = k.get("alasan")
            kutipan_dari = k.get("kutipan_dari") or "sub_bidang_urusan"
        elif rsub_name:
            fkode, fsub = rkode, rsub_name
            alasan = None
            kutipan_dari = None
            if name_sub is None:
                status = "TERPETAKAN"
            elif (name_kode, name_sub) == (rkode, rsub_name):
                status = "TERPETAKAN"
            else:
                status = "KONFLIK_TERSELESAIKAN"
                alasan = ("Nama cocok ke target lain (kemungkinan sub nama duplikat/varian); "
                          "resolver per-bidang dipilih.")
        else:
            status = "TIDAK_TERPETAKAN"
            fkode, fsub = None, None
            alasan = "Tidak ada overlay dan resolver tidak menemukan sub-urusan."
            kutipan_dari = None

        quote = r.get(kutipan_dari) if kutipan_dari else None
        quote = str(quote) if quote is not None else ""

        rows.append({
            "id_usulan": rid,
            "asal_instansi": r.get("asal_instansi"),
            "dokumen_sumber": r.get("dokumen_sumber"),
            "halaman_sumber": r.get("halaman_sumber"),
            "kelas_lampiran": kelas,
            "bidang_record": clean(r.get("bidang_urusan")),
            "sub_record": clean(r.get("sub_bidang_urusan")),
            "v2_nama_target_kode": name_kode,
            "v2_nama_target_sub": name_sub,
            "v2_skor": nscore,
            "v2_metode": nmethod,
            "v3_resolver_kode": rkode,
            "v3_resolver_sub": rsub_name,
            "v3_resolver_metode": rmethod,
            "v3_resolver_ada": bool(rsub_name),
            "status_final": status,
            "final_kode": fkode,
            "final_sub": fsub,
            "final_bidang": bidang_info.get(fkode, {}).get("nama") if fkode else None,
            "alasan": alasan,
            "kutipan_dari": kutipan_dari,
            "kutipan_verbatim": quote,
        })

    # Ringkasan.
    status_counts = Counter(x["status_final"] for x in rows)
    mapped = [x for x in rows if x["final_sub"]]
    conflicted = [x for x in rows if x["status_final"] == "KONFLIK_TERSELESAIKAN"]
    overlay_rows = [x for x in rows if x["id_usulan"] in keputusan]
    unresolved = [x for x in rows if x["status_final"] == "TIDAK_TERPETAKAN"]

    sub_hit = Counter((x["final_kode"], x["final_sub"]) for x in mapped)
    per_bidang = []
    total_sub = 0
    total_empty = 0
    for kode, info in bidang_info.items():
        subs = []
        for s in info["subs"]:
            n = sub_hit[(kode, s)]
            subs.append({"nama_sub_urusan": s, "n_record": n,
                         "record": [x["id_usulan"] for x in mapped
                                    if x["final_kode"] == kode and x["final_sub"] == s][:8]})
        empty = [s["nama_sub_urusan"] for s in subs if s["n_record"] == 0]
        total_sub += len(subs)
        total_empty += len(empty)
        per_bidang.append({
            "kode": kode, "nama_bidang": info["nama"], "is_new_bidang": info["is_new"],
            "n_sub_urusan": len(subs), "n_record": sum(s["n_record"] for s in subs),
            "n_sub_tanpa_record": len(empty), "sub_tanpa_record": empty, "sub_urusan": subs,
        })

    payload = {
        "sumber_baseline": str(BASELINE),
        "sumber_master": str(MASTER),
        "sumber_overlay": str(KEPUTUSAN),
        "resolver": str(RESOLVER),
        "fuzzy_min": FUZZY_MIN,
        "ringkasan": {
            "n_record": len(rows),
            "n_status": dict(sorted(status_counts.items())),
            "n_terpetakan_ke_sub": len(mapped),
            "n_tidak_terpetakan": len(unresolved),
            "n_overlay": len(overlay_rows),
            "n_konflik_nama_vs_resolver": len(conflicted),
            "n_sub_baseline": total_sub,
            "n_sub_tanpa_record": total_empty,
            "n_bidang": len(per_bidang),
            "n_bidang_tanpa_record": sum(1 for b in per_bidang if b["n_record"] == 0),
        },
        "record": rows,
        "konflik_nama_vs_resolver": [
            {k: x[k] for k in ("id_usulan", "kelas_lampiran", "sub_record",
                               "v2_nama_target_kode", "v2_nama_target_sub", "v2_skor",
                               "v3_resolver_kode", "v3_resolver_sub", "status_final",
                               "final_kode", "final_sub")}
            for x in conflicted
        ],
        "bidang": per_bidang,
    }
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    with OUT_CSV.open("w", encoding="utf-8", newline="") as fh:
        fieldnames = ["id_usulan", "asal_instansi", "kelas_lampiran", "bidang_record",
                      "sub_record", "v2_metode", "v2_skor", "v2_nama_target_kode",
                      "v2_nama_target_sub", "v3_resolver_metode", "v3_resolver_kode",
                      "v3_resolver_sub", "status_final", "final_kode", "final_sub",
                      "final_bidang", "alasan"]
        w = csv.DictWriter(fh, fieldnames=fieldnames, lineterminator="\n")
        w.writeheader()
        for x in rows:
            w.writerow({k: x[k] for k in fieldnames})

    write_markdown(payload, rows, overlay_rows, conflicted, unresolved, per_bidang)

    s = payload["ringkasan"]
    print(f"record lampiran          : {s['n_record']}")
    print(f"status final             : {s['n_status']}")
    print(f"terpetakan ke sub        : {s['n_terpetakan_ke_sub']}")
    print(f"tidak terpetakan         : {s['n_tidak_terpetakan']}")
    print(f"overlay keputusan        : {s['n_overlay']}")
    print(f"konflik nama vs resolver : {s['n_konflik_nama_vs_resolver']}")
    print(f"sub baseline tanpa record: {s['n_sub_tanpa_record']}/{s['n_sub_baseline']}")
    print(f"bidang tanpa record      : {s['n_bidang_tanpa_record']}")
    print(f"\nartefak: {OUT_JSON} · {OUT_CSV} · {OUT_MD}")
    return 0


def write_markdown(payload, rows, overlay_rows, conflicted, unresolved, per_bidang):
    s = payload["ringkasan"]
    lines = ["# Rekonsiliasi 274 Record Lampiran UU 23/2014 (Fase 1 TASK-220)", "",
             "**Tanggal:** 2026-10-18  ",
             f"**Sumber master:** `{MASTER}`  ",
             f"**Sumber baseline:** `{BASELINE}`  ",
             f"**Overlay keputusan:** `{KEPUTUSAN}`", "",
             "> Read-only. Tidak ada mutasi master, baseline, atau matriks terbit.", "",
             "## 1. Ringkasan", "",
             "| Metrik | Nilai |", "| :--- | ---: |",
             f"| Record LAMPIRAN_URUSAN | {s['n_record']} |",
             f"| Terpetakan ke sub-urusan | {s['n_terpetakan_ke_sub']} |",
             f"| Tidak terpetakan | {s['n_tidak_terpetakan']} |",
             f"| Overlay adjudikasi | {s['n_overlay']} |",
             f"| Konflik nama vs resolver | {s['n_konflik_nama_vs_resolver']} |",
             f"| Sub-urusan baseline tanpa record | {s['n_sub_tanpa_record']}/{s['n_sub_baseline']} |",
             f"| Bidang tanpa record | {s['n_bidang_tanpa_record']} |", "",
             "### Status final", "", "| Status | Jumlah |", "| :--- | ---: |"]
    for k, v in s["n_status"].items():
        lines.append(f"| `{k}` | {v} |")

    lines += ["", "## 2. Perbedaan tiga sudut pandang", "",
              "`kelas_lampiran = LAMPIRAN_VALID` di pipeline lama berarti `lookup_sub` resolver "
              "menemukan sub, bukan bahwa targetnya terverifikasi. Pencocokan nama Fase 0 "
              "(exact/fuzzy >= 0,75) lebih ketat dan tidak mengenal field eksplisit "
              "(`naskah_asli_ref`, `sub_urusan_baseline`).", "",
              "| Pola | Jumlah |", "| :--- | ---: |",
              f"| Nama cocok, resolver cocok, target sama | {sum(1 for x in rows if x['status_final']=='TERPETAKAN' and x['v2_nama_target_sub'] and (x['v2_nama_target_kode'],x['v2_nama_target_sub'])==(x['v3_resolver_kode'],x['v3_resolver_sub']))} |",
              f"| Resolver cocok, nama tidak cocok (field deskriptif/eksplisit) | {sum(1 for x in rows if x['status_final']=='TERPETAKAN' and not x['v2_nama_target_sub'])} |",
              f"| Nama vs resolver beda target (diselesaikan) | {len(conflicted)} |",
              f"| Tidak ada di kedua sudut pandang (overlay) | {sum(1 for x in overlay_rows if not x['v3_resolver_ada'])} |", ""]

    lines += ["## 3. Konflik nama vs resolver (diselesaikan)", "",
              "Aturan: `naskah_asli_ref`/`sub_urusan_baseline` > bidang record sendiri > "
              "sub dalam bidang yang sama > sub-global hanya bila bidang record tidak dapat "
              "diresolusi. Kasus di bawah adalah nama yang menunjuk target berbeda; resolver "
              "per-bidang dipilih karena sub nama baseline duplikat atau field record deskriptif.", "",
              "| ID | Kelas | Sub record | Nama -> | Resolver -> | Final |", "| :--- | :--- | :--- | :--- | :--- | :--- |"]
    for x in conflicted:
        nm = f"{x['v2_nama_target_kode']}:{x['v2_nama_target_sub']}" if x['v2_nama_target_sub'] else "—"
        rv = f"{x['v3_resolver_kode']}:{x['v3_resolver_sub']}" if x['v3_resolver_sub'] else "—"
        fv = f"{x['final_kode']}:{x['final_sub']}" if x['final_sub'] else "—"
        lines.append(f"| `{x['id_usulan']}` | {x['kelas_lampiran']} | {x['sub_record'][:70]} | {nm} | {rv} | **{fv}** |")

    if unresolved:
        lines += ["", "## 4. Record tidak terpetakan", "",
                  "| ID | Kelas | Bidang | Sub |", "| :--- | :--- | :--- | :--- |"]
        for x in unresolved:
            lines.append(f"| `{x['id_usulan']}` | {x['kelas_lampiran']} | {x['bidang_record']} | {x['sub_record']} |")
    else:
        lines += ["", "## 4. Record tidak terpetakan", "",
                  "**Nol.** Seluruh 274 record terpetakan atau terklasifikasi."]

    lines += ["", "## 5. Overlay adjudikasi", "",
              "| ID | Status | Target final | Alasan |", "| :--- | :--- | :--- | :--- |"]
    for x in overlay_rows:
        target = f"{x['final_kode']}:{x['final_sub']}" if x['final_sub'] else (x['final_kode'] or "—")
        lines.append(f"| `{x['id_usulan']}` | {x['status_final']} | {target} | {x['alasan']} |")

    lines += ["", "## 6. Coverage per bidang", "",
              "| Kode | Bidang | Record | Sub tanpa record |", "| :--- | :--- | ---: | ---: |"]
    for b in per_bidang:
        lines.append(f"| {b['kode']} | {b['nama_bidang']} | {b['n_record']} | {b['n_sub_tanpa_record']}/{b['n_sub_urusan']} |")

    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
