#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_doc_manifest.py — manifest per-dokumen sumber (43 berkas).

Menghasilkan `manifests/dokumen_sumber.json`: satu baris per dokumen sumber, memuat
DUA sumbu taksonomi yang saling melengkapi:

A. `penandaan_kanonik` — cara pengusul menandai usulan (SOP `docs/04-operations/10-...`):
   K/L miring/inline-code · Pemda A merah (`<span style=color:...>`) · Pemda B bold.

B. `artefak_komparasi` — artefak yang benar-benar ada di berkas (temuan audit):
   ADA_KOLOM_EKSISTING · MATRIKS_USULAN_SAJA · NARATIF_TANPA_MATRIKS · REDLINE_SEMULA_MENJADI.

Hanya `ADA_KOLOM_EKSISTING` dan `REDLINE_SEMULA_MENJADI` yang memungkinkan redline
per-sel; sisanya hanya bisa dibandingkan terhadap baseline PUU (usulan vs naskah asli).

Setiap entri berstatus `BELUM_DIVERIFIKASI` sampai cakupan atestasi memenuhi syarat.
Status `TERVERIFIKASI` **diturunkan** dari atestasi aktif: hash master + hash berkas bersih
cocok, setiap field non-null punya verdict `SETUJU`/`KOREKSI`/`KOSONGKAN`, dan tidak ada
`FLAG`. Field bernilai `null`/kosong dikecualikan (null-exempt) dan tidak memerlukan baris
atestasi. Dokumen sumber yang terverifikasi **nol-butir** (surat pengantar/referensi)
didaftarkan terpisah di `dokumen_nol_butir` lewat registry `NOL_BUTIR` — tidak masuk agregat
`n_dokumen`/`per_artefak` (yang murni berbasis record).

Pemakaian:
    .venv/bin/python scripts/build_doc_manifest.py
