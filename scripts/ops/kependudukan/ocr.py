"""OCR lokal untuk halaman scan KK dan foto KTP.

Mesin utama easyocr (CPU, 150 dpi, mag_ratio 1.0) karena docTR pada mesin ini
memakan >7 GiB memori untuk satu halaman 300 dpi dan menjatuhkan layanan.
Tesseract disediakan sebagai cadangan ringan.
"""

from __future__ import annotations

import json
import re
import statistics
from pathlib import Path

import fitz
import numpy as np
from PIL import Image

from . import db
from .ekstraksi import Kata

DIREKTORI_OCR = db.DIREKTORI_CACHE / "ocr"
DPI_UTAMA = 150
MAG_RATIO = 1.0
AMBANG_CONF = 0.3
MIN_MEMORI_MB = 400

_reader = None


def _memori_tersedia_mb() -> int:
    try:
        with open("/proc/meminfo", encoding="ascii") as berkas:
            for baris in berkas:
                if baris.startswith("MemAvailable:"):
                    return int(baris.split()[1]) // 1024
    except OSError:
        return 0
    return 0


def pastikan_memori(minimal_mb: int = MIN_MEMORI_MB) -> None:
    tersedia = _memori_tersedia_mb()
    if tersedia and tersedia < minimal_mb:
        raise RuntimeError(
            f"memori tersedia {tersedia} MB < {minimal_mb} MB; OCR dihentikan agar mesin tidak kehabisan memori"
        )


def _reader_easyocr():
    global _reader
    if _reader is None:
        import easyocr

        _reader = easyocr.Reader(["id", "en"], gpu=False, verbose=False)
    return _reader


def gambar_halaman(halaman: fitz.Page, dpi: int = DPI_UTAMA) -> np.ndarray:
    pix = halaman.get_pixmap(dpi=dpi)
    return np.array(Image.frombytes("RGB", (pix.width, pix.height), pix.samples).convert("L"))


def gambar_berkas(path: Path) -> np.ndarray:
    with Image.open(path) as gambar:
        return np.array(gambar.convert("L"))


def kata_easyocr(gambar: np.ndarray) -> tuple[list[Kata], str]:
    hasil = _reader_easyocr().readtext(gambar, detail=1, paragraph=False, mag_ratio=MAG_RATIO)
    kata: list[Kata] = []
    for kotak, teks, keyakinan in hasil:
        teks = (teks or "").strip()
        if not teks or keyakinan < AMBANG_CONF:
            continue
        xs = [titik[0] for titik in kotak]
        ys = [titik[1] for titik in kotak]
        kata.append(
            Kata(
                teks=teks,
                vx=(min(xs) + max(xs)) / 2,
                vy=(min(ys) + max(ys)) / 2,
                ukuran=max(4.0, (max(ys) - min(ys)) / 2),
            )
        )
    kata.sort(key=lambda k: (k.vy, k.vx))
    return kata, _teks_baris(kata)


def kata_tesseract(gambar: np.ndarray) -> tuple[list[Kata], str]:
    import pytesseract
    from pytesseract import Output

    data = pytesseract.image_to_data(
        gambar, lang="ind+eng", config="--psm 6", output_type=Output.DICT
    )
    kata: list[Kata] = []
    for teks, kiri, atas, lebar, tinggi, keyakinan in zip(
        data["text"], data["left"], data["top"], data["width"], data["height"], data["conf"]
    ):
        teks = (teks or "").strip()
        if not teks or float(keyakinan) <= 0:
            continue
        kata.append(
            Kata(
                teks=teks,
                vx=kiri + lebar / 2,
                vy=atas + tinggi / 2,
                ukuran=max(4.0, min(lebar, tinggi)),
            )
        )
    kata.sort(key=lambda k: (k.vy, k.vx))
    return kata, _teks_baris(kata)


def _teks_baris(kata: list[Kata]) -> str:
    if not kata:
        return ""
    toleransi = max(6.0, statistics.median(k.ukuran for k in kata) * 1.2)
    baris: list[list[Kata]] = []
    for k in kata:
        if baris and abs(k.vy - baris[-1][0].vy) <= toleransi:
            baris[-1].append(k)
        else:
            baris.append([k])
    return "\n".join(" ".join(x.teks for x in sorted(b, key=lambda z: z.vx)) for b in baris)


def ocr_gambar(gambar: np.ndarray, mesin: str = "easyocr") -> tuple[list[Kata], str]:
    pastikan_memori()
    if mesin == "tesseract":
        return kata_tesseract(gambar)
    return kata_easyocr(gambar)


def sudut_osd(gambar: np.ndarray) -> int | None:
    """Deteksi sudut rotasi halaman (0/90/180/270) memakai Tesseract OSD."""
    try:
        import pytesseract

        hasil = pytesseract.image_to_osd(Image.fromarray(gambar))
        for baris in hasil.splitlines():
            if baris.lower().startswith("rotate:"):
                sudut = int(baris.split(":")[1].strip()) % 360
                return sudut or None
    except Exception:
        return None
    return None


def putar(gambar: np.ndarray, sudut: int) -> np.ndarray:
    return np.array(Image.fromarray(gambar).rotate(-sudut, expand=True))


def jalur_cache(dokumen_id: str, halaman: int, mesin: str) -> Path:
    aman = re.sub(r"[^A-Za-z0-9._-]", "_", dokumen_id)
    return DIREKTORI_OCR / f"{aman}_p{halaman:03d}_{mesin}.json"


def muat_cache(dokumen_id: str, halaman: int, mesin: str) -> dict | None:
    jalur = jalur_cache(dokumen_id, halaman, mesin)
    if not jalur.exists():
        return None
    return json.loads(jalur.read_text(encoding="utf-8"))


def simpan_cache(dokumen_id: str, halaman: int, mesin: str, kata: list[Kata], teks: str) -> None:
    DIREKTORI_OCR.mkdir(parents=True, exist_ok=True)
    isi = {
        "dokumen_id": dokumen_id,
        "halaman": halaman,
        "mesin": mesin,
        "dpi": DPI_UTAMA,
        "teks": teks,
        "kata": [{"t": k.teks, "x": k.vx, "y": k.vy, "u": k.ukuran} for k in kata],
    }
    jalur_cache(dokumen_id, halaman, mesin).write_text(
        json.dumps(isi, ensure_ascii=False), encoding="utf-8"
    )


def kata_dari_cache(isi: dict) -> tuple[list[Kata], str]:
    kata = [Kata(k["t"], k["x"], k["y"], k["u"]) for k in isi.get("kata", [])]
    return kata, isi.get("teks", "")
