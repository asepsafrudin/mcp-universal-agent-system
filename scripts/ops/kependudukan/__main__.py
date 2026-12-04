"""CLI fondasi database kependudukan: init, status, verify."""

from __future__ import annotations

import argparse
import sys

from .db import JALUR_DB, inisialisasi, ringkasan, verifikasi


def _perintah_init(args: argparse.Namespace) -> int:
    hasil = inisialisasi(reset=getattr(args, "reset", False))
    status = "baru dibuat" if hasil.dibuat_baru else "sudah ada (skema diselaraskan)"
    print(f"Database : {hasil.jalur_db} ({status})")
    print(f"Skema    : v{hasil.versi_skema} — {hasil.jumlah_tabel} tabel, {hasil.jumlah_view} view")
    masalah = verifikasi()
    if masalah:
        print("Verifikasi: GAGAL")
        for baris in masalah:
            print(f"  - {baris}")
        return 1
    print("Verifikasi: OK (integrity_check, foreign_key_check, objek skema lengkap)")
    return 0


def _perintah_status(_: argparse.Namespace) -> int:
    if not JALUR_DB.exists():
        print(f"Database belum ada: {JALUR_DB}. Jalankan 'init' lebih dulu.")
        return 1
    print(f"Database: {JALUR_DB}")
    for nama, jumlah in ringkasan().items():
        print(f"  {nama:16s} {jumlah:6d} baris")
    return 0


def _perintah_verify(_: argparse.Namespace) -> int:
    masalah = verifikasi()
    if not masalah:
        print("Verifikasi: OK")
        return 0
    print("Verifikasi: GAGAL")
    for baris in masalah:
        print(f"  - {baris}")
    return 1


def _perintah_ekstrak(args: argparse.Namespace) -> int:
    from .tier0 import jalankan

    ringkasan = jalankan(dry_run=args.dry_run)
    label = "PRATINJAU" if args.dry_run else "EKSEKUSI"
    print(f"[{label}] dokumen terdaftar : {ringkasan.dokumen_terdaftar}")
    print(f"[{label}] diproses          : {ringkasan.diproses}")
    print(f"[{label}] selesai/sebagian  : {ringkasan.selesai}/{ringkasan.sebagian}")
    print(f"[{label}] gagal/tertunda    : {ringkasan.gagal}/{ringkasan.tertunda}")
    print(f"[{label}] anggota & KK      : {ringkasan.total_anggota} orang, {ringkasan.total_kk} KK")
    for baris in ringkasan.detail:
        print(f"  - {baris}")
    return 0 if ringkasan.gagal == 0 else 1


def _perintah_ocr(args: argparse.Namespace) -> int:
    from .tier2 import jalankan

    ringkasan = jalankan(dry_run=args.dry_run, batas=args.batas, mesin=args.mesin)
    label = "PRATINJAU" if args.dry_run else "EKSEKUSI"
    print(f"[{label}] dokumen terpilih     : {ringkasan.dokumen}")
    print(f"[{label}] halaman OCR/cache    : {ringkasan.halaman_baru}/{ringkasan.halaman_cache}")
    print(f"[{label}] selesai/sebagian/gagal: {ringkasan.selesai}/{ringkasan.sebagian}/{ringkasan.gagal}")
    print(f"[{label}] anggota & KK         : {ringkasan.anggota} orang, {ringkasan.nomor_kk} KK")
    print(f"[{label}] KTP terbaca          : {ringkasan.ktp}")
    for baris in ringkasan.detail:
        print(f"  - {baris}")
    return 0


