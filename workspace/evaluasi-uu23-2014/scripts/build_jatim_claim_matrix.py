#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_jatim_claim_matrix.py — claim matrix 101 atom vision → record kanonik.

Membaca lima mapping batch Jatim 02, menempelkan keputusan rekonsiliasi
(ACCEPT / CORRECT / SIDECAR / REJECT), lalu menulis:
    storage/reports/task-237-claim-matrix.json
    storage/reports/task-237-claim-matrix.md

Read-only terhadap dataset kanonik: skrip ini tidak menulis master/batch.
"""

import json
from pathlib import Path

PROJECT = Path("/home/aseps/MCP/workspace/evaluasi-uu23-2014")
BATCH_DIR = PROJECT / "storage/reports/jatim_vision_batches"
OUT_JSON = PROJECT / "storage/reports/task-237-claim-matrix.json"
OUT_MD = PROJECT / "storage/reports/task-237-claim-matrix.md"

# Keputusan rekonsiliasi per atom. Hanya atom yang TIDAK sekadar ACCEPT.
DECISIONS = {
    "JATIM-B1-001": ("SIDECAR", "Metadata surat → sidecar Zona I; nomor 34024, NIP 19700805 199703 1 004."),
    "JATIM-B1-002": ("ACCEPT", "Skeleton header UU; bukan usulan."),
    "JATIM-B2-004": ("ACCEPT", "Skeleton header BAB."),
    "JATIM-B2-006": ("CORRECT", "027 = fragmen lanjutan 026 (Pasal 279 jo. Pasal 27); tambah record FRAGMEN 027, bukan usulan baru."),
    "JATIM-B2-011": ("ACCEPT", "Skeleton header BAB."),
    "JATIM-B2-013": ("ACCEPT", "Skeleton header BAB."),
    "JATIM-B2-025": ("ACCEPT", "Skeleton header BAB."),
    "JATIM-B2-027": ("ACCEPT", "Skeleton header BAB."),
    "JATIM-B2-029": ("ACCEPT", "Skeleton header BAB."),
    "JATIM-B3-001": ("CORRECT", "Inline PERMASALAHAN DAN MASUKAN di 047 dipisah ke pokok_masalah."),
    "JATIM-B3-002": ("CORRECT", "Inline PERMASALAHAN DAN MASUKAN di 048 dipisah ke pokok_masalah."),
    "JATIM-B3-003": ("CORRECT", "Inline PERMASALAHAN DAN MASUKAN di 049 dipisah ke pokok_masalah."),
    "JATIM-B3-006": ("ACCEPT", "Flag ORPHAN_BULLET pada 052 (huruf d kosong di kolom Pusat)."),
    "JATIM-B3-008": ("ACCEPT", "Flag SEQUENCE_GAP pada 054 (nomor 5 tidak tercetak)."),
    "JATIM-B3-018": ("ACCEPT", "Flag DUPLICATE_NUMBERING pada 064 (nomor 5 dipakai ulang)."),
    "JATIM-B3-019": ("ACCEPT", "Flag DUPLICATE_NUMBERING pada 065 (nomor 5 kedua)."),
    "JATIM-B3-020": ("ACCEPT", "Flag ORPHAN_BULLET dan TYPO_SOURCE pada 066 (huruf c kosong; 'menengan')."),
    "JATIM-B3-021": ("CORRECT", "Narasi Kemenkumham di 067 dipindah ke pokok_masalah; kewenangan_provinsi dikosongkan."),
    "JATIM-B4-003": ("CORRECT", "072 salah target BATANG_TUBUH → LAMPIRAN_URUSAN (TPI)."),
    "JATIM-B4-004": ("CORRECT", "073 salah target → LAMPIRAN_URUSAN; proposisi 1/4 disimpan di sidecar."),
    "JATIM-B4-005": ("CORRECT", "073 salah target → LAMPIRAN_URUSAN; proposisi 2/4 disimpan di sidecar."),
    "JATIM-B4-006": ("CORRECT", "073 salah target → LAMPIRAN_URUSAN; proposisi 3/4 disimpan di sidecar."),
    "JATIM-B4-007": ("CORRECT", "073 salah target → LAMPIRAN_URUSAN; proposisi 4/4 disimpan di sidecar."),
    "JATIM-B4-010": ("ACCEPT", "077 merged EBT + Mineral/Batubara; flag MERGED_SUB_URUSAN dan NUMBER_VS_WORDS (150.000)."),
    "JATIM-B4-011": ("ACCEPT", "077 merged; numbering ESDM kacau tidak tersimpan di kanonik."),
    "JATIM-B5-001": ("CORRECT", "092 label/bidang KEBUDAYAAN/Kesenian Tradisional → PENDIDIKAN/Seni dan Budaya."),
    "JATIM-B5-002": ("CORRECT", "Narasi Seni Budaya → record KAJIAN_NARATIF SARM-DAERAH-02-100."),
    "JATIM-B5-006": ("CORRECT", "Naskah justifikasi Penerbangan → record KAJIAN_NARATIF SARM-DAERAH-02-101."),
    "JATIM-B1-019": ("ACCEPT", "Duplikasi substansi sumber dengan B1-022 (kanonik 018/021); flag DUPLIKAT_SUBSTANSI."),
    "JATIM-B1-022": ("ACCEPT", "Duplikasi substansi sumber (kanonik 021); flag DUPLIKAT_SUBSTANSI."),
    "JATIM-B1-016": ("ACCEPT", "One-to-many 012+016+017; 016/017 kandidat FRAGMEN (dicatat, belum dimutasi)."),
    "JATIM-B4-016": ("ACCEPT", "Split 088–091; flag DUPLIKAT_SUBSTANSI pada 090/091."),
    "JATIM-B5-010": ("ACCEPT", "Penandatangan akhir Adhy Karyono (An. Gubernur) terverifikasi visual hlm. 70."),
}

BLOCK_LABEL = {
    "CLAUSE_INVENTORY_MATRIX": "matriks pasal",
    "CONCURRENT_MATRIX_STANDARD": "matriks sub-urusan",
    "CONCURRENT_MATRIX_WITH_INLINE_NOTES": "matriks + inline notes",
    "EXISTING_VS_PROPOSED_SPLIT_MATRIX": "split eksisting/usulan",
    "REGULATORY_GAP_COMPARISON_MATRIX": "gap comparison",
    "METADATA_SIGNATURE_BLOCK": "metadata",
    "SKELETON_HEADER_ONLY": "skeleton",
    "NARRATIVE_JUSTIFICATION_BLOCK": "narasi justifikasi",
    "NARRATIVE_LEGAL_BRIEF": "naskah hukum",
}


def load_atoms():
    atoms = {}
    for path in sorted(BATCH_DIR.glob("jatim02_batch0*_pages*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                atom = json.loads(line)
                atoms[atom["atom_id"]] = atom
    return atoms


def load_mapping():
    mapping = []
    for path in sorted(BATCH_DIR.glob("jatim02_batch0*_mapping.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        for entry in doc["mapping"]:
            entry["batch_id"] = doc["batch_id"]
            mapping.append(entry)
    return mapping


def build():
    atoms = load_atoms()
    mapping = load_mapping()
    rows = []
    for entry in mapping:
        atom = atoms[entry["atom_id"]]
        claim, note = DECISIONS.get(entry["atom_id"], ("ACCEPT", ""))
        rows.append({
            "atom_id": entry["atom_id"],
            "batch_id": entry["batch_id"],
            "page_pdf": entry.get("page_pdf") or atom.get("page_pdf"),
            "block_type": atom.get("block_type"),
            "relation": entry["relation"],
            "candidate_ids": entry.get("candidate_ids") or [],
            "confidence": entry.get("confidence"),
            "claim": claim,
            "decision_note": note or entry.get("notes", ""),
            "model_note": entry.get("notes", ""),
            "sub_urusan": entry.get("sub_urusan"),
        })

    totals = {
        "atoms": len(rows),
        "canonical_records_before": 98,
        "canonical_records_after": 101,
        "active_after": 100,
        "claims": {k: sum(1 for r in rows if r["claim"] == k)
                   for k in ("ACCEPT", "CORRECT", "SIDECAR", "REJECT")},
        "relations": {},
    }
    for row in rows:
        totals["relations"][row["relation"]] = totals["relations"].get(row["relation"], 0) + 1
    return rows, totals


def render_md(rows, totals):
    out = [
        "# Claim Matrix Rekonsiliasi Jatim 02 — TASK-237",
        "",
        "> Dokumen: `SARM-DAERAH-02` — Matriks Saran dan Masukan UU 23/2014, Provinsi Jawa Timur (70 halaman).",
        "> Read-only: skrip ini tidak memutasi dataset kanonik.",
        "",
        "## 1. Rekap",
        "",
        "| Metrik | Nilai |",
        "| :--- | ---: |",
        f"| Atom model vision | **{totals['atoms']}** |",
        f"| Record kanonik sebelum | **{totals['canonical_records_before']}** |",
        f"| Record kanonik sesudah | **{totals['canonical_records_after']}** |",
        f"| Record aktif sesudah | **{totals['active_after']}** |",
        f"| Klaim `ACCEPT` | {totals['claims']['ACCEPT']} |",
        f"| Klaim `CORRECT` | {totals['claims']['CORRECT']} |",
        f"| Klaim `SIDECAR` | {totals['claims']['SIDECAR']} |",
        f"| Klaim `REJECT` | {totals['claims']['REJECT']} |",
        "",
        "Rekap relasi atom: " + " · ".join(
            f"`{k}` {v}" for k, v in sorted(totals["relations"].items())),
        "",
        "Selisih 101 atom vs 98 record pra-patch dijelaskan oleh merged (10 atom), skeleton (7),",
        "metadata (1), narrative-only (2), one-to-many (7), dan 027 yang hilang sebagai fragmen 026.",
        "Patch menambah 3 record (027 `FRAGMEN`, 100 dan 101 `KAJIAN_NARATIF`) sehingga total menjadi 101.",
        "",
        "## 2. Matriks",
        "",
        "| Atom | Hal. PDF | Blok | Relasi | Record kanonik | Klaim | Catatan |",
        "| :--- | :---: | :--- | :--- | :--- | :---: | :--- |",
    ]
    for row in rows:
        pages = row["page_pdf"] or []
        page = ", ".join(str(p) for p in pages) if isinstance(pages, list) else str(pages)
        cands = ", ".join(f"`{c.split('-')[-1]}`" for c in row["candidate_ids"]) or "—"
        note = (row["decision_note"] or "").replace("|", "\\|")
        out.append(
            f"| `{row['atom_id']}` | {page} | {BLOCK_LABEL.get(row['block_type'], row['block_type'])} "
            f"| `{row['relation']}` | {cands} | `{row['claim']}` | {note} |"
        )

    out += [
        "",
        "## 3. Tindakan yang menyertai matriks",
        "",
        "1. **Target**: 072 dan 073 → `LAMPIRAN_URUSAN` (bidang Kelautan dan Perikanan).",
        "2. **Sidecar**: empat proposisi 073 disimpan terpisah tanpa memecah record.",
        "3. **Inline commentary**: 047, 048, 049, 067 dibersihkan dari field kewenangan.",
        "4. **Label**: 092 → Pendidikan/Seni dan Budaya.",
        "5. **Provenance**: 027 ditambahkan sebagai `FRAGMEN` dari 026.",
        "6. **Narasi**: dua naskah menjadi `KAJIAN_NARATIF` 100 dan 101.",
        "7. **Flag**: numbering/orphan/duplikat dicatat di sidecar anomali, bukan di kanonik.",
        "",
        "*Dihasilkan oleh `scripts/build_jatim_claim_matrix.py`.*",
        "",
    ]
    return "\n".join(out)


def main():
    rows, totals = build()
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps({"rekap": totals, "butir": rows}, ensure_ascii=False, indent=2),
                        encoding="utf-8")
    OUT_MD.write_text(render_md(rows, totals), encoding="utf-8")
    print(f"✅ {OUT_MD} ({len(rows)} atom)")
    print(f"✅ {OUT_JSON}")
    print(json.dumps(totals, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