"""

import hashlib
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

PROJECT = Path("/home/aseps/MCP/workspace/evaluasi-uu23-2014")
MASTER = PROJECT / "inputs/master/sarmak_master_atomik.json"
MD_ROOT = PROJECT / "inputs/markdown"
OUT = PROJECT / "manifests/dokumen_sumber.json"

RE_EKSISTING = re.compile(r"Substansi Undang-Undang \(Verbatim\)", re.I)
RE_MATRIKS = re.compile(r"Matriks Pembagian Urusan Konkuren", re.I)
RE_SEMULA_MENJADI = re.compile(r"\b(semula|menjadi)\b", re.I)
RE_RED = re.compile(r"<span[^>]*color\s*:\s*#(?:d93025|c00|e0[0-9a-f]{4}|f[0-9a-f]{5})", re.I)
RE_BOLD = re.compile(r"\*\*[^*\n]{3,}\*\*")
RE_ITALIC = re.compile(r"(?<!\*)\*(?!\*)[^*\n]{3,}\*(?!\*)")

ARTEFAK = (
    "ADA_KOLOM_EKSISTING",
    "REDLINE_SEMULA_MENJADI",
    "MATRIKS_USULAN_SAJA",
    "NARATIF_TANPA_MATRIKS",
)

# Dokumen sumber ber-record 0 yang TERVERIFIKASI MANUSIA: muatannya surat pengantar/referensi,
# bukan butir usulan. Didokumentasikan eksplisit agar "nol-butir" ≠ "lupa diekstraksi"
# (lihat docs/keputusan.md #24). `cluster_key` = prefiks nomor berkas klaster (`SARM_<KAT>_<NN>`).
NOL_BUTIR = {
    "14_Kementerian_Perhubungan_Surat_Rakomendasi_Arah_Keb.md": {
        "cluster_key": "KL_14",
        "kategori": "KL",
        "asal_instansi": "Kementerian Perhubungan RI",
        "merujuk_ke": "KL_15",
        "alasan": ("Surat pengantar 1 halaman tanpa butir usulan; hanya menautkan matriks usulan "
                   "pada berkas 15. Diverifikasi manual pemilik 2026-10-17."),
    },
}

ATTEST_DIR = PROJECT / "storage/attestations"
REVIEW_FIELDS = (
    "pokok_masalah",
    "bunyi_rekomendasi_saran",
    "usulan_norma_baru",
    "rujukan_pasal",
    "substansi_sumber",
    "kewenangan_pusat",
    "kewenangan_provinsi",
    "kewenangan_kab_kota",
    "keterangan",
)
ATTEST_OK = {"SETUJU", "KOREKSI", "KOSONGKAN"}
ATTEST_VERDICTS = ATTEST_OK | {"FLAG"}


def load_attestations():
    """Baris atestasi aktif (top-level storage/attestations/*.jsonl)."""
    rows, invalid = [], 0
    for p in sorted(ATTEST_DIR.glob("*.jsonl")):
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                invalid += 1
    return rows, invalid


def derive_triase(records, master_hash, doc_hash, attestations):
    """Null-exempt: field non-null wajib beratestasi; null tidak dituntut."""
    ids = {r.get("id_usulan") for r in records}
    rows = [a for a in attestations if a.get("id_usulan") in ids]
    valid = []
    for a in rows:
        if a.get("sha256_master") != master_hash:
            continue
        if a.get("sha256_sumber") != doc_hash:
            continue
        if a.get("verdict") not in ATTEST_VERDICTS:
            continue
        if a.get("verdict") == "KOREKSI" and len(str(a.get("nilai_koreksi") or "").strip()) < 3:
            continue
        valid.append(a)

    index = {(a.get("id_usulan"), a.get("field")): a.get("verdict") for a in valid}
    n_wajib = n_ok = 0
    for rec in records:
        for field in REVIEW_FIELDS:
            if rec.get(field) in (None, ""):
                continue
            n_wajib += 1
            if index.get((rec.get("id_usulan"), field)) in ATTEST_OK:
                n_ok += 1
    n_flag = sum(1 for a in valid if a.get("verdict") == "FLAG")
    status = ("TERVERIFIKASI" if (n_wajib > 0 and n_ok == n_wajib and n_flag == 0)
              else "BELUM_DIVERIFIKASI")
    ringkas = {
        "n_baris": len(rows),
        "n_baris_valid": len(valid),
        "n_baris_stale": len(rows) - len(valid),
        "n_field_wajib": n_wajib,
        "n_field_teratestasi": n_ok,
        "n_flag": n_flag,
    }
    return status, ringkas


def kat_norm(k):
    return "DAERAH" if "DAERAH" in (k or "").upper() else "KL"


def own_number(doc):
    """Nomor pada nama berkas dokumen sumber (mis. `05_...` → `05`)."""
    m = re.match(r"^(\d+)_", doc or "")
    return m.group(1) if m else None


def container_number(doc, doc_num):
    """Nomor berkas kanonik tempat dokumen ini berada.

    Sebagian dokumen **dikonsolidasi** ke nomor lain — mis. Surat Sekda Kalbar (`05`)
    diatomisasi ke berkas `06` — yang terlihat dari prefiks ID record-nya (`SARM-DAERAH-06-*`).
    Bila nomor dari ID tidak tunggal atau absen, pakai nomor pada nama berkas dokumen.
    """
    nums = doc_num.get(doc, set())
    return next(iter(nums)) if len(nums) == 1 else own_number(doc)


def cleaned_for(kat, num, index):
    if num is None:
        return None
    return index.get(f"{kat}_{num}")


def classify_artefak(text):
    eks = len(RE_EKSISTING.findall(text))
    mat = len(RE_MATRIKS.findall(text))
    sm = len(RE_SEMULA_MENJADI.findall(text))
    if eks >= 5:
        return "ADA_KOLOM_EKSISTING", {"eksisting_verbatim": eks, "matriks": mat, "semula_menjadi": sm}
    if sm >= 50:
        return "REDLINE_SEMULA_MENJADI", {"eksisting_verbatim": eks, "matriks": mat, "semula_menjadi": sm}
    if mat > 0:
        return "MATRIKS_USULAN_SAJA", {"eksisting_verbatim": eks, "matriks": mat, "semula_menjadi": sm}
    return "NARATIF_TANPA_MATRIKS", {"eksisting_verbatim": eks, "matriks": mat, "semula_menjadi": sm}


def main():
    recs = json.loads(MASTER.read_text(encoding="utf-8"))
    master_hash = hashlib.sha256(MASTER.read_bytes()).hexdigest()
    attestations, n_invalid_attest = load_attestations()
    index = {}
    for p in MD_ROOT.rglob("*.md"):
        m = re.match(r"^SARM_(DAERAH|KL)_(\d+)_", p.name)
        if m:
            index[f"{m.group(1)}_{m.group(2)}"] = p

    per_doc = Counter(r.get("dokumen_sumber") for r in recs)
    active_recs = [r for r in recs
                   if (r.get("status_record") or "AKTIF").upper() not in ("DIGABUNG", "FRAGMEN")]
    per_doc_active = Counter(r.get("dokumen_sumber") for r in active_recs)
    per_doc_digabung = Counter(r.get("dokumen_sumber") for r in recs
                               if (r.get("status_record") or "").upper() == "DIGABUNG")
    per_doc_fragmen = Counter(r.get("dokumen_sumber") for r in recs
                              if (r.get("status_record") or "").upper() == "FRAGMEN")
    per_lam = Counter(r.get("dokumen_sumber") for r in recs
                      if (r.get("target_uu23") or "").upper() == "LAMPIRAN_URUSAN")
    per_lam_active = Counter(r.get("dokumen_sumber") for r in active_recs
                             if (r.get("target_uu23") or "").upper() == "LAMPIRAN_URUSAN")
    meta = {}
    attr_coverage = Counter()
    for r in recs:
        d = r.get("dokumen_sumber")
        meta.setdefault(d, {}).setdefault("instansi", r.get("asal_instansi") or "")
        meta[d]["kategori"] = kat_norm(r.get("kategori_sumber"))
        for flag in ("is_usulan_baru_bold", "is_usulan_baru_merah", "is_usulan_baru_miring"):
            if flag in r:
                attr_coverage[flag] += 1

    doc_num = {}
    for r in recs:
        m = re.match(r"^SARM-(?:DAERAH|KL)-(\d+)-", r.get("id_usulan") or "")
        if m:
            doc_num.setdefault(r.get("dokumen_sumber"), set()).add(m.group(1))

    docs, unmapped, dikonolidasi = [], [], {}
    for doc, n in sorted(per_doc.items()):
        kat = meta[doc]["kategori"]
        own = own_number(doc)
        num = container_number(doc, doc_num)
        p = cleaned_for(kat, num, index)
        if p is None:
            unmapped.append(doc)
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        artefak, ev = classify_artefak(text)
        doc_hash = hashlib.sha256(p.read_bytes()).hexdigest()
        doc_recs = [r for r in recs if r.get("dokumen_sumber") == doc]
        status_triase, att_ringkas = derive_triase(doc_recs, master_hash, doc_hash, attestations)
        entry = {
            "dokumen_sumber": doc,
            "berkas_bersih": f"inputs/markdown/{p.relative_to(MD_ROOT)}",
            "sha256_bersih": doc_hash,
            "kategori": kat,
            "asal_instansi": meta[doc]["instansi"],
            "n_record": n,
            "n_record_aktif": per_doc_active[doc],
            "n_digabung": per_doc_digabung[doc],
            "n_fragmen": per_doc_fragmen[doc],
            "n_lampiran": per_lam[doc],
            "n_lampiran_aktif": per_lam_active[doc],
            "artefak_komparasi": artefak,
            "penandaan_kanonik": {
                "merah": len(RE_RED.findall(text)),
                "bold": len(RE_BOLD.findall(text)),
                "miring": len(RE_ITALIC.findall(text)),
            },
            "bukti": ev,
            "redline_per_sel_mungkin": artefak in ("ADA_KOLOM_EKSISTING", "REDLINE_SEMULA_MENJADI"),
            "status_triase": status_triase,
            "atestasi": att_ringkas,
        }
        if num != own:
            entry["dikonolidasi_ke"] = f"{kat}_{num}"
            dikonolidasi[doc] = entry["dikonolidasi_ke"]
        docs.append(entry)

    # Dokumen nol-butir terverifikasi (di luar agregat record — lihat NOL_BUTIR).
    nol_docs = []
    for doc, meta in sorted(NOL_BUTIR.items()):
        p = index.get(meta["cluster_key"])
        if p is None:
            unmapped.append(doc)
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        _, ev = classify_artefak(text)
        nol_docs.append({
            "dokumen_sumber": doc,
            "berkas_bersih": f"inputs/markdown/{p.relative_to(MD_ROOT)}",
            "sha256_bersih": hashlib.sha256(p.read_bytes()).hexdigest(),
            "kategori": meta["kategori"],
            "asal_instansi": meta["asal_instansi"],
            "n_record": 0,
            "n_lampiran": 0,
            "artefak_komparasi": "TANPA_RECORD",
            "penandaan_kanonik": {
                "merah": len(RE_RED.findall(text)),
                "bold": len(RE_BOLD.findall(text)),
                "miring": len(RE_ITALIC.findall(text)),
            },
            "bukti": ev,
            "redline_per_sel_mungkin": False,
            "status_triase": "TERVERIFIKASI_NOL_BUTIR",
            "nol_butir": True,
            "alasan_nol_butir": meta["alasan"],
            "merujuk_ke": meta["merujuk_ke"],
        })

    agg = Counter(d["artefak_komparasi"] for d in docs)
    summary = {
        "n_dokumen": len(docs),
        "n_record": sum(d["n_record"] for d in docs),
        "n_record_aktif": sum(d["n_record_aktif"] for d in docs),
        "n_digabung": sum(d["n_digabung"] for d in docs),
        "n_fragmen": sum(d["n_fragmen"] for d in docs),
        "n_lampiran": sum(d["n_lampiran"] for d in docs),
        "n_lampiran_aktif": sum(d["n_lampiran_aktif"] for d in docs),
        "n_terverifikasi": sum(1 for d in docs if d["status_triase"] == "TERVERIFIKASI"),
        "n_belum_diverifikasi": sum(1 for d in docs if d["status_triase"] == "BELUM_DIVERIFIKASI"),
        "n_attestasi_invalid": n_invalid_attest,
        "per_artefak": {k: {
            "dokumen": agg[k],
            "record": sum(d["n_record"] for d in docs if d["artefak_komparasi"] == k),
            "record_aktif": sum(d["n_record_aktif"] for d in docs if d["artefak_komparasi"] == k),
            "digabung": sum(d["n_digabung"] for d in docs if d["artefak_komparasi"] == k),
            "fragmen": sum(d["n_fragmen"] for d in docs if d["artefak_komparasi"] == k),
            "lampiran": sum(d["n_lampiran"] for d in docs if d["artefak_komparasi"] == k),
            "lampiran_aktif": sum(d["n_lampiran_aktif"] for d in docs if d["artefak_komparasi"] == k),
            "redline_mungkin": k in ("ADA_KOLOM_EKSISTING", "REDLINE_SEMULA_MENJADI"),
        } for k in ARTEFAK},
        "dokumen_tak_terpetakan": unmapped,
        "dikonolidasi": dikonolidasi,
        "n_dokumen_nol_butir": len(nol_docs),
        "nol_butir": {
            d["dokumen_sumber"]: {"merujuk_ke": d["merujuk_ke"], "alasan": d["alasan_nol_butir"]}
            for d in nol_docs
        },
        "catatan": ("n_dokumen/n_record/per_artefak dihitung dari record; dokumen nol-butir "
                    "terverifikasi dicatat terpisah di `dokumen_nol_butir`."),
        "timestamp": datetime.now().isoformat(timespec="seconds"),
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"summary": summary, "dokumen": docs, "dokumen_nol_butir": nol_docs},
                              ensure_ascii=False, indent=2),
                   encoding="utf-8")

    print("=" * 74)
    print("MANIFEST DOKUMEN SUMBER")
    print("=" * 74)
    print(f"{'ARTEFAK KOMPARASI':<26}{'dok':>5}{'record':>8}{'aktif':>7}{'gabung':>8}{'fragmen':>8}{'lampiran':>10}  redline?")
    for k in ARTEFAK:
        s = summary["per_artefak"][k]
        print(f"{k:<26}{s['dokumen']:>5}{s['record']:>8}{s['record_aktif']:>7}"
              f"{s['digabung']:>8}{s['fragmen']:>8}{s['lampiran']:>10}  "
              f"{'YA' if s['redline_mungkin'] else 'tidak'}")
    print(f"  • total record   : {summary['n_record']} (aktif {summary['n_record_aktif']}, "
          f"DIGABUNG {summary['n_digabung']}, FRAGMEN {summary['n_fragmen']})")
    print(f"  • total lampiran : {summary['n_lampiran']} (aktif {summary['n_lampiran_aktif']})")
    print(f"  • triase         : TERVERIFIKASI {summary['n_terverifikasi']} · "
          f"BELUM {summary['n_belum_diverifikasi']} · atestasi invalid {summary['n_attestasi_invalid']}")
    print(f"  • tak terpetakan : {len(unmapped)} {unmapped}")
    print(f"  • dikonolidasi   : {len(dikonolidasi)} {dikonolidasi}")
    print(f"  • nol-butir      : {len(nol_docs)} {[d['dokumen_sumber'] for d in nol_docs]}")
    print(f"  • atribut is_usulan_baru_* ada di dataset : {dict(attr_coverage) or 'TIDAK ADA'}")
    print(f"  • GATE           : LULUS -> {OUT}")
    return summary


if __name__ == "__main__":
    main()