def _perintah_konsolidasi(args: argparse.Namespace) -> int:
    from .konsolidasi import jalankan

    ringkasan = jalankan(dry_run=args.dry_run)
    label = "PRATINJAU" if args.dry_run else "EKSEKUSI"
    print(f"[{label}] kandidat KK            : {ringkasan.kandidat_kk}")
    print(f"[{label}] KK kanonik             : {ringkasan.kk_kanonik}")
    print(f"[{label}] anggota kanonik        : {ringkasan.anggota}")
    print(f"[{label}] KK duplikat/bermasalah : {ringkasan.kk_duplikat}/{ringkasan.kk_bermasalah}")
    print(f"[{label}] rumah tangga CSV       : {ringkasan.rumah_tangga_csv} (terhubung {ringkasan.csv_terhubung})")
    print(f"[{label}] KTP dan temuan         : {ringkasan.ktp}/{ringkasan.temuan}")
    for baris in ringkasan.detail:
        print(f"  - {baris}")
    return 0


def _perintah_ekspor(args: argparse.Namespace) -> int:
    from pathlib import Path

    from .ekspor import jalankan

    hasil = jalankan(Path(args.keluaran) if args.keluaran else None)
    print(f"Berkas    : {hasil.jalur}")
    print(f"Penduduk  : {hasil.penduduk} baris (kunci: nama)")
    print(f"KK/KTP    : {hasil.kk}/{hasil.ktp} baris")
    print(f"Temuan    : {hasil.temuan} baris")
    print(f"Nama ganda: {hasil.nama_duplikat}")
    return 0


def _perintah_vlm(args: argparse.Namespace) -> int:
    from .tier3 import jalankan

    ringkasan = jalankan(
        dry_run=args.dry_run,
        batas=args.batas,
        jeda_endpoint=False if args.biarkan else None,
        backend=args.backend,
        target=args.target,
    )
    label = "PRATINJAU" if args.dry_run else "EKSEKUSI"
    print(f"[{label}] backend/target : {args.backend}/{args.target}")
    print(f"[{label}] dokumen        : {ringkasan.dokumen}")
    print(f"[{label}] halaman VLM/cache: {ringkasan.halaman_baru}/{ringkasan.halaman_cache}")
    print(f"[{label}] anggota & KK    : {ringkasan.anggota} orang, {ringkasan.nomor_kk} KK")
    print(f"[{label}] gagal/selesai/sebagian: {ringkasan.gagal}/{ringkasan.selesai}/{ringkasan.sebagian}")
    for baris in ringkasan.detail:
        print(f"  - {baris}")
    return 0


def _perintah_doctr(args: argparse.Namespace) -> int:
    from .tier_doctr import jalankan

    ringkasan = jalankan(dry_run=args.dry_run, batas=args.batas)
    label = "PRATINJAU" if args.dry_run else "EKSEKUSI"
    print(f"[{label}] dokumen          : {ringkasan.dokumen}")
    print(f"[{label}] halaman docTR/cache: {ringkasan.halaman_baru}/{ringkasan.halaman_cache}")
    print(f"[{label}] anggota & KK      : {ringkasan.anggota} orang, {ringkasan.nomor_kk} KK")
    print(f"[{label}] gagal/selesai/sebagian: {ringkasan.gagal}/{ringkasan.selesai}/{ringkasan.sebagian}")
    for baris in ringkasan.detail:
        print(f"  - {baris}")
    return 0


def _perintah_mutu(_: argparse.Namespace) -> int:
    from . import mutu
    from .db import sambung

    koneksi = sambung()
    try:
        daftar = mutu.nilai_halaman(koneksi)
    finally:
        koneksi.close()
    hasil = mutu.tulis_laporan(daftar)
    rekap = hasil["rekap"]
    print(f"Halaman dinilai : {rekap['halaman']}")
    print(f"Anggota/NIK     : {rekap['anggota']}/{rekap['nik_valid']}")
    print(f"Status          : {rekap['status']}")
    print(f"Status lemah    : {len(rekap['lemah'])} halaman")
    print(f"Laporan         : {hasil['json']}")
    print(f"                  {hasil['markdown']}")
    return 0


