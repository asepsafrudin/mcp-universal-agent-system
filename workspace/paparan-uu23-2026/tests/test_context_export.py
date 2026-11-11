import build_context_export as export
import common


def test_context_path_auto_memilih_structured(tmp_path, monkeypatch):
    for name in ("STRUCTURED_DIR", "NORMALIZED_DIR", "EXTRACT_DIR"):
        folder = tmp_path / name.lower()
        folder.mkdir()
        monkeypatch.setattr(common, name, folder)
    common.STRUCTURED_DIR.joinpath("dok.md").write_text("structured", encoding="utf-8")
    common.NORMALIZED_DIR.joinpath("dok.md").write_text("normalized", encoding="utf-8")
    common.EXTRACT_DIR.joinpath("dok.md").write_text("extracted", encoding="utf-8")

    monkeypatch.setenv(common.CONTEXT_SOURCE_ENV, "auto")
    assert common.context_path("dok") == common.STRUCTURED_DIR / "dok.md"
    assert common.context_path("dok", "normalized") == common.NORMALIZED_DIR / "dok.md"
    assert common.context_path("dok", "extracted") == common.EXTRACT_DIR / "dok.md"


def test_default_l3_memakai_normalized(tmp_path, monkeypatch):
    for name in ("STRUCTURED_DIR", "NORMALIZED_DIR"):
        folder = tmp_path / name.lower()
        folder.mkdir()
        monkeypatch.setattr(common, name, folder)
    common.STRUCTURED_DIR.joinpath("dok.md").write_text("s", encoding="utf-8")
    common.NORMALIZED_DIR.joinpath("dok.md").write_text("n", encoding="utf-8")
    monkeypatch.delenv(common.CONTEXT_SOURCE_ENV, raising=False)
    assert common.context_path("dok") == common.NORMALIZED_DIR / "dok.md"


def test_context_path_env_override(tmp_path, monkeypatch):
    for name in ("STRUCTURED_DIR", "NORMALIZED_DIR"):
        folder = tmp_path / name.lower()
        folder.mkdir()
        monkeypatch.setattr(common, name, folder)
    common.STRUCTURED_DIR.joinpath("dok.md").write_text("s", encoding="utf-8")
    common.NORMALIZED_DIR.joinpath("dok.md").write_text("n", encoding="utf-8")
    monkeypatch.setenv(common.CONTEXT_SOURCE_ENV, "normalized")
    assert common.context_path("dok") == common.NORMALIZED_DIR / "dok.md"


def test_context_path_fallback_ke_normalized(tmp_path, monkeypatch):
    for name in ("STRUCTURED_DIR", "NORMALIZED_DIR", "EXTRACT_DIR"):
        folder = tmp_path / name.lower()
        folder.mkdir()
        monkeypatch.setattr(common, name, folder)
    monkeypatch.delenv(common.CONTEXT_SOURCE_ENV, raising=False)
    assert common.context_path("hilang") == common.NORMALIZED_DIR / "hilang.md"


def test_page_records_membuang_komentar_dan_lampiran():
    markdown = (
        "---\nvarian: terstruktur-b1\n---\n\n"
        "<!-- halaman 1 -->\n<!-- arketipe: TABLE -->\n\nIsi satu\n\n"
        "| A | B |\n| --- | --- |\n| 1 | 2 |\n\n"
        "<!-- halaman 2 -->\n\nIsi dua\n\n"
        "## Lampiran OCR\n\nhasil ocr\n"
    )
    records = export.page_records("dok", markdown, {1: "TABLE", 2: "MIXED"})
    assert [record["page"] for record in records] == [1, 2]
    assert records[0]["archetype"] == "TABLE"
    assert records[1]["archetype"] == "MIXED"
    assert "<!--" not in records[0]["text"]
    assert "| A | B |" in records[0]["text"]
    assert "hasil ocr" not in "\n".join(record["text"] for record in records)
    assert len(records[0]["sha256"]) == 64


def test_frontmatter_data_membaca_varian():
    markdown = "---\nvarian: terstruktur-b1\njumlah_halaman: 2\n---\n\nisi"
    data = export.frontmatter_data(markdown)
    assert data["varian"] == "terstruktur-b1"
    assert data["jumlah_halaman"] == 2


