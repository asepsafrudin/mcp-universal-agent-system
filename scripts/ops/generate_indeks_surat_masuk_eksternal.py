#!/usr/bin/env python3
"""Generator indeks surat masuk eksternal berbasis hierarki peraturan perundang-undangan.

Mengambil data dari salah satu atau kombinasi sumber berikut:
- PostgreSQL lokal (port 5433) via search_korespondensi_bangda
- Supabase Cloud via search_cloud_archive (PostgREST)

Lalu mengelompokkan setiap surat menurut level hierarki peraturan
(Undang-Undang, PP, Perpres, Permen, SE, SK, Lainnya).

Output: berkas Markdown di storage/reports/

Jalankan:
    python3 scripts/ops/generate_indeks_surat_masuk_eksternal.py --tahun 2026 --source pg
    python3 scripts/ops/generate_indeks_surat_masuk_eksternal.py --tahun 2026 --source supabase
    python3 scripts/ops/generate_indeks_surat_masuk_eksternal.py --tahun 2026 --source all --dry-run
"""

from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import re
import sys
from pathlib import Path
from typing import Any

# Tambahkan root workspace ke sys.path agar import modul servers.* bekerja.
MCP_ROOT = next(
    (p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()),
    Path(__file__).resolve().parents[2],
)
sys.path.insert(0, str(MCP_ROOT))

from servers.ula.tools.korespondensi_pg import search_korespondensi_bangda  # noqa: E402
from servers.ula.tools.supabase_client import search_cloud_archive  # noqa: E402

STORAGE = MCP_ROOT / "storage"
REPORT_DIR = STORAGE / "reports"
DEFAULT_OUTPUT_PG = REPORT_DIR / "indeks_surat_masuk_eksternal_2026.md"
DEFAULT_OUTPUT_SUPABASE = REPORT_DIR / "indeks_surat_masuk_eksternal_2026_supabase.md"
DEFAULT_OUTPUT_ALL = REPORT_DIR / "indeks_surat_masuk_eksternal_2026_all.md"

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

# Sinyal kode klasifikasi Supabase -> level hierarki (fallback jika pola teks tidak cocok)
KODE_KLASIFIKASI_TO_LEVEL: dict[str, int] = {
    "100.4": 1,  # Undang-Undang / Peraturan Pemerintah
    "100": 2,    # Peraturan Pemerintah
    "050": 4,    # Keputusan Menteri
    "060": 4,    # Keputusan Menteri
    "070": 4,    # Keputusan Menteri
}


def klasifikasi_hierarki(hal: str, nomor_surat: str, kode_klasifikasi: str | None = None) -> int:
    """Kembalikan level hierarki (1-7) berdasarkan pola teks dan kode klasifikasi."""
    teks = f"{hal or ''} {nomor_surat or ''}".upper()
    for level, pattern in PATTERN_LEVEL:
        if re.search(pattern, teks, re.IGNORECASE):
            return level
    # Fallback: gunakan kode klasifikasi Supabase sebagai sinyal tambahan
    if kode_klasifikasi:
        for prefix, level in KODE_KLASIFIKASI_TO_LEVEL.items():
            if str(kode_klasifikasi).strip().startswith(prefix):
                return level
    return 7


def level_to_nama(level: int) -> str:
    for lvl, nama in HIERARKI_LEVEL:
        if lvl == level:
            return nama
    return "Lainnya"


def normalize_supabase_item(item: dict[str, Any]) -> dict[str, Any]:
    """Map kolom Supabase ke skema output standar yang sama dengan PostgreSQL."""
    return {
        "nomor_nd": item.get("no_surat") or item.get("no_agenda") or "-",
        "tanggal": item.get("tgl_surat") or item.get("diterima_tgl") or item.get("updated_at") or "-",
        "dari": item.get("surat_dari") or "-",
        "hal": item.get("hal") or "-",
        "posisi": item.get("diteruskan_kepada") or "-",
        "disposisi": item.get("arahaan_lanjut") or "-",
        "link_berkas": item.get("gdrive_url") or "-",
        "status_pengiriman": item.get("sifat_pekerjaan") or "-",
        "_source": "supabase",
        "_kode_klasifikasi": item.get("kode_klasifikasi") or None,
        "_stream": item.get("stream") or None,
    }


def normalize_pg_item(item: dict[str, Any]) -> dict[str, Any]:
    """Normalisasi item PostgreSQL ke skema output standar."""
    item = dict(item)
    item["_source"] = "pg"
    item["_kode_klasifikasi"] = None
    item["_stream"] = None
    return item


