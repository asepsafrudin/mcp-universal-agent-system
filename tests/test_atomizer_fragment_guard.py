"""Unit test guard fragmen atomizer (TASK-217).

Guard ini mencegah pola KL-28 lama: tabel OCR yang pecah per kata
menghasilkan record dengan semua kolom struktural kosong.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from atomize_saran_kl_squad2 import is_fragment_row  # noqa: E402


def test_empty_structural_row_is_fragment():
    assert is_fragment_row("", "", "", "", "") is True


def test_single_word_is_fragment():
    assert is_fragment_row("", "DAN", "", "", "") is True
    assert is_fragment_row("", "", "PERMUKIMAN", "", "") is True


def test_two_short_words_still_fragment():
    assert is_fragment_row("DAN", "PERMUKIMAN", "", "", "") is True


def test_short_label_is_not_fragment():
    assert is_fragment_row("PERUMAHAN", "", "", "", "") is False


def test_full_sub_urusan_is_not_fragment():
    assert is_fragment_row("KAWASAN PERMUKIMAN", "", "", "", "") is False


def test_psu_row_is_not_fragment():
    assert is_fragment_row(
        "PRASARANA, SARANA, DAN UTILITAS UMUM (PSU)",
        "", "", "", "SNI 03-1733-2004",
    ) is False


def test_real_row_from_reextraction_is_not_fragment():
    assert is_fragment_row(
        "PENYEDIAAN TANAH UNTUK PEMBANGUNAN PERUMAHAN DAN KAWASAN PERMUKIMAN",
        "Mengoordinasikan pencadangan atau penyediaan tanah untuk MBR",
        "mengoordinasikan pencadangan atau penyediaan tanah untuk MBR",
        "mencadangkan atau menyediakan tanah untuk MBR",
        "Sesuai dengan amanat UU 1/2011",
    ) is False
