import build_structured_plain as plain
import common


def test_plain_text_membuang_tabel_dan_markdown():
    text = (
        "## Judul\n"
        "| A | B |\n"
        "| --- | --- |\n"
        "| 1 | 2 |\n"
        "* butir\n"
        "1. satu\n"
    )
    result = plain.plain_text(text)
    assert "|" not in result and "---" not in result
    assert "##" not in result and "* " not in result and "1. " not in result
    assert "Judul" in result
    assert "A\nB" in result
    assert "butir" in result and "satu" in result


def test_plain_line_menjaga_pipa_escape():
    assert plain.plain_line("| a \\| b | c |") == "a | b\nc"


def test_build_document_menulis_view_dan_lampiran(tmp_path, monkeypatch):
    structured = tmp_path / "structured"
    target = tmp_path / "structured-plain"
    structured.mkdir()
    monkeypatch.setattr(common, "STRUCTURED_DIR", structured)
    monkeypatch.setattr(common, "STRUCTURED_PLAIN_DIR", target)
    (structured / "dok.md").write_text(
        "---\njudul: Uji\nvarian: terstruktur-b1\n---\n\n"
        "<!-- halaman 1 -->\n\n## Judul\n| A | B |\n| --- | --- |\n| 1 | 2 |\n\n"
        "<!-- halaman 2 -->\n\nTeks dua\n\n## Lampiran OCR\n\nisi ocr\n",
        encoding="utf-8",
    )
    path, pages = plain.build_document("dok")
    assert pages == 2
    text = (target / "dok.md").read_text(encoding="utf-8")
    assert "varian: terstruktur-plain-l3" in text
    assert "<!-- halaman 1 -->" in text and "<!-- halaman 2 -->" in text
    assert "| A | B |" not in text
    assert "A\nB" in text
    assert "## Lampiran OCR" in text and "isi ocr" in text
