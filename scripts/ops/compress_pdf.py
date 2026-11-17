#!/usr/bin/env python3
"""
Utilitas CLI Operasional: Kompresi & Reduksi Ukuran Berkas PDF
Bagian dari Pustaka Bersama MCP Unified Hub (shared.office)
"""
import argparse
import sys
from pathlib import Path

# Memastikan workspace root berada di sys.path
WORKSPACE_ROOT = Path(__file__).resolve().parent.parent.parent
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))

from shared.office import compress_pdf  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Kompresi berkas PDF dengan optimasi struktural & adaptif (PyMuPDF / shared.office)",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("file_path", help="Jalur berkas PDF yang akan dikompresi")
    parser.add_argument("-o", "--output", dest="output_path", default=None, help="Jalur berkas PDF keluaran (opsional)")
    parser.add_argument("--max-mb", dest="max_size_mb", type=float, default=None, help="Target batas maksimal ukuran berkas dalam MB (misal: 5.0 atau 2.0)")
    parser.add_argument("--mode", choices=["auto", "lossless", "balanced", "aggressive"], default="auto", help="Mode kompresi")
    parser.add_argument("--quality", type=int, default=40, help="Kualitas JPEG raster (10-100) untuk mode manual")
    parser.add_argument("--scale", type=float, default=0.70, help="Faktor skala dimensi gambar (0.3-1.0) untuk mode manual")
    parser.add_argument("--no-gray", dest="grayscale", action="store_false", default=True, help="Jangan ubah gambar raster menjadi grayscale (pertahankan warna)")

    args = parser.parse_args()

    print(f"[*] Memproses berkas: {args.file_path}")
    if args.max_size_mb:
        print(f"[*] Target batas ukuran: <= {args.max_size_mb} MB (mode: {args.mode})")
    else:
        print(f"[*] Mode kompresi: {args.mode}")

    result = compress_pdf(
        file_path=args.file_path,
        output_path=args.output_path,
        max_size_mb=args.max_size_mb,
        mode=args.mode,
        quality=args.quality,
        scale=args.scale,
        grayscale=args.grayscale,
    )

    if not result.get("success"):
        print(f"[ERROR] Kompresi gagal: {result.get('error')}", file=sys.stderr)
        return 1

    print("\n[+] Kompresi Berhasil!")
    print(f"    - Berkas Sumber : {result['input_path']}")
    print(f"    - Berkas Hasil  : {result['output_path']}")
    print(f"    - Ukuran Awal   : {result['original_size_mb']} MB ({result['original_size_bytes']:,} bytes)")
    print(f"    - Ukuran Akhir  : {result['compressed_size_mb']} MB ({result['compressed_size_bytes']:,} bytes)")
    print(f"    - Penghematan   : {result['reduction_ratio_percent']}%")
    print(f"    - Total Halaman : {result['pages']} halaman")
    print(f"    - Gbr Dioptimasi: {result['images_optimized']} objek")
    print(f"    - Profil Dipakai: {result['mode_used']}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
