#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_landing_enduser.py — suntik payload statistik ke halaman peta substansi.

Logika penyusunan payload berada di `serve/peta_data.py`, yang juga dipakai
server agar data di rute `/` selalu segar. Skrip ini hanya membekukan payload
ke `design/landing-enduser.html` untuk pratinjau statis via file://.

Pemakaian:
    .venv/bin/python scripts/build_landing_enduser.py [--dry-run]
"""

import argparse
import importlib.util
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
PAGE = PROJECT / "design/landing-enduser.html"
MODULE = PROJECT / "serve/peta_data.py"


def muat_modul():
    spec = importlib.util.spec_from_file_location("uu23_peta_data", MODULE)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    peta = muat_modul()
    p = peta.build()
    L = p["lampiran"]
    print(f"record={p['total_record']} aktif={p['total_aktif']} instansi={p['total_instansi']} "
          f"dokumen={p['total_dokumen']} pasal_unik={p['pasal_unik']}")
    print(f"lapisan={p['lapisan']}")
    print(f"pasal_ref={p['record_pasal']} bab_only={p['record_bab_only']} "
          f"tanpa_rujukan={p['record_tanpa_rujukan']}")
    print(f"lampiran={L['n']} bidang={L['n_bidang']} resmi={L['n_resmi']}/{L['n_bidang_resmi_total']} "
          f"bidang_baru={L['n_bidang_baru']} ({L['n_usulan_bidang_baru']} usulan)")
    print(f"sub_baru={L['n_usulan_sub_baru']} sub_perubahan={L['n_usulan_perubahan']} "
          f"sub_unik={L['n_sub_unik']}")
    print(f"lint ok={p['lint'].get('ok')}")

    if args.dry_run:
        print("DRY-RUN: halaman tidak ditulis.")
        return
    n = peta.inject(PAGE)
    print(f"payload {n} byte disuntik ke {PAGE.relative_to(PROJECT.parent)}")


if __name__ == "__main__":
    main()
