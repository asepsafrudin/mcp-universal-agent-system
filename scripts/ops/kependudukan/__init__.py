"""Paket fondasi database kependudukan.

Dijalankan sebagai modul dari akar repo:

    .venv/bin/python -m scripts.ops.kependudukan init
    .venv/bin/python -m scripts.ops.kependudukan status
    .venv/bin/python -m scripts.ops.kependudukan verify
"""

from .db import VERSI_SKEMA, inisialisasi, ringkasan, verifikasi

__all__ = ["VERSI_SKEMA", "inisialisasi", "ringkasan", "verifikasi"]
