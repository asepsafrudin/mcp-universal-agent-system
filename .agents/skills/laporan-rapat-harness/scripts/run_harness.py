#!/usr/bin/env python3
"""Runner harness laporan rapat: ekstraksi → Nota Dinas → validasi → brief → serah.

Laporan WhatsApp opsional: `--whatsapp-spec` menyusun pesan, `--wa-to` mempratinjau,
dan `--wa-send` mengirim hanya bila disebut eksplisit.

Contoh:
  .venv/bin/python scripts/run_harness.py \
    --folder "/mnt/c/.../folder-bahan" \
    --spec storage/tmp/rapat-x/spesifikasi.json \
    --brief storage/reports/laporan-rapat/rapat-x/brief.html \
    --out storage/reports/laporan-rapat/rapat-x \
    --dest "/mnt/c/.../folder-tujuan" \
    --whatsapp-spec storage/tmp/rapat-x/whatsapp.json --wa-to 08xxxxxxxxxx
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def step(title: str, cmd: list[str]) -> None:
    print(f"\n▶ {title}", flush=True)
    print("  " + " ".join(cmd), flush=True)
    result = subprocess.run(cmd, text=True)
    if result.returncode != 0:
        raise SystemExit(f"❌ gagal pada langkah: {title}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--folder", help="Folder bahan rapat (untuk ekstraksi)")
    ap.add_argument("--extract-out", help="Folder keluaran ekstraksi")
    ap.add_argument("--skip-extract", action="store_true")
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out", required=True, help="Folder keluaran laporan")
    ap.add_argument("--template")
    ap.add_argument("--no-pdf", action="store_true")
    ap.add_argument("--brief", help="Berkas brief HTML untuk diuji render")
    ap.add_argument("--screenshots", help="Folder tangkapan layar render")
    ap.add_argument("--whatsapp-spec", help="Spesifikasi JSON laporan WhatsApp")
    ap.add_argument("--wa-caption", help="Berkas teks WhatsApp yang sudah disusun")
    ap.add_argument("--wa-to", help="JID/nomor tujuan WhatsApp")
    ap.add_argument("--wa-send", action="store_true", help="Benar-benar mengirim WhatsApp")
    ap.add_argument("--wa-document", help="Lampiran PDF (bawaan: PDF laporan)")
    ap.add_argument(
        "--allow-warnings",
        action="store_true",
        help="Izinkan kirim WhatsApp meski ada peringatan pesan",
    )
    ap.add_argument("--dest", help="Folder serah-terima")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    out = Path(args.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    docx = out / "laporan-rapat.docx"

    if args.folder and not args.skip_extract:
        ekstrak = Path(args.extract_out).expanduser() if args.extract_out else out / "ekstraksi"
        step("Ekstraksi bahan", [sys.executable, str(HERE / "extract_sources.py"),
                                 args.folder, "--out", str(ekstrak)])

    cmd = [sys.executable, str(HERE / "build_nota_dinas.py"),
           "--spec", args.spec, "--out", str(docx)]
    if args.template:
        cmd += ["--template", args.template]
    if not args.no_pdf:
        cmd.append("--pdf")
    step("Bangun Nota Dinas", cmd)

    val = [sys.executable, str(HERE / "validate_nota_dinas.py"), "--docx", str(docx)]
    if not args.no_pdf:
        val += ["--pdf", str(docx.with_suffix(".pdf"))]
    step("Validasi Nota Dinas", val)

    whatsapp_txt = None
    if args.whatsapp_spec:
        whatsapp_txt = out / "whatsapp.txt"
        step("Susun laporan WhatsApp", [
            sys.executable, str(HERE / "build_whatsapp_report.py"),
            "--spec", args.whatsapp_spec, "--out", str(whatsapp_txt),
        ])
    elif args.wa_caption:
        whatsapp_txt = Path(args.wa_caption).expanduser()
        if not whatsapp_txt.is_file():
            raise SystemExit(f"❌ Berkas caption WhatsApp tidak ditemukan: {whatsapp_txt}")

    if args.brief:
        render = [sys.executable, str(HERE / "render_check.py"), args.brief]
        if args.screenshots:
            render += ["--screenshots", args.screenshots]
        step("Uji render brief", render)

    if args.dest:
        files = [str(docx)]
        if not args.no_pdf:
            files.append(str(docx.with_suffix(".pdf")))
        if args.brief:
            files.append(args.brief)
        deliver = [sys.executable, str(HERE / "deliver.py"), "--dest", args.dest]
        for f in files:
            deliver += ["--src", f]
        if args.force:
            deliver.append("--force")
        step("Serah-terima", deliver)

    if args.wa_send and not args.wa_to:
        raise SystemExit("❌ --wa-send memerlukan --wa-to")
    if args.wa_to:
        if not whatsapp_txt:
            raise SystemExit("❌ --wa-to memerlukan --whatsapp-spec atau --wa-caption")
        lampiran = (
            Path(args.wa_document).expanduser() if args.wa_document else docx.with_suffix(".pdf")
        )
        if not lampiran.is_file():
            raise SystemExit(
                f"❌ Lampiran WhatsApp tidak ditemukan: {lampiran} (gunakan --wa-document)"
            )
        wa = [
            sys.executable, str(HERE / "send_whatsapp.py"),
            "--to", args.wa_to,
            "--caption-file", str(whatsapp_txt),
            "--document", str(lampiran),
        ]
        if args.wa_send:
            wa.append("--send")
        if args.allow_warnings:
            wa.append("--allow-warnings")
        step("Kirim laporan WhatsApp" if args.wa_send else "Pratinjau laporan WhatsApp", wa)

    print("\n✅ Harness selesai tanpa kegagalan.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
