"""TASK-232 — guard tabel naratif KL-07 dan reklasifikasi ke KAJIAN_NARATIF."""

import importlib.util
import json
from pathlib import Path

import pytest

_DATA_ATOMIK = (
    Path(__file__).resolve().parents[1]
    / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
)
pytestmark = pytest.mark.skipif(
    not _DATA_ATOMIK.is_file(),
    reason=("butuh storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json "
            "(tidak tersedia di runner CI)"),
)

ROOT = Path(__file__).resolve().parents[1]


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


atom = _load("scripts/atomize_saran_kl_squad2.py", "atomize_kl_232")
gen = _load("workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py", "gen_232")
script = _load("scripts/reclassify_narrative_kl07.py", "reclassify_232")


def test_narrative_table_target_is_kajian():
    header = ["NO", "GAMBARAN MASALAH", "RUMUSAN PENGUATAN", "URGENSI KEMENDESAKAN"]
    assert atom.table_target(header, is_lamp=False, is_ting=False, is_pasal=False, batang=False) == "KAJIAN_NARATIF"


def test_matrix_table_target_stays_lampiran():
    header = ["NO", "SUB URUSAN", "PUSAT", "PROVINSI", "KABUPATEN/KOTA"]
    assert atom.table_target(header, is_lamp=True, is_ting=False, is_pasal=False, batang=False) == "LAMPIRAN_URUSAN"


def test_pasal_table_target_stays_batang():
    header = ["PASAL", "SUBSTANSI", "USULAN"]
    assert atom.table_target(header, is_lamp=False, is_ting=False, is_pasal=True, batang=False) == "BATANG_TUBUH"


def test_lookup_sub_rejects_sub_bidang_without_ref():
    bm, _, _ = gen.load_lampiran_baseline()
    label = "Sub bidang Penempatan Tenaga Kerja Dan Perluasan Kesempatan Kerja"
    assert gen.lookup_sub({"sub_bidang_urusan": label}, "G", bm) is None
    explicit = {
        "sub_bidang_urusan": label,
        "naskah_asli_ref": {"bidang_kode": "G", "sub_urusan": "Penempatan Tenaga Kerja"},
    }
    assert gen.lookup_sub(explicit, "G", bm)["nama"] == "Penempatan Tenaga Kerja"
    normal = {"sub_bidang_urusan": "Penempatan Tenaga Kerja"}
    assert gen.lookup_sub(normal, "G", bm)["nama"] == "Penempatan Tenaga Kerja"


def test_kl07_records_reclassified():
    records = json.loads(
        (ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json").read_text(encoding="utf-8")
    )
    by_id = {r["id_usulan"]: r for r in records}
    for rid in script.IDS:
        rec = by_id[rid]
        assert rec["target_uu23"] == "KAJIAN_NARATIF"
        assert rec["kelas_lampiran"] == "KAJIAN_NARATIF"
        assert rec["halaman_sumber"] == script.NEW_PAGE
        assert not any(rec.get(k) for k in ("kewenangan_pusat", "kewenangan_provinsi", "kewenangan_kab_kota"))
    assert script.plan(records)["changes"] == []
    assert script.plan(records)["errors"] == []


def test_batch_kl07_matches_master():
    master = json.loads(
        (ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json").read_text(encoding="utf-8")
    )
    batch = [
        json.loads(line)
        for line in (ROOT / "storage/processed/saran_masukan_atomik/json/batch_kl_squad2.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    mb = {r["id_usulan"]: r for r in master}
    bb = {r["id_usulan"]: r for r in batch}
    for rid in script.IDS:
        for key in ("target_uu23", "kelas_lampiran", "halaman_sumber"):
            assert bb[rid].get(key) == mb[rid].get(key)
