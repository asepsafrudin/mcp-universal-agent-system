#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Diff penempatan record antara matriks terbit dan dry-run TASK-223 (Fase 3).

Kategori: TETAP, PINDAH, BARU, HILANG. Tidak menulis ke path matriks terbit.
"""

import hashlib
import json
import re

BASE = "/home/aseps/MCP"
PUBLISHED = f"{BASE}/workspace/korespondensi-server/docs/matriks-komparasi-perubahan-uu23-redline.md"
DRYRUN = f"{BASE}/storage/reports/task-223-dryrun/matriks-komparasi-perubahan-uu23-redline.md"
BASELINE_JSON = f"{BASE}/storage/reports/matriks_komparasi_lampiran_uu23.json"
MASTER = f"{BASE}/storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
MANIFEST_222 = f"{BASE}/storage/reports/remediasi_salah_segmentasi_manifest.json"
OUT_JSON = f"{BASE}/storage/reports/task-223_matriks_dryrun_diff.json"
OUT_MD = f"{BASE}/storage/reports/task-223_matriks_dryrun_diff.md"

EXPECTED_PUBLISHED_SHA = "1f9386c9fa1fff0357facfd5a95aee034d0ff6f40881d433e66f6f6110ce4338"
EXPECTED_BASELINE_SHA = "27ea2b4cd06e2a23f0e8bd8c5261bb206f3ac0b5d928d27ad35f3d8729e913b1"
EXPECTED_RESIDU_SHA = "22eab2d2f561df4e17433a0a8abc2d881dd7c5a3e3e218cfb5bddc7f0d647e45"
PUBLISHED_RESIDU = f"{BASE}/storage/reports/matriks_komparasi_residu_v4.json"

FIX1 = {
    "SARM-DAERAH-06-120", "SARM-DAERAH-08-148", "SARM-DAERAH-08-149",
    "SARM-DAERAH-08-152", "SARM-KL-11-007",
}
FIX3 = {"SARM-DAERAH-10-018", "SARM-DAERAH-10-020", "SARM-DAERAH-14-033"}
FIX4 = {"SARM-KL-18-007"}


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def norm_cell(text):
    t = re.sub(r"<[^>]+>", " ", text or "")
    t = t.replace("**", "").replace("*", "")
    return re.sub(r"\s+", " ", t).strip()


def split_row(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    parts, buf, esc = [], [], False
    for ch in s:
        if esc:
            buf.append(ch)
            esc = False
        elif ch == "\\":
            buf.append(ch)
            esc = True
        elif ch == "|":
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    parts.append("".join(buf))
    return [p.strip() for p in parts]


def parse_matrix(path):
    rows, section, bidang = {}, None, None
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.startswith("#### <a id=") and "Huruf" in line:
                m = re.search(r"Huruf ([A-Z]+)\.", line)
                bidang = m.group(1) if m else None
                section = "LAMPIRAN"
            elif line.startswith("## <a id="):
                if "bidang-baru" in line:
                    section, bidang = "BIDANG_BARU", "BIDANG_BARU"
                elif "kajian-lampiran" in line:
                    section, bidang = "KAJIAN", "KAJIAN"
                elif "residu" in line:
                    section, bidang = "RESIDU", "RESIDU"
            m = re.search(r"`ID: (SARM-[A-Z0-9-]+)`", line)
            if not m:
                continue
            cells = split_row(line)
            rows[m.group(1)] = {
                "bidang": bidang if section == "LAMPIRAN" else section,
                "sub": norm_cell(cells[1] if len(cells) > 1 else ""),
                "section": section,
            }
    return rows


def main():
    master = json.load(open(MASTER, "r", encoding="utf-8"))
    manifest = json.load(open(MANIFEST_222, "r", encoding="utf-8"))
    lamp_ids = {r["id_usulan"] for r in master if (r.get("target_uu23") or "").upper() == "LAMPIRAN_URUSAN"}
    remap222 = {m["id_usulan"] for m in manifest["manifest"] if m["keputusan"] == "REMAP_KE_SUB_BASELINE"}

    pub = {k: v for k, v in parse_matrix(PUBLISHED).items() if k in lamp_ids}
    dry = {k: v for k, v in parse_matrix(DRYRUN).items() if k in lamp_ids}

    details = []
    counts = {"TETAP": 0, "PINDAH": 0, "BARU": 0, "HILANG": 0}
    causes = {}
    for rid in sorted(lamp_ids):
        if rid not in dry:
            status = "HILANG"
        elif rid not in pub:
            status = "BARU"
        elif pub[rid]["bidang"] == dry[rid]["bidang"] and pub[rid]["sub"] == dry[rid]["sub"]:
            status = "TETAP"
        else:
            status = "PINDAH"
        counts[status] += 1
        if status in ("PINDAH", "BARU", "HILANG"):
            sebab = []
            if rid in remap222:
                sebab.append("TASK-222_REMAP")
            if rid in FIX1:
                sebab.append("TASK-223_FIX1_SUB_GLOBAL")
            if rid in FIX3:
                sebab.append("TASK-223_FIX3_MULTI_SUB")
            if rid in FIX4:
                sebab.append("TASK-223_FIX4_LOOKUP_SUB")
            if not sebab:
                sebab.append("LAINNYA")
            for s in sebab:
                causes[s] = causes.get(s, 0) + 1
            details.append({
                "id_usulan": rid,
                "status": status,
                "sebab": sebab,
                "bidang_sebelum": pub.get(rid, {}).get("bidang"),
                "bidang_sesudah": dry.get(rid, {}).get("bidang"),
                "sub_sebelum": pub.get(rid, {}).get("sub"),
                "sub_sesudah": dry.get(rid, {}).get("sub"),
            })

    n_lainnya = sum(1 for d in details if d["sebab"] == ["LAINNYA"])
    moved_ids = {d["id_usulan"] for d in details}
    remap_stabil = sorted(remap222 - moved_ids)
    hash_pub = sha256(PUBLISHED)
    hash_base = sha256(BASELINE_JSON)
    hash_residu = sha256(PUBLISHED_RESIDU)
    output = {
        "task": "TASK-223",
        "fase": "Fase 3",
        "tanggal": "2026-10-18",
        "sumber": {
            "matriks_terbit": PUBLISHED,
            "matriks_terbit_sha256": hash_pub,
            "dryrun": DRYRUN,
            "dryrun_sha256": sha256(DRYRUN),
            "baseline_sha256": hash_base,
            "residu_terbit_sha256": hash_residu,
            "master_sha256": sha256(MASTER),
        },
        "ringkasan": {
            "n_record_lampiran": len(lamp_ids),
            "n_terbaca_terbit": len(pub),
            "n_terbaca_dryrun": len(dry),
            **{f"n_{k.lower()}": v for k, v in counts.items()},
            "n_tak_terklasifikasi": n_lainnya,
            "n_remap222_tetap_tampilan": len(remap_stabil),
            "remap222_tetap_tampilan": remap_stabil,
            "penyebab": causes,
        },
        "gate": {
            "nol_penimpaan_matriks_terbit": hash_pub == EXPECTED_PUBLISHED_SHA,
            "nol_perubahan_baseline": hash_base == EXPECTED_BASELINE_SHA,
            "nol_perubahan_residu_terbit": hash_residu == EXPECTED_RESIDU_SHA,
            "diff_terdokumentasi": True,
            "tak_terklasifikasi": n_lainnya,
        },
        "per_record": details,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    lines = [
        "# TASK-223 — Diff Dry-Run Matriks vs Matriks Terbit",
        "",
        "**Tanggal:** 2026-10-18  ",
        "**Sifat:** dry-run; matriks terbit dan baseline tidak ditimpa.  ",
        f"**Matriks terbit:** `{PUBLISHED}`  ",
        f"**Dry-run:** `{DRYRUN}`",
        "",
        "## Ringkasan",
        "",
        "| Metrik | Nilai |",
        "| :--- | ---: |",
        f"| Record lampiran | {len(lamp_ids)} |",
        f"| Terbaca di matriks terbit | {len(pub)} |",
        f"| Terbaca di dry-run | {len(dry)} |",
        f"| Tetap | {counts['TETAP']} |",
        f"| Pindah | {counts['PINDAH']} |",
        f"| Baru | {counts['BARU']} |",
        f"| Hilang | {counts['HILANG']} |",
        f"| Tak terklasifikasi | {n_lainnya} |",
        f"| Remap TASK-222 tetap secara tampilan | {len(remap_stabil)} |",
        "",
        "**Penyebab perubahan:** " + ", ".join(f"`{k}` {v}" for k, v in sorted(causes.items())),
        "",
        "> `TASK-222_REMAP` berasal dari apply TASK-222 yang tidak meregenerasi matriks; "
        "`TASK-223_FIX*` berasal dari patch resolver sesi ini.",
        "",
        f"> {len(remap_stabil)} remap TASK-222 tidak mengubah sel matriks karena resolver lama sudah "
        "memindahkannya lewat sub-global. Setelah fix 1, penempatan yang sama kini berasal dari "
        "bidang record sendiri, bukan dari fallback lintas bidang.",
        "",
        "## Record berpindah",
        "",
        "| ID | Sebab | Bidang sebelum → sesudah | Sub sebelum → sesudah |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for d in details:
        lines.append(
            f"| `{d['id_usulan']}` | {', '.join(d['sebab'])} | "
            f"{d['bidang_sebelum']} → {d['bidang_sesudah']} | "
            f"{(d['sub_sebelum'] or '—')[:90]} → {(d['sub_sesudah'] or '—')[:90]} |"
        )
    lines += [
        "",
        "## Gate",
        "",
        f"- 0 penimpaan matriks terbit: `{output['gate']['nol_penimpaan_matriks_terbit']}` "
        f"(sha256 `{hash_pub[:16]}…`).",
        f"- 0 perubahan baseline: `{output['gate']['nol_perubahan_baseline']}` "
        f"(sha256 `{hash_base[:16]}…`).",
        f"- 0 perubahan residu terbit: `{output['gate']['nol_perubahan_residu_terbit']}` "
        f"(sha256 `{hash_residu[:16]}…`).",
        f"- {n_lainnya} record tak terklasifikasi (harus 0).",
        "",
    ]
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"✅ {OUT_JSON}")
    print(f"✅ {OUT_MD}")
    print(json.dumps(output["ringkasan"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
