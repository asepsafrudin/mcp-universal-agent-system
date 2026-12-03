"""Validasi skill `wa-gateway-operations` (frontmatter, rujukan, isi kunci, anti-pola)."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents/skills/wa-gateway-operations"
SKILL_MD = SKILL / "SKILL.md"


def _teks() -> str:
    return SKILL_MD.read_text(encoding="utf-8")


def _frontmatter() -> str:
    teks = _teks()
    assert teks.startswith("---\n"), "SKILL.md wajib diawali frontmatter"
    return teks.split("---", 2)[1]


def test_nama_folder_sama_dengan_frontmatter() -> None:
    assert SKILL.name == "wa-gateway-operations"
    assert re.search(r"^name:\s*wa-gateway-operations\s*$", _frontmatter(), re.M)


def test_description_memuat_kata_pemicu() -> None:
    baris = re.search(r"^description:\s*(.+)$", _frontmatter(), re.M)
    assert baris, "field description wajib ada"
    deskripsi = baris.group(1).lower()
    assert len(deskripsi) <= 1024
    for kata in ("whatsapp", "gateway", "perangkat tertaut", "penautan ulang"):
        assert kata in deskripsi, f"kata pemicu '{kata}' hilang dari description"


def test_rujukan_pendukung_ada() -> None:
    assert (SKILL / "references/insiden-20261203.md").is_file()


def test_memuat_invarian_dan_bukti_kunci() -> None:
    teks = _teks()
    for frasa in (
        "Browsers.ubuntu",
        "auth_info",
        "wa_guard",
        "--logout-self --confirm",
        "WEBHOOK_SECRET",
    ):
        assert frasa in teks, f"frasa penting hilang: {frasa}"


def test_memuat_anti_pola_yang_benar() -> None:
    teks = _teks()
    assert "Jangan memakai `scripts/start-whatsapp-bot.sh`" in teks
    assert "Jangan `kill -9`" in teks  # disebut sebagai larangan, bukan instruksi
    for baris in teks.splitlines():
        assert not baris.strip().startswith("kill -9"), "skill tidak boleh mengajarkan kill -9"
    assert "pair_code.js`/`web_qr_server.js`" in teks


def test_terdaftar_di_peta_skill_agents_md() -> None:
    peta = (ROOT / ".agents/AGENTS.md").read_text(encoding="utf-8")
    assert "`wa-gateway-operations`" in peta