def _perintah_teks(_: argparse.Namespace) -> int:
    from . import teks
    from .db import sambung

    koneksi = sambung()
    try:
        daftar = teks.audit(koneksi)
        total = sum(
            koneksi.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            for t in ("anggota", "kk", "ktp")
        )
    finally:
        koneksi.close()
    hasil = teks.tulis_laporan(daftar, total)
    rekap = hasil["rekap"]
    print(f"Rekaman diperiksa : {total}")
    print(f"Temuan            : {rekap['temuan']} ({rekap['per_tingkat']})")
    print(f"Bersih/catatan/perlu/rusak: {rekap['bersih']}/{rekap['catatan_sah']}/{rekap['perlu_tinjauan']}/{rekap['rusak']}")
    print("Field terbanyak   :", dict(list(rekap["per_field"].items())[:5]))
    print(f"Laporan           : {hasil['json']}")
    print(f"                    {hasil['markdown']}")
    return 0


def _perintah_ktp_scan(args: argparse.Namespace) -> int:
    from .ktp_scan import jalankan

    ringkasan = jalankan(dry_run=args.dry_run)
    label = "PRATINJAU" if args.dry_run else "EKSEKUSI"
    print(f"[{label}] dokumen KTP    : {ringkasan.dokumen}")
    print(f"[{label}] baru/cache      : {ringkasan.halaman_baru}/{ringkasan.halaman_cache}")
    print(f"[{label}] NIK terbaca     : {ringkasan.nik}")
    print(f"[{label}] selesai/sebagian/gagal: {ringkasan.selesai}/{ringkasan.sebagian}/{ringkasan.gagal}")
    for baris in ringkasan.detail:
        print(f"  - {baris}")
    return 0


