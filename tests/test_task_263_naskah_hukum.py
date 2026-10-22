"""TASK-263: regresi normalizer naskah hukum (reflow + hierarki + markup redline)."""

import importlib.util
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NORMALIZER = ROOT / "scripts/naskah_hukum.py"


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def nh():
    return _load(NORMALIZER, "naskah_hukum_task263")


SAMPLE = (
    "Ketentuan umum harus berisi:<br>a. batasan pengertian atau<br>definisi;<br>"
    "b. singkatan atau akronim yang<br>dituangkan dalam batasan<br>pengertian atau definisi;<br>"
    "dan/atau<br>c. hal-hal lain yang bersifat umum<br>yang berlaku bagi pasal atau<br>"
    "beberapa pasal berikutnya<br>antara lain ketentuan yang<br>mencerminkan asas, maksud,<br>"
    "dan tujuan tanpa dirumuskan<br>tersendiri dalam pasal atau bab."
)


def test_reflow_kulon_progo_16_004(nh):
    blocks = nh.parse_blocks(SAMPLE)
    assert [b["type"] for b in blocks] == ["teks", "huruf", "huruf", "huruf"]
    assert blocks[1]["text"] == "a. batasan pengertian atau definisi;"
    assert blocks[2]["text"].endswith("pengertian atau definisi; dan/atau")
    assert blocks[3]["text"].endswith("tersendiri dalam pasal atau bab.")
    assert all(b["level"] == 1 for b in blocks[1:])


def test_output_has_no_hard_break(nh):
    out = nh.normalize_html(SAMPLE)
    assert "<br" not in out.lower()
    assert 'class="nk nk-list nk-huruf nk-l1"' in out
    assert '<span class="nk-marker">a.</span>' in out
    assert '<span class="nk-body">batasan pengertian atau definisi;</span>' in out


def test_hyphen_and_slash_join(nh):
    text = "peraturan perundang-<br>undangan dan upaya-<br>upaya antar-<br>daerah"
    blocks = nh.parse_blocks(text)
    assert blocks[0]["text"] == "peraturan perundang-undangan dan upaya-upaya antar-daerah"

    slashed = nh.parse_blocks("lembaga keuangan/e-<br>commerce/dalam negeri")
    assert slashed[0]["text"] == "lembaga keuangan/e-commerce/dalam negeri"


def test_paragraph_break_preserved(nh):
    blocks = nh.parse_blocks("Akhir paragraf pertama.<br><br>Paragraf kedua dimulai.")
    assert [b["text"] for b in blocks] == ["Akhir paragraf pertama.", "Paragraf kedua dimulai."]


def test_hierarchy_levels(nh):
    text = (
        "(1) Ayat satu.<br>a. huruf a;<br>1. angka satu;<br>a) huruf kurung;<br>"
        "(1) angka kurung;<br>b) huruf kurung dua;<br>2. angka dua;<br>b. huruf b.<br>"
        "(2) Ayat dua."
    )
    blocks = nh.parse_blocks(text)
    assert [(b["type"], b["level"]) for b in blocks] == [
        ("ayat", 0),
        ("huruf", 1),
        ("angka", 2),
        ("huruf-kurung", 3),
        ("angka-kurung", 4),
        ("huruf-kurung", 3),
        ("angka", 2),
        ("huruf", 1),
        ("ayat", 0),
    ]


def test_definition_list_starts_shallow(nh):
    text = "1. Pemerintah Pusat adalah Presiden.<br>2. Pemerintahan Daerah adalah penyelenggaraan."
    blocks = nh.parse_blocks(text)
    assert [b["type"] for b in blocks] == ["angka", "angka"]
    assert [b["level"] for b in blocks] == [1, 1]


def test_redline_span_preserved_and_balanced(nh):
    text = (
        'Pasal 12<br>Urusan Wajib: <span style="color:red">pendidikan<br>dan kesehatan</span>'
        '<br>a. butir baru'
    )
    out = nh.normalize_html(text)
    assert out.count("<span") == out.count("</span>")
    assert 'style="color:red"' in out
    assert "pendidikan dan kesehatan" in re.sub(r"<[^>]+>", "", out)


def test_redline_span_reopened_across_blocks(nh):
    text = '<span style="color:red">awal kalimat<br>a. butir tetap merah</span>'
    out = nh.normalize_html(text)
    assert out.count("<span") == out.count("</span>")
    assert out.count('style="color:red"') == 2


