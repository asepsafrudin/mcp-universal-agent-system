"""Uji regresi untuk generator paparan deterministik 12 slide (Multi-Mesin Payload + DeckCraft)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = WORKSPACE_DIR / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import build_paparan_deckcraft as bpd  # noqa: E402


def _load_real_inputs():
    status = json.loads(bpd.DEFAULT_STATUS_JSON.read_text(encoding="utf-8"))
    peta = bpd.load_peta_payload()
    with bpd.DEFAULT_STRICT_PRESENTASI.open(encoding="utf-8") as f:
        pres = [json.loads(line) for line in f if line.strip()]
    with bpd.DEFAULT_MASTER_JSONL.open(encoding="utf-8") as f:
        master = {
            r["id_usulan"]: r
            for r in (json.loads(l) for l in f if l.strip())
            if r.get("id_usulan")
        }
    return status, peta, pres, master


def test_build_payload_12_slides_integrity():
    """Pastikan payload terstruktur memuat seluruh angka kanonik dashboard, pasal krusial, dan lampiran."""
    status, peta, pres, master = _load_real_inputs()
    payload = bpd.build_payload(status, peta, pres, master)

    assert payload["meta"]["total_slides"] == 12
    assert payload["slide_03_pemangku_kepentingan"]["pemda"]["usulan"] == 581
    assert payload["slide_03_pemangku_kepentingan"]["kl"]["usulan"] == 188
    assert len(payload["slide_06_08_pasal_krusial"]) == 5
    assert payload["slide_06_08_pasal_krusial"][0]["pasal"] == "Pasal 12"

    harm = payload["slide_09_10_harmonisasi_urusan"]
    assert harm["n_bidang"] == 35
    assert harm["n_usulan"] == 322
    assert harm["n_bidang_baru"] == 3
    assert harm["n_usulan_bidang_baru"] == 15
    assert harm["n_lintas_bidang"] == 4

    sub = payload["slide_11_12_sub_urusan_baru"]
    assert sub["total_usulan"] == 14
    assert sub["n_baru"] == 10
    assert sub["n_penambahan"] == 4


def test_build_commands_12_slides_vibrant_design_system():
    """Pastikan 12 slide valid JSON, memakai tema cerah, dan mengikuti Design System."""
    status, peta, pres, master = _load_real_inputs()
    payload = bpd.build_payload(status, peta, pres, master)
    lines = bpd.build_commands(payload)
    cmd_lines = [l for l in lines if l.strip() and not l.lstrip().startswith("#")]

    parsed: list[tuple[str, dict]] = []
    for line in cmd_lines:
        if "=" in line:
            name, raw_json = line.split("=", 1)
            parsed.append((name, json.loads(raw_json)))
        else:
            parsed.append((line.strip(), {}))

    slide_starts = [n for n, _ in parsed if n in ("slide.layout", "slide.new")]
    assert len(slide_starts) == 12, f"Harusnya 12 slide, dapat {len(slide_starts)}"

    for idx, (name, params) in enumerate(parsed):
        if name == "shape.insert" and params.get("preset") == "roundRect":
            assert parsed[idx + 1][0] == "shape.smoothCorners"

    table_count = sum(1 for n, _ in parsed if n == "insert.table")
    assert table_count == 4  # Slide 5, Slide 10, Slide 11, Slide 12

    # Audit bahasa baku: pastikan tidak ada singkatan informal pada teks slide
    joined = "\n".join(cmd_lines)
    for forbidden in ("Pemprov ", "Pemkab ", "Pemkot ", " dok ", "HITL", "ESDM", "GWPP", "KKP", "Komdigi", "Kemensos", "Kemnaker"):
        assert forbidden not in joined, f"Ditemukan singkatan tidak baku: {forbidden!r}"


def test_cli_dry_run_exports_payload_and_commands(tmp_path: Path, monkeypatch):
    """Pastikan --dry-run menulis paparan_payload.json dan paparan_uu23_commands.txt."""
    monkeypatch.setattr(
        sys,
        "argv",
        ["build_paparan_deckcraft.py", "--out-dir", str(tmp_path), "--dry-run"],
    )
    rc = bpd.main()
    assert rc == 0
    assert (tmp_path / "paparan_payload.json").exists()
    assert (tmp_path / "paparan_uu23_commands.txt").exists()


def test_auto_paged_table_splits_into_multiple_slides():
    """Pastikan tabel melebihi max_rows_per_slide otomatis terpecah ke beberapa slide."""
    rows = [[f"Sub-{i}", f"Bidang {i}", "Sub-Urusan Baru"] for i in range(14)]
    cmds = bpd.add_paged_table_slides(
        title="Uji Sub-Urusan",
        subtitle="Subjudul",
        headers=["Sub", "Bidang", "Kategori"],
        rows=rows,
        col_widths=[414, 240, 210],
        start_slide_num=11,
        total_slides=12,
        accent_color="#7C3AED",
        max_rows_per_slide=7,
    )
    slide_headers = [c for c in cmds if c.startswith("slide.new=")]
    assert len(slide_headers) == 2
    assert any("(1/2)" in c for c in cmds)
    assert any("(2/2)" in c for c in cmds)