def _perintah_harness(args: argparse.Namespace) -> int:
    from .harness import jalankan, muat_konfigurasi

    konfigurasi = muat_konfigurasi()
    profil = args.profil or konfigurasi.get("profil", "pemeliharaan")
    backend = args.backend or konfigurasi.get("backend", "gemini")
    lewati = [x.strip() for x in args.lewati.split(",")] if args.lewati else None
    hasil = jalankan(
        profil=profil, backend=backend, dari=args.dari, hingga=args.hingga,
        lewati=lewati, dry_run=args.dry_run,
    )
    label = "RENCANA" if args.dry_run else "EKSEKUSI"
    print(f"[{label}] profil={hasil.profil} backend={hasil.backend}")
    for tahap in hasil.tahap:
        ekor = f" ({tahap.durasi_detik:.1f} dtk)" if tahap.durasi_detik else ""
        print(f"  - {tahap.nama:14s} {tahap.status}{ekor}")
        if tahap.ringkasan:
            print(f"      {tahap.ringkasan}")
        if tahap.galat:
            print(f"      galat: {tahap.galat}")
    if hasil.gate_dijalankan:
        print("Gate dataset:")
        if not hasil.gate:
            print("  - OK: tidak ada temuan")
        for gate in hasil.gate:
            print(f"  - [{gate['tingkat']}] {gate['aturan']}: {gate['pesan']}")
    else:
        print("Gate dataset: tidak dijalankan")
    print(f"Status akhir: {'GAGAL' if hasil.gagal else 'OK'}")
    return 1 if hasil.gagal else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m scripts.ops.kependudukan",
        description="Fondasi database kependudukan (Fase 0).",
    )
    sub = parser.add_subparsers(dest="perintah")
    init = sub.add_parser("init", help="Buat/selaraskan skema dan verifikasi")
    init.add_argument("--reset", action="store_true", help="Hapus database lama lalu buat ulang")
    init.set_defaults(fungsi=_perintah_init)
    sub.add_parser("status", help="Tampilkan jumlah baris per tabel").set_defaults(fungsi=_perintah_status)
    sub.add_parser("verify", help="Periksa integritas dan kelengkapan skema").set_defaults(fungsi=_perintah_verify)
    ekstrak = sub.add_parser("ekstrak-tier0", help="Ekstraksi PDF text layer + CSV ke database")
    ekstrak.add_argument("--dry-run", action="store_true", help="Pratinjau tanpa menulis apa pun")
    ekstrak.set_defaults(fungsi=_perintah_ekstrak)
    ocr_cmd = sub.add_parser("ocr-scan", help="OCR lokal halaman scan KK dan foto KTP")
    ocr_cmd.add_argument("--dry-run", action="store_true", help="OCR tanpa menulis ke database")
    ocr_cmd.add_argument("--batas", type=int, default=None, help="Batas halaman baru per jalankan")
    ocr_cmd.add_argument("--mesin", choices=("easyocr", "tesseract"), default="easyocr")
    ocr_cmd.set_defaults(fungsi=_perintah_ocr)
    konsolidasi = sub.add_parser("konsolidasi", help="Bangun tabel kanonik KK/anggota/KTP + temuan")
    konsolidasi.add_argument("--dry-run", action="store_true", help="Hitung tanpa menulis")
    konsolidasi.set_defaults(fungsi=_perintah_konsolidasi)
    ekspor = sub.add_parser("ekspor", help="Ekspor registri kanonik ke XLSX")
    ekspor.add_argument("--keluaran", default=None, help="Path XLSX (default: storage/.../ekspor/kependudukan.xlsx)")
    ekspor.set_defaults(fungsi=_perintah_ekspor)
    vlm_cmd = sub.add_parser("vlm-scan", help="Ekstraksi halaman kosong via VLM RunPod")
    vlm_cmd.add_argument("--dry-run", action="store_true", help="Panggil VLM tanpa menulis ke database")
    vlm_cmd.add_argument("--batas", type=int, default=None, help="Batas halaman baru per jalankan")
    vlm_cmd.add_argument("--biarkan", action="store_true", help="Jangan jeda endpoint setelah selesai")
    vlm_cmd.add_argument("--backend", choices=("gemini", "runpod"), default="gemini")
    vlm_cmd.add_argument("--target", choices=("lemah", "header"), default="lemah")
    vlm_cmd.set_defaults(fungsi=_perintah_vlm)
    doctr_cmd = sub.add_parser("doctr-scan", help="Enrich halaman kosong via docTR lokal (word boxes)")
    doctr_cmd.add_argument("--dry-run", action="store_true", help="Panggil docTR tanpa menulis ke database")
    doctr_cmd.add_argument("--batas", type=int, default=None, help="Batas halaman baru per jalankan")
    doctr_cmd.set_defaults(fungsi=_perintah_doctr)
    sub.add_parser("mutu", help="Hitung mutu per halaman dan tulis laporan fidelity").set_defaults(fungsi=_perintah_mutu)
    sub.add_parser("teks-audit", help="Audit kualitas teks (karakter/format/kosakata)").set_defaults(fungsi=_perintah_teks)
    ktp_cmd = sub.add_parser("ktp-scan", help="Ekstraksi foto KTP via VLM Gemini")
    ktp_cmd.add_argument("--dry-run", action="store_true", help="Panggil VLM tanpa menulis ke database")
    ktp_cmd.set_defaults(fungsi=_perintah_ktp_scan)
    harness_cmd = sub.add_parser("harness", help="Jalankan pipeline lengkap (stage registry + gate)")
    harness_cmd.add_argument("--profil", choices=("cepat", "standar", "lengkap", "pemeliharaan", "audit"), default=None)
    harness_cmd.add_argument("--backend", choices=("gemini", "runpod"), default=None)
    harness_cmd.add_argument("--dari", default=None, help="Mulai dari tahap tertentu")
    harness_cmd.add_argument("--hingga", default=None, help="Berhenti setelah tahap tertentu")
    harness_cmd.add_argument("--lewati", default=None, help="Daftar tahap dipisah koma")
    harness_cmd.add_argument("--dry-run", action="store_true", help="Tampilkan rencana tanpa eksekusi")
    harness_cmd.set_defaults(fungsi=_perintah_harness)
    args = parser.parse_args(argv)
    if not getattr(args, "fungsi", None):
        args = parser.parse_args(["init"])
    return args.fungsi(args)


if __name__ == "__main__":
    sys.exit(main())
