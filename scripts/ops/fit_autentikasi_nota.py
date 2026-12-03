#!/usr/bin/env python3
"""Jaga blok autentikasi tetap satu halaman bersama paragraf penutup.

Aturan: paragraf penutup tidak boleh terpisah halaman dari blok tanda tangan,
dan blok tanda tangan tidak boleh terpecah antarhalaman. Bila hasil render
melanggar, margin bawah digeser bertahap dalam rentang **1,5-2,5 cm** sampai
keduanya berada pada halaman terakhir yang sama. Margin atas, kiri, dan kanan
tidak diubah; jumlah halaman tidak boleh bertambah.

Pemakaian CLI::

    .venv/bin/python scripts/ops/fit_autentikasi_nota.py NASKAH.docx
    .venv/bin/python scripts/ops/fit_autentikasi_nota.py NASKAH.docx --json
    .venv/bin/python scripts/ops/fit_autentikasi_nota.py NASKAH.docx --max 2.5 --out lain.docx

Sebagai pustaka::

    from fit_autentikasi_nota import fit
    hasil = fit("ND.docx")   # mengubah margin bawah bila perlu
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import docx
from docx.shared import Cm

BATAS_MIN_CM = 1.5
BATAS_MAX_CM = 2.5
MARGIN_BAKU_CM = 2.5
LANGKAH_CM = 0.1
TOLERANSI_CM = 0.05

POLA_PENUTUP = re.compile(r"^demikian\b", re.I)
POLA_NIP = re.compile(r"\bNIP\b\s*\d")


@dataclass
class Status:
    """Posisi halaman elemen kunci pada satu render."""

    penutup: int | None
    ttd_awal: int | None
    ttd_akhir: int | None
    jumlah_halaman: int

    @property
    def lengkap(self) -> bool:
        return None not in (self.penutup, self.ttd_awal, self.ttd_akhir)

    @property
    def ok(self) -> bool:
        """Penutup dan seluruh blok tanda tangan di halaman terakhir yang sama."""
        return self.lengkap and self.penutup == self.ttd_awal == self.ttd_akhir == self.jumlah_halaman

    @property
    def penutup_terpisah(self) -> bool:
        return self.lengkap and self.penutup != self.ttd_awal

    @property
    def ttd_terpecah(self) -> bool:
        return self.lengkap and self.ttd_awal != self.ttd_akhir

    @property
    def ttd_bukan_halaman_akhir(self) -> bool:
        return self.lengkap and self.ttd_akhir != self.jumlah_halaman

    def ringkas(self) -> str:
        if not self.lengkap:
            return "kunci tidak ditemukan pada PDF"
        if self.ok:
            return f"OK: penutup + autentikasi pada halaman {self.jumlah_halaman}"
        bagian = []
        if self.penutup_terpisah:
            bagian.append(f"penutup di hlm {self.penutup}, autentikasi di hlm {self.ttd_awal}")
        if self.ttd_terpecah:
            bagian.append(f"blok autentikasi terpecah hlm {self.ttd_awal}-{self.ttd_akhir}")
        if self.ttd_bukan_halaman_akhir:
            bagian.append(f"autentikasi berakhir di hlm {self.ttd_akhir} dari {self.jumlah_halaman}")
        return "; ".join(bagian) or "tidak sesuai"


def _normal(teks: str) -> str:
    return re.sub(r"\s+", " ", teks).lower().strip()


def halaman_kunci(halaman_teks: list[str], kunci: str, mulai: int = 1) -> int | None:
    """Nomor halaman (1-based) pertama yang memuat kunci; toleran pemenggalan baris."""
    target = _normal(kunci)
    if not target:
        return None
    for i, teks in enumerate(halaman_teks, start=1):
        if i < mulai:
            continue
        if target in _normal(teks):
            return i
    return None


def klasifikasi(halaman_teks: list[str], kunci: dict) -> Status:
    penutup = halaman_kunci(halaman_teks, kunci["penutup"])
    mulai = penutup or 1
    return Status(
        penutup=penutup,
        ttd_awal=halaman_kunci(halaman_teks, kunci["ttd_awal"], mulai=mulai),
        ttd_akhir=halaman_kunci(halaman_teks, kunci["ttd_akhir"], mulai=mulai),
        jumlah_halaman=len(halaman_teks),
    )


def kunci_dari_docx(jalur: Path) -> dict:
    """Turunkan kunci pencarian dari struktur naskah (penutup + blok tanda tangan)."""
    dokumen = docx.Document(str(jalur))
    isi = [p.text.strip() for p in dokumen.paragraphs if p.text.strip()]
    if not isi or not POLA_NIP.search(isi[-1]):
        raise SystemExit("ABORT: baris NIP pada blok tanda tangan tidak ditemukan")
    idx_penutup = max((i for i, t in enumerate(isi) if POLA_PENUTUP.match(t)), default=None)
    if idx_penutup is None or idx_penutup + 1 >= len(isi):
        raise SystemExit("ABORT: paragraf penutup ('Demikian ...') tidak ditemukan")
    return {
        "penutup": isi[idx_penutup][:60],
        "ttd_awal": isi[idx_penutup + 1][:60],
        "ttd_akhir": isi[-1][:40],
    }


# --------------------------------------------------------------- margin

def baca_margin_cm(jalur: Path) -> float:
    return docx.Document(str(jalur)).sections[0].bottom_margin.cm


def tulis_margin_cm(jalur: Path, nilai: float, tujuan: Path | None = None) -> None:
    dokumen = docx.Document(str(jalur))
    for seksi in dokumen.sections:
        seksi.bottom_margin = Cm(nilai)
    dokumen.save(str(tujuan or jalur))


# --------------------------------------------------------------- render

def render_pdf(docx_path: Path, kerja: Path) -> Path:
    biner = shutil.which("soffice") or shutil.which("libreoffice")
    if not biner:
        raise SystemExit("ABORT: soffice/libreoffice tidak tersedia untuk mengukur paginasi")
    # Profil terisolasi per render: aman ketika beberapa harness berjalan paralel.
    profil = (kerja / "lo-profil").resolve()
    proses = subprocess.run(
        [biner, f"-env:UserInstallation={profil.as_uri()}", "--headless",
         "--convert-to", "pdf", "--outdir", str(kerja), str(docx_path)],
        capture_output=True, timeout=180,
    )
    pdf = kerja / (docx_path.stem + ".pdf")
    if proses.returncode != 0 or not pdf.is_file():
        pesan = proses.stderr.decode("utf-8", "replace").strip()[:300]
        raise SystemExit(f"ABORT: konversi PDF gagal (exit {proses.returncode}): {pesan}")
    return pdf


def teks_per_halaman(pdf_path) -> list[str]:
    proses = subprocess.run(["pdftotext", "-layout", str(pdf_path), "-"],
                            check=True, capture_output=True, timeout=120)
    halaman = proses.stdout.decode("utf-8", "replace").split("\f")
    if len(halaman) > 1 and not halaman[-1].strip():
        halaman.pop()
    return halaman


def kandidat_margin(margin_min: float, margin_max: float, langkah: float,
                    sekarang: float) -> list[float]:
    """Nilai margin kandidat, diurutkan dari yang paling dekat dengan nilai sekarang.

    Dengan baku 2,5 cm (batas atas), urutan efektifnya menurun: 2,4 · 2,3 · … · 1,5.
    Dengan baku 1,5 cm (batas bawah), urutannya menaik: 1,6 · 1,7 · … · 2,5.
    """
    nilai, v = [], margin_min
    while v <= margin_max + 1e-9:
        if abs(v - sekarang) > TOLERANSI_CM:
            nilai.append(round(v, 2))
        v += langkah
    nilai.sort(key=lambda x: (round(abs(x - sekarang), 2), x))
    return nilai


def fit(naskah, *, out=None, margin_min: float = BATAS_MIN_CM, margin_max: float = BATAS_MAX_CM,
        langkah: float = LANGKAH_CM, kunci: dict | None = None, renderer=None, pengukur=None,
        verbose: bool = True) -> dict:
    """Pastikan penutup + autentikasi satu halaman dengan menggeser margin bawah.

    ``renderer(docx_path, kerja) -> pdf_path`` dan ``pengukur(pdf_path) -> [teks halaman]``
    dapat diinjeksi untuk pengujian tanpa LibreOffice.
    """
    naskah = Path(naskah)
    kunci = kunci or kunci_dari_docx(naskah)
    render = renderer or render_pdf
    ukur = pengukur or teks_per_halaman
    margin_awal = baca_margin_cm(naskah)

    hasil = {
        "berkas": str(naskah),
        "kunci": kunci,
        "margin_awal_cm": round(margin_awal, 2),
        "margin_terpilih_cm": round(margin_awal, 2),
        "diubah": False,
        "ok": False,
        "status_awal": None,
        "percobaan": [],
    }

    with tempfile.TemporaryDirectory(prefix="fit-autentikasi-") as tmp:
        kerja = Path(tmp)
        awal = kerja / "awal.docx"
        shutil.copyfile(naskah, awal)
        status_awal = klasifikasi(ukur(render(awal, kerja)), kunci)
        hasil["status_awal"] = status_awal.ringkas()
        if verbose:
            print(f"  margin bawah {margin_awal:.2f} cm -> {status_awal.ringkas()}")
        if status_awal.ok:
            hasil["ok"] = True
            return hasil

        terpilih = None
        for i, nilai in enumerate(kandidat_margin(margin_min, margin_max, langkah, margin_awal)):
            calon = kerja / f"calon-{i}.docx"
            tulis_margin_cm(naskah, nilai, calon)
            status = klasifikasi(ukur(render(calon, kerja)), kunci)
            hasil["percobaan"].append({"margin_cm": nilai, "status": status.ringkas(),
                                       "ok": status.ok, "halaman": status.jumlah_halaman})
            if verbose:
                tanda = "cocok" if status.ok else "tolak"
                print(f"  margin bawah {nilai:.2f} cm -> {tanda}: {status.ringkas()}")
            if status.ok and status.jumlah_halaman <= status_awal.jumlah_halaman:
                terpilih = nilai
                break

    if terpilih is None:
        if verbose:
            print("  TIDAK ADA margin dalam rentang yang memenuhi; naskah tidak diubah")
        return hasil

    tujuan = Path(out) if out else naskah
    tulis_margin_cm(naskah, terpilih, tujuan)
    hasil.update({"ok": True, "diubah": True, "margin_terpilih_cm": round(terpilih, 2)})
    if verbose:
        print(f"  margin bawah disetel ke {terpilih:.2f} cm -> {tujuan}")
    return hasil


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Setel margin bawah agar penutup + autentikasi satu halaman.")
    p.add_argument("naskah", type=Path, help="berkas .docx")
    p.add_argument("--out", type=Path, default=None, help="keluaran (bawaan: ubah di tempat)")
    p.add_argument("--min", dest="margin_min", type=float, default=BATAS_MIN_CM)
    p.add_argument("--max", dest="margin_max", type=float, default=BATAS_MAX_CM)
    p.add_argument("--langkah", type=float, default=LANGKAH_CM)
    p.add_argument("--json", action="store_true", help="keluaran JSON")
    args = p.parse_args(argv)

    if not args.naskah.is_file():
        print(f"GAGAL: berkas tidak ditemukan: {args.naskah}", file=sys.stderr)
        return 2
    hasil = fit(args.naskah, out=args.out, margin_min=args.margin_min,
                margin_max=args.margin_max, langkah=args.langkah, verbose=not args.json)
    if args.json:
        print(json.dumps(hasil, ensure_ascii=False, indent=2))
    return 0 if hasil["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