def test_entities_and_spacing(nh):
    blocks = nh.parse_blocks("Pasal 1 &amp; Pasal 2&nbsp;huruf a.")
    assert blocks[0]["text"] == "Pasal 1 & Pasal 2 huruf a."
    assert "&amp;" in nh.normalize_html("Pasal 1 &amp; Pasal 2")


def test_limit_wraps_details(nh):
    text = SAMPLE + "<br><br>" + SAMPLE
    out = nh.normalize_html(text, limit=80)
    assert out.startswith('<details class="kutipan">')
    assert "kutipan-full" in out
    assert out.count("<span") == out.count("</span>")


def test_label_lines_split_and_bold(nh):
    text = ("Pusat: Penyelenggaraan DAS<br><br>Provinsi: Lintas daerah<br><br>"
            "Ketentuan umum harus berisi:")
    blocks = nh.parse_blocks(text)
    assert [b["type"] for b in blocks] == ["label", "teks", "label", "teks", "teks"]
    out = nh.normalize_html(text)
    assert "<strong>Pusat:</strong>" in out
    assert "<strong>Provinsi:</strong>" in out


def test_semicolon_marks_next_line(nh):
    text = (
        "Pemerintah Daerah Kabupaten/Kota melaksanakan pembentukan Puskesos dan "
        "pengusulan gelar/tanda jasa ke tingkat provinsi; Pemerintah Daerah Provinsi "
        "memfasilitasi dan mengoordinasikan Puskesos serta meneruskan rekomendasi gelar "
        "ke Pusat; Pemerintah Pusat mengelola Puskesos nasional dan menetapkan "
        "rekomendasi gelar."
    )
    blocks = nh.parse_blocks(text)
    assert len(blocks) == 3
    assert all(b["type"] == "aktor" for b in blocks)
    assert [b["prefix"] for b in blocks] == [
        "Pemerintah Daerah Kabupaten/Kota", "Pemerintah Daerah Provinsi", "Pemerintah Pusat",
    ]
    assert blocks[0]["text"].endswith("tingkat provinsi;")
    assert blocks[1]["text"].endswith("gelar ke Pusat;")
    assert blocks[2]["text"].endswith("rekomendasi gelar.")


def test_semicolon_inside_parentheses_not_split(nh):
    text = "Register disampaikan (Gubernur kepada Mendagri; Bupati kepada Gubernur), lalu direkap."
    blocks = nh.parse_blocks(text)
    assert len(blocks) == 1
    assert "Mendagri; Bupati" in blocks[0]["text"]


def test_semicolon_entity_not_split(nh):
    blocks = nh.parse_blocks("Pasal 1 &amp; Pasal 2; Pasal 3")
    assert [b["text"] for b in blocks] == ["Pasal 1 & Pasal 2;", "Pasal 3"]


def test_semicolon_split_keeps_redline_balanced(nh):
    text = 'A; <span style="color:red">B; C</span>'
    out = nh.normalize_html(text)
    assert out.count("<span") == out.count("</span>")
    assert out.count('style="color:red"') == 2


def test_label_with_first_marker_splits(nh):
    text = (
        "Pusat: a. Pengawasan terhadap penyelenggaraan pendidikan kepramukaan tingkat nasional<br>"
        "b. Fasilitasi penyelenggaraan pendidikan kepramukaan tingkat nasional<br>"
        "Provinsi: a. Pengawasan terhadap penyelenggaraan pendidikan kepramukaan tingkat provinsi<br>"
        "b. Fasilitasi penyelenggaraan pendidikan kepramukaan tingkat provinsi"
    )
    blocks = nh.parse_blocks(text)
    assert [(b["type"], b["level"]) for b in blocks] == [
        ("label", 0), ("huruf", 1), ("huruf", 1),
        ("label", 0), ("huruf", 1), ("huruf", 1),
    ]
    assert blocks[0]["text"] == "Pusat:"
    assert blocks[1]["text"].startswith("a. Pengawasan")
    assert blocks[3]["text"] == "Provinsi:"
    assert 'class="nk nk-list nk-huruf nk-l1"' in nh.normalize_html(text)


