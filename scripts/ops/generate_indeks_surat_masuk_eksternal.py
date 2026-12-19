#!/usr/bin/env python3
"""Generator indeks surat masuk eksternal berbasis hierarki peraturan perundang-undangan.

Mengambil data dari PostgreSQL (port 5433) melalui search_korespondensi_bangda
dengan filter jenis="eksternal" dan tahun=2026, lalu mengelompokkan setiap surat
menurut level hierarki peraturan (Undang-Undang, PP, Perpres, Permen, SE, SK, Lainnya).

Output: berkas Markdown di storage/reports/indeks_surat_masuk_eksternal_2026.md

Jalankan:
    python3 scripts/reports/generate_indeks_surat_masuk_eksternal.py --tahun 2026
    python3 scripts/reports/generate_indeks_surat_masuk_eksternal.py --tahun 2026 --dry-run
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

# Tambahkan root workspace ke sys.path agar import modul servers.* bekerja.
MCP_ROOT = next(
    (p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()),
    Path(__file__).resolve().parents[2],
)
sys.path.insert(0, str(MCP_ROOT))

from servers.ula.tools.korespondensi_pg import search_korespondensi_bangda  # noqa: E402

STORAGE = MCP_ROOT / "storage"
REPORT_DIR = STORAGE / "reports"
DEFAULT_OUTPUT = REPORT_DIR / "indeks_surat_masuk_eksternal_2026.md"

# Level hierarki peraturan (urutan dari yang tertinggi ke terendah)
HIERARKI_LEVEL: list[tuple[int, str]] = [
    (1, "Undang-Undang (UU)"),
    (2, "Peraturan Pemerintah (PP)"),
    (3, "Peraturan Presiden (Perpres)"),
    (4, "Peraturan Menteri / Kementerian (Permen)"),
    (5, "Surat Edaran (SE / SEB)"),
    (6, "Surat Keputusan (SK)"),
    (7, "Lainnya"),
]

# Pola deteksi untuk setiap level (dicocokkan pada kolom hal dan nomor surat)
PATTERN_LEVEL: list[tuple[int, str]] = [
    (1, r"\b(UU|Undang[- ]Undang)\b"),
    (2, r"\b(PP|Peraturan Pemerintah)\b"),
    (3, r"\b(Perpres|Peraturan Presiden)\b"),
    (4, r"\b(Permen|Peraturan Menteri|Kementerian|Menteri)\b"),
    (5, r"\b(SE\b|Surat Edaran|SEB)\b"),
    (6, r"\b(SK\b|Surat Keputusan|Keputusan)\b"),
]


def klasifikasi_hierarki(hal: str, nomor_surat: str) -> int:
    """Kembalikan level hierarki (1-7) berdasarkan pola teks."""
    teks = f"{hal or ''} {nomor_surat or ''}".upper()
    for level, pattern in PATTERN_LEVEL:
        if re.search(pattern, teks, re.IGNORECASE):
            return level
    return 7


def level_to_nama(level: int) -> str:
    for lvl, nama in HIERARKI_LEVEL:
        if lvl == level:
            return nama
    return "Lainnya"


def generate_markdown(items: list[dict], tahun: int) -> str:
    """Render daftar surat menjadi Markdown terstruktur per level hierarki."""
    lines: list[str] = []
    tanggal_cetak = dt.datetime.now().strftime("%d %B %Y")

    lines.append(f"# Indeks Surat Masuk Eksternal — Hierarki Peraturan dan Kebijakan {tahun}")
    lines.append("")
    lines.append(f"Tanggal cetak: {tanggal_cetak}")
    lines.append("Sumber data: korespondensi_raw_pool (PostgreSQL :5433, read-only)")
    lines.append(f"Filter: jenis = eksternal, tahun = {tahun}")
    lines.append(f"Total surat: {len(items)}")
    lines.append("")

    # Hitung jumlah per level
    count_per_level: dict[int, int] = {lvl: 0 for lvl, _ in HIERARKI_LEVEL}
    for item in items:
        level = item.get("_level", 7)
        count_per_level[level] = count_per_level.get(level, 0) + 1

    lines.append("## Ringkasan per Level Hierarki")
    lines.append("")
    lines.append("| Level | Jenis Peraturan | Jumlah Surat |")
    lines.append("|-------|-----------------|--------------|")
    for level, nama in HIERARKI_LEVEL:
        lines.append(f"| {level} | {nama} | {count_per_level.get(level, 0)} |")
    lines.append("")

    # Detail per level
    for level, nama in HIERARKI_LEVEL:
        items_level = [it for it in items if it.get("_level", 7) == level]
        if not items_level:
            continue
        lines.append(f"## Level {level} — {nama} ({len(items_level)} surat)")
        lines.append("")
        lines.append(
            "| No. | Nomor Surat | Tanggal | Pengirim | Perihal | Posisi / Disposisi | Link Berkas | Status |"
        )
        lines.append("|-----|-------------|---------|----------|---------|--------------------|-------------|--------|")
        for idx, it in enumerate(items_level, start=1):
            nomor_nd = it.get("nomor_nd") or "-"
            tanggal = it.get("tanggal") or it.get("tanggal_diterima_ula") or "-"
            dari = it.get("dari") or "-"
            hal = (it.get("hal") or "-")[:80]
            posisi = it.get("posisi") or it.get("disposisi") or "-"
            link = it.get("link_berkas") or "-"
            status = it.get("status_pengiriman") or it.get("posisi") or "-"
            lines.append(
                f"| {idx} | {nomor_nd} | {tanggal} | {dari} | {hal} | {posisi} | {link} | {status} |"
            )
        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append("*Dihasilkan oleh `scripts/reports/generate_indeks_surat_masuk_eksternal.py`*")
    lines.append("*Output disimpan di `storage/reports/` sesuai kebijakan storage isolation.*")

    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generator indeks surat masuk eksternal hierarki peraturan"
    )
    parser.add_argument(
        "--tahun", type=int, default=2026, help="Tahun takwim (default: 2026)"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Tampilkan preview tanpa menulis berkas"
    )
    parser.add_argument(
        "--output", type=str, default=str(DEFAULT_OUTPUT), help="Path berkas output Markdown"
    )
    args = parser.parse_args()

    print(f"[INFO] Mengambil data surat masuk eksternal tahun {args.tahun}...")
    result = search_korespondensi_bangda(jenis="eksternal", tahun=args.tahun, limit=50)
    items = result.get("items", [])

    # Tambahkan level hierarki ke setiap item
    for it in items:
        it["_level"] = klasifikasi_hierarki(it.get("hal", ""), it.get("nomor_nd", ""))

    md = generate_markdown(items, args.tahun)

    if args.dry_run:
        print(md)
        return 0

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(md, encoding="utf-8")
    print(f"[OK] Berkas indeks ditulis ke: {output_path}")
    print(f"[INFO] Total surat: {len(items)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
