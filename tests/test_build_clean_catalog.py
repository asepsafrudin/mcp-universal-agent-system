"""Unit tests untuk build_clean_catalog.py (Fase A pembersihan data & normalisasi struktur)."""

import json
from pathlib import Path
import sys

APP_DIR = Path(__file__).resolve().parents[1] / "apps" / "gdrive-index"
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import build_clean_catalog as bcc  # noqa: E402


def test_normalize_ocr_text_structure_fixes_fullwidth_and_unwraps_lines():
    raw = (
        "ＳＡＬＩＮＡＮ\n"
        "MENTERI DALAM NEGERI\n"
        "TENTANG\n"
        "Pembentukan Satuan Tugas\n"
        "Tingkat Pusat\n"
        "Menimbang : bahwa dalam rangka\n"
        "pelaksanaan tugas perlu\n"
        "menetapkan keputusan.\n"
    )
    cleaned = bcc.normalize_ocr_text_structure(raw)
    assert "SALINAN" in cleaned
    assert "Pembentukan Satuan Tugas Tingkat Pusat" in cleaned
    assert "\n\nMenimbang : bahwa dalam rangka pelaksanaan tugas perlu menetapkan keputusan." in cleaned


def test_se_sj_with_uu_citation_is_not_misclassified_as_uu(tmp_path: Path):
    ocr_dir = tmp_path / "ocr_text"
    files_dir = tmp_path / "files"
    verified_dir = tmp_path / "verified"
    ocr_dir.mkdir()
    files_dir.mkdir()
    verified_dir.mkdir()

    (ocr_dir / "se_sj_001.json").write_text(
        json.dumps({
            "file_id": "se_sj_001",
            "sha256": "sha_se_1",
            "page_count": 2,
            "ocr_page_count": 1,
            "pages": [
                {
                    "page": 1,
                    "source": "ocr",
                    "text": (
                        "MENTERI DALAM NEGERI\n"
                        "NOMOR 500.7/2702/SJ\n"
                        "Dalam rangka pelaksanaan Undang-Undang Nomor 23 Tahun 2014\n"
                        "Perihal: Penanganan Perlintasan Sebidang\n"
                    ),
                },
                {
                    "page": 2,
                    "source": "ocr",
                    "text": "Jakarta, 21 Mei 202s\nMENTERI DALAM NEGERI\nM. TITO KARNAVIAN",
                },
            ],
        }),
        encoding="utf-8",
    )

    out_path = tmp_path / "catalog_clean.json"
    result = bcc.build_clean_catalog(
        files_dir=files_dir,
        ocr_dir=ocr_dir,
        verified_dir=verified_dir,
        cache_file=tmp_path / "cache.json",
        readme_path=tmp_path / "README.md",
        output_path=out_path,
    )

    item = result["items"][0]
    assert item["jenis_produk"] == "SE"
    assert item["hierarki_level"] == 11
    assert item["nomor"] == "500.7/2702/SJ"
    assert "Penanganan Perlintasan Sebidang" in item["tentang"]
    assert item["tanggal_iso"] == "2025-05-21"
    assert "M. Tito Karnavian" in item["pejabat_penandatangan"]
