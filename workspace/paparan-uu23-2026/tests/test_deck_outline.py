import json
import re
from pathlib import Path

import build_deck_outline as bdo
import build_source_manifest as bsm

EVIDENCE_ID_RE = re.compile(r"\[SRC-\d{3} · hlm \d+ · (?:data|kutipan|poin|anomali|inti_pesan|judul)(?:\[\d+\])?\]")
RESIDUAL_STATUS = {"L0_GAP", "PARAFRASE", "TIDAK_LITERAL", "TURUNAN"}


def record(page, path, teks, status, bbox=None, region="body", catatan=None, hukum=None):
    sumber = {
        "region_id": region if status == "OK" else None,
        "bbox": bbox if status == "OK" else None,
        "kutipan_verbatim": teks,
    }
    return {
        "doc": "uji",
        "page": page,
        "card_path": path,
        "kategori": path.split("[")[0],
        "teks": teks,
        "status": status,
        "sumber": sumber,
        "rujukan_hukum": hukum or [],
        "catatan": catatan,
    }


def fixture(tmp_path: Path, records: list[dict], cards: dict[int, dict]) -> dict:
    (tmp_path / "pointers").mkdir(parents=True)
    (tmp_path / "semantic").mkdir(parents=True)
    (tmp_path / "pointers" / "uji.jsonl").write_text(
        "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in records),
        encoding="utf-8",
    )
    (tmp_path / "semantic" / "uji.json").write_text(
        json.dumps({"slug": "uji", "model_cards": {str(page): {"card": card} for page, card in cards.items()}}),
        encoding="utf-8",
    )
    return {
        "schema_version": "1.0.0",
        "count": 1,
        "sources": [
            {
                "source_id": "SRC-001",
                "slug": "uji",
                "format": ".pdf",
                "sha256": "0" * 64,
                "halaman_atau_slide": 3,
                "jumlah_kartu": len(cards),
                "selisih_kartu_halaman": 3 - len(cards),
                "pemilik_kandidat": {
                    "nama": "Nama Uji",
                    "institusi": "Institusi Uji",
                    "jabatan": None,
                    "bukti_halaman": 1,
                    "kutipan": "Nama Uji",
                    "sumber_bukti": "l0_teks_halaman_1",
                    "terverifikasi": False,
                    "status": "kandidat",
                    "catatan": "",
                },
            }
        ],
    }


def test_bullet_bukti_ber_id_dan_residual_terpisah(tmp_path):
    records = [
        record(1, "kutipan[0]", "Kutipan bukti dengan region pada halaman satu.", "OK", bbox=[1, 2, 3, 4]),
        record(1, "data[0]", "158,40", "NO_REGION", catatan="cocok ke token angka berdiri sendiri"),
        record(1, "data[1]", "Parafrase tanpa teks L0", "PARAFRASE", catatan="kartu menulis parafrase"),
        record(2, "data[0]", "Hanya residual di halaman dua", "L0_GAP"),
    ]
    cards = {
        1: {"judul": "Judul Uji", "data": [{"nilai": "158,40"}], "kutipan": ["Kutipan bukti"]},
        2: {"judul": "Halaman residual", "data": [{"nilai": "x"}], "kutipan": []},
    }
    registry = fixture(tmp_path, records, cards)
    text, totals = bdo.render(registry, tmp_path / "pointers", tmp_path / "semantic")

    assert totals["slide"] == 1
    assert totals["bukti"] == 2
    assert totals["residual"] == 2

    bullets = [line for line in text.splitlines() if line.startswith("- ")]
    assert len(bullets) == 2
    for line in bullets:
        assert EVIDENCE_ID_RE.search(line), line

    ok_line = next(line for line in bullets if "`OK`" in line)
    nr_line = next(line for line in bullets if "`NO_REGION`" in line)
    assert "bbox `1,2,3,4`" in ok_line
    assert "bbox" not in nr_line
    assert "halaman saja" in nr_line
    assert "Parafrase tanpa teks L0" not in "\n".join(bullets)

    residual_section = text.split("## Residual (bukan bukti)", 1)[1]
    assert "`PARAFRASE`" in residual_section
    assert "`L0_GAP`" in residual_section
    assert "`SRC-001 · hlm 2`" in text


def test_slide_hanya_untuk_halaman_berbukti(tmp_path):
    records = [
        record(1, "kutipan[0]", "Bukti halaman satu.", "OK", bbox=[1, 2, 3, 4]),
        record(2, "data[0]", "Residual saja.", "TIDAK_LITERAL"),
    ]
    cards = {
        1: {"judul": "Satu", "data": [], "kutipan": ["Bukti"]},
        2: {"judul": "Dua", "data": ["x"], "kutipan": []},
        3: {"judul": "Tiga", "data": [], "kutipan": []},
    }
    registry = fixture(tmp_path, records, cards)
    text, totals = bdo.render(registry, tmp_path / "pointers", tmp_path / "semantic")

    assert totals["slide"] == 1
    assert "## S-001" in text
    assert "## S-002" not in text
    assert "`SRC-001 · hlm 2`" in text
    assert "1 kartu** tidak memiliki butir" in text or "**1 kartu** tidak memiliki butir" in text


def test_render_deterministik(tmp_path):
    records = [record(1, "kutipan[0]", "Bukti stabil.", "OK", bbox=[1, 2, 3, 4])]
    cards = {1: {"judul": "Satu", "data": [], "kutipan": ["Bukti"]}}
    registry = fixture(tmp_path, records, cards)
    first, _ = bdo.render(registry, tmp_path / "pointers", tmp_path / "semantic")
    second, _ = bdo.render(registry, tmp_path / "pointers", tmp_path / "semantic")
    assert first == second


def test_outline_nyata_214_slide_dan_971_bukti():
    registry = bsm.build_registry()
    text, totals = bdo.render(registry)

    assert len(registry["sources"]) == 17
    assert totals == {
        "kartu": 232,
        "kartu_berbutir": 216,
        "kartu_tanpa_butir": 16,
        "halaman_berbukti": 215,
        "bukti": 969,
        "ok": 487,
        "no_region": 308,
        "residual": 15,
        "pemilik_terverifikasi": 0,
        "slide": 215,
    }

    slides = [line for line in text.splitlines() if line.startswith("## S-")]
    bullets = [line for line in text.splitlines() if line.startswith("- ")]
    assert len(slides) == 215
    assert len(bullets) == 969
    assert text.count("**Sumber:**") == 215
    for line in bullets:
        assert EVIDENCE_ID_RE.search(line), line
    assert not [line for line in bullets if "NO_REGION" in line and "bbox" in line]

    residual_section = text.split("## Residual (bukan bukti)", 1)[1].split("## Kartu tanpa bukti", 1)[0]
    residual_rows = [line for line in residual_section.splitlines() if line.startswith("| SRC-")]
    assert len(residual_rows) == 15
    for status in {"L0_GAP", "PARAFRASE", "NO_QUOTE"}:
        assert f"`{status}`" in residual_section

    assert "`SRC-009 · hlm 11`" in text
    assert "| Sumber (SRC) | 17 |" in text
    assert "| Pemilik terverifikasi | 0/17 |" in text
    assert "Bukti hlm 1" in text
    assert "OCR hlm 1" in text
    assert "**PPTX:**" in text
    assert "verifikasi lisensi dan kredit" in text


def test_berkas_outline_sesuai_render():
    path = Path(bdo.DEFAULT_OUT)
    if not path.exists():
        return
    expected, _ = bdo.render(bsm.build_registry())
    assert path.read_text(encoding="utf-8") == expected