def test_label_with_bold_marker_splits(nh):
    text = (
        "Pusat: **a.** Pengawasan tingkat nasional<br><br>**b.** Fasilitasi tingkat nasional<br>"
        "Provinsi: **a.** Pengawasan tingkat provinsi<br><br>**b.** Fasilitasi tingkat provinsi"
    )
    blocks = nh.parse_blocks(text)
    assert [(b["type"], b["level"]) for b in blocks] == [
        ("label", 0), ("huruf", 1), ("huruf", 1),
        ("label", 0), ("huruf", 1), ("huruf", 1),
    ]
    assert blocks[1]["prefix"] == "a."


def test_label_prose_splits(nh):
    blocks = nh.parse_blocks("Pusat: Penyelenggaraan pengelolaan DAS")
    assert [b["type"] for b in blocks] == ["label", "teks"]
    assert blocks[0]["text"] == "Pusat:"
    assert blocks[1]["text"] == "Penyelenggaraan pengelolaan DAS"


def test_label_placeholder_stays_whole(nh):
    blocks = nh.parse_blocks("Kabupaten/Kota: -")
    assert [b["type"] for b in blocks] == ["label"]
    assert blocks[0]["text"] == "Kabupaten/Kota: -"


def test_actor_label_without_colon(nh):
    text = (
        "Pusat berwenang menetapkan kebijakan nasional, membina dan mengawasi kearsipan "
        "tingkat pusat dan provinsi; Provinsi menetapkan kebijakan teknis provinsi, membina "
        "internal provinsi dan mengawasi eksternal kab/kota; Kab/Kota menetapkan kebijakan "
        "teknis kab/kota, membina dan mengawasi internal kab/kota hingga tingkat desa/kelurahan."
    )
    blocks = nh.parse_blocks(text)
    assert [(b["type"], b["prefix"]) for b in blocks] == [
        ("aktor", "Pusat"), ("aktor", "Provinsi"), ("aktor", "Kab/Kota"),
    ]
    assert blocks[0]["text"].endswith("tingkat pusat dan provinsi;")
    out = nh.normalize_html(text)
    assert out.count('class="nk nk-list nk-aktor nk-l0"') == 3
    assert '<span class="nk-marker">Pusat</span>' in out


def test_actor_does_not_swallow_uppercase_noun(nh):
    blocks = nh.parse_blocks("Pusat Kesejahteraan Sosial (Puskesos) dibentuk oleh daerah.")
    assert blocks[0]["type"] == "teks"


def test_document_number_not_treated_as_marker(nh):
    text = (
        "Pemerintah Kalbar telah menerbitkan surat<br>Gubernur Kalbar Nomor:<br>"
        "500.4.7.14/911/LHK.RPM tanggal<br>30 Agustus 2024."
    )
    blocks = nh.parse_blocks(text)
    assert len(blocks) == 1
    assert blocks[0]["text"] == (
        "Pemerintah Kalbar telah menerbitkan surat Gubernur Kalbar Nomor: "
        "500.4.7.14/911/LHK.RPM tanggal 30 Agustus 2024."
    )


def test_numbered_item_still_detected(nh):
    blocks = nh.parse_blocks("1. Perlu pengaturan kewenangan.<br>2. Perlu sinergi lintas sektor.")
    assert [(b["type"], b["prefix"]) for b in blocks] == [("angka", "1."), ("angka", "2.")]


def test_private_use_bullet_becomes_list(nh):
    text = (
        "\uf0b7 Perlu peningkatan kapasitas SDM.<br>"
        "\uf0b7 Perlunya kelembagaan pengelola dana iklim.<br>"
        "\uf0a7 Perlu regulasi perdagangan karbon."
    )
    blocks = nh.parse_blocks(text)
    assert [(b["type"], b["prefix"]) for b in blocks] == [
        ("butir", "•"), ("butir", "•"), ("butir", "•"),
    ]
    assert blocks[1]["text"] == "• Perlunya kelembagaan pengelola dana iklim."
    assert "\uf0b7" not in nh.normalize_html(text)


def test_inline_bullet_splits_items(nh):
    blocks = nh.parse_blocks("Catatan: A. • B. • C.")
    assert [b["type"] for b in blocks] == ["label", "teks", "butir", "butir"]


def test_idempotent_on_plain_input(nh):
    first = nh.normalize_html(SAMPLE)
    assert nh.normalize_html(first) == first