def dedupe_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Hapus duplikasi berdasarkan nomor_surat (no_surat / nomor_nd)."""
    seen: set[str] = set()
    result: list[dict[str, Any]] = []
    for it in items:
        key = str(it.get("nomor_nd") or it.get("no_surat") or "").strip()
        if not key or key in seen:
            continue
        seen.add(key)
        result.append(it)
    return result


def generate_markdown(items: list[dict], tahun: int, source: str) -> str:
    """Render daftar surat menjadi Markdown terstruktur per level hierarki."""
    lines: list[str] = []
    tanggal_cetak = dt.datetime.now().strftime("%d %B %Y")

    source_label = {
        "pg": "PostgreSQL Lokal (:5433)",
        "supabase": "Supabase Cloud",
        "all": "Gabungan (PG + Supabase)",
    }.get(source, source)

    lines.append(f"# Indeks Surat Masuk Eksternal — Hierarki Peraturan dan Kebijakan {tahun}")
    lines.append("")
    lines.append(f"Tanggal cetak: {tanggal_cetak}")
    lines.append(f"Sumber data: {source_label}")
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
            "| No. | Nomor Surat | Tanggal | Pengirim | Perihal | Posisi / Disposisi | Link Berkas | Status | Sumber |"
        )
        lines.append("|-----|-------------|---------|----------|---------|--------------------|-------------|--------|--------|")
        for idx, it in enumerate(items_level, start=1):
            nomor_nd = it.get("nomor_nd") or "-"
            tanggal = it.get("tanggal") or "-"
            dari = it.get("dari") or "-"
            hal = (it.get("hal") or "-")[:80]
            posisi = it.get("posisi") or it.get("disposisi") or "-"
            link = it.get("link_berkas") or "-"
            status = it.get("status_pengiriman") or it.get("posisi") or "-"
            src = it.get("_source") or "-"
            lines.append(
                f"| {idx} | {nomor_nd} | {tanggal} | {dari} | {hal} | {posisi} | {link} | {status} | {src} |"
            )
        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append("*Dihasilkan oleh `scripts/ops/generate_indeks_surat_masuk_eksternal.py`*")
    lines.append(f"*Sumber: {source_label} | Output disimpan di `storage/reports/` sesuai kebijakan storage isolation.*")

    return "\n".join(lines)


async def fetch_supabase_items(tahun: int, limit: int) -> list[dict[str, Any]]:
    """Ambil data surat masuk eksternal dari Supabase Cloud."""
    result = await search_cloud_archive(tahun=tahun, limit=limit)
    if not result.get("success"):
        print(f"[WARN] Supabase gagal: {result.get('error', 'unknown error')}")
        return []
    items = result.get("items", [])
    return [normalize_supabase_item(it) for it in items]


def fetch_pg_items(tahun: int, limit: int) -> list[dict[str, Any]]:
    """Ambil data surat masuk eksternal dari PostgreSQL lokal."""
    result = search_korespondensi_bangda(jenis="eksternal", tahun=tahun, limit=limit)
    items = result.get("items", [])
    return [normalize_pg_item(it) for it in items]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generator indeks surat masuk eksternal hierarki peraturan"
    )
    parser.add_argument(
        "--tahun", type=int, default=2026, help="Tahun takwim (default: 2026)"
    )
    parser.add_argument(
        "--source",
        type=str,
        choices=["pg", "supabase", "all"],
        default="pg",
        help="Sumber data: pg (PostgreSQL lokal), supabase (Supabase Cloud), all (keduanya)",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Tampilkan preview tanpa menulis berkas"
    )
    parser.add_argument(
        "--output", type=str, default="", help="Path berkas output Markdown (opsional)"
    )
    parser.add_argument(
        "--limit", type=int, default=50, help="Batas jumlah data per sumber (default: 50)"
    )
    args = parser.parse_args()

    safe_limit = max(1, min(args.limit, 200))

    # Kumpulkan item dari sumber yang dipilih
    items: list[dict[str, Any]] = []

    if args.source in ("pg", "all"):
        print(f"[INFO] Mengambil data dari PostgreSQL lokal (tahun {args.tahun})...")
        pg_items = fetch_pg_items(args.tahun, safe_limit)
        items.extend(pg_items)
        print(f"[INFO] PostgreSQL: {len(pg_items)} surat")

    if args.source in ("supabase", "all"):
        print(f"[INFO] Mengambil data dari Supabase Cloud (tahun {args.tahun})...")
        sb_items = asyncio.run(fetch_supabase_items(args.tahun, safe_limit))
        items.extend(sb_items)
        print(f"[INFO] Supabase: {len(sb_items)} surat")

    # Deduplikasi jika sumber gabungan
    if args.source == "all":
        before = len(items)
        items = dedupe_items(items)
        print(f"[INFO] Setelah deduplikasi: {len(items)} surat (dari {before})")

    # Tambahkan level hierarki ke setiap item
    for it in items:
        it["_level"] = klasifikasi_hierarki(
            it.get("hal", ""),
            it.get("nomor_nd", ""),
            it.get("_kode_klasifikasi"),
        )

    md = generate_markdown(items, args.tahun, args.source)

    if args.dry_run:
        print(md)
        return 0

    # Tentukan path output
    if args.output:
        output_path = Path(args.output)
    else:
        default_map = {
            "pg": DEFAULT_OUTPUT_PG,
            "supabase": DEFAULT_OUTPUT_SUPABASE,
            "all": DEFAULT_OUTPUT_ALL,
        }
        output_path = default_map[args.source]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(md, encoding="utf-8")
    print(f"[OK] Berkas indeks ditulis ke: {output_path}")
    print(f"[INFO] Total surat: {len(items)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
