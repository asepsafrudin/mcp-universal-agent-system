"""Uji verifier WhatsApp Web (read-only) tanpa membuka browser.

Fokus: batas keamanan (tidak ada aksi kirim), penamaan artefak, klasifikasi status,
masking nomor, dan ketersediaan CLI.
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts/ops/wa_web_verifier.py"
STORAGE = REPO_ROOT / "storage"


def _muat(nama: str, berkas: Path):
    spec = importlib.util.spec_from_file_location(nama, berkas)
    assert spec and spec.loader
    modul = importlib.util.module_from_spec(spec)
    sys.modules[nama] = modul
    spec.loader.exec_module(modul)
    return modul


verifier = _muat("wa_web_verifier", SCRIPT)


def test_aksi_kirim_ditolak() -> None:
    with pytest.raises(PermissionError):
        verifier.assert_read_only("send_message")
    with pytest.raises(PermissionError):
        verifier.assert_read_only("delete_linked_device")
    with pytest.raises(PermissionError):
        verifier.assert_read_only("logout-self")
    verifier.assert_read_only("screenshot")


def test_aksi_destruktif_wajib_konfirmasi() -> None:
    with pytest.raises(PermissionError):
        verifier.assert_confirmed("logout-self", confirmed=False)
    verifier.assert_confirmed("logout-self", confirmed=True)
    with pytest.raises(PermissionError):
        verifier.assert_confirmed("send_message", confirmed=True)


def test_daftar_aksi_bebas_kirim() -> None:
    for aksi in verifier.READ_ONLY_ACTIONS:
        assert not any(kata in aksi for kata in ("send", "kirim", "write", "delete", "unlink"))


def test_profil_terpisah_per_browser_dan_di_storage() -> None:
    chromium = verifier.profile_dir("chromium")
    firefox = verifier.profile_dir("firefox")
    assert chromium != firefox
    assert STORAGE in chromium.parents and STORAGE in firefox.parents


def test_artefak_stabil_dan_di_dalam_folder() -> None:
    paths = verifier.artifact_paths("chromium", when="20261203-170000")
    assert paths["folder"].name == "20261203-170000-chromium"
    for key in ("main", "devices", "report"):
        assert paths["folder"] in paths[key].parents
    assert paths["main"].suffix == ".png"
    assert paths["report"].suffix == ".json"


def test_klasifikasi_status() -> None:
    assert verifier.classify_state(has_qr=True, has_chat_list=False) == "BUTUH_PINDAI"
    assert verifier.classify_state(has_qr=False, has_chat_list=True) == "TERTAUT"
    assert verifier.classify_state(has_qr=False, has_chat_list=False) == "TIDAK_DIKENALI"
    assert verifier.classify_state(has_qr=True, has_chat_list=True) == "BUTUH_PINDAI"


def test_masking_nomor() -> None:
    hasil = verifier.mask_numbers("Kirim ke 6285217973038 atau 085717223889 sekarang")
    assert "6285217973038" not in hasil
    assert "085717223889" not in hasil
    assert "…" in hasil
    assert verifier.mask_numbers("JID grup 120363427529184049@g.us") == "JID grup 120363427529184049@g.us"


def test_sumber_tidak_memuat_aksi_tulis() -> None:
    teks = SCRIPT.read_text(encoding="utf-8")
    for terlarang in ("send_message", "send_document", "keyboard.type", "fill(", ".press("):
        assert terlarang not in teks


def test_cli_help() -> None:
    hasil = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
    assert hasil.returncode == 0
    assert "--devices" in hasil.stdout
    assert "--require-login" in hasil.stdout
    assert "--browser" in hasil.stdout


def test_klasifikasi_browser_tidak_didukung() -> None:
    assert (
        verifier.classify_state(has_qr=False, has_chat_list=False, unsupported_browser=True)
        == "BROWSER_TIDAK_DIDUKUNG"
    )
    assert (
        verifier.classify_state(has_qr=True, has_chat_list=True, unsupported_browser=True)
        == "BROWSER_TIDAK_DIDUKUNG"
    )


def test_ua_headless_bukan_headlesschrome() -> None:
    ua = verifier.HEADLESS_USER_AGENT
    assert "HeadlessChrome" not in ua
    assert "Chrome/" in ua


def test_deteksi_penolakan_browser() -> None:
    halaman = "WhatsApp works with Google Chrome 100+ To use WhatsApp, update Chrome"
    assert verifier.looks_unsupported(halaman) is True
    assert verifier.looks_unsupported("Daftar chat — Perangkat tertaut") is False


def test_deteksi_sesi_tertaut() -> None:
    assert verifier.looks_logged_in("Obrolan baru\nKetik pesan") is True
    assert verifier.looks_logged_in("Pindai kode QR untuk login") is False
    assert verifier.looks_login_page("Pindai kode QR dengan kamera telepon Anda") is True
    assert verifier.looks_login_page("Obrolan baru\nKetik pesan") is False


def test_artefak_menyertakan_berkas_qr() -> None:
    paths = verifier.artifact_paths("firefox", when="20261203-170000")
    assert paths["qr"].name == "qr-verifier.png"
    assert paths["folder"] in paths["qr"].parents
