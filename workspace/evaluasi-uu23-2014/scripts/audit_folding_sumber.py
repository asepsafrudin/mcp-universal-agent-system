#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audit_folding_sumber.py — bukti pelipatan berkas sumber tanpa record ke container-nya.

Read-only. Untuk tiap berkas sumber yang **nol record** (daftar dari docs/keputusan.md
#24/#25), laporkan:
  1. jumlah baris tabel "usulan" bernomor (indikasi usulan atomik yang mungkin terlewat);
  2. apakah teks berkas benar-benar muncul di `clean.md` container-nya (bukti pelipatan);
  3. kode container + jumlah record container di master.

Dipakai sebagai bahan **verifikasi manual** sesi `docs/sesi-verifikasi-folding-11-berkas.md`.

Pemakaian:
    .venv/bin/python scripts/audit_folding_sumber.py
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, "/home/aseps/MCP/scripts")
from lint_sarmak_atomik import (  # noqa: E402
    _is_separator,
    _norm_header,
    _ROW_MARKER_RE,
    _split_row,
    _table_is_usulan,
)

ROOT = Path("/home/aseps/MCP")
KL_DIR = ROOT / "storage/reports/saran_masukan_kl_extracted"
DA_DIR = ROOT / "storage/reports/saran_masukan_daerah_extracted"
MD_DIR = ROOT / "storage/processed/saran_masukan_atomik/markdown"
MASTER = ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"

# (berkas_sumber, kategori, clean.md_container) — 11 berkas nol-record, peran lihat
# config atomizer `scripts/atomize_saran_kl_squad2.py` (front/narrative/split).
TARGETS = [
    ("08_Badan_Pangan_Nasional_Penyampaian_Saran_dan_Masuka.md", "KL", "SARM_KL_09_Bapanas_clean.md"),
    ("14_Kementerian_Perhubungan_Surat_Rakomendasi_Arah_Keb.md", "KL", "SARM_KL_14_Kemenhub_Suplemen_clean.md"),
    ("15_Kab_Kulon_Progo_Surat_Pengantar_Masukan.md", "DAERAH", "SARM_DAERAH_16_Kulon_Progo_clean.md"),
    ("16_Bappenas_B-16849_Surat_Penyampaian_Masukan_Revisi_.md", "KL", "SARM_KL_17_Bappenas_clean.md"),
    ("20_Kementerian_Pemuda_dan_Olahraga_matriks.md", "KL", "SARM_KL_19_Kemenpora_clean.md"),
    ("21_Kementerian_Pemuda_dan_Olahraga_penyampaian_nama_p.md", "KL", "SARM_KL_19_Kemenpora_clean.md"),
    ("22_Kementerian_Pemuda_dan_Olahraga_penyampaian_masuka.md", "KL", "SARM_KL_19_Kemenpora_clean.md"),
    ("25_Kementerian_Ekonomi_Kreatif_Bagi_Surat_Penyampaian.md", "KL", "SARM_KL_26_Kemenekraf_clean.md"),
    ("32_BPOM_Surat_Masukan_BPOM_terkait_Rekomendasi_Arah_K.md", "KL", "SARM_KL_31_BPOM_clean.md"),
    ("34_Kementerian_Kependudukan_Kajian_Akademik_Urusan_Ke.md", "KL", "SARM_KL_35_BKKBN_clean.md"),
    ("36_Kementerian_Kependudukan_BKKBN_jawaban_surat_ke_ke.md", "KL", "SARM_KL_35_BKKBN_clean.md"),
]


def strip_frontmatter(text):
    lines = text.replace("\r\n", "\n").split("\n")
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                return "\n".join(lines[i + 1:])
    return text


def usulan_rows(text):
    lines, i, rows = text.splitlines(), 0, 0
    while i < len(lines):
        if lines[i].lstrip().startswith("|") and i + 1 < len(lines) and _is_separator(lines[i + 1]):
            relevant = _table_is_usulan(_split_row(lines[i]))
            i += 2
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                if not _is_separator(lines[i]) and relevant:
                    cells = _split_row(lines[i])
                    if cells and _ROW_MARKER_RE.match(cells[0].strip()):
                        rows += 1
                i += 1
        else:
            i += 1
    return rows


def longest_probe(text, min_len=45):
    best = ""
    for line in text.split("\n"):
        s = line.strip().lstrip(">#-* ").strip()
        if len(_norm_header(s)) >= min_len and len(s) > len(best):
            best = s
    return _norm_header(best)


def main():
    master = json.loads(MASTER.read_text(encoding="utf-8"))
    print("=" * 96)
    print("AUDIT PELIPATAN — berkas sumber tanpa record (bahan verifikasi manual)")
    print("=" * 96)
    print(f"{'berkas sumber':<52}{'rows':>5}{'lipat':>7}{'container':>22}{'rec':>5}")
    print("-" * 96)
    flagged = []
    for fname, kat, container in TARGETS:
        src = (KL_DIR if kat == "KL" else DA_DIR) / fname
        if not src.exists():
            print(f"{fname:<52}  TIDAK ADA")
            continue
        text = strip_frontmatter(src.read_text(encoding="utf-8", errors="replace"))
        rows = usulan_rows(text)
        cpath = MD_DIR / ("kl" if kat == "KL" else "daerah") / container
        ctext = cpath.read_text(encoding="utf-8", errors="replace") if cpath.exists() else ""
        folded = bool(longest_probe(text)) and longest_probe(text) in _norm_header(ctext)
        m = re.match(r"SARM_(DAERAH|KL)_(\d+)_", container)
        prefix = f"SARM-{m.group(1)}-{m.group(2)}-" if m else "??"
        nrec = sum(1 for r in master if r["id_usulan"].startswith(prefix))
        print(f"{fname:<52}{rows:>5}{str(folded):>7}{container:>22}{nrec:>5}")
        if rows or not folded:
            flagged.append((fname, rows, folded))
    print("-" * 96)
    if flagged:
        print("PERLU TINJAUAN MANUAL (ada baris usulan / teks tak terlipat):")
        for fname, rows, folded in flagged:
            print(f"  - {fname}: rows={rows} folded={folded}")
    else:
        print("Semua berkas: 0 baris usulan && teks terlipat ke container → tidak ada usulan terlewat.")


if __name__ == "__main__":
    main()
