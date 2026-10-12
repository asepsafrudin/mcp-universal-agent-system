#!/usr/bin/env python3
"""Guard reprodusibilitas (READ-ONLY) — pencegahan anomali §4b/§4c.

Mendeteksi entri `usulan_kl_bidang` di master yang tidak konsisten dengan sumber
`kompilasi_kementerian.json`, memakai dua pemeriksaan:
  1. MISROUTE — substansi entri ada di sumber, tetapi kode bidang hasil routing
     sumber ≠ kode bidang tempat entri berada di master (pola anomali §4c: entri
     N yang seharusnya di B).
  2. LABEL-MISMATCH — `bidang_nama_asli` entri route ke kode berbeda dari
     `bidang_kode`/posisinya (pola penulisan ulang label).

Script ini hanya MELAPOR (tidak memutasi master, tidak masuk pipeline STAGES).
Keluar 0 dengan ringkasan + daftar temuan; cocok dijalankan manual atau di CI.
"""
import json
import os
import re

WORKSPACE_DIR = os.environ.get("MCP_WORKSPACE_DIR", "/home/aseps/MCP")
MASTER_PATH = os.path.join(WORKSPACE_DIR, "storage", "reports", "matriks_komparasi_lampiran_uu23.json")
KL_SOURCE_PATH = os.path.join(WORKSPACE_DIR, "workspace", "Gdrive-sync", "saran-masukan-kementerian", "output", "kompilasi_kementerian.json")
MAPPING_PATH = os.path.join(WORKSPACE_DIR, "configs", "bidang_mapping.json")


def load_mapping():
    with open(MAPPING_PATH, "r", encoding="utf-8") as f:
        return json.load(f).get("mapping", {})


def resolve(text, mapping):
    clean = re.sub(r"[^a-zA-Z0-9\s]", " ", str(text)).upper().strip()
    for kw, code in mapping.items():
        if kw in clean:
            return code
    return "CROSS_CUTTING"


def main():
    mapping = load_mapping()
    with open(MASTER_PATH, "r", encoding="utf-8") as f:
        master = json.load(f)

    # substansi -> himpunan kode bidang hasil routing sumber (deteksi ambiguitas)
    routed = {}
    if os.path.exists(KL_SOURCE_PATH):
        with open(KL_SOURCE_PATH, "r", encoding="utf-8") as f:
            src = json.load(f)
        for doc in src:
            for sec in doc.get("sections", []):
                code = resolve(sec.get("bidang", ""), mapping)
                for pt in sec.get("points", []):
                    sub = pt.get("substansi", "")
                    if sub:
                        routed.setdefault(sub, set()).add(code)
    else:
        print(f"[WARN] sumber kompilasi tidak ada: {KL_SOURCE_PATH} (lewati cek #1)")

    # LINTAS_BIDANG adalah wadah sintetis untuk CROSS_CUTTING -> anggap ekuivalen.
    def norm(code):
        return "CROSS_CUTTING" if code in ("CROSS_CUTTING", "LINTAS_BIDANG") else code

    misroute, label_mismatch = [], []
    for b in master.get("data_komparasi", []):
        here = b.get("kode")
        for u in b.get("usulan_kl_bidang", []):
            sub = u.get("substansi", "")
            codes = routed.get(sub)
            # hanya flag bila routing sumber TUNGGAL, konkret, dan posisinya beda
            if codes and len(codes) == 1:
                want = next(iter(codes))
                if want != "CROSS_CUTTING" and norm(want) != norm(here):
                    misroute.append((here, want, str(sub)[:70]))
            asli = u.get("bidang_nama_asli")
            if asli:
                routed_asli = resolve(asli, mapping)
                if norm(routed_asli) != norm(u.get("bidang_kode") or here):
                    label_mismatch.append((here, routed_asli, str(asli)[:50]))

    print("=" * 70)
    print("GUARD REPRODUSIBILITAS — audit §4b/§4c")
    print("=" * 70)
    print(f"[1] MISROUTE (posisi != routing sumber, routing tunggal): {len(misroute)}")
    for here, want, sub in misroute:
        print(f"    di={here} seharusnya={want} :: {sub}")
    print(f"[2] LABEL-MISMATCH (bidang_nama_asli route beda): {len(label_mismatch)}")
    for here, want, asli in label_mismatch:
        print(f"    di={here} asli->{want} :: {asli}")
    if not misroute and not label_mismatch:
        print("[OK] tidak ada inkonsistensi K/L terhadap sumber.")


if __name__ == "__main__":
    main()
