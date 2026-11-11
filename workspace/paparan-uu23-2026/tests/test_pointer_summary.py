import json
import re
from pathlib import Path

import build_pointer_summary as bps

EVIDENCE_ID_RE = re.compile(r"\[[a-z0-9-]+ hlm \d+ · (?:data|kutipan)\[\d+\]\]")
EVIDENCE_ROW_RE = re.compile(r"^\| `(?:data|kutipan)\[\d+\]` \|")
STATUS_RESIDUAL = {"L0_GAP", "PARAFRASE", "TIDAK_LITERAL", "TURUNAN", "NO_QUOTE"}


def record(page, path, teks, status, kategori="data", catatan=None, konteks=None, hukum=None):
    sumber = None
    if status in {"OK", "NO_REGION"}:
        sumber = {
            "halaman": page,
            "level": "REGION" if status == "OK" else "PAGE",
            "region_id": "body" if status == "OK" else None,
            "bbox": [1.0, 2.0, 3.0, 4.0] if status == "OK" else None,
            "kutipan_verbatim": teks,
        }
    return {
        "doc": "uji",
        "page": page,
        "card_path": path,
        "kategori": kategori,
        "teks": teks,
        "konteks": konteks,
        "status": status,
        "sumber": sumber,
        "rujukan_hukum": hukum or [],
        "catatan": catatan,
    }


def write_fixture(base: Path, slug: str, records: list[dict], cards: dict[int, dict]) -> tuple[Path, Path]:
    pointer_dir = base / "pointers"
    semantic_dir = base / "semantic"
    pointer_dir.mkdir(parents=True, exist_ok=True)
    semantic_dir.mkdir(parents=True, exist_ok=True)
    (pointer_dir / f"{slug}.jsonl").write_text(
        "".join(json.dumps(rec, ensure_ascii=False) + "\n" for rec in records),
        encoding="utf-8",
    )
    (semantic_dir / f"{slug}.json").write_text(
        json.dumps({"slug": slug, "model_cards": {str(page): {"card": card} for page, card in cards.items()}}),
        encoding="utf-8",
    )
    return pointer_dir, semantic_dir


def test_id_bukti_dan_residual_terpisah(tmp_path):
    records = [
        record(1, "data[0]", "Angka anggaran Rp158,40 miliar pada tahun 2023", "OK"),
        record(1, "data[1]", "Rp506.560,74", "L0_GAP", catatan="nilai hanya ada di citra halaman"),
        record(1, "data[2]", "86,07", "NO_REGION", catatan="cocok ke token angka berdiri sendiri"),
        record(1, "kutipan[0]", "Kutipan verbatim panjang yang membuktikan klaim pada halaman ini.", "OK",
               kategori="kutipan"),
        record(2, "data[0]", "Parafrase tanpa teks L0", "PARAFRASE", catatan="kartu menulis parafrase"),
    ]
    cards = {
        1: {"judul": "PDRB & IPM", "inti_pesan": "Ringkasan kartu uji.", "poin": ["a", "b"],
            "data": [], "kutipan": []},
        2: {"judul": "Halaman residual", "inti_pesan": "", "poin": [], "data": [], "kutipan": []},
        3: {"judul": "Kartu kosong", "inti_pesan": "", "poin": [], "data": [], "kutipan": []},
    }
    pointer_dir, semantic_dir = write_fixture(tmp_path, "uji", records, cards)
    text, totals = bps.render(["uji"], pointer_dir, semantic_dir)

    assert totals == {
        "kartu": 3, "pointer": 5, "bukti": 3, "ok": 2, "no_region": 1,
        "residual": 2, "catatan": 1,
    }
    assert "Kartu tanpa butir" in text
    assert "| uji | 3 | Kartu kosong |" in text
    assert "Konteks kartu (tanpa pointer, bukan bukti)" in text

    evidence_rows = [
        line for line in text.splitlines()
        if EVIDENCE_ROW_RE.match(line) and ("`OK`" in line or "`NO_REGION`" in line)
    ]
    assert len(evidence_rows) == 3
    for line in evidence_rows:
        assert EVIDENCE_ID_RE.search(line), line

    residual_table = text.split("### Residual dokumen", 1)[1]
    for status in ("L0_GAP", "PARAFRASE"):
        assert f"| `{status}` |" in residual_table
    evidence_part = text.split("### Residual dokumen", 1)[0]
    assert "| `L0_GAP` |" not in evidence_part
    assert "| `PARAFRASE` |" not in evidence_part


