"""Pastikan skrip start WhatsApp lama tetap nonaktif (fail-closed)."""
from __future__ import annotations

import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/start-whatsapp-bot.sh"


def test_skrip_menolak_dijalankan_dan_menunjuk_jalur_resmi() -> None:
    assert SCRIPT.is_file(), "skrip harus tetap ada sebagai penanda deprecated"
    hasil = subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True)
    assert hasil.returncode == 1, "skrip deprecated wajib keluar non-nol"
    gabungan = hasil.stdout + hasil.stderr
    assert "DINONAKTIFKAN" in gabungan
    assert "systemctl start whatsapp-bot-ai" in gabungan


def test_skrip_tidak_lagi_menyalakan_proses_ad_hoc() -> None:
    teks = SCRIPT.read_text(encoding="utf-8")
    assert "nohup node index.js" not in teks
    assert "lsof -ti:8001" not in teks
