import build_semantic_seed as seed
import common


def test_layout_title_dari_region_dan_geometry():
    geometry_page = {
        "blocks": [
            {"id": 1, "type": "text",
             "lines": [{"text": "Judul"}, {"text": "Halaman"}]},
            {"id": 2, "type": "text", "lines": [{"text": "Bukan judul"}]},
        ]
    }
    layout_page = {
        "regions": [
            {"role": "title", "block_ids": [1]},
            {"role": "body", "block_ids": [2]},
        ]
    }
    assert seed.layout_title(geometry_page, layout_page) == "Judul Halaman"


def test_page_map_membaca_dan_mengabaikan_halaman_tanpa_nomor(tmp_path):
    path = tmp_path / "layout.json"
    path.write_text(
        '{"pages": [{"page": 1, "archetype": "TABLE"}, {"archetype": "X"}]}',
        encoding="utf-8",
    )
    mapping = seed.page_map(path)
    assert mapping[1]["archetype"] == "TABLE"
    assert len(mapping) == 1


def test_page_map_file_tidak_ada(tmp_path):
    assert seed.page_map(tmp_path / "hilang.json") == {}


def test_context_default_normalized_untuk_seed(monkeypatch):
    monkeypatch.delenv(common.CONTEXT_SOURCE_ENV, raising=False)
    assert common.context_source() == "normalized"