def test_catatan_audit_inline_dan_tabel(tmp_path):
    refs = [{"teks": "Pasal 245", "kode": "PASAL_SEBAGIAN_DICABUT", "status": "SEBAGIAN",
             "oleh": "UU-1-2022 Pasal 189 ayat (1)", "pesan": "sebagian dicabut"}]
    refs_berlaku = [{"teks": "Pasal 242 ayat (3)", "kode": "OK", "status": "BERLAKU",
                     "oleh": None, "pesan": None}]
    records = [
        record(1, "data[0]", "12", "NO_REGION", catatan="cocok ke token angka berdiri sendiri (label sumbu)"),
        record(1, "kutipan[0]", "Pasal 245 mengatur evaluasi rancangan Perda oleh Menteri.", "OK",
               kategori="kutipan", hukum=refs),
        record(1, "kutipan[1]", "Pasal 242 ayat (3) mengatur nomor register Perda.", "OK",
               kategori="kutipan", hukum=refs_berlaku),
    ]
    cards = {1: {"judul": "Evaluasi", "inti_pesan": "Evaluasi Perda.", "poin": [], "data": [], "kutipan": []}}
    pointer_dir, semantic_dir = write_fixture(tmp_path, "uji", records, cards)
    text, _ = bps.render(["uji"], pointer_dir, semantic_dir)

    assert "| `angka` |" in text
    assert "### Catatan audit dokumen (1)" in text
    assert "`SEBAGIAN` Pasal 245 → UU-1-2022 Pasal 189 ayat (1)" in text
    assert "BERLAKU 1" in text
    assert "`BERLAKU` Pasal 242" not in text


def test_ringkasan_dokumen_maksimal_lima_poin(tmp_path):
    records = [
        record(page, "kutipan[0]", f"Kutipan bukti halaman {page} yang cukup panjang untuk ringkasan.", "OK",
               kategori="kutipan")
        for page in range(1, 8)
    ]
    cards = {
        page: {"judul": f"Halaman {page}", "inti_pesan": "", "poin": [], "data": [], "kutipan": []}
        for page in range(1, 8)
    }
    pointer_dir, semantic_dir = write_fixture(tmp_path, "uji", records, cards)
    text, _ = bps.render(["uji"], pointer_dir, semantic_dir)

    summary = text.split("### Ringkasan dokumen", 1)[1].split("### hlm", 1)[0]
    points = [line for line in summary.splitlines() if line.startswith("- ")]
    assert len(points) == bps.SUMMARY_POINTS
    for line in points:
        assert EVIDENCE_ID_RE.search(line), line


def test_render_deterministik(tmp_path):
    records = [
        record(2, "data[0]", "Nilai 2026 pada halaman dua yang cukup panjang.", "OK"),
        record(1, "data[0]", "Nilai kedua yang juga cukup panjang untuk ringkasan.", "NO_REGION"),
    ]
    cards = {
        1: {"judul": "Satu", "inti_pesan": "", "poin": [], "data": [], "kutipan": []},
        2: {"judul": "Dua", "inti_pesan": "", "poin": [], "data": [], "kutipan": []},
    }
    pointer_dir, semantic_dir = write_fixture(tmp_path, "uji", records, cards)
    first, _ = bps.render(["uji"], pointer_dir, semantic_dir)
    second, _ = bps.render(["uji"], pointer_dir, semantic_dir)
    assert first == second


def test_baseline_data_nyata():
    slugs = bps.all_slugs()
    text, totals = bps.render(slugs, bps.POINTER_DIR, bps.SEMANTIC_DIR)

    assert len(slugs) == 17
    assert totals == {
        "kartu": 232, "pointer": 984, "bukti": 969, "ok": 487, "no_region": 308,
        "residual": 15, "catatan": 270,
    }
    assert "- Residual: **15** (`L0_GAP` 11 · `NO_QUOTE` 1 · `PARAFRASE` 3)" in text
    assert "16 tanpa butir" in text

    residual_rows = [
        line for line in text.split("### Residual dokumen", 1)[1].splitlines()
        if line.startswith("| ") and any(f"`{status}`" in line for status in STATUS_RESIDUAL)
    ]
    assert len(residual_rows) == 15

    evidence_rows = [
        line for line in text.splitlines()
        if EVIDENCE_ROW_RE.match(line)
    ]
    assert len(evidence_rows) == 969
    for line in evidence_rows:
        assert EVIDENCE_ID_RE.search(line), line
