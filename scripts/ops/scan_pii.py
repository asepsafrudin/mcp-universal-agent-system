#!/usr/bin/env python3
"""Gerbang pertumbuhan PII pada berkas ter-track (TASK-350, mode privat).

Latar: audit 2026-12-08 menemukan PII yang sudah ada di riwayat repositori
(407 nomor HP, 482 NIP, 283 email, 59 berkas JID WhatsApp). Membersihkan seluruh
riwayat adalah proyek tersendiri; yang **bisa** ditegakkan sekarang adalah
**mencegah penambahan PII baru**.

Mekanisme (baseline-aware, fail-closed):
- `config/pii-baseline.json` mencatat jumlah temuan **per berkas** saat baseline
  dibuat. Angka itu adalah "utang lama" yang diakui, bukan izin menambah.
- Gerbang GAGAL bila:
    * ada berkas yang **tidak** ada di baseline tetapi mengandung PII, atau
    * jumlah temuan sebuah berkas **melebihi** baseline-nya.
- Berkas baseline yang sudah hilang hanya menghasilkan WARN (bukan kegagalan).

Kode keluar: 0 bersih · 1 pelanggaran · 2 galat/argumen.

Usage:
    python3 scripts/ops/scan_pii.py                 # gerbang (default)
    python3 scripts/ops/scan_pii.py --json
    python3 scripts/ops/scan_pii.py --write-baseline            # DRY-RUN
    python3 scripts/ops/scan_pii.py --write-baseline --confirm  # tulis baseline
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / "config" / "pii-baseline.json"

BERSIH = "bersih"
PELANGGARAN = "pelanggaran"
GALAT = "galat"
_KODE_EXIT = {BERSIH: 0, PELANGGARAN: 1, GALAT: 2}

POLA: dict[str, str] = {
    # Pola ERE (POSIX) — `git grep -E` tidak mendukung `\b`.
    "phone": r"([+]?62|0)8[0-9]{7,12}",
    "nip": r"(^|[^0-9])(19|20)[0-9]{16}([^0-9]|$)",
    "email": r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
    "jid": r"[0-9]{8,}@(s[.]whatsapp[.]net|lid|c[.]us)",
}


def hitung_pola(pola: str) -> dict[str, int]:
    """Hitung kemunculan pola per berkas ter-track (memakai `git grep -c`)."""
    hasil = subprocess.run(
        ["git", "grep", "-I", "-c", "-E", pola],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if hasil.returncode not in (0, 1):  # 1 = tidak ada kecocokan (bukan galat)
        raise RuntimeError(f"git grep gagal: {hasil.stderr.strip()}")
    keluaran: dict[str, int] = {}
    for baris in hasil.stdout.splitlines():
        if ":" not in baris:
            continue
        jalur, _, angka = baris.rpartition(":")
        try:
            jumlah = int(angka)
        except ValueError:
            continue
        if jumlah > 0:
            keluaran[jalur] = jumlah
    return keluaran


def pindai() -> dict[str, dict[str, int]]:
    """Pindai seluruh berkas ter-track; {path: {pola: jumlah}}."""
    per_berkas: dict[str, dict[str, int]] = {}
    for nama, pola in POLA.items():
        for jalur, jumlah in hitung_pola(pola).items():
            per_berkas.setdefault(jalur, {})[nama] = jumlah
    return per_berkas


def total(per_berkas: dict[str, dict[str, int]]) -> dict[str, int]:
    jumlah: dict[str, int] = {nama: 0 for nama in POLA}
    for nilai in per_berkas.values():
        for nama, angka in nilai.items():
            jumlah[nama] = jumlah.get(nama, 0) + angka
    return jumlah


def bandingkan(
    baseline: dict[str, dict[str, int]], sekarang: dict[str, dict[str, int]]
) -> tuple[list[str], list[str]]:
    """Kembalikan (pelanggaran, peringatan) secara fail-closed."""
    pelanggaran: list[str] = []
    peringatan: list[str] = []

    for jalur in sorted(sekarang):
        baru = sekarang[jalur]
        lama = baseline.get(jalur)
        if lama is None:
            rinci = ", ".join(f"{k}={v}" for k, v in sorted(baru.items()))
            pelanggaran.append(f"berkas baru mengandung PII (tidak ada di baseline): {jalur} [{rinci}]")
            continue
        for nama, angka in sorted(baru.items()):
            batas = lama.get(nama, 0)
            if angka > batas:
                pelanggaran.append(f"{jalur}: {nama} naik {batas} → {angka}")

    for jalur in sorted(baseline):
        if jalur not in sekarang:
            peringatan.append(f"berkas baseline tidak lagi terdeteksi: {jalur}")

    return pelanggaran, peringatan


def muat_baseline(path: Path = BASELINE) -> dict[str, dict[str, int]]:
    """Baca baseline; berkas tidak ada diperlakukan sebagai baseline kosong."""
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {k: {p: int(v) for p, v in nilai.items()} for k, nilai in (data.get("files") or {}).items()}


def bangun_baseline(per_berkas: dict[str, dict[str, int]]) -> dict[str, object]:
    """Susun dokumen baseline baru (hanya jumlah, bukan isi PII-nya)."""
    return {
        "schema_version": 1,
        "catatan": (
            "Baseline utang PII historis. Gerbang scan_pii.py GAGAL bila ada berkas "
            "baru mengandung PII atau jumlah temuan melebihi angka di sini. "
            "Jangan memperbarui baseline untuk meloloskan PII baru — anonimkan dulu."
        ),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "pola": POLA,
        "totals": total(per_berkas),
        "files": {k: per_berkas[k] for k in sorted(per_berkas)},
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Gerbang pertumbuhan PII (baseline-aware).")
    parser.add_argument("--json", action="store_true", help="Keluarkan hasil sebagai JSON")
    parser.add_argument("--baseline", type=Path, default=BASELINE)
    parser.add_argument("--write-baseline", action="store_true", help="Perbarui baseline (perlu --confirm)")
    parser.add_argument("--confirm", action="store_true", help="Benar-benar menulis baseline")
    args = parser.parse_args(argv)

    try:
        sekarang = pindai()
    except RuntimeError as exc:
        print(f"[pii] ERROR: {exc}", file=sys.stderr)
        return _KODE_EXIT[GALAT]

    if args.write_baseline:
        dokumen = json.dumps(bangun_baseline(sekarang), ensure_ascii=False, indent=2) + "\n"
        if not args.confirm:
            print("[pii] DRY-RUN — baseline TIDAK ditulis. Ringkasan yang akan disimpan:")
            print(json.dumps({"totals": total(sekarang), "files": len(sekarang)}, indent=2))
            return _KODE_EXIT[BERSIH]
        args.baseline.write_text(dokumen, encoding="utf-8")
        jumlah = total(sekarang)
        print(f"[pii] Baseline ditulis: {args.baseline} ({len(sekarang)} berkas, {jumlah})")
        return _KODE_EXIT[BERSIH]

    baseline = muat_baseline(args.baseline)
    pelanggaran, peringatan = bandingkan(baseline, sekarang)
    status = PELANGGARAN if pelanggaran else BERSIH

    if args.json:
        print(
            json.dumps(
                {
                    "status": status,
                    "totals_sekarang": total(sekarang),
                    "berkas_terpindai": len(sekarang),
                    "pelanggaran": pelanggaran,
                    "peringatan": peringatan,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        jumlah = total(sekarang)
        print(
            f"[pii] {len(sekarang)} berkas mengandung PII · "
            f"phone={jumlah.get('phone', 0)} nip={jumlah.get('nip', 0)} "
            f"email={jumlah.get('email', 0)} jid={jumlah.get('jid', 0)}"
        )
        for baris in peringatan[:5]:
            print(f"  WARN  {baris}")
        for baris in pelanggaran[:20]:
            print(f"  GAGAL {baris}")
        if len(pelanggaran) > 20:
            print(f"  ... dan {len(pelanggaran) - 20} pelanggaran lain")
        print(f"[pii] HASIL: {status.upper()} (exit {_KODE_EXIT[status]})")

    return _KODE_EXIT[status]


if __name__ == "__main__":
    raise SystemExit(main())
