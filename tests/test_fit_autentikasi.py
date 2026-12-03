"""Uji penjagaan blok autentikasi (penutup + tanda tangan satu halaman).

Baku margin bawah 2,5 cm; rentang penyesuaian 1,5-2,5 cm. Renderer dan pengukur
halaman diinjeksi sehingga uji tidak memerlukan LibreOffice maupun PDF sungguhan.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import docx
import pytest
from docx.shared import Cm

ROOT = Path(__file__).resolve().parents[1]


def _muat_modul():
    jalur = ROOT / "scripts/ops/fit_autentikasi_nota.py"
    spec = importlib.util.spec_from_file_location("fit_autentikasi_nota", jalur)
    modul = importlib.util.module_from_spec(spec)
    sys.modules["fit_autentikasi_nota"] = modul
    spec.loader.exec_module(modul)
    return modul


fit_mod = _muat_modul()

PENUTUP = "Demikian kami laporkan dan mohon arahan Sekretaris Ditjen lebih lanjut."
JABATAN = "Analis Hukum Ahli Madya,"
NAMA = "Nama Pejabat, MH"
PANGKAT = "Pembina (IV/a)"
NIP = "NIP 19830301 200801 1 001"
TTD = f"{JABATAN} {NAMA} {PANGKAT} {NIP}"


@pytest.fixture()
def naskah(tmp_path):
    dokumen = docx.Document()
    dokumen.add_paragraph("NOTA DINAS")
    dokumen.add_paragraph("Isi naskah.")
    dokumen.add_paragraph(PENUTUP)
    dokumen.add_paragraph(JABATAN)
    dokumen.add_paragraph(NAMA)
    dokumen.add_paragraph(PANGKAT)
    dokumen.add_paragraph(NIP)
    for seksi in dokumen.sections:
        seksi.bottom_margin = Cm(fit_mod.MARGIN_BAKU_CM)
    jalur = tmp_path / "naskah.docx"
    dokumen.save(str(jalur))
    return jalur


def _kunci():
    return {"penutup": PENUTUP[:60], "ttd_awal": JABATAN[:60], "ttd_akhir": NIP[:40]}


def test_halaman_kunci_toleran_pemenggalan_baris():
    halaman = ["Judul\n\nDemikian kami laporkan dan\nmohon arahan."]
    assert fit_mod.halaman_kunci(halaman, "Demikian kami laporkan dan mohon arahan") == 1
    assert fit_mod.halaman_kunci(halaman, PENUTUP) is None


def test_kunci_dari_docx_menemukan_penutup_dan_ttd(naskah):
    kunci = fit_mod.kunci_dari_docx(naskah)
    assert kunci["penutup"].startswith("Demikian kami laporkan")
    assert kunci["ttd_awal"] == JABATAN
    assert kunci["ttd_akhir"] == NIP


def test_klasifikasi_satu_halaman_dinilai_ok():
    halaman = ["hal 1", f"{PENUTUP} {TTD}"]
    status = fit_mod.klasifikasi(halaman, _kunci())
    assert status.ok and not status.penutup_terpisah


def test_klasifikasi_menandai_penutup_terpisah():
    halaman = ["hal 1", PENUTUP, TTD]
    status = fit_mod.klasifikasi(halaman, _kunci())
    assert not status.ok
    assert status.penutup_terpisah
    assert status.penutup == 2 and status.ttd_awal == 3


def test_klasifikasi_menandai_blok_ttd_terpecah():
    halaman = ["hal 1", f"{PENUTUP} {JABATAN} {NAMA}", f"{PANGKAT} {NIP}"]
    status = fit_mod.klasifikasi(halaman, _kunci())
    assert not status.ok
    assert status.ttd_terpecah


def test_pencarian_ttd_dimulai_dari_halaman_penutup():
    """Teks jabatan pada tabel atribut halaman 1 tidak boleh dianggap blok tanda tangan."""
    halaman = [f"Dari : {JABATAN}", "hal 2", PENUTUP, TTD]
    status = fit_mod.klasifikasi(halaman, _kunci())
    assert status.ttd_awal == 4
    assert status.penutup == 3
    assert not status.ok


def test_kandidat_margin_diurutkan_dari_nilai_sekarang():
    turun = fit_mod.kandidat_margin(1.5, 2.5, 0.1, 2.5)   # baku batas atas
    assert turun[0] == pytest.approx(2.4) and turun[-1] == pytest.approx(1.5)
    assert 2.5 not in turun
    naik = fit_mod.kandidat_margin(1.5, 2.5, 0.1, 1.5)     # baku batas bawah
    assert naik[0] == pytest.approx(1.6) and naik[-1] == pytest.approx(2.5)
    assert 1.5 not in naik
    assert 2.0 not in fit_mod.kandidat_margin(1.5, 2.5, 0.1, 2.0)


def _pasang_renderer_palsu(state, batas=2.25):
    """Margin > batas menghasilkan halaman pendek (penutup terpisah dari tanda tangan)."""

    def renderer(docx_path, kerja):
        state["margin"] = docx.Document(str(docx_path)).sections[0].bottom_margin.cm
        return Path(str(docx_path) + ".pdf")

    def pengukur(_pdf):
        if state["margin"] > batas + 1e-9:
            return ["hal 1", "hal 2", "hal 3", "hal 4", PENUTUP, TTD]
        return ["hal 1", "hal 2", "hal 3", "hal 4", "hal 5", f"{PENUTUP} {TTD}"]

    return renderer, pengukur


def test_fit_memilih_margin_terdekat_yang_memenuhi(naskah):
    state = {}
    renderer, pengukur = _pasang_renderer_palsu(state, batas=2.25)
    hasil = fit_mod.fit(naskah, renderer=renderer, pengukur=pengukur, verbose=False)
    assert hasil["ok"] and hasil["diubah"]
    assert hasil["margin_awal_cm"] == pytest.approx(2.5, abs=0.01)
    assert hasil["margin_terpilih_cm"] == pytest.approx(2.2, abs=0.01)
    assert docx.Document(str(naskah)).sections[0].bottom_margin.cm == pytest.approx(2.2, abs=0.01)


def test_fit_tidak_mengubah_naskah_yang_sudah_sesuai(naskah):
    state = {}
    renderer, pengukur = _pasang_renderer_palsu(state, batas=9.0)
    hasil = fit_mod.fit(naskah, renderer=renderer, pengukur=pengukur, verbose=False)
    assert hasil["ok"] and not hasil["diubah"]
    assert hasil["margin_awal_cm"] == pytest.approx(2.5, abs=0.01)


def test_fit_tidak_mengubah_bila_tidak_ada_margin_memenuhi(naskah):
    state = {}
    renderer, pengukur = _pasang_renderer_palsu(state, batas=1.0)
    hasil = fit_mod.fit(naskah, renderer=renderer, pengukur=pengukur, verbose=False)
    assert not hasil["ok"] and not hasil["diubah"]
    assert len(hasil["percobaan"]) == len(fit_mod.kandidat_margin(1.5, 2.5, 0.1, 2.5))
    assert docx.Document(str(naskah)).sections[0].bottom_margin.cm == pytest.approx(
        hasil["margin_awal_cm"], abs=0.02)


def test_fit_menolak_kandidat_yang_menambah_halaman(naskah):
    """Kandidat yang memperbaiki letak tetapi menambah halaman harus ditolak."""
    state = {}

    def renderer(docx_path, kerja):
        state["margin"] = docx.Document(str(docx_path)).sections[0].bottom_margin.cm
        return Path(str(docx_path) + ".pdf")

    def pengukur(_pdf):
        m = state["margin"]
        if m > 2.3:
            return ["hal 1", PENUTUP, TTD]                    # 3 hlm, terpisah (baseline)
        if m > 2.05:
            return ["a", "b", "c", f"{PENUTUP} {TTD}"]        # 4 hlm, cocok (tolak: menambah halaman)
        return ["a", "b", f"{PENUTUP} {TTD}"]                 # 3 hlm, cocok (terima)

    hasil = fit_mod.fit(naskah, renderer=renderer, pengukur=pengukur, verbose=False)
    assert hasil["ok"] and hasil["diubah"]
    assert hasil["margin_terpilih_cm"] == pytest.approx(2.0, abs=0.01)
