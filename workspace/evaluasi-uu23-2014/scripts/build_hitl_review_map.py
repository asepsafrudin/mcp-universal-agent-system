#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_hitl_review_map.py — peta kerja HITL Review seluruh dokumen.

Menggabungkan manifest, master atomik, sidecar metadata, atestasi, dan guard entitas
menjadi rencana gelombang review. Read-only; menulis dua artefak:

    storage/reports/hitl-review-map.json
    storage/reports/hitl-review-map.md
"""

import importlib.util
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
PROJECT = ROOT / "workspace/evaluasi-uu23-2014"
MANIFEST = PROJECT / "manifests/dokumen_sumber.json"
MASTER = ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
METADATA = ROOT / "storage/processed/saran_masukan_atomik/metadata/sarmak_dokumen_metadata.jsonl"
ATTEST = PROJECT / "storage/attestations"
KL_MANIFEST = ROOT / "storage/reports/saran_masukan_kl_extracted/manifest_ekstraksi.json"
DAERAH_DIR = ROOT / "storage/reports/saran_masukan_daerah_extracted"
OUT_JSON = PROJECT / "storage/reports/hitl-review-map.json"
OUT_MD = PROJECT / "storage/reports/hitl-review-map.md"

REVIEW_FIELDS = (
    "pokok_masalah", "bunyi_rekomendasi_saran", "usulan_norma_baru", "rujukan_pasal",
    "substansi_sumber", "kewenangan_pusat", "kewenangan_provinsi", "kewenangan_kab_kota",
    "keterangan",
)

FAMILY_ORDER = {
    "NARATIF_TANPA_MATRIKS": 1,
    "MATRIKS_USULAN_SAJA": 2,
    "ADA_KOLOM_EKSISTING": 3,
    "REDLINE_SEMULA_MENJADI": 4,
}


def load_lint():
    spec = importlib.util.spec_from_file_location("lint_sarmak", ROOT / "scripts/lint_sarmak_atomik.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def scan_flags():
    """Peta dokumen_sumber -> (perlu_ocr, catatan) dari manifest KL + frontmatter daerah."""
    flags = {}
    if KL_MANIFEST.exists():
        for item in json.loads(KL_MANIFEST.read_text(encoding="utf-8")):
            name = item.get("file_markdown")
            if not name:
                continue
            scan = item.get("halaman_scan") or 0
            total = item.get("total_halaman") or 0
            if scan:
                flags[name] = (True, f"{scan}/{total} halaman scan")
    for path in sorted(DAERAH_DIR.glob("*.md")):
        head = "\n".join(path.read_text(encoding="utf-8", errors="replace").splitlines()[:40])
        m = re.search(r"engine_ekstraksi:\s*\"?(.*?)\"?\s*$", head, re.MULTILINE)
        engine = (m.group(1) if m else "").lower()
        if "ocr" in engine or "scan" in engine:
            flags[path.name] = (True, "engine ekstraksi menyebut OCR/scan")
    return flags


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    records = json.loads(MASTER.read_text(encoding="utf-8"))
    lint = load_lint()
    entity_loss = lint.find_entity_loss(records)

    sidecar_docs = set()
    if METADATA.exists():
        for line in METADATA.read_text(encoding="utf-8").splitlines():
            if line.strip():
                sidecar_docs.add(json.loads(line)["id_dokumen"])
    attest_prefixes = {p.stem.split("_clean")[0] for p in ATTEST.glob("*.jsonl")}
    scans = scan_flags()

    by_doc = defaultdict(list)
    for rec in records:
        by_doc[rec.get("dokumen_sumber")].append(rec)

    docs, nol_butir = [], []
    for entry in manifest["dokumen"]:
        doc_name = entry["dokumen_sumber"]
        recs = by_doc.get(doc_name, [])
        active = [r for r in recs if (r.get("status_record") or "AKTIF") == "AKTIF"]
        prefix = recs[0]["id_usulan"].rsplit("-", 1)[0] if recs else None
        fields = sum(1 for r in active for f in REVIEW_FIELDS if r.get(f) not in (None, ""))
        rec_fields = [(r["id_usulan"], sum(1 for f in REVIEW_FIELDS if r.get(f) not in (None, "")))
                      for r in sorted(active, key=lambda x: x["id_usulan"])]
        docs.append({
            "kode": ("D-" if entry.get("kategori") == "DAERAH" else "K-") + doc_name.split("_")[0],
            "dokumen_sumber": doc_name,
            "slug": Path(entry["berkas_bersih"]).stem,
            "id_dokumen": prefix,
            "family": entry["artefak_komparasi"],
            "n_record": entry["n_record"],
            "n_aktif": entry["n_record_aktif"],
            "n_lampiran": entry["n_lampiran_aktif"],
            "n_field": fields,
            "rec_fields": rec_fields,
            "n_digabung": entry.get("n_digabung", 0),
            "n_fragmen": entry.get("n_fragmen", 0),
            "status_triase": entry["status_triase"],
            "sidecar_zona1": prefix in sidecar_docs if prefix else False,
            "atestasi": prefix in attest_prefixes if prefix else False,
            "perlu_ocr": scans.get(doc_name, (False, ""))[0],
            "ocr_catatan": scans.get(doc_name, (False, ""))[1],
            "entity_missing": entity_loss.get(doc_name, []),
            "kelas_review": sum(1 for r in recs if (r.get("kelas_lampiran") or "") == "REVIEW"),
            "redline": entry.get("redline_per_sel_mungkin", False),
        })

    for entry in manifest.get("dokumen_nol_butir", []):
        nol_butir.append({
            "kode": entry["dokumen_sumber"].split("_")[0],
            "dokumen_sumber": entry["dokumen_sumber"],
            "slug": Path(entry["berkas_bersih"]).stem,
            "status_triase": entry["status_triase"],
            "merujuk_ke": entry.get("merujuk_ke"),
            "alasan": entry.get("alasan_nol_butir"),
        })

    # Gelombang: mudah -> sukar, lalu beban keputusan menaik.
    def wave_of(doc):
        if doc["status_triase"] == "TERVERIFIKASI":
            return "SELESAI"
        return f"W{FAMILY_ORDER.get(doc['family'], 9)}"

    for doc in docs:
        doc["gelombang"] = wave_of(doc)
    docs.sort(key=lambda d: (d["gelombang"], d["n_field"], d["n_aktif"], d["slug"]))

    # Batch per gelombang: dokumen besar dipecah per rentang record, maksimum 120 keputusan.
    def chunks(doc):
        items = doc["rec_fields"] or []
        if doc["n_field"] <= 120:
            yield f"{doc['kode']} {doc['slug']}", doc["n_field"]
            return
        cur, cur_f = [], 0
        for rid, f in items:
            if cur and cur_f + f > 120:
                yield f"{doc['kode']} {doc['slug']} [{cur[0][-3:]}–{cur[-1][-3:]}]", cur_f
                cur, cur_f = [], 0
            cur.append(rid)
            cur_f += f
        if cur:
            yield f"{doc['kode']} {doc['slug']} [{cur[0][-3:]}–{cur[-1][-3:]}]", cur_f

    batches = []
    for doc in docs:
        if doc["gelombang"] == "SELESAI":
            continue
        for label, n in chunks(doc):
            if (batches and batches[-1]["gelombang"] == doc["gelombang"]
                    and batches[-1]["n_field"] + n <= 120):
                batches[-1]["dokumen"].append(label)
                batches[-1]["n_field"] += n
            else:
                batches.append({"gelombang": doc["gelombang"], "dokumen": [label], "n_field": n})

    totals = {
        "dokumen_total": len(docs) + len(nol_butir),
        "dokumen_review": sum(1 for d in docs if d["status_triase"] != "TERVERIFIKASI"),
        "dokumen_selesai": sum(1 for d in docs if d["status_triase"] == "TERVERIFIKASI"),
        "dokumen_nol_butir": len(nol_butir),
        "record": sum(d["n_record"] for d in docs),
        "record_aktif": sum(d["n_aktif"] for d in docs),
        "field": sum(d["n_field"] for d in docs),
        "field_tersisa": sum(d["n_field"] for d in docs if d["status_triase"] != "TERVERIFIKASI"),
        "per_gelombang": {},
        "sidecar_kurang": sum(1 for d in docs if not d["sidecar_zona1"]),
        "perlu_ocr": sum(1 for d in docs if d["perlu_ocr"]),
        "entity_blocker": sum(1 for d in docs if d["entity_missing"]),
    }
    for wave in ("W1", "W2", "W3", "W4"):
        rows = [d for d in docs if d["gelombang"] == wave]
        if rows:
            totals["per_gelombang"][wave] = {
                "dokumen": len(rows), "record": sum(d["n_record"] for d in rows),
                "field": sum(d["n_field"] for d in rows),
                "family": sorted({d["family"] for d in rows}),
            }

    payload = {"ringkasan": totals, "dokumen": docs, "nol_butir": nol_butir, "batch": batches}
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    OUT_MD.write_text(render_md(payload), encoding="utf-8")
    print(f"✅ {OUT_MD} · {len(docs)} dokumen · {totals['field']} keputusan field")
    print(json.dumps(totals, ensure_ascii=False, indent=2))


def render_md(payload):
    t = payload["ringkasan"]
    out = [
        "# Peta Kerja HITL Review — Evaluasi UU 23/2014",
        "",
        "> Dihitung dari manifest, master atomik, sidecar metadata, atestasi, dan guard entitas.",
        "> Urutan gelombang mengikuti README §5 (mudah → sukar). Read-only.",
        "",
        "## 1. Ringkasan",
        "",
        "| Metrik | Nilai |",
        "| :--- | ---: |",
        f"| Dokumen total | {t['dokumen_total']} |",
        f"| Dokumen dalam antrean review | **{t['dokumen_review']}** |",
        f"| Sudah terverifikasi | {t['dokumen_selesai']} |",
        f"| Dokumen nol-butir (terverifikasi) | {t['dokumen_nol_butir']} |",
        f"| Record | {t['record']} |",
        f"| Record aktif | {t['record_aktif']} |",
        f"| Keputusan field (total) | {t['field']} |",
        f"| **Keputusan field tersisa** | **{t['field_tersisa']}** |",
        f"| Sidecar Zona I belum ada | **{t['sidecar_kurang']}** dokumen |",
        f"| Perlu OCR/scan | {t['perlu_ocr']} dokumen |",
        f"| Punya blocker guard entitas | {t['entity_blocker']} dokumen |",
        "",
        "## 2. Beban per gelombang",
        "",
        "| Gelombang | Keluarga | Dokumen | Record | Keputusan field |",
        "| :--- | :--- | ---: | ---: | ---: |",
    ]
    for wave, v in t["per_gelombang"].items():
        out.append(f"| **{wave}** | {', '.join(v['family'])} | {v['dokumen']} | {v['record']} | {v['field']} |")

    out += [
        "",
        "## 3. Rincian per dokumen",
        "",
        "| Gelombang | Kode | Dokumen | Keluarga | Rec | Aktif | Lamp | Field | Sidecar | OCR | Blocker |",
        "| :---: | :---: | :--- | :--- | ---: | ---: | ---: | ---: | :---: | :---: | :--- |",
    ]
    for d in payload["dokumen"]:
        blocker = []
        if d["entity_missing"]:
            blocker.append("entity: " + ", ".join(d["entity_missing"][:3]))
        if d["n_digabung"]:
            blocker.append(f"{d['n_digabung']} DIGABUNG")
        if d["n_fragmen"]:
            blocker.append(f"{d['n_fragmen']} FRAGMEN")
        if d["kelas_review"]:
            blocker.append(f"{d['kelas_review']} REVIEW")
        if d["status_triase"] == "TERVERIFIKASI":
            blocker.append("selesai")
        out.append(
            f"| {d['gelombang']} | `{d['kode']}` | `{d['slug']}` | {d['family']} | {d['n_record']} | {d['n_aktif']} "
            f"| {d['n_lampiran']} | {d['n_field']} | {'ada' if d['sidecar_zona1'] else '—'} "
            f"| {'ya' if d['perlu_ocr'] else '—'} | {' · '.join(blocker) or '—'} |"
        )

    out += ["", "## 4. Usulan batch sesi review (≤120 keputusan)", "",
            "| Batch | Gelombang | Dokumen | Keputusan |", "| :---: | :---: | :--- | ---: |"]
    for i, b in enumerate(payload["batch"], 1):
        out.append(f"| {i} | {b['gelombang']} | {', '.join('`%s`' % s for s in b['dokumen'])} | {b['n_field']} |")

    out += ["", "## 5. Dokumen nol-butir", ""]
    if payload["nol_butir"]:
        for n in payload["nol_butir"]:
            out.append(f"- `#{n['kode']} {n['dokumen_sumber']}` — {n['alasan'] or 'tanpa catatan'} "
                       f"(merujuk `{n['merujuk_ke']}`; status `{n['status_triase']}`)")
    else:
        out.append("- Tidak ada.")

    out += ["", "## 6. Catatan & prasyarat", ""]
    out += [
        "- **Slug unik vs entri dokumen.** Hanya ada 42 berkas review untuk 44 entri dokumen:",
        "  `05`+`06` Kalbar berbagi `SARM_DAERAH_06_Kalbar_clean`, dan `27`+`28`(+`29`) Perumahan",
        "  berbagi `SARM_KL_28_Perumahan_Suplemen_clean`. Satu halaman review menampung record",
        "  kedua dokumen, karena itu batch dipecah per **rentang record**, bukan per slug.",
        f"- **Sidecar Zona I.** {t['sidecar_kurang']} dari {t['dokumen_review']} dokumen belum punya "
        f"baris sidecar. Prioritaskan {t['perlu_ocr']} dokumen ber-OCR karena nomor/NIP/penandatangan "
        "wajib dibaca visual.",
        "- **Urutan per dokumen:** sidecar metadata → review field → ekspor atestasi JSONL →",
        "  `validate_attestations.py --min-rows 1` → `apply_attestations.py` → rebuild manifest.",
        "- **`kelas_lampiran=REVIEW`** pada beberapa dokumen berarti reklasifikasi lampiran belum",
        "  diputuskan; putuskan saat review agar target tidak salah.",
        "- **DIGABUNG/FRAGMEN** adalah provenance, bukan usulan aktif; jangan diminta verdict",
        "  sebagai usulan baru.",
        "- **Tidak ada blocker guard entitas** pada master saat ini (0 dokumen).",
        "- Perintah per batch:",
        "",
        "```bash",
        "P=/home/aseps/MCP/.venv/bin/python",
        "$P workspace/evaluasi-uu23-2014/review/build_review_page.py --doc <slug>",
        "$P workspace/evaluasi-uu23-2014/scripts/build_review_uu23.py",
        "# verifikasi di http://localhost:8085/review/<slug>.html, unduh JSONL",
        "$P workspace/evaluasi-uu23-2014/review/validate_attestations.py 'storage/attestations/*.jsonl' --min-rows 1",
        "$P workspace/evaluasi-uu23-2014/review/apply_attestations.py 'storage/attestations/*.jsonl'",
        "$P workspace/evaluasi-uu23-2014/scripts/build_doc_manifest.py",
        "```",
    ]
    out += ["", "*Dihasilkan oleh `scripts/build_hitl_review_map.py`.*", ""]
    return "\n".join(out)


if __name__ == "__main__":
    main()
