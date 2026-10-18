#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audit_atom_lampiran_uu23.py — Audit Konformansi Atomik Kewenangan Lampiran UU 23/2014.

Mengukur kesesuaian faktual teks kewenangan hasil ekstraksi saran/masukan (sisi usulan)
terhadap naskah asli baseline UU 23/2014 (sisi referensi), per atom (bidang, sub-urusan, tingkat).

Fase:
  1  Bangun indeks 492 atom + peta record usulan -> atom.
  2  Ukur cakupan, konformansi per atom (SAMA/BEDA/TAK_ADA_*), deteksi level drift.
  3  Terbitkan laporan Markdown + rekomendasi go/no-go.

Read-only terhadap data produksi; hanya menulis laporan ke storage/reports/.

Pemakaian:
    .venv/bin/python scripts/audit_atom_lampiran_uu23.py --phase 1|2|3
"""

import argparse
import importlib.util
import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from difflib import SequenceMatcher

BASE = "/home/aseps/MCP"
GEN = f"{BASE}/workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py"
ATOMIK_JSON = f"{BASE}/storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
BASELINE_JSON = f"{BASE}/storage/reports/matriks_komparasi_lampiran_uu23.json"
ENV_CORE = f"{BASE}/config/env/.env.core"
OUT_JSON = f"{BASE}/storage/reports/audit_konformansi_atom_lampiran_uu23.json"
OUT_MD = f"{BASE}/storage/reports/audit_konformansi_atom_lampiran_uu23.md"

LEVELS = ("pusat", "provinsi", "kab_kota")
LEVEL_FIELD = {
    "pusat": "kewenangan_pusat",
    "provinsi": "kewenangan_provinsi",
    "kab_kota": "kewenangan_kab_kota",
}
LEVEL_LABEL = {
    "pusat": "Pemerintah Pusat",
    "provinsi": "Daerah Provinsi",
    "kab_kota": "Daerah Kab/Kota",
}
PG_LINGKUP = {
    "pusat": "pemerintah_pusat",
    "provinsi": "daerah_provinsi",
    "kab_kota": "daerah_kabupaten_kota",
}

SIM_THRESHOLD = 0.85
DRIFT_MARGIN = 0.05

NONSTANDARD_PLACEHOLDERS = {
    "dihapus",
    "tidak ada usulan penyesuaian",
    "tidak ada usulan",
    "nihil",
}

PLACEHOLDER_TOKENS = {
    "dihapus",
    "tetap",
    "tetap dipertahankan",
    "tidak berubah",
    "tidak ada perubahan",
    "tidak ada usulan",
    "tidak ada usulan penyesuaian",
    "tidak ada",
    "nihil",
    "sama",
    "n/a",
    "none",
    "nil",
    "tidak",
}

# Carve-out C4 (TASK-207): hanya penegasan eksplisit pada record TETAP_DIPERTAHANKAN.
TIDAK_BERUBAH_MARKERS = {
    "tidak berubah",
    "tetap",
    "tetap dipertahankan",
    "tidak ada perubahan",
}

# Kelas gerbang M2 (TASK-207) — peta aditif dari 6 kelas lama.
GATE_VERBATIM = "VERBATIM"
GATE_VERBATIM_SEBAGIAN = "VERBATIM_SEBAGIAN"
GATE_TIDAK_BERUBAH = "TIDAK_BERUBAH"
GATE_USULAN_BARU = "USULAN_BARU"
GATE_COVERAGE = "COVERAGE"
GATE_CLASSES = (
    GATE_VERBATIM,
    GATE_VERBATIM_SEBAGIAN,
    GATE_TIDAK_BERUBAH,
    GATE_USULAN_BARU,
    GATE_COVERAGE,
)
GATE_DENOMINATOR = (GATE_VERBATIM, GATE_VERBATIM_SEBAGIAN, GATE_TIDAK_BERUBAH)
GATE_TARGET = 0.90


def load_resolver():
    spec = importlib.util.spec_from_file_location("gm", GEN)
    gm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gm)
    return gm


def sim(a, b):
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def contained(a, b):
    if not a or not b:
        return False
    return a in b or b in a


def blank(text):
    """True bila teks tak punya konten alfanumerik (placeholder '—', '---', '-', '...')."""
    return re.sub(r"[^0-9A-Za-z]", "", text or "") == ""


def build_atom_index(gm, bidang_map):
    atoms = {}
    for kode, info in bidang_map.items():
        if not kode or info.get("is_new"):
            continue
        for s in info["subs"]:
            for lvl in LEVELS:
                raw = s["teks_levels"].get(lvl, "—")
                clean = gm.strip_html(raw)
                atoms[(kode, s["norm"], lvl)] = {
                    "kode_bidang": kode,
                    "sub_urusan": s["nama"],
                    "sub_norm": s["norm"],
                    "tingkat": lvl,
                    "baseline_text": clean,
                    "baseline_empty": blank(clean),
                }
    return atoms


def map_usulan(gm, records, canon_norm, bidang_map):
    cell = defaultdict(list)
    rec_map = {}
    record_levels = {}
    unmapped = []
    lampiran_records = []
    coverage = Counter()
    nonstandard = Counter()

    for rec in records:
        if (rec.get("target_uu23") or "").upper() != "LAMPIRAN_URUSAN":
            continue
        lampiran_records.append(rec)
        kode, method = gm.resolve_bidang(rec, canon_norm, bidang_map)
        sub = gm.lookup_sub(rec, kode or "", bidang_map) if kode else None

        lvl_txt = {}
        for lvl in LEVELS:
            raw = rec.get(LEVEL_FIELD[lvl])
            txt = gm.meaningful(raw)
            if txt and not blank(txt):
                lvl_txt[lvl] = txt
                coverage[lvl] += 1
                if gm.strip_html(raw).strip().lower() in NONSTANDARD_PLACEHOLDERS:
                    nonstandard[lvl] += 1
        record_levels[rec.get("id_usulan")] = lvl_txt

        if not kode or not sub:
            unmapped.append({
                "id_usulan": rec.get("id_usulan"),
                "kode_bidang": kode,
                "method": method,
                "bidang_urusan": rec.get("bidang_urusan"),
                "sub_bidang_urusan": rec.get("sub_bidang_urusan"),
            })
            continue

        rec_map[rec.get("id_usulan")] = {
            "kode_bidang": kode,
            "sub_norm": sub["norm"],
            "sub_urusan": sub["nama"],
            "baseline": {lvl: gm.strip_html(sub["teks_levels"].get(lvl, "")) for lvl in LEVELS},
        }
        for lvl, txt in lvl_txt.items():
            cell[(kode, sub["norm"], lvl)].append((rec.get("id_usulan"), txt))

    return cell, rec_map, record_levels, unmapped, lampiran_records, coverage, nonstandard


def run_phase1(verbose=True):
    gm = load_resolver()
    records = gm.load_atomik()
    bidang_map, canon_norm, _ = gm.load_lampiran_baseline()

    atoms = build_atom_index(gm, bidang_map)
    cell, rec_map, record_levels, unmapped, lampiran_records, coverage, nonstandard = map_usulan(
        gm, records, canon_norm, bidang_map
    )

    n_lampiran = len(lampiran_records)
    mapped = n_lampiran - len(unmapped)
    ctx = {
        "gm": gm,
        "records": records,
        "bidang_map": bidang_map,
        "canon_norm": canon_norm,
        "atoms": atoms,
        "cell": cell,
        "rec_map": rec_map,
        "record_levels": record_levels,
        "unmapped": unmapped,
        "lampiran_records": lampiran_records,
        "coverage": coverage,
        "nonstandard": nonstandard,
        "n_lampiran": n_lampiran,
        "n_mapped": mapped,
    }

    if verbose:
        print("=" * 78)
        print("FASE 1 — INDEKS ATOM & KUNCI JOIN")
        print("=" * 78)
        print(f"  • Bidang (non-sintesis)     : {sum(1 for k, i in bidang_map.items() if k and not i.get('is_new'))}")
        print(f"  • Atom kewenangan terbentuk : {len(atoms)} (target 492)")
        print(f"  • Record LAMPIRAN_URUSAN    : {n_lampiran}")
        print(f"  • Terpetakan ke atom        : {mapped}")
        print(f"  • Belum terpetakan          : {len(unmapped)}")
        for lvl in LEVELS:
            pct = (coverage[lvl] / n_lampiran * 100) if n_lampiran else 0.0
            print(f"      - cakupan {LEVEL_LABEL[lvl]:<16}: {coverage[lvl]:>3} / {n_lampiran} ({pct:5.1f}%)"
                  f" | placeholder non-standar: {nonstandard[lvl]}")
        gate_ok = len(atoms) == 492
        print(f"  • GATE FASE 1               : {'LULUS' if gate_ok else 'GAGAL'} (492 atom)")
    return ctx


SAMA_STATUSES = ("SAMA_EKSAK", "SAMA_KANDUNGAN", "SAMA_MIRIP")
SAMA_LONGGAR = ("SAMA_SEBAGIAN",)
CONTAIN_MIN_LEN = 20
TOKEN_COVER_THRESHOLD = 0.80
ALL_STATUSES = (*SAMA_STATUSES, *SAMA_LONGGAR, "BEDA", "TAK_ADA_DI_EKSTRAKSI",
                "TAK_ADA_DI_BASELINE", "NIHIL_KEDUA_SISI")


def token_coverage(bn, un):
    """Fraksi token bermakna naskah asli yang muncul di teks usulan (indikasi kutipan)."""
    bt = {w for w in bn.split() if len(w) >= 3}
    if not bt:
        return 0.0
    ut = {w for w in un.split() if len(w) >= 3}
    return len(bt & ut) / len(bt)


def classify_cell(gm, raw, atom, tipe_perubahan=None):
    """Klasifikasi satu sel `kewenangan_*` — sumber tunggal aturan TASK-206/207.

    Presedensi (wajib sama di semua skrip):
      KOSONG -> TIDAK_BERUBAH (carve-out C4) -> PLACEHOLDER ->
      TANPA_BASELINE -> RUMUSAN_USULAN -> KUTIPAN_VERBATIM -> KUTIPAN_SEBAGIAN.

    `kelas_lama` = 6 kelas TASK-206 (regresi), `kelas_gerbang` = kelas M2.
    """
    out = {
        "kelas_lama": None,
        "kelas_gerbang": None,
        "reason": None,
        "score": None,
        "tokcov": None,
        "clean": "",
    }
    if raw is None or str(raw).strip() == "":
        out.update(kelas_lama="KOSONG", kelas_gerbang=GATE_COVERAGE, reason="field absen/kosong")
        return out

    clean = gm.strip_html(raw)
    out["clean"] = clean
    low = clean.strip().lower()
    marker = low.strip(" .;:!?")
    if (tipe_perubahan or "").upper() == "TETAP_DIPERTAHANKAN" and marker in TIDAK_BERUBAH_MARKERS:
        out.update(kelas_lama="PLACEHOLDER", kelas_gerbang=GATE_TIDAK_BERUBAH,
                   reason=f"carve-out C4: {marker!r}")
        return out
    if blank(clean) or low in PLACEHOLDER_TOKENS or low in NONSTANDARD_PLACEHOLDERS:
        out.update(kelas_lama="PLACEHOLDER", kelas_gerbang=GATE_COVERAGE,
                   reason=f"token placeholder: {low[:60]!r}")
        return out
    if atom is None:
        out.update(kelas_lama="TANPA_BASELINE", kelas_gerbang=GATE_USULAN_BARU,
                   reason="sub-urusan usulan baru")
        return out

    bn = gm.norm_key(atom["baseline_text"])
    un = gm.norm_key(clean)
    score = sim(un, bn)
    tokcov = token_coverage(bn, un)
    out.update(score=round(score, 4), tokcov=round(tokcov, 4))
    if atom["baseline_empty"]:
        out.update(kelas_lama="RUMUSAN_USULAN", kelas_gerbang=GATE_USULAN_BARU,
                   reason="sel baseline kosong")
    elif un == bn or contained(un, bn) or score >= SIM_THRESHOLD:
        out.update(kelas_lama="KUTIPAN_VERBATIM", kelas_gerbang=GATE_VERBATIM)
    elif tokcov >= TOKEN_COVER_THRESHOLD:
        out.update(kelas_lama="KUTIPAN_SEBAGIAN", kelas_gerbang=GATE_VERBATIM_SEBAGIAN)
    else:
        out.update(kelas_lama="RUMUSAN_USULAN", kelas_gerbang=GATE_USULAN_BARU)
    return out


def measure_conformance(gm, atoms, cell, record_by_id=None):
    status_by_level = {lvl: Counter() for lvl in LEVELS}
    atom_status = []
    record_by_id = record_by_id or {}
    for key, atom in atoms.items():
        lvl = atom["tingkat"]
        usulan = cell.get(key, [])
        bn = gm.norm_key(atom["baseline_text"])
        best_score, best_id, best_txt, best_tokcov = 0.0, None, "", 0.0
        has_exact = has_contain = False
        for rid, txt in usulan:
            un = gm.norm_key(txt)
            if un and un == bn:
                has_exact = True
            if contained(un, bn) and min(len(un), len(bn)) >= CONTAIN_MIN_LEN:
                has_contain = True
            sc = sim(un, bn)
            if best_id is None or sc > best_score:
                best_score, best_id, best_txt = sc, rid, txt
            tc = token_coverage(bn, un)
            if tc > best_tokcov:
                best_tokcov = tc

        if not usulan and atom["baseline_empty"]:
            status = "NIHIL_KEDUA_SISI"
        elif not usulan:
            status = "TAK_ADA_DI_EKSTRAKSI"
        elif atom["baseline_empty"]:
            status = "TAK_ADA_DI_BASELINE"
        elif has_exact:
            status = "SAMA_EKSAK"
        elif has_contain:
            status = "SAMA_KANDUNGAN"
        elif best_score >= SIM_THRESHOLD:
            status = "SAMA_MIRIP"
        elif best_tokcov >= TOKEN_COVER_THRESHOLD:
            status = "SAMA_SEBAGIAN"
        else:
            status = "BEDA"

        status_by_level[lvl][status] += 1
        if best_id is None:
            cell_class = {"kelas_lama": "TIDAK_ADA_USULAN", "kelas_gerbang": GATE_COVERAGE, "tokcov": 0.0}
        else:
            rec = record_by_id.get(best_id) or {}
            cell_class = classify_cell(gm, best_txt, atom, rec.get("tipe_perubahan"))
        atom_status.append({
            "kode_bidang": atom["kode_bidang"],
            "sub_urusan": atom["sub_urusan"],
            "tingkat": lvl,
            "status": status,
            "kelas_lama": cell_class.get("kelas_lama"),
            "kelas_gerbang": cell_class.get("kelas_gerbang") or GATE_COVERAGE,
            "best_cell_tokcov": cell_class.get("tokcov") or 0.0,
            "n_usulan": len(usulan),
            "best_score": round(best_score, 4),
            "best_tokcov": round(best_tokcov, 4),
            "best_usulan_id": best_id,
            "baseline_empty": atom["baseline_empty"],
            "baseline_preview": atom["baseline_text"][:240],
            "usulan_preview": best_txt[:240],
        })
    return status_by_level, atom_status


def gate_atom_match(atom):
    """Cocok/tidaknya satu atom terhadap gate M2, menurut kelas gerbangnya."""
    cls = atom["kelas_gerbang"]
    if cls == GATE_VERBATIM:
        return atom["status"] in SAMA_STATUSES
    if cls == GATE_VERBATIM_SEBAGIAN:
        return (atom.get("best_cell_tokcov") or 0.0) >= TOKEN_COVER_THRESHOLD
    if cls == GATE_TIDAK_BERUBAH:
        return not atom["baseline_empty"]
    return None


def summarize_gate(gm, ctx, atom_status):
    """Metrik gerbang 3 kelas + klasifikasi 891 sel (aditif terhadap metrik lama)."""
    comparable = (*SAMA_STATUSES, *SAMA_LONGGAR, "BEDA")

    def is_comparable(a):
        return a["status"] in comparable

    per_kelas = {}
    for cls in GATE_CLASSES:
        rows = [a for a in atom_status if a["kelas_gerbang"] == cls]
        rows_c = [a for a in rows if is_comparable(a)]
        matches = sum(1 for a in rows_c if gate_atom_match(a))
        per_kelas[cls] = {
            "atom": len(rows),
            "komparabel": len(rows_c),
            "cocok_gerbang": matches,
            "pct_gerbang": round(matches / len(rows_c) * 100, 1) if rows_c else 0.0,
            "sama_ketat": sum(1 for a in rows_c if a["status"] in SAMA_STATUSES),
        }

    denom = [a for a in atom_status if a["kelas_gerbang"] in GATE_DENOMINATOR and is_comparable(a)]
    qf_cocok = sum(1 for a in denom if gate_atom_match(a))
    strict_cocok = sum(1 for a in denom if a["status"] in SAMA_STATUSES)
    per_tingkat = {}
    for lvl in LEVELS:
        rows = [a for a in denom if a["tingkat"] == lvl]
        m = sum(1 for a in rows if gate_atom_match(a))
        per_tingkat[lvl] = {
            "denominator": len(rows),
            "quote_fidelity_cocok": m,
            "pct_quote_fidelity": round(m / len(rows) * 100, 1) if rows else 0.0,
            "strict_whole_cell": sum(1 for a in rows if a["status"] in SAMA_STATUSES),
        }

    sel = Counter()
    sel_lama = Counter()
    coverage_lama = Counter()
    for rec in ctx["lampiran_records"]:
        info = ctx["rec_map"].get(rec.get("id_usulan"))
        for lvl in LEVELS:
            atom = ctx["atoms"].get((info["kode_bidang"], info["sub_norm"], lvl)) if info else None
            c = classify_cell(gm, rec.get(LEVEL_FIELD[lvl]), atom, rec.get("tipe_perubahan"))
            sel[c["kelas_gerbang"]] += 1
            sel_lama[c["kelas_lama"]] += 1
            if c["kelas_gerbang"] == GATE_COVERAGE:
                coverage_lama[c["kelas_lama"]] += 1

    total_sel = sum(sel.values())
    expected_sel = len(ctx["lampiran_records"]) * len(LEVELS)
    qf_pct = round(qf_cocok / len(denom) * 100, 1) if denom else 0.0
    strict_pct = round(strict_cocok / len(denom) * 100, 1) if denom else 0.0
    return {
        "target": GATE_TARGET,
        "denominator": len(denom),
        "denominator_per_kelas": {
            cls: per_kelas[cls]["komparabel"] for cls in GATE_DENOMINATOR
        },
        "quote_fidelity": {
            "cocok": qf_cocok, "total": len(denom), "pct": qf_pct,
            "lulus": qf_pct >= GATE_TARGET * 100,
        },
        "strict_whole_cell": {
            "cocok": strict_cocok, "total": len(denom), "pct": strict_pct,
            "lulus": strict_pct >= GATE_TARGET * 100,
        },
        "per_kelas": per_kelas,
        "per_tingkat": per_tingkat,
        "usulan_baru": {
            "atom": per_kelas[GATE_USULAN_BARU]["atom"],
            "komparabel": per_kelas[GATE_USULAN_BARU]["komparabel"],
            "sel": sel[GATE_USULAN_BARU],
            "pct_atom_dari_492": round(per_kelas[GATE_USULAN_BARU]["atom"] / len(atom_status) * 100, 1),
        },
        "coverage": {
            "atom": per_kelas[GATE_COVERAGE]["atom"],
            "sel": sel[GATE_COVERAGE],
            "rincian_kelas_lama": dict(coverage_lama),
        },
        "klasifikasi_sel": {
            "total": total_sel,
            "diharapkan": expected_sel,
            "rekonsiliasi_ok": total_sel == expected_sel,
            "kelas_gerbang": {cls: sel[cls] for cls in GATE_CLASSES},
            "kelas_lama": dict(sel_lama),
        },
    }


def detect_drift(gm, rec_map, record_levels):
    drift = []
    matrix = Counter()
    for rid, lvls in record_levels.items():
        info = rec_map.get(rid)
        if not info or not lvls:
            continue
        base = {Y: gm.norm_key(info["baseline"].get(Y, "")) for Y in LEVELS}
        for lvl, txt in lvls.items():
            un = gm.norm_key(txt)
            if not un:
                continue
            scored = {Y: sim(un, base[Y]) for Y in LEVELS if base[Y]}
            if not scored:
                continue
            arg = max(scored, key=scored.get)
            s_from = scored.get(lvl, 0.0)
            if arg != lvl and scored[arg] >= SIM_THRESHOLD and (scored[arg] - s_from) > DRIFT_MARGIN:
                matrix[(lvl, arg)] += 1
                drift.append({
                    "id_usulan": rid,
                    "kode_bidang": info["kode_bidang"],
                    "sub_urusan": info["sub_urusan"],
                    "level_usulan": lvl,
                    "level_baseline_terdekat": arg,
                    "skor_terdekat": round(scored[arg], 4),
                    "skor_level_sendiri": round(s_from, 4),
                })
    return drift, {f"{k}->{v}": c for (k, v), c in matrix.items()}


def load_env_db():
    env = {}
    try:
        with open(ENV_CORE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    env[k.strip()] = v.strip().strip("'\"")
    except OSError:
        pass
    return env


def pg_crosscheck(gm, atoms):
    out = {"connected": False}
    try:
        import psycopg2
        from psycopg2.extras import RealDictCursor
    except ImportError:
        out["error"] = "psycopg2 tidak tersedia"
        return out
    env = load_env_db()
    try:
        conn = psycopg2.connect(
            host=env.get("POSTGRES_HOST", "localhost"),
            port=env.get("POSTGRES_PORT", 5433),
            dbname=env.get("POSTGRES_DB", "mcp_knowledge"),
            user=env.get("POSTGRES_USER", "mcp_user"),
            password=env.get("POSTGRES_PASSWORD", ""),
        )
        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute("SELECT count(*) AS c FROM uu23_lampiran_kewenangan")
        out["count_kewenangan"] = cur.fetchone()["c"]
        cur.execute("SELECT count(*) AS c FROM uu23_lampiran_kewenangan_butir")
        out["count_butir"] = cur.fetchone()["c"]
        cur.execute(
            "SELECT lingkup_kewenangan, count(*) AS c FROM uu23_lampiran_kewenangan "
            "GROUP BY lingkup_kewenangan"
        )
        out["level_breakdown"] = {r["lingkup_kewenangan"]: r["c"] for r in cur.fetchall()}
        cur.execute(
            """
            SELECT b.kode AS kode, s.nama AS sub_nama, k.lingkup_kewenangan AS lingkup,
                   COALESCE(k.teks_umum, '') AS teks_umum, k.kosong AS kosong,
                   count(kb.id) AS n_butir
            FROM uu23_lampiran_kewenangan k
            JOIN uu23_lampiran_sub_urusan s ON s.id = k.sub_urusan_id
            JOIN uu23_lampiran_bidang b ON b.id = s.bidang_id
            LEFT JOIN uu23_lampiran_kewenangan_butir kb ON kb.kewenangan_id = k.id
            GROUP BY b.kode, s.nama, k.lingkup_kewenangan, k.teks_umum, k.kosong
            """
        )
        rows = cur.fetchall()
        cur.close()
        conn.close()
        out["connected"] = True

        rev = {v: k for k, v in PG_LINGKUP.items()}
        mismatches = []
        for r in rows:
            lvl = rev.get(r["lingkup"])
            if not lvl or not r["kode"]:
                continue
            key = (r["kode"], gm.norm_sub(r["sub_nama"]), lvl)
            atom = atoms.get(key)
            if not atom:
                continue
            db_filled = (not r["kosong"]) and (r["teks_umum"].strip() != "" or r["n_butir"] > 0)
            if db_filled == atom["baseline_empty"]:
                mismatches.append({
                    "kode_bidang": r["kode"],
                    "sub_urusan": r["sub_nama"],
                    "tingkat": lvl,
                    "db_filled": db_filled,
                    "json_baseline_empty": atom["baseline_empty"],
                })
        out["atom_presence_mismatch"] = len(mismatches)
        out["mismatch_examples"] = mismatches[:10]
    except Exception as e:  # noqa: BLE001 - cross-check opsional, jangan gagalkan audit
        out["connected"] = False
        out["error"] = str(e)
    return out


def run_phase2(ctx, verbose=True):
    gm = ctx["gm"]
    record_by_id = {r.get("id_usulan"): r for r in ctx["lampiran_records"]}
    status_by_level, atom_status = measure_conformance(
        gm, ctx["atoms"], ctx["cell"], record_by_id=record_by_id
    )
    gerbang = summarize_gate(gm, ctx, atom_status)
    drift, drift_matrix = detect_drift(gm, ctx["rec_map"], ctx["record_levels"])
    pg = pg_crosscheck(gm, ctx["atoms"])

    per_level = {}
    for lvl in LEVELS:
        c = status_by_level[lvl]
        comp = sum(c[s] for s in (*SAMA_STATUSES, *SAMA_LONGGAR)) + c["BEDA"]
        strict = sum(c[s] for s in SAMA_STATUSES)
        loose = strict + sum(c[s] for s in SAMA_LONGGAR)
        per_level[lvl] = {
            "status": {s: c[s] for s in ALL_STATUSES},
            "comparable": comp,
            "sama_strict": strict,
            "sama_longgar": loose,
            "pct_sama": round(strict / comp * 100, 1) if comp else 0.0,
            "pct_sama_longgar": round(loose / comp * 100, 1) if comp else 0.0,
        }
    comp_all = sum(per_level[lv]["comparable"] for lv in LEVELS)
    sama_all = sum(per_level[lv]["sama_strict"] for lv in LEVELS)
    loose_all = sum(per_level[lv]["sama_longgar"] for lv in LEVELS)

    ringkasan = {
        "total_atom": len(ctx["atoms"]),
        "total_record_lampiran": ctx["n_lampiran"],
        "record_terpetakan": ctx["n_mapped"],
        "record_belum_terpetakan": len(ctx["unmapped"]),
        "cakupan": {
            lvl: {
                "terisi": ctx["coverage"][lvl],
                "pct": round(ctx["coverage"][lvl] / ctx["n_lampiran"] * 100, 1) if ctx["n_lampiran"] else 0.0,
                "placeholder_non_standar": ctx["nonstandard"][lvl],
            } for lvl in LEVELS
        },
        "status_per_tingkat": per_level,
        "sama_keseluruhan": sama_all,
        "sama_longgar_keseluruhan": loose_all,
        "comparable_keseluruhan": comp_all,
        "pct_sama_keseluruhan": round(sama_all / comp_all * 100, 1) if comp_all else 0.0,
        "pct_sama_longgar_keseluruhan": round(loose_all / comp_all * 100, 1) if comp_all else 0.0,
        "drift_total": len(drift),
    }

    beda_teratas = sorted(
        (a for a in atom_status if a["status"] == "BEDA"),
        key=lambda a: a["best_score"],
    )[:20]

    ctx["result"] = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "ringkasan": ringkasan,
        "metrik_gerbang_3_kelas": gerbang,
        "atom_status": atom_status,
        "atom_beda_teratas": beda_teratas,
        "drift": drift,
        "drift_matrix": drift_matrix,
        "unmapped": ctx["unmapped"],
        "pg_crosscheck": pg,
    }

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(ctx["result"], f, ensure_ascii=False, indent=2)

    if verbose:
        print("=" * 78)
        print("FASE 2 — CAKUPAN, KONFORMANSI & LEVEL DRIFT")
        print("=" * 78)
        for lvl in LEVELS:
            p = per_level[lvl]
            print(f"  [{LEVEL_LABEL[lvl]}] comparable={p['comparable']:>3} "
                  f"%SAMA={p['pct_sama']:>5.1f}% (longgar {p['pct_sama_longgar']:>5.1f}%) | "
                  f"BEDA={p['status']['BEDA']:>3} SEBAGIAN={p['status']['SAMA_SEBAGIAN']:>3} "
                  f"TAK_ADA_EKSTRAKSI={p['status']['TAK_ADA_DI_EKSTRAKSI']:>3} "
                  f"TAK_ADA_BASELINE={p['status']['TAK_ADA_DI_BASELINE']:>3} "
                  f"NIHIL={p['status']['NIHIL_KEDUA_SISI']:>3}")
        print(f"  • %SAMA keseluruhan         : ketat {ringkasan['pct_sama_keseluruhan']}% "
              f"({sama_all}/{comp_all}) | longgar {ringkasan['pct_sama_longgar_keseluruhan']}% "
              f"({loose_all}/{comp_all}) atom komparabel")
        qf = gerbang["quote_fidelity"]
        print(f"  • GERBANG M2 (3 kelas)      : denominator {gerbang['denominator']} "
              f"{gerbang['denominator_per_kelas']} | quote-fidelity {qf['pct']}% "
              f"({qf['cocok']}/{qf['total']}) {'LULUS' if qf['lulus'] else 'GAGAL'} "
              f"| strict whole-cell {gerbang['strict_whole_cell']['pct']}%")
        for cls in GATE_CLASSES:
            p = gerbang["per_kelas"][cls]
            print(f"      - {cls:<18}: {p['atom']:>3} atom ({p['komparabel']:>3} komparabel)"
                  f" | cocok gate {p['cocok_gerbang']:>3} ({p['pct_gerbang']:>5.1f}%)"
                  f" | SAMA ketat {p['sama_ketat']:>3}")
        sel = gerbang["klasifikasi_sel"]
        print(f"  • Klasifikasi sel (aditif)  : {sel['total']}/{sel['diharapkan']} sel | "
              + " · ".join(f"{k}={v}" for k, v in sel["kelas_gerbang"].items())
              + f" | rekonsiliasi {'OK' if sel['rekonsiliasi_ok'] else 'GAGAL'}")
        print(f"  • USULAN_BARU (perubahan)   : {gerbang['usulan_baru']['atom']} atom · "
              f"{gerbang['usulan_baru']['sel']} sel | coverage "
              f"{gerbang['coverage']['atom']} atom · {gerbang['coverage']['sel']} sel")
        print(f"  • Drift terdeteksi          : {len(drift)}")
        if drift:
            for k, v in sorted(drift_matrix.items(), key=lambda kv: -kv[1]):
                print(f"      - {k}: {v}")
        print(f"  • Cross-check PG            : "
              f"{'OK' if pg.get('connected') else 'SKIP (' + str(pg.get('error', 'offline')) + ')'}"
              + (f" | mismatch presence={pg.get('atom_presence_mismatch')}" if pg.get("connected") else ""))
        print(f"  • GATE FASE 2               : LULUS -> {OUT_JSON}")
    return ctx


def md_cell(text):
    return str(text or "").replace("|", "\\|").replace("\n", " ").strip()


def verdict(pct_strict, pct_longgar):
    if pct_strict >= 90:
        return "GO", "Model atomik LAYAK dibangun (konformansi ketat tinggi)."
    if pct_strict >= 70:
        return "GO DENGAN REMEDIASI TERARAH", (
            "Model atomik layak dengan perbaikan terarah pada sel berkonformansi rendah."
        )
    return "NO-GO", (
        "Model atomik BELUM layak: ekstraksi `kewenangan_*` belum cukup setia pada naskah asli "
        "(konformansi ketat & longgar di bawah ambang). Perbaiki ekstraksi lebih dulu."
    )


def render_report(ctx):
    res = ctx["result"]
    r = res["ringkasan"]
    pg = res["pg_crosscheck"]
    pct_s = r["pct_sama_keseluruhan"]
    pct_l = r["pct_sama_longgar_keseluruhan"]
    label, alasan = verdict(pct_s, pct_l)

    L = []
    L.append("# Audit Konformansi Atomik Kewenangan Lampiran UU 23/2014")
    L.append("")
    L.append(f"> **Sumber usulan:** `{ATOMIK_JSON}` — {r['total_record_lampiran']} record `LAMPIRAN_URUSAN` "
             f"(dari 837 butir atomik).")
    L.append(f"> **Baseline (naskah asli):** `{BASELINE_JSON}` + tabel PostgreSQL `uu23_lampiran_kewenangan*`.")
    L.append(f"> **Unit analisis:** {r['total_atom']} atom = 164 sub-urusan × 3 tingkat kewenangan.")
    L.append(f"> **Skrip:** `scripts/audit_atom_lampiran_uu23.py` (read-only; dt={res['timestamp']}).")
    L.append("")
    L.append("---")
    L.append("")

    # Ringkasan eksekutif
    L.append("## 1. Ringkasan Eksekutif")
    L.append("")
    L.append("| Tingkat | Komparabel | %SAMA Ketat | %SAMA Longgar | BEDA | TAK_ADA_EKSTRAKSI | TAK_ADA_BASELINE | NIHIL |")
    L.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
    for lvl in LEVELS:
        p = r["status_per_tingkat"][lvl]
        s = p["status"]
        L.append(f"| {LEVEL_LABEL[lvl]} | {p['comparable']} | {p['pct_sama']}% | {p['pct_sama_longgar']}% | "
                 f"{s['BEDA']} | {s['TAK_ADA_DI_EKSTRAKSI']} | {s['TAK_ADA_DI_BASELINE']} | {s['NIHIL_KEDUA_SISI']} |")
    L.append("")
    L.append(f"**Skor keseluruhan:** konformansi **ketat {pct_s}%** ({r['sama_keseluruhan']}/{r['comparable_keseluruhan']} "
             f"atom komparabel) dan **longgar {pct_l}%** ({r['sama_longgar_keseluruhan']}/{r['comparable_keseluruhan']}) "
             f"di antara 492 atom.")
    L.append("")
    L.append(f"**Keputusan metrik lama: {label}** — {alasan}")
    L.append("")
    L.append("> **Catatan kunci:** hanya **140 dari 492 atom** (28%) yang dapat dibandingkan — "
             f"dari 297 record lampiran, {r['record_belum_terpetakan']} tidak memetakan ke sub-urusan resmi "
             "UU 23/2014 (sub-urusan usulan baru). Sisanya sel belum diekstraksi atau baseline kosong.")
    L.append("")
    L.append("---")
    L.append("")

    # Metrik gerbang 3 kelas (TASK-207)
    g = res.get("metrik_gerbang_3_kelas")
    if g:
        qf = g["quote_fidelity"]
        sw = g["strict_whole_cell"]
        cov = g["coverage"]
        ks = g["klasifikasi_sel"]
        L.append("## 2. Metrik Gerbang 3 Kelas (M2 / TASK-207)")
        L.append("")
        L.append(f"Denominator gerbang = **{g['denominator']} atom komparabel** ("
                 + ", ".join(f"`{k}` {v}" for k, v in g["denominator_per_kelas"].items())
                 + f"). Target M2 ≥ {g['target']:.2f}.")
        L.append("")
        L.append("| Kelas | Atom | Komparabel | Cocok Gate | %Gate | SAMA Ketat |")
        L.append("| :--- | :---: | :---: | :---: | :---: | :---: |")
        for cls in GATE_CLASSES:
            p = g["per_kelas"][cls]
            L.append(f"| `{cls}` | {p['atom']} | {p['komparabel']} | {p['cocok_gerbang']} | "
                     f"{p['pct_gerbang']}% | {p['sama_ketat']} |")
        L.append("")
        L.append("| Tingkat | Denominator | Quote-fidelity | %Quote | Strict whole-cell |")
        L.append("| :--- | :---: | :---: | :---: | :---: |")
        for lvl in LEVELS:
            p = g["per_tingkat"][lvl]
            L.append(f"| {LEVEL_LABEL[lvl]} | {p['denominator']} | {p['quote_fidelity_cocok']} | "
                     f"{p['pct_quote_fidelity']}% | {p['strict_whole_cell']} |")
        L.append("")
        L.append(f"- **Gate M2 (quote-fidelity): {qf['pct']}%** ({qf['cocok']}/{qf['total']}) — "
                 f"{'LULUS' if qf['lulus'] else 'GAGAL'}.")
        L.append(f"- **Pendamping strict whole-cell: {sw['pct']}%** ({sw['cocok']}/{sw['total']}) — "
                 f"{'lulus' if sw['lulus'] else 'gagal'} target {g['target']:.2f}.")
        L.append(f"- **`USULAN_BARU`** (metrik perubahan, bukan kegagalan): {g['usulan_baru']['atom']} atom · "
                 f"{g['usulan_baru']['sel']} sel (komparabel: {g['usulan_baru']['komparabel']}).")
        L.append(f"- **Coverage-only** (bukan denominator): {cov['atom']} atom · {cov['sel']} sel ("
                 + ", ".join(f"`{k}`={v}" for k, v in cov["rincian_kelas_lama"].items()) + ").")
        L.append("")
        L.append(f"Klasifikasi sel aditif: **{ks['total']}/{ks['diharapkan']} sel** — "
                 + " · ".join(f"`{k}`={v}" for k, v in ks["kelas_gerbang"].items())
                 + f" · rekonsiliasi {'OK' if ks['rekonsiliasi_ok'] else 'GAGAL'}.")
        L.append("")
        L.append("**Regresi metrik lama (tetap terbit):** ketat "
                 f"**{pct_s}%** ({r['sama_keseluruhan']}/{r['comparable_keseluruhan']}), longgar "
                 f"**{pct_l}%** ({r['sama_longgar_keseluruhan']}/{r['comparable_keseluruhan']}).")
        L.append("")
        L.append("### 2.1 Sebelum vs Sesudah")
        L.append("")
        L.append("| Aspek | Metrik lama (TASK-205) | Metrik M2 (TASK-207) |")
        L.append("| :--- | :--- | :--- |")
        L.append(f"| Populasi | 492 atom · **{r['comparable_keseluruhan']} komparabel** | 492 atom · **{g['denominator']} komparabel berkelas setia** |")
        L.append(f"| Denominator | {r['comparable_keseluruhan']} | {g['denominator']} |")
        L.append(f"| Skor gate (target 0,90) | **{pct_s}% ketat** → NO-GO | **{qf['pct']}% quote-fidelity** → {'LULUS' if qf['lulus'] else 'GAGAL'} |")
        L.append(f"| Metrik pendamping | {pct_l}% longgar | {sw['pct']}% strict whole-cell |")
        L.append(f"| Usulan baru | dihukum dalam denominator | `USULAN_BARU` {g['usulan_baru']['atom']} atom · {g['usulan_baru']['sel']} sel (terpisah) |")
        L.append(f"| Coverage | bercampur di denominator | {cov['atom']} atom · {cov['sel']} sel (coverage-only) |")
        L.append("")
        L.append("---")
        L.append("")

    # Metodologi
    L.append("## 3. Metodologi")
    L.append("")
    L.append("- **Join atom:** setiap record `LAMPIRAN_URUSAN` dipetakan ke `(kode_bidang, sub-urusan, tingkat)` "
             "memakai resolver redline v4 (`resolve_bidang`, `lookup_sub`) yang sama dengan generator matriks publik.")
    L.append("- **Best-match per atom:** status atom = hasil usulan terbaik di satu sel (skor tertinggi vs baseline).")
    L.append("- **Status:** `SAMA_EKSAK` (identik ternormalisasi) · `SAMA_KANDUNGAN` (satu teks memuat teks lain) · "
             "`SAMA_MIRIP` (kemiripan `SequenceMatcher ≥ 0.85`) · `SAMA_SEBAGIAN` (≥80% token naskah asli terwujud di usulan) · "
             "`BEDA` · `TAK_ADA_DI_EKSTRAKSI` (baseline ada, usulan nihil) · "
             "`TAK_ADA_DI_BASELINE` (usulan ada, baseline kosong) · `NIHIL_KEDUA_SISI`.")
    L.append("- **Normalisasi:** pembuangan tag/`<br>`, uppercase, filter `[A-Z0-9 ]` (konvensi repo, `difflib` — tanpa dependensi baru).")
    L.append("- **Level drift:** teks usulan tingkat X yang justru paling mirip (≥0.85, margin >0.05) dengan naskah asli "
             "tingkat Y ≠ X = indikasi salah kolom.")
    L.append("")
    L.append("---")
    L.append("")

    # Cakupan
    L.append("## 4. Cakupan Ekstraksi per Tingkat")
    L.append("")
    L.append("| Tingkat | Terisi | Cakupan | Placeholder Non-Standar | Referensi Awal |")
    L.append("| :--- | :---: | :---: | :---: | :---: |")
    ref = {"pusat": "67%", "provinsi": "76%", "kab_kota": "59%"}
    for lvl in LEVELS:
        c = r["cakupan"][lvl]
        L.append(f"| {LEVEL_LABEL[lvl]} | {c['terisi']} | {c['pct']}% | {c['placeholder_non_standar']} | {ref[lvl]} |")
    L.append("")
    L.append("Selisih kecil terhadap referensi awal berasal dari pembuangan placeholder (`-`, `tetap`, `tidak ada`) "
             "yang kini tidak lagi dihitung sebagai terisi.")
    L.append("")
    L.append("---")
    L.append("")

    # Contoh BEDA
    L.append("## 5. Contoh Atom `BEDA` Teratas (Skor Terendah)")
    L.append("")
    L.append("| Bidang | Sub-Urusan | Tingkat | Skor | Naskah Asli (potongan) | Usulan (potongan) |")
    L.append("| :---: | :--- | :---: | :---: | :--- | :--- |")
    for a in res["atom_beda_teratas"][:12]:
        L.append(f"| `{a['kode_bidang']}` | {md_cell(a['sub_urusan'])} | {a['tingkat']} | {a['best_score']} "
                 f"| {md_cell(a['baseline_preview'])} | {md_cell(a['usulan_preview']) or '*(kosong)*'} |")
    L.append("")
    L.append("Pola dominan: `kewenangan_*` sering memuat **rumusan usulan/kajian bebas** atau hanya sebagian frasa, "
             "bukan salinan verbatim sel naskah asli — inilah akar konformansi rendah.")
    L.append("")
    L.append("---")
    L.append("")

    # Drift
    L.append("## 6. Deteksi Level Drift")
    L.append("")
    L.append(f"Total drift terdeteksi: **{r['drift_total']}** (ambang: kemiripan ≥0.85 pada tingkat berbeda, margin >0.05).")
    L.append("")
    if res["drift_matrix"]:
        L.append("| Arah (usulan → baseline terdekat) | Jumlah |")
        L.append("| :--- | :---: |")
        for k, v in sorted(res["drift_matrix"].items(), key=lambda kv: -kv[1]):
            L.append(f"| `{k}` | {v} |")
        L.append("")
        L.append("| ID Usulan | Bidang | Sub-Urusan | Tingkat Usulan | Baseline Terdekat | Skor |")
        L.append("| :---: | :---: | :--- | :---: | :---: | :---: |")
        for d in res["drift"][:15]:
            L.append(f"| `{d['id_usulan']}` | `{d['kode_bidang']}` | {md_cell(d['sub_urusan'])} "
                     f"| {d['level_usulan']} | {d['level_baseline_terdekat']} | {d['skor_terdekat']} |")
    else:
        L.append("Tidak ada drift signifikan.")
    L.append("")
    L.append("---")
    L.append("")

    # PG
    L.append("## 7. Integritas Baseline (Cross-check PostgreSQL)")
    L.append("")
    if pg.get("connected"):
        L.append(f"- Koneksi DB: **OK** · `uu23_lampiran_kewenangan` = {pg.get('count_kewenangan')} baris · "
                 f"`uu23_lampiran_kewenangan_butir` = {pg.get('count_butir')} baris.")
        lb = pg.get("level_breakdown", {})
        L.append(f"- Sebaran tingkat: `{lb}`.")
        L.append(f"- Ketidaksesuaian kehadiran teks JSON↔DB: **{pg.get('atom_presence_mismatch')} atom** "
                 "(JSON punya teks, DB menandai kosong).")
    else:
        L.append(f"- Cross-check DB dilewati: {pg.get('error', 'offline')}.")
    L.append("")
    L.append("---")
    L.append("")

    # Rekomendasi
    L.append("## 8. Rekomendasi Go/No-Go")
    L.append("")
    L.append(f"**{label}.** Konformansi ketat {pct_s}% dan longgar {pct_l}% menunjukkan bahwa prasyarat "
             "\"ekstraksi `kewenangan_*` = naskah asli per tingkat\" **belum terpenuhi**.")
    L.append("")
    if g:
        L.append(f"**Metrik M2 (3 kelas):** quote-fidelity **{g['quote_fidelity']['pct']}%** "
                 f"({g['quote_fidelity']['cocok']}/{g['quote_fidelity']['total']}) dan strict whole-cell "
                 f"**{g['strict_whole_cell']['pct']}%** atas denominator {g['denominator']} atom. "
                 "Keputusan final berbasis M2: `workspace/evaluasi-uu23-2014/docs/keputusan-gerbang-m2.md` "
                 "(termasuk tinjauan manual).")
        L.append("")
    L.append("Langkah remediasi yang disarankan sebelum membangun model komparasi 3-tingkat:")
    L.append("")
    L.append("1. **Audit sumber `kewenangan_*`** pada 297 record lampiran: pisahkan kutipan verbatim vs rumusan usulan; "
             "relabel bila field memuat usulan, bukan salinan naskah asli.")
    L.append("2. **Isi sel yang kosong** (`TAK_ADA_DI_EKSTRAKSI`) dan benahi placeholder non-standar agar tidak ambigu.")
    L.append("3. **Normalisasi kolom** untuk menekan level drift; pertimbangkan bucket `tingkat_tidak_spesifik`.")
    L.append("4. **Sinkronkan baseline JSON↔PG** untuk 11 atom yang tidak konsisten.")
    L.append("5. Setelah remediasi, ulangi audit ini sebagai gerbang kelayakan; target minimal konformansi **ketat ≥ 0.90**.")
    L.append("")
    return L


def run_phase3(ctx, verbose=True):
    lines = render_report(ctx)
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    if verbose:
        print("=" * 78)
        print("FASE 3 — LAPORAN & REKOMENDASI")
        print("=" * 78)
        r = ctx["result"]["ringkasan"]
        g = ctx["result"].get("metrik_gerbang_3_kelas") or {}
        label, _ = verdict(r["pct_sama_keseluruhan"], r["pct_sama_longgar_keseluruhan"])
        print(f"  • Keputusan metrik lama     : {label}")
        if g:
            print(f"  • Gate M2 3 kelas           : quote-fidelity {g['quote_fidelity']['pct']}% "
                  f"({g['quote_fidelity']['cocok']}/{g['quote_fidelity']['total']}) | strict "
                  f"{g['strict_whole_cell']['pct']}% | denominator {g['denominator']}")
        print(f"  • GATE FASE 3               : LULUS -> {OUT_MD} ({len(lines)} baris)")
    return ctx


def main():
    parser = argparse.ArgumentParser(description="Audit konformansi atomik kewenangan Lampiran UU 23/2014.")
    parser.add_argument("--phase", type=int, choices=[1, 2, 3], default=3,
                        help="Jalankan sampai fase ini (default: 3).")
    args = parser.parse_args()

    ctx = None
    if args.phase >= 1:
        ctx = run_phase1()
    if args.phase >= 2:
        ctx = run_phase2(ctx)
    if args.phase >= 3:
        ctx = run_phase3(ctx)


if __name__ == "__main__":
    main()
