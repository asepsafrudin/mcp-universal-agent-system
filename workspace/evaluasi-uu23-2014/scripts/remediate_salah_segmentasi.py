#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TASK-222 — remediasi 43 record SALAH_SEGMENTASI Lampiran UU 23/2014.

Mode default DRY-RUN (read-only):
  1. Fase 0 — susun manifest 43 baris (28 remap + 15 keputusan eksplisit).
  2. Fase 1 — validasi target baseline, collision check, simulasi resolver,
     dry-run diff, dan delta coverage.
  3. Fase 2 — tulis paket persetujuan owner (token + sha256 master).

Mode --apply hanya berjalan bila token persetujuan cocok, master belum berubah
sejak dry-run, dan backup bertimestamp berhasil dibuat. Fase 3 tidak dijalankan
oleh sesi TASK-222 tanpa persetujuan eksplisit owner.

Pemakaian:
    .venv/bin/python workspace/evaluasi-uu23-2014/scripts/remediate_salah_segmentasi.py
    .venv/bin/python .../remediate_salah_segmentasi.py --apply --approval-token <token>
"""

import argparse
import csv
import hashlib
import importlib.util
import json
import shutil
import subprocess
from collections import Counter
from copy import deepcopy
from datetime import datetime
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
BASELINE = ROOT / "storage/reports/matriks_komparasi_lampiran_uu23.json"
MASTER = ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
MASTER_JSONL = ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl"
JSON_DIR = MASTER.parent
KATALOG = ROOT / "storage/reports/katalog_usulan_lampiran_uu23.json"
KEPUTUSAN = ROOT / "storage/reports/gap_lampiran_uu23_keputusan.json"
REKONSILIASI = ROOT / "storage/reports/rekonsiliasi_gap_lampiran_uu23.json"
RESOLVER = ROOT / "workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py"
AUDIT = ROOT / "workspace/evaluasi-uu23-2014/scripts/audit_fragmen_lanjutan.py"
OUT_MANIFEST = ROOT / "storage/reports/remediasi_salah_segmentasi_manifest.json"
OUT_DRYRUN = ROOT / "storage/reports/remediasi_salah_segmentasi_dryrun.json"
OUT_CSV = ROOT / "storage/reports/remediasi_salah_segmentasi_manifest.csv"
OUT_MD = ROOT / "storage/reports/remediasi_salah_segmentasi_laporan.md"
BACKUP_ROOT = ROOT / "storage/backups"

TEXT_FIELDS = (
    "bunyi_rekomendasi_saran",
    "usulan_norma_baru",
    "pokok_masalah",
    "keterangan",
    "substansi_sumber",
    "kewenangan_pusat",
    "kewenangan_provinsi",
    "kewenangan_kab_kota",
)

DECISION_REMAP = "REMAP_KE_SUB_BASELINE"
DECISION_BIARKAN = "BIARKAN"
DECISION_KAJIAN = "REKLASIFIKASI_KAJIAN"
DECISION_OWNER = "PERLU_DECISION_OWNER"

# Keputusan Fase 0 untuk 15 record tanpa target (tidak mengubah teks/field).
NO_TARGET_DECISIONS = {
    "SARM-DAERAH-08-171": (
        DECISION_BIARKAN,
        "Dibiarkan sebagai artefak; tidak dihitung dalam coverage.",
    ),
    "SARM-DAERAH-08-172": (
        DECISION_BIARKAN,
        "Dibiarkan sebagai artefak; tidak dihitung dalam coverage.",
    ),
    "SARM-DAERAH-08-173": (
        DECISION_OWNER,
        "Substansi bidang Pemberdayaan Masyarakat dan Desa (sarana-prasarana desa), "
        "tetapi baseline M hanya memuat Penataan Desa dan Kerja Sama Desa. "
        "Kandidat sub baru untuk TASK-223; owner memutuskan rute.",
    ),
    "SARM-DAERAH-08-174": (
        DECISION_OWNER,
        "Substansi bidang Pemberdayaan Masyarakat dan Desa (kapasitas aparatur desa), "
        "tidak ada sub baseline yang cocok. Kandidat sub baru TASK-223; perlu keputusan owner.",
    ),
    "SARM-DAERAH-08-175": (
        DECISION_OWNER,
        "Substansi bidang Pemberdayaan Masyarakat dan Desa (usaha ekonomi desa), "
        "tidak ada sub baseline yang cocok. Kandidat sub baru TASK-223; perlu keputusan owner.",
    ),
    "SARM-DAERAH-08-176": (
        DECISION_OWNER,
        "Substansi bidang Pemberdayaan Masyarakat dan Desa (ketahanan pangan desa); "
        "sumber juga mencatat 'Tidak Ada Usulan Khusus'. Perlu keputusan owner.",
    ),
    "SARM-DAERAH-08-178": (
        DECISION_KAJIAN,
        "Direkomendasikan ke jalur kajian/naratif (tanpa mutasi).",
    ),
    "SARM-DAERAH-10-018": (
        DECISION_OWNER,
        "Label tingkat bidang 'Perhubungan (Transportasi)'; isi mencakup terminal, "
        "pelabuhan, dan bandara (LLAJ, Pelayaran, Penerbangan sekaligus).",
    ),
    "SARM-DAERAH-10-020": (
        DECISION_OWNER,
        "Label gabungan dua bidang 'Pertanian Dan Perikanan'; tidak dapat dipetakan "
        "ke satu sub tunggal tanpa keputusan owner.",
    ),
    "SARM-DAERAH-14-033": (
        DECISION_OWNER,
        "Label tingkat bidang ESDM; isi mencakup galian C dan energi terbarukan "
        "(Mineral dan Batubara serta Energi Baru Terbarukan sekaligus).",
    ),
    "SARM-KL-01-001": (
        DECISION_OWNER,
        "Usulan restrukturisasi 7 subbidang Sosial, bukan satu sub-urusan. "
        "Perlu diputuskan sebagai katalog sub baru TASK-223.",
    ),
    "SARM-KL-03-001": (
        DECISION_OWNER,
        "Penegasan pembinaan/pengawasan kearsipan lintas sub; tidak ada satu sub "
        "baseline yang eksplisit menjadi target.",
    ),
    "SARM-KL-11-001": (
        DECISION_BIARKAN,
        "Field sub hanya angka '**2**' (artefak penomoran halaman), "
        "bukan nama sub-urusan.",
    ),
    "SARM-KL-18-003": (
        DECISION_KAJIAN,
        "Direkomendasikan ke jalur kajian/naratif (tanpa mutasi).",
    ),
    "SARM-KL-33-001": (
        DECISION_OWNER,
        "Usulan restrukturisasi 10 sub-urusan Pekerjaan Umum, bukan satu sub-urusan. "
        "Perlu diputuskan sebagai katalog sub baru TASK-223.",
    ),
}


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_text(rec):
    payload = {f: rec.get(f) for f in TEXT_FIELDS}
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def load_resolver():
    spec = importlib.util.spec_from_file_location("gm", RESOLVER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def dump_jsonl(path, records):
    path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n",
        encoding="utf-8",
    )


def resolve(gm, canon, bmap, rec):
    kode, metode = gm.resolve_bidang(rec, canon, bmap)
    sub = gm.lookup_sub(rec, kode or "", bmap)
    return kode, (sub["nama"] if sub else None), metode


def build_rows(katalog, overlay, master_by_id, bmap, canon, gm):
    rows = []
    kelompok = (
        ("BERTARGET", katalog["salah_segmentasi_bertarget"]),
        ("TANPA_TARGET", katalog["salah_segmentasi_tanpa_target"]),
    )
    no = 0
    for nama_kelompok, items in kelompok:
        for x in items:
            no += 1
            rid = x["id_usulan"]
            rec = master_by_id[rid]
            lama = {
                "bidang_urusan": rec.get("bidang_urusan"),
                "sub_bidang_urusan": rec.get("sub_bidang_urusan"),
            }
            provenance = {
                "naskah_asli_ref": rec.get("naskah_asli_ref"),
                "sub_urusan_baseline": rec.get("sub_urusan_baseline"),
            }
            row = {
                "no": no,
                "id_usulan": rid,
                "kategori_sumber": rec.get("kategori_sumber"),
                "target_uu23": rec.get("target_uu23"),
                "kelompok": nama_kelompok,
                "keputusan": None,
                "nilai_lama": lama,
                "nilai_baru": dict(lama),
                "perubahan": [],
                "target": None,
                "alasan": x.get("alasan"),
                "rekomendasi": None,
                "bukti": {
                    "dokumen_sumber": x.get("dokumen_sumber"),
                    "halaman_sumber": x.get("halaman_sumber"),
                    "kelas_lampiran": x.get("kelas_lampiran"),
                    "kutipan_dari": x.get("kutipan_dari"),
                    "kutipan_verbatim": x.get("kutipan_verbatim"),
                },
                "provenance_tidak_diubah": provenance,
                "sha256_teks_sebelum": sha256_text(rec),
                "validasi": {},
            }
            if nama_kelompok == "BERTARGET":
                kode = x["bidang_induk_kode"]
                sub = x["target_sub"]
                nama_bidang = bmap[kode]["nama"]
                # Pertahankan nilai lama bila normalisasinya sudah sama (hindari
                # perubahan kosmetik kapitalisasi).
                bidang_baru = (
                    lama["bidang_urusan"]
                    if gm.norm_key(lama["bidang_urusan"]) == gm.norm_key(nama_bidang)
                    else nama_bidang
                )
                sub_baru = (
                    lama["sub_bidang_urusan"]
                    if gm.norm_sub(lama["sub_bidang_urusan"]) == gm.norm_sub(sub)
                    else sub
                )
                baru = {"bidang_urusan": bidang_baru, "sub_bidang_urusan": sub_baru}
                for field in ("bidang_urusan", "sub_bidang_urusan"):
                    if lama[field] != baru[field]:
                        row["perubahan"].append(
                            {"field": field, "sebelum": lama[field], "sesudah": baru[field]}
                        )
                row["nilai_baru"] = baru
                row["keputusan"] = DECISION_REMAP
                row["target"] = {
                    "bidang_kode": kode,
                    "bidang_nama": nama_bidang,
                    "sub_urusan": sub,
                }
                simulasi = dict(rec)
                simulasi.update(baru)
                skode, ssub, smetode = resolve(gm, canon, bmap, simulasi)
                row["validasi"] = {
                    "resolver_sebelum": dict(zip(("kode", "sub", "metode"), resolve(gm, canon, bmap, rec))),
                    "resolver_sesudah": {"kode": skode, "sub": ssub, "metode": smetode},
                    "target_ada_di_baseline": (kode, sub) in {
                        (b["kode"], s["nama_sub_urusan"])
                        for b in _baseline_bidang(bmap)
                        for s in b["sub_urusan"]
                    },
                    "overlay_cocok": (overlay[rid].get("kode"), overlay[rid].get("sub")) == (kode, sub),
                    "simulasi_cocok": skode == kode and ssub == sub,
                }
            else:
                keputusan, rekomendasi = NO_TARGET_DECISIONS[rid]
                row["keputusan"] = keputusan
                row["rekomendasi"] = rekomendasi
                row["validasi"] = {
                    "resolver_sebelum": dict(zip(("kode", "sub", "metode"), resolve(gm, canon, bmap, rec))),
                    "target_ada_di_baseline": None,
                    "overlay_cocok": overlay[rid].get("kode") is None and overlay[rid].get("sub") is None,
                    "simulasi_cocok": None,
                }
            rows.append(row)
    return rows


def _baseline_bidang(bmap):
    return [
        {
            "kode": kode,
            "nama_bidang": info["nama"],
            "is_new_bidang": bool(info.get("is_new")),
            "sub_urusan": [{"nama_sub_urusan": s["nama"]} for s in info["subs"]],
        }
        for kode, info in bmap.items()
    ]


def valid_pairs(bmap):
    return {
        (kode, s["nama"])
        for kode, info in bmap.items()
        if not info.get("is_new")
        for s in info["subs"]
    }


def assess_coverage(ids, master_by_id, patch, targets, gm, canon, bmap):
    pairs = valid_pairs(bmap)
    hits = {}
    methods = Counter()
    kode_counts = Counter()
    exact = 0
    for rid in ids:
        rec = dict(master_by_id[rid])
        if rid in patch:
            rec.update(patch[rid])
        kode, sub, metode = resolve(gm, canon, bmap, rec)
        methods[metode] += 1
        kode_counts[kode] += 1
        key = (kode, sub) if kode and sub else None
        hits[rid] = key if key in pairs else None
        if rid in targets and hits[rid] == targets[rid]:
            exact += 1
    sub_hit = Counter(v for v in hits.values() if v)
    covered = set(sub_hit)
    all_pairs = sorted(pairs)
    empty = [p for p in all_pairs if p not in covered]
    return {
        "mapped": sum(1 for v in hits.values() if v),
        "unmapped": sum(1 for v in hits.values() if not v),
        "distinct_sub": len(covered),
        "sub_kosong": len(empty),
        "sub_kosong_daftar": [f"{k}/{s}" for k, s in empty],
        "methods": dict(sorted(methods.items())),
        "kode_counts": dict(sorted(kode_counts.items())),
        "sub_hit": {f"{k}/{s}": n for (k, s), n in sorted(sub_hit.items())},
        "exact_target": exact,
        "hits": hits,
    }


def collision_report(rows, master, master_by_id, overlay, bmap):
    pairs = valid_pairs(bmap)
    ids = [r["id_usulan"] for r in rows]
    remap = [r for r in rows if r["keputusan"] == DECISION_REMAP]
    problems = []

    dup = [i for i, n in Counter(ids).items() if n > 1]
    if dup:
        problems.append(f"id duplikat: {dup}")
    if len(ids) != 43:
        problems.append(f"jumlah manifest {len(ids)} != 43")

    grup = Counter(r["kelompok"] for r in rows)
    if grup != {"BERTARGET": 28, "TANPA_TARGET": 15}:
        problems.append(f"komposisi kelompok salah: {dict(grup)}")

    for row in rows:
        rid = row["id_usulan"]
        if rid not in master_by_id:
            problems.append(f"{rid}: tidak ada di master")
            continue
        if master_by_id[rid].get("target_uu23") != "LAMPIRAN_URUSAN":
            problems.append(f"{rid}: target_uu23 bukan LAMPIRAN_URUSAN")
        if not row["keputusan"]:
            problems.append(f"{rid}: keputusan kosong")
        if row["kelompok"] == "BERTARGET":
            tgt = row["target"]
            key = (tgt["bidang_kode"], tgt["sub_urusan"])
            if key not in pairs:
                problems.append(f"{rid}: target {key} tidak ada di baseline")
            if (overlay[rid].get("kode"), overlay[rid].get("sub")) != key:
                problems.append(f"{rid}: target berbeda dari overlay")
            if not row["perubahan"]:
                problems.append(f"{rid}: tidak ada perubahan field")
            if not row["validasi"]["simulasi_cocok"]:
                problems.append(f"{rid}: simulasi resolver tidak cocok")
        else:
            if row["perubahan"]:
                problems.append(f"{rid}: record tanpa target justru punya perubahan")
            if row["keputusan"] not in {DECISION_BIARKAN, DECISION_KAJIAN, DECISION_OWNER}:
                problems.append(f"{rid}: keputusan tanpa target tidak dikenal")

    target_pairs = Counter(
        (r["target"]["bidang_kode"], r["target"]["sub_urusan"]) for r in remap
    )
    for key, n in target_pairs.items():
        if key not in pairs:
            problems.append(f"target ganda tidak valid {key}")
    if any(k[0] == "LINTAS_BIDANG" for k in target_pairs):
        problems.append("target memakai bidang LINTAS_BIDANG")

    return {
        "lolos": not problems,
        "masalah": problems,
        "n_id_unik": len(set(ids)),
        "n_record": len(rows),
        "n_remap": len(remap),
        "n_tanpa_target": len(rows) - len(remap),
        "n_field_change": sum(len(r["perubahan"]) for r in rows),
        "n_record_berubah": sum(1 for r in rows if r["perubahan"]),
        "target_ganda": [
            {"bidang_kode": k[0], "sub_urusan": k[1], "n_record": n}
            for k, n in sorted(target_pairs.items())
            if n > 1
        ],
        "master_n": len(master),
        "master_target_uu23": dict(
            sorted(Counter(r.get("target_uu23") for r in master).items())
        ),
    }


def text_immutability(rows, master_by_id):
    out = []
    for row in rows:
        before = row["sha256_teks_sebelum"]
        rec = dict(master_by_id[row["id_usulan"]])
        rec.update(row["nilai_baru"])
        after = sha256_text(rec)
        out.append(
            {
                "id_usulan": row["id_usulan"],
                "sama": before == after,
                "sha256_sebelum": before,
                "sha256_sesudah": after,
            }
        )
    return out


def patch_map(rows):
    return {
        r["id_usulan"]: dict(r["nilai_baru"])
        for r in rows
        if r["keputusan"] == DECISION_REMAP
    }


def run_audit():
    proc = subprocess.run(
        [str(ROOT / ".venv/bin/python"), str(AUDIT), "--strict"],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    summary = ""
    for line in proc.stdout.splitlines():
        if line.startswith("record bertemuan"):
            summary = line.strip()
            break
    return {
        "exit": proc.returncode,
        "ringkasan": summary,
        "tail": proc.stdout.strip().splitlines()[-4:],
    }


def approval_token(rows, master_sha):
    payload = {
        "task": "TASK-222",
        "master_sha256": master_sha,
        "rows": [
            {
                "id_usulan": r["id_usulan"],
                "keputusan": r["keputusan"],
                "nilai_baru": r["nilai_baru"],
                "target": r["target"],
            }
            for r in rows
        ],
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def check_apply_sources(remap_ids):
    in_master_jsonl = {r["id_usulan"] for r in load_jsonl(MASTER_JSONL)} & set(remap_ids)
    batches = {}
    for path in sorted(JSON_DIR.glob("*.jsonl")):
        if path == MASTER_JSONL:
            continue
        hit = {r["id_usulan"] for r in load_jsonl(path)} & set(remap_ids)
        if hit:
            batches[path.name] = len(hit)
    return {
        "master_jsonl": len(in_master_jsonl),
        "master_jsonl_lengkap": len(in_master_jsonl) == len(remap_ids),
        "batch": batches,
        "batch_total": sum(batches.values()),
    }


def build_outputs(rows, master, master_by_id, ids_lampiran, gm, canon, bmap, collision, audit):
    patch = patch_map(rows)
    targets = {
        r["id_usulan"]: (r["target"]["bidang_kode"], r["target"]["sub_urusan"])
        for r in rows
        if r["keputusan"] == DECISION_REMAP
    }
    cov_before = assess_coverage(ids_lampiran, master_by_id, {}, targets, gm, canon, bmap)
    cov_after = assess_coverage(ids_lampiran, master_by_id, patch, targets, gm, canon, bmap)

    new_subs = sorted(set(cov_after["sub_hit"]) - set(cov_before["sub_hit"]))
    lost_subs = sorted(set(cov_before["sub_hit"]) - set(cov_after["sub_hit"]))
    per_bidang = []
    for kode in sorted(set(cov_before["kode_counts"]) | set(cov_after["kode_counts"])):
        before = sum(1 for v in cov_before["hits"].values() if v and v[0] == kode)
        after = sum(1 for v in cov_after["hits"].values() if v and v[0] == kode)
        if before != after:
            per_bidang.append(
                {
                    "kode": kode,
                    "bidang": bmap[kode]["nama"] if kode in bmap else kode,
                    "sebelum": before,
                    "sesudah": after,
                    "delta": after - before,
                }
            )

    before_map = {k: v for k, v in cov_before.items() if k not in {"hits", "sub_hit", "kode_counts"}}
    after_map = {k: v for k, v in cov_after.items() if k not in {"hits", "sub_hit", "kode_counts"}}

    coverage = {
        "definisi": (
            "Record terpetakan = resolver menghasilkan pasangan (kode bidang, sub) "
            "yang persis ada di baseline 32 bidang/164 sub; LINTAS_BIDANG dikecualikan."
        ),
        "n_record_lampiran": len(ids_lampiran),
        "sebelum": before_map,
        "sesudah": after_map,
        "delta": {
            "record_terpetakan": after_map["mapped"] - before_map["mapped"],
            "sub_tercakup": after_map["distinct_sub"] - before_map["distinct_sub"],
            "sub_kosong": after_map["sub_kosong"] - before_map["sub_kosong"],
            "resolver_bidang_sub": after_map["methods"].get("bidang+sub", 0)
            - before_map["methods"].get("bidang+sub", 0),
            "target_persis": after_map["exact_target"] - before_map["exact_target"],
        },
        "sub_baru_tercakup": new_subs,
        "sub_kehilangan_cakupan": lost_subs,
        "per_bidang": per_bidang,
        "catatan": (
            "Angka rekonsiliasi adjudikasi (227/274 record; 102/164 sub) memakai overlay "
            "TASK-220, termasuk VARIAN_NOMENKLATUR dan target 28 remap. Angka di sini "
            "mengukur field master apa adanya melalui resolver, sehingga lebih rendah "
            "sebelum patch dan menjadi dasar delta."
        ),
    }

    text_check = text_immutability(rows, master_by_id)
    applies = check_apply_sources([r["id_usulan"] for r in rows if r["keputusan"] == DECISION_REMAP])
    master_sha = sha256_file(MASTER)
    token = approval_token(rows, master_sha)

    summary = {
        "n_manifest": len(rows),
        "n_remap": sum(1 for r in rows if r["keputusan"] == DECISION_REMAP),
        "n_tanpa_target": sum(1 for r in rows if r["kelompok"] == "TANPA_TARGET"),
        "keputusan_tanpa_target": dict(
            sorted(
                Counter(
                    r["keputusan"] for r in rows if r["kelompok"] == "TANPA_TARGET"
                ).items()
            )
        ),
        "n_field_change": collision["n_field_change"],
        "n_record_berubah": collision["n_record_berubah"],
        "n_text_berubah": sum(1 for x in text_check if not x["sama"]),
        "master_n": len(master),
    }

    manifest = {
        "task": "TASK-222",
        "tanggal_dibuat": datetime.now().isoformat(timespec="seconds"),
        "sifat": "READ-ONLY manifest; belum ada mutasi master.",
        "sumber": {
            "katalog": str(KATALOG),
            "overlay_keputusan": str(KEPUTUSAN),
            "rekonsiliasi": str(REKONSILIASI),
            "baseline": str(BASELINE),
            "master": str(MASTER),
            "resolver": str(RESOLVER),
        },
        "master_sha256_sebelum": master_sha,
        "master_jsonl_sha256_sebelum": sha256_file(MASTER_JSONL),
        "ringkasan": summary,
        "gate": {
            "gate_0_manifest_lengkap": len(rows) == 43 and all(r["keputusan"] for r in rows),
            "gate_1_validasi_target": collision["lolos"],
            "gate_1_collision_nol": not collision["masalah"],
            "gate_1_teks_tidak_berubah": summary["n_text_berubah"] == 0,
            "gate_2_persetujuan": False,
        },
        "collision": collision,
        "coverage": coverage,
        "sumber_apply": applies,
        "persetujuan": {
            "token": token[:16],
            "token_sha256": token,
            "master_sha256": master_sha,
            "pernyataan": (
                "Apply 28 remap bidang/sub pada TASK-222 dengan token ini; "
                "15 record tanpa target tetap tanpa mutasi."
            ),
        },
        "manifest": rows,
    }

    dryrun = {
        "task": "TASK-222",
        "mode": "DRY_RUN",
        "tanggal": datetime.now().isoformat(timespec="seconds"),
        "ringkasan": summary,
        "diff": [
            {
                "id_usulan": r["id_usulan"],
                "keputusan": r["keputusan"],
                "perubahan": r["perubahan"],
                "target": r["target"],
                "resolver_sebelum": r["validasi"].get("resolver_sebelum"),
                "resolver_sesudah": r["validasi"].get("resolver_sesudah"),
            }
            for r in rows
            if r["perubahan"]
        ],
        "coverage": coverage,
        "collision": collision,
        "text_immutability": text_check,
        "sumber_apply": applies,
        "audit_strict": audit,
        "mutasi": False,
    }
    return manifest, dryrun


def write_csv(rows, path):
    fields = [
        "no",
        "id_usulan",
        "kelompok",
        "keputusan",
        "kategori_sumber",
        "bidang_lama",
        "sub_lama",
        "bidang_baru",
        "sub_baru",
        "bidang_kode",
        "alasan",
        "kutipan_dari",
        "kutipan_verbatim",
        "dokumen_sumber",
        "halaman_sumber",
    ]
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for r in rows:
            writer.writerow(
                {
                    "no": r["no"],
                    "id_usulan": r["id_usulan"],
                    "kelompok": r["kelompok"],
                    "keputusan": r["keputusan"],
                    "kategori_sumber": r["kategori_sumber"],
                    "bidang_lama": r["nilai_lama"]["bidang_urusan"],
                    "sub_lama": r["nilai_lama"]["sub_bidang_urusan"],
                    "bidang_baru": r["nilai_baru"]["bidang_urusan"],
                    "sub_baru": r["nilai_baru"]["sub_bidang_urusan"],
                    "bidang_kode": (r["target"] or {}).get("bidang_kode", ""),
                    "alasan": r["alasan"],
                    "kutipan_dari": r["bukti"]["kutipan_dari"],
                    "kutipan_verbatim": r["bukti"]["kutipan_verbatim"],
                    "dokumen_sumber": r["bukti"]["dokumen_sumber"],
                    "halaman_sumber": r["bukti"]["halaman_sumber"],
                }
            )


def esc(value):
    text = str(value if value is not None else "")
    text = text.replace("<br>", " ").replace("<br/>", " ").replace("<br />", " ")
    return text.replace("|", "\\|").replace("\n", " ")


def write_markdown(manifest, dryrun):
    s = manifest["ringkasan"]
    cov = manifest["coverage"]
    col = manifest["collision"]
    pb = manifest["persetujuan"]
    remap = [r for r in manifest["manifest"] if r["keputusan"] == DECISION_REMAP]
    tanpa = [r for r in manifest["manifest"] if r["kelompok"] == "TANPA_TARGET"]
    lines = [
        "# TASK-222 — Manifest & Dry-run Remediasi 43 Record SALAH_SEGMENTASI",
        "",
        f"**Tanggal:** {manifest['tanggal_dibuat']}  ",
        "**Sifat:** READ-ONLY — belum ada mutasi master.  ",
        "**Sumber:** katalog TASK-220, overlay keputusan, rekonsiliasi, master 787 record.",
        "",
        "## 1. Ringkasan",
        "",
        "| Metrik | Nilai |",
        "| :--- | ---: |",
        f"| Record manifest | {s['n_manifest']} |",
        f"| Remap ke sub baseline | {s['n_remap']} |",
        f"| Tanpa target (keputusan eksplisit) | {s['n_tanpa_target']} |",
        f"| Field berubah | {s['n_field_change']} |",
        f"| Record berubah | {s['n_record_berubah']} |",
        f"| Field teks berubah | {s['n_text_berubah']} |",
        f"| Master sebelum/sesudah simulasi | {s['master_n']} / {s['master_n']} |",
        "",
        "Keputusan 15 record tanpa target: "
        + ", ".join(f"`{k}` {v}" for k, v in s["keputusan_tanpa_target"].items())
        + ".",
        "",
        "## 2. Gate Fase 0–2",
        "",
        "| Gate | Status |",
        "| :--- | :--- |",
        f"| Fase 0 — manifest 43/43 lengkap | {'LOLOS' if manifest['gate']['gate_0_manifest_lengkap'] else 'GAGAL'} |",
        f"| Fase 1 — validasi target & collision | {'LOLOS' if manifest['gate']['gate_1_validasi_target'] else 'GAGAL'} |",
        f"| Fase 1 — teks tidak berubah | {'LOLOS' if manifest['gate']['gate_1_teks_tidak_berubah'] else 'GAGAL'} |",
        "| Fase 2 — persetujuan owner | MENUNGGU |",
        "",
        f"Collision check: **{len(col['masalah'])} masalah**, 0 tabrakan ID, "
        f"{col['n_remap']} remap, {col['n_field_change']} perubahan field. "
        "Sub tujuan yang dipakai lebih dari satu record: "
        + (
            ", ".join(
                f"{x['bidang_kode']}/{x['sub_urusan']} ({x['n_record']})"
                for x in col["target_ganda"]
            )
            or "tidak ada"
        )
        + " — sah, bukan tabrakan identitas.",
        "",
        "Distribusi `target_uu23` master: "
        + ", ".join(f"`{k}` {v}" for k, v in col["master_target_uu23"].items())
        + " (tidak berubah pada simulasi).",
        "",
        "## 3. Delta coverage (master-based)",
        "",
        "| Metrik | Sebelum | Sesudah | Delta |",
        "| :--- | ---: | ---: | ---: |",
        f"| Record terpetakan | {cov['sebelum']['mapped']} | {cov['sesudah']['mapped']} | {cov['delta']['record_terpetakan']:+d} |",
        f"| Sub tercakup | {cov['sebelum']['distinct_sub']} | {cov['sesudah']['distinct_sub']} | {cov['delta']['sub_tercakup']:+d} |",
        f"| Sub kosong | {cov['sebelum']['sub_kosong']} | {cov['sesudah']['sub_kosong']} | {cov['delta']['sub_kosong']:+d} |",
        f"| Resolusi bidang+sub | {cov['sebelum']['methods'].get('bidang+sub', 0)} | {cov['sesudah']['methods'].get('bidang+sub', 0)} | {cov['delta']['resolver_bidang_sub']:+d} |",
        f"| Resolusi tepat ke target | {cov['sebelum']['exact_target']} | {cov['sesudah']['exact_target']} | {cov['delta']['target_persis']:+d} |",
        "",
        f"- Sub baru tercakup: {', '.join(f'`{x}`' for x in cov['sub_baru_tercakup']) or '—'}.",
        f"- Sub kehilangan cakupan: {', '.join(f'`{x}`' for x in cov['sub_kehilangan_cakupan']) or 'tidak ada'}.",
        "",
        "| Bidang | Sebelum | Sesudah | Delta |",
        "| :--- | ---: | ---: | ---: |",
    ]
    for b in cov["per_bidang"]:
        lines.append(
            f"| {esc(b['kode'])} — {esc(b['bidang'])} | {b['sebelum']} | {b['sesudah']} | {b['delta']:+d} |"
        )
    lines += [
        "",
        f"> {cov['catatan']}",
        "",
        "## 4. Manifest 28 remap",
        "",
        "| # | ID | Bidang lama → baru | Sub lama → baru | Target | Validasi |",
        "| ---: | :--- | :--- | :--- | :--- | :--- |",
    ]
    for r in remap:
        tgt = r["target"]
        valid = r["validasi"]
        lines.append(
            "| {no} | `{rid}` | {bl} → {bb} | {sl} → {sb} | {kode}/{tsub} | "
            "baseline={bl_ok}, overlay={ov_ok}, resolver={sim_ok} |".format(
                no=r["no"],
                rid=r["id_usulan"],
                bl=esc(r["nilai_lama"]["bidang_urusan"]),
                bb=esc(r["nilai_baru"]["bidang_urusan"]),
                sl=esc(r["nilai_lama"]["sub_bidang_urusan"]),
                sb=esc(r["nilai_baru"]["sub_bidang_urusan"]),
                kode=tgt["bidang_kode"],
                tsub=esc(tgt["sub_urusan"]),
                bl_ok="ya" if valid["target_ada_di_baseline"] else "TIDAK",
                ov_ok="ya" if valid["overlay_cocok"] else "TIDAK",
                sim_ok="cocok" if valid["simulasi_cocok"] else "TIDAK",
            )
        )
    lines += [
        "",
        "## 5. Keputusan 15 record tanpa target",
        "",
        "| # | ID | Keputusan | Alasan katalog | Rekomendasi | Bukti |",
        "| ---: | :--- | :--- | :--- | :--- | :--- |",
    ]
    for r in tanpa:
        halaman = r["bukti"]["halaman_sumber"] or "tidak tercatat"
        lines.append(
            f"| {r['no']} | `{r['id_usulan']}` | `{r['keputusan']}` | {esc(r['alasan'])} | "
            f"{esc(r['rekomendasi'])} | {esc(r['bukti']['dokumen_sumber'])} — {esc(halaman)} |"
        )
    lines += [
        "",
        "## 6. Paket persetujuan owner (Fase 2)",
        "",
        f"**Token persetujuan:** `{pb['token']}`  ",
        f"**SHA256 master saat dry-run:** `{pb['master_sha256']}`  ",
        f"**SHA256 manifest penuh:** `{pb['token_sha256']}`",
        "",
        "Permintaan persetujuan:",
        "",
        f"> {pb['pernyataan']}",
        "",
        "Perintah Fase 3 (hanya setelah persetujuan tertulis):",
        "",
        "```bash",
        "cd /home/aseps/MCP",
        ".venv/bin/python workspace/evaluasi-uu23-2014/scripts/remediate_salah_segmentasi.py \\",
        f"  --apply --approval-token {pb['token']}",
        "```",
        "",
        "Apply akan: (1) memverifikasi hash master, (2) membuat backup bertimestamp, "
        "(3) menambal hanya `bidang_urusan`/`sub_bidang_urusan` pada master JSON, master "
        "JSONL, dan batch JSONL terkait, (4) memverifikasi 787 record + teks tidak berubah, "
        "(5) menjalankan audit `--strict`.",
        "",
        "## 7. Gate repo & mutasi",
        "",
        f"- Audit fragmen `--strict`: exit **{dryrun['audit_strict']['exit']}**, "
        f"{dryrun['audit_strict']['ringkasan'] or 'ringkasan tidak terbaca'}.",
        f"- Mutasi dataset: **{'YA' if dryrun['mutasi'] else 'TIDAK'}** (mode dry-run).",
        f"- Sumber apply: master JSONL {manifest['sumber_apply']['master_jsonl']}/28; "
        f"batch JSONL {manifest['sumber_apply']['batch_total']} baris pada "
        f"{len(manifest['sumber_apply']['batch'])} berkas "
        f"({', '.join(manifest['sumber_apply']['batch']) or '—'}).",
        "",
        "## 8. Bukti kutipan (sampel lengkap di CSV/JSON)",
        "",
    ]
    for r in manifest["manifest"][:5]:
        lines.append(
            f"- `{r['id_usulan']}` — kutipan `{r['bukti']['kutipan_dari']}`: "
            f"“{esc(r['bukti']['kutipan_verbatim'])[:300]}”"
        )
    lines += [
        "",
        "> Artefak lengkap: `remediasi_salah_segmentasi_manifest.json`, "
        "`remediasi_salah_segmentasi_manifest.csv`, "
        "`remediasi_salah_segmentasi_dryrun.json`.",
        "",
    ]
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")


def write_reports(manifest, dryrun, rows):
    OUT_MANIFEST.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    OUT_DRYRUN.write_text(
        json.dumps(dryrun, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    write_csv(rows, OUT_CSV)
    write_markdown(manifest, dryrun)


def apply_manifest(manifest, rows, token, gm, canon, bmap):
    expected = manifest["persetujuan"]["token"]
    if token != expected:
        print(f"BATAL: token persetujuan tidak cocok (diberikan {token!r}, harapan {expected!r}).")
        return 2
    if sha256_file(MASTER) != manifest["master_sha256_sebelum"]:
        print("BATAL: master berubah sejak dry-run; jalankan ulang dry-run.")
        return 2

    remap = patch_map(rows)
    targets = {
        r["id_usulan"]: (r["target"]["bidang_kode"], r["target"]["sub_urusan"])
        for r in rows
        if r["keputusan"] == DECISION_REMAP
    }
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = BACKUP_ROOT / f"task-222-remediasi-segmentasi-{ts}"
    backup.mkdir(parents=True, exist_ok=False)

    batch_paths = []
    for path in sorted(JSON_DIR.glob("*.jsonl")):
        records = load_jsonl(path)
        if any(r.get("id_usulan") in remap for r in records):
            batch_paths.append(path)

    for path in [MASTER, MASTER_JSONL, *batch_paths]:
        shutil.copy2(path, backup / path.name)
        print("Backup:", path.name)

    master = load_json(MASTER)
    pre_master = deepcopy(master)
    before_text = {r["id_usulan"]: sha256_text(r) for r in master}
    changes = []
    touched = 0
    for rec in master:
        patch = remap.get(rec.get("id_usulan"))
        if not patch:
            continue
        for field, new_value in patch.items():
            old_value = rec.get(field)
            if old_value != new_value:
                changes.append(
                    {
                        "id_usulan": rec["id_usulan"],
                        "field": field,
                        "sebelum": old_value,
                        "sesudah": new_value,
                    }
                )
        rec.update(patch)
        touched += 1
    MASTER.write_text(json.dumps(master, ensure_ascii=False, indent=2), encoding="utf-8")

    jsonl = load_jsonl(MASTER_JSONL)
    for rec in jsonl:
        patch = remap.get(rec.get("id_usulan"))
        if patch:
            rec.update(patch)
    dump_jsonl(MASTER_JSONL, jsonl)

    batch_touched = 0
    for path in batch_paths:
        records = load_jsonl(path)
        for rec in records:
            patch = remap.get(rec.get("id_usulan"))
            if patch:
                rec.update(patch)
                batch_touched += 1
        dump_jsonl(path, records)

    after_text = {r["id_usulan"]: sha256_text(r) for r in master}
    text_changed = [rid for rid in before_text if before_text[rid] != after_text[rid]]
    target_cocok = 0
    for rid, target in targets.items():
        kode, sub, _ = resolve(gm, canon, bmap, index_by_id(master)[rid])
        if (kode, sub) == target:
            target_cocok += 1
    allowed = {"bidang_urusan", "sub_bidang_urusan"}
    unexpected = []
    changed_ids = []
    for before, after in zip(pre_master, master):
        for field in set(before) | set(after):
            if before.get(field) != after.get(field):
                if field not in allowed:
                    unexpected.append(
                        {
                            "id_usulan": after["id_usulan"],
                            "field": field,
                            "sebelum": before.get(field),
                            "sesudah": after.get(field),
                        }
                    )
                elif after["id_usulan"] not in changed_ids:
                    changed_ids.append(after["id_usulan"])
    jsonl_konsisten = jsonl == master
    audit = run_audit()
    payload = {
        "task": "TASK-222",
        "tanggal": datetime.now().isoformat(timespec="seconds"),
        "mode": "APPLY",
        "token": token,
        "backup": str(backup),
        "n_record_manifest": len(rows),
        "n_record_dipatch": touched,
        "n_field_change": len(changes),
        "changes": changes,
        "n_batch_baris_dipatch": batch_touched,
        "batch_berkas": [p.name for p in batch_paths],
        "n_master": len(master),
        "n_master_jsonl": len(jsonl),
        "n_record_berubah": len(changed_ids),
        "changed_ids": sorted(changed_ids),
        "unexpected_field_changes": unexpected,
        "kategori_target_uu23": dict(
            sorted(Counter(r.get("target_uu23") for r in master).items())
        ),
        "jsonl_konsisten": jsonl_konsisten,
        "target_cocok": target_cocok,
        "text_changed": text_changed,
        "master_sha256_sebelum": manifest["master_sha256_sebelum"],
        "master_sha256_sesudah": sha256_file(MASTER),
        "audit_strict": audit,
    }
    out = ROOT / f"storage/reports/remediasi_salah_segmentasi_apply_{ts}.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    write_apply_markdown(payload, rows, out.with_suffix(".md"))
    print(
        f"Apply selesai: {touched} record, {len(changes)} field, "
        f"{batch_touched} baris batch, master {len(master)}, "
        f"target cocok {target_cocok}/28, teks berubah {len(text_changed)}, "
        f"audit exit {audit['exit']}."
    )
    print("Log:", out)
    ok = (
        touched == 28
        and len(changes) == 44
        and target_cocok == 28
        and not text_changed
        and not unexpected
        and len(changed_ids) == 28
        and jsonl_konsisten
        and len(master) == 787
        and audit["exit"] == 0
    )
    return 0 if ok else 1


def write_apply_markdown(payload, rows, path):
    remap = [r for r in rows if r["keputusan"] == DECISION_REMAP]
    lines = [
        "# TASK-222 — Laporan Apply Fase 3",
        "",
        f"**Tanggal:** {payload['tanggal']}  ",
        f"**Token:** `{payload['token']}`  ",
        f"**Backup:** `{payload['backup']}`",
        "",
        "## 1. Ringkasan",
        "",
        "| Metrik | Nilai |",
        "| :--- | ---: |",
        f"| Record dipatch | {payload['n_record_dipatch']} |",
        f"| Record berubah (field-level) | {payload['n_record_berubah']} |",
        f"| Field berubah | {payload['n_field_change']} |",
        f"| Baris batch dipatch | {payload['n_batch_baris_dipatch']} |",
        f"| Master sesudah | {payload['n_master']} |",
        f"| Target cocok | {payload['target_cocok']}/28 |",
        f"| Teks berubah | {len(payload['text_changed'])} |",
        f"| Field di luar segmentasi berubah | {len(payload['unexpected_field_changes'])} |",
        f"| JSONL = JSON | {'ya' if payload['jsonl_konsisten'] else 'TIDAK'} |",
        f"| Audit `--strict` | exit {payload['audit_strict']['exit']} — {payload['audit_strict']['ringkasan']} |",
        "",
        "Distribusi `target_uu23`: "
        + ", ".join(f"`{k}` {v}" for k, v in payload["kategori_target_uu23"].items())
        + ".",
        "",
        "## 2. Sebelum/sesudah per record (28 remap)",
        "",
        "| # | ID | Bidang sebelum | Bidang sesudah | Sub sebelum | Sub sesudah |",
        "| ---: | :--- | :--- | :--- | :--- | :--- |",
    ]
    for r in remap:
        lines.append(
            f"| {r['no']} | `{r['id_usulan']}` | {esc(r['nilai_lama']['bidang_urusan'])} | "
            f"{esc(r['nilai_baru']['bidang_urusan'])} | "
            f"{esc(r['nilai_lama']['sub_bidang_urusan'])} | "
            f"{esc(r['nilai_baru']['sub_bidang_urusan'])} |"
        )
    lines += [
        "",
        "Nilai yang sama pada kolom sebelum/sesudah berarti bidang tersebut sudah benar "
        "dan hanya berbeda kapitalisasi; nilainya dipertahankan.",
        "",
        "## 3. Diff field-level",
        "",
        "| ID | Field | Sebelum | Sesudah |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for c in payload["changes"]:
        lines.append(
            f"| `{c['id_usulan']}` | `{c['field']}` | {esc(c['sebelum'])} | {esc(c['sesudah'])} |"
        )
    lines += [
        "",
        "## 4. Verifikasi",
        "",
        f"- Backup: `{payload['backup']}` (master JSON, master JSONL, dan batch JSONL terkait).",
        f"- SHA256 master sebelum: `{payload['master_sha256_sebelum']}`.",
        f"- SHA256 master sesudah: `{payload['master_sha256_sesudah']}`.",
        f"- Audit `--strict`: exit {payload['audit_strict']['exit']}, "
        f"{payload['audit_strict']['ringkasan']}.",
        "- Teks rekomendasi/norma dan field di luar `bidang_urusan`/`sub_bidang_urusan` "
        "tidak berubah.",
        "",
        "> Manifest dan dry-run di `storage/reports/` tetap merupakan paket pra-apply "
        "yang disetujui owner.",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def index_by_id(records):
    return {r["id_usulan"]: r for r in records}


def main():
    parser = argparse.ArgumentParser(description="TASK-222 — remediasi SALAH_SEGMENTASI")
    parser.add_argument("--apply", action="store_true", help="tulis perubahan setelah token cocok")
    parser.add_argument("--approval-token", default="", help="token persetujuan owner")
    args = parser.parse_args()

    katalog = load_json(KATALOG)
    overlay = load_json(KEPUTUSAN)["keputusan"]
    rekonsiliasi = load_json(REKONSILIASI)
    master = load_json(MASTER)
    master_by_id = {r["id_usulan"]: r for r in master}
    gm = load_resolver()
    bmap, canon, _ = gm.load_lampiran_baseline()

    rows = build_rows(katalog, overlay, master_by_id, bmap, canon, gm)
    collision = collision_report(rows, master, master_by_id, overlay, bmap)
    ids_lampiran = [r["id_usulan"] for r in rekonsiliasi["record"]]
    audit = run_audit()
    manifest, dryrun = build_outputs(
        rows, master, master_by_id, ids_lampiran, gm, canon, bmap, collision, audit
    )

    print("Mode:", "APPLY" if args.apply else "DRY-RUN")
    print("Manifest:", manifest["ringkasan"])
    print("Collision:", "LOLOS" if collision["lolos"] else "GAGAL")
    if collision["masalah"]:
        for item in collision["masalah"]:
            print("  -", item)
    cov = manifest["coverage"]
    print(
        "Coverage delta: record {:+d}, sub {:+d}, sub kosong {:+d}, target tepat {:+d}".format(
            cov["delta"]["record_terpetakan"],
            cov["delta"]["sub_tercakup"],
            cov["delta"]["sub_kosong"],
            cov["delta"]["target_persis"],
        )
    )

    if collision["masalah"]:
        print("Tidak menulis artefak karena gate Fase 1 gagal.")
        return 2

    write_reports(manifest, dryrun, rows)
    print("Artefak:", OUT_MANIFEST)
    print("Artefak:", OUT_DRYRUN)
    print("Artefak:", OUT_CSV)
    print("Artefak:", OUT_MD)
    print("Token persetujuan:", manifest["persetujuan"]["token"])

    if not args.apply:
        print("DRY-RUN selesai; tidak ada mutasi dataset.")
        return 0
    return apply_manifest(manifest, rows, args.approval_token, gm, canon, bmap)


if __name__ == "__main__":
    raise SystemExit(main())
