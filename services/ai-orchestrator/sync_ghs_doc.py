#!/usr/bin/env python3
"""
services/ai-orchestrator/sync_ghs_doc.py
[DIPENSIUNKAN] Skrip parser LLM `ghs_doc.txt` -> `ghs_info.json` telah dinonaktifkan.

Alasan Keamanan & Integritas Data:
- Ekstraksi dokumen bebas menggunakan LLM ke `ghs_info.json` sebelumnya menulis tarif
  default Rp 150.000 (tidak sesuai tarif kanonik Rp 70.000) dan jadwal ronda harian
  Senin-Minggu fiktif yang memicu halusinasi HasanahBot.
- Seluruh data iuran, jadwal ronda, pengumuman, dan peran pengurus kini bersumber
  langsung dari database kanonik `ghs_keuangan.db` melalui modul `ghs_data.py`.
"""

import sys


def parse_ghs_document(text_content: str) -> dict:
    raise RuntimeError(
        "Parser LLM ghs_doc.txt -> ghs_info.json telah dipensiunkan. "
        "Gunakan database kanonik ghs_keuangan.db melalui modul ghs_data."
    )


def main() -> int:
    print(
        "⛔ [DIPENSIUNKAN] sync_ghs_doc.py tidak lagi menulis ke ghs_info.json.\n"
        "Seluruh data iuran, jadwal ronda, dan pengumuman HasanahBot kini dibaca "
        "langsung dari database kanonik ghs_keuangan.db."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
