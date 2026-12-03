"""Uji harness laporan rapat: kontrak spesifikasi, builder, validator, ekstraksi, brief.

Tes builder dilewati bila template Nota Dinas tidak tersedia di mesin ini.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest
from docx import Document
from docx.shared import Pt

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL = REPO_ROOT / ".agents/skills/laporan-rapat-harness"
SCRIPTS = SKILL / "scripts"
CONTOH = SKILL / "assets/spesifikasi-contoh.json"
TEMPLATE = Path(
    "/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/Desember/kegiatan LSDP/"
    "contoh format laporan kegiatan.docx"
)


def _muat(nama: str, berkas: Path):
    spec = importlib.util.spec_from_file_location(nama, berkas)
    assert spec and spec.loader
    modul = importlib.util.module_from_spec(spec)
    sys.modules[nama] = modul
    spec.loader.exec_module(modul)
    return modul


builder = _muat("laporan_builder", SCRIPTS / "build_nota_dinas.py")
validator = _muat("laporan_validator", SCRIPTS / "validate_nota_dinas.py")
extractor = _muat("laporan_extractor", SCRIPTS / "extract_sources.py")
composer = _muat("laporan_wa_composer", SCRIPTS / "build_whatsapp_report.py")
sender = _muat("laporan_wa_sender", SCRIPTS / "send_whatsapp.py")


@pytest.fixture()
def spesifikasi() -> dict:
    return json.loads(CONTOH.read_text(encoding="utf-8"))


def test_manifest_skill_valid() -> None:
    teks = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert teks.startswith("---\n")
    front = teks.split("---", 2)[1]
    assert "name: laporan-rapat-harness" in front
    assert "description:" in front
    assert (SKILL / "references/format-nota-dinas.md").is_file()
    assert (SKILL / "references/bahasa-laporan-netral.md").is_file()
    assert (SKILL / "references/html-brief.md").is_file()
    assert (SKILL / "references/format-laporan-whatsapp.md").is_file()
    assert (SKILL / "assets/template-whatsapp.json").is_file()
    assert (SKILL / "assets/template-whatsapp.txt").is_file()


def test_spesifikasi_contoh_valid(spesifikasi: dict) -> None:
    builder.validate_spec(spesifikasi)
    assert spesifikasi["blok"]


def test_spesifikasi_tanpa_identitas_ditolak(spesifikasi: dict) -> None:
    del spesifikasi["identitas"]["nomor"]
    with pytest.raises(builder.SpecError):
        builder.validate_spec(spesifikasi)


def test_spesifikasi_tipe_blok_asing_ditolak(spesifikasi: dict) -> None:
    spesifikasi["blok"].append({"tipe": "tabel", "teks": "x"})
    with pytest.raises(builder.SpecError):
        builder.validate_spec(spesifikasi)


def test_validator_menemukan_dokumen_salah(tmp_path: Path) -> None:
    salah = tmp_path / "salah.docx"
    doc = Document()
    run = doc.add_paragraph().add_run("Dokumen salah")
    run.font.name = "Times New Roman"
    run.font.size = Pt(10)
    doc.save(salah)
    errors, _warnings, _info = validator.validate_docx(salah)
    assert any("HALAMAN" in e for e in errors)
    assert any("TABEL_JUMLAH" in e for e in errors)
    assert any("FONT" in e for e in errors)


def test_ekstraksi_txt(tmp_path: Path) -> None:
    sumber = tmp_path / "catatan.txt"
    sumber.write_text("baris satu\nbaris dua", encoding="utf-8")
    out = tmp_path / "keluar"
    out.mkdir()
    meta = extractor.extract_text(sumber, out)
    assert meta["output"] == "catatan.txt"
    assert (out / "catatan.txt").read_text(encoding="utf-8") == sumber.read_text(encoding="utf-8")


@pytest.mark.skipif(not TEMPLATE.is_file(), reason="template Nota Dinas tidak tersedia")
def test_bangun_dan_validasi(spesifikasi: dict, tmp_path: Path) -> None:
    out = tmp_path / "laporan.docx"
    builder.build(spesifikasi, TEMPLATE, out)
    errors, _warnings, info = validator.validate_docx(out)
    assert errors == []
    assert info["page_emu"] == [validator.A4_W, validator.A4_H]


def test_brief_tanpa_dependensi_eksternal() -> None:
    html = (SKILL / "assets/brief-template.html").read_text(encoding="utf-8")
    assert "<script src=" not in html
    assert "<link" not in html or "stylesheet" not in html
    assert "http://" not in html and "https://" not in html


def test_brief_bahasa_netral() -> None:
    html = (SKILL / "assets/brief-template.html").read_text(encoding="utf-8").lower()
    for frasa in ["materi belajar", "cek pemahaman", "glosarium", "cara membaca"]:
        assert frasa not in html


def test_runner_help() -> None:
    hasil = subprocess.run(
        [sys.executable, str(SCRIPTS / "run_harness.py"), "--help"],
        capture_output=True, text=True,
    )
    assert hasil.returncode == 0
    assert "--spec" in hasil.stdout and "--brief" in hasil.stdout


def test_deliver_tidak_menimpa(tmp_path: Path) -> None:
    sumber = tmp_path / "berkas.txt"
    sumber.write_text("baru", encoding="utf-8")
    tujuan = tmp_path / "tujuan"
    tujuan.mkdir()
    (tujuan / "berkas.txt").write_text("lama", encoding="utf-8")

    hasil = subprocess.run(
        [sys.executable, str(SCRIPTS / "deliver.py"),
         "--src", str(sumber), "--dest", str(tujuan)],
        capture_output=True, text=True,
    )
    assert hasil.returncode == 0
    assert "dilewati" in hasil.stdout
    assert (tujuan / "berkas.txt").read_text(encoding="utf-8") == "lama"


# ── Laporan WhatsApp ──────────────────────────────────────────────────────


@pytest.fixture()
def spesifikasi_wa() -> dict:
    return json.loads((SKILL / "assets/template-whatsapp.json").read_text(encoding="utf-8"))


def test_wa_compose_urutan_struktur(spesifikasi_wa: dict) -> None:
    teks = composer.compose(spesifikasi_wa)
    urutan = [
        "Yth. Ibu",
        "*Laporan Rapat",
        "Kamis, 3 Desember 2026",
        "Pokok hasil:",
        "1. Sumatera Selatan",
        "Temuan lintas provinsi:",
        "Rekomendasi:",
        "Mohon arahan.",
        "Hormat kami,",
        "_Lampiran:",
    ]
    posisi = [teks.index(frasa) for frasa in urutan]
    assert posisi == sorted(posisi)


def test_wa_template_txt_sama_dengan_json(spesifikasi_wa: dict) -> None:
    tersimpan = (SKILL / "assets/template-whatsapp.txt").read_text(encoding="utf-8").strip()
    assert composer.compose(spesifikasi_wa).strip() == tersimpan


def test_wa_template_lolos_validasi(spesifikasi_wa: dict) -> None:
    teks = composer.compose(spesifikasi_wa)
    errors, warnings = composer.check_message(
        teks, spesifikasi_wa.get("lampiran"), len(spesifikasi_wa["butir"])
    )
    assert errors == []
    assert warnings == []
    assert len(teks) <= composer.MAX_IDEAL


def test_wa_batas_panjang() -> None:
    errors, _warnings = composer.check_message("x" * (composer.MAX_HARD + 1))
    assert any("PANJANG" in e for e in errors)
    errors, warnings = composer.check_message("x" * (composer.MAX_IDEAL + 1))
    assert errors == []
    assert any("PANJANG" in w for w in warnings)


def test_wa_larangan_placeholder_dan_elipsis() -> None:
    errors, _warnings = composer.check_message("TODO menindaklanjuti ...")
    assert any("PLACEHOLDER" in e for e in errors)
    assert any("ELIPSIS" in e for e in errors)


def test_wa_pdp_dan_emoji_diperingatkan() -> None:
    _errors, warnings = composer.check_message(
        "NIP 19900101 202001 1 001, hubungi 085717223889 🙂"
    )
    assert any("NIP" in w for w in warnings)
    assert any("telepon" in w for w in warnings)
    assert any("EMOJI" in w for w in warnings)


def test_wa_butir_lebih_dari_lima_diperingatkan() -> None:
    _errors, warnings = composer.check_message("Pesan singkat", butir_count=6)
    assert any("BUTIR" in w for w in warnings)


def test_wa_normalize_dan_mask_penerima() -> None:
    assert sender.normalize("0857-1722-3889") == "6285717223889@s.whatsapp.net"
    assert sender.normalize("85717223889") == "6285717223889@s.whatsapp.net"
    assert sender.normalize("6285717223889@s.whatsapp.net") == "6285717223889@s.whatsapp.net"
    assert sender.mask("6285717223889@s.whatsapp.net") == "6285…889"


def test_wa_validate_menolak_lampiran_bukan_pdf(tmp_path: Path) -> None:
    dokumen = tmp_path / "laporan.docx"
    dokumen.write_text("bukan pdf", encoding="utf-8")
    errors, _warnings, _blocked = sender.validate_outgoing("Laporan terlampir.", dokumen)
    assert any("PDF" in e for e in errors)


def test_wa_html_butuh_flag(tmp_path: Path) -> None:
    dokumen = tmp_path / "laporan.html"
    dokumen.write_text("<html><body>Rp9,02 T</body></html>", encoding="utf-8")
    errors, _warnings, _blocked = sender.validate_outgoing("Laporan terlampir.", dokumen)
    assert any("--allow-html" in e for e in errors)


def test_wa_html_diterima_dengan_flag(tmp_path: Path) -> None:
    dokumen = tmp_path / "laporan.html"
    dokumen.write_text("<html><body>Rp9,02 T</body></html>", encoding="utf-8")
    errors, _warnings, blocked = sender.validate_outgoing(
        "Laporan terlampir.", dokumen, allow_html=True
    )
    assert errors == []
    assert blocked is False


def test_wa_html_beraset_eksternal_ditolak(tmp_path: Path) -> None:
    dokumen = tmp_path / "laporan.html"
    dokumen.write_text('<script src="https://contoh.test/x.js"></script>', encoding="utf-8")
    errors, _warnings, _blocked = sender.validate_outgoing(
        "Laporan.", dokumen, allow_html=True
    )
    assert any("aset eksternal" in e for e in errors)


def test_wa_validate_menolak_dokumen_tanpa_caption(tmp_path: Path) -> None:
    dokumen = tmp_path / "laporan.pdf"
    dokumen.write_bytes(b"%PDF-1.4")
    errors, _warnings, _blocked = sender.validate_outgoing("", dokumen)
    assert any("pengantar" in e for e in errors)


def test_wa_peringatan_memblokir_pengiriman() -> None:
    errors, warnings, blocked = sender.validate_outgoing("Laporan 🙂", None)
    assert errors == []
    assert warnings
    assert blocked is True
    _errors, _warnings, blocked = sender.validate_outgoing(
        "Laporan 🙂", None, allow_warnings=True
    )
    assert blocked is False


def test_runner_help_memuat_opsi_whatsapp() -> None:
    hasil = subprocess.run(
        [sys.executable, str(SCRIPTS / "run_harness.py"), "--help"],
        capture_output=True, text=True,
    )
    assert hasil.returncode == 0
    assert "--whatsapp-spec" in hasil.stdout
    assert "--wa-send" in hasil.stdout
