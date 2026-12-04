"""TASK-231: verifikasi rekonstruksi EE, baseline 1-3, DD notes, dan guard."""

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
MASTER = ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
BASELINE = ROOT / "storage/reports/matriks_komparasi_lampiran_uu23.json"
SOURCE = ROOT / "storage/reports/saran_masukan_daerah_extracted/08_Prov_Sulawesi_Selatan_Surat_Penyampaian_Usulan_UU_Pemda.md"
LINTER = ROOT / "scripts/lint_sarmak_atomik.py"
REPAIR = ROOT / "scripts/repair_ee_perindustrian.py"


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_master_reconstruction_state():
    repair = _load(REPAIR, "repair_ee_task231")
    records = json.loads(MASTER.read_text(encoding="utf-8"))
    by = {r["id_usulan"]: r for r in records}
    # Baseline 788 (TASK-231). Data master bertumbuh sah seiring ingest daerah baru,
    # jadi yang dijaga adalah "tidak menyusut di bawah baseline", bukan angka beku.
    assert len(records) >= 788, f"records menyusut: {len(records)} < 788"
    assert "SARM-DAERAH-08-179" in by
    assert by["SARM-DAERAH-08-179"]["sub_bidang_urusan"] == "Infrastruktur Industri"
    assert "Infrastruktur Industri" in by["SARM-DAERAH-08-179"]["kewenangan_pusat"]
    for rid, key in (("SARM-DAERAH-08-116", "Pembina industri"),
                     ("SARM-DAERAH-08-117", "Penguatan kapasitas"),
                     ("SARM-DAERAH-08-118", "peningkatan daya saing Industri")):
        assert key in by[rid]["kewenangan_provinsi"]
        assert key in by[rid]["bunyi_rekomendasi_saran"]
    assert by["SARM-DAERAH-08-178"]["status_record"] == "DIGABUNG"
    assert by["SARM-DAERAH-08-178"]["digabung_ke"] == "SARM-DAERAH-08-110"
    assert by["SARM-DAERAH-08-110"]["pokok_masalah"] == repair.DD_NOTE_1
    assert by["SARM-DAERAH-08-111"]["pokok_masalah"] == repair.DD_NOTE_2


def test_baseline_ee_rows_1_to_3():
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    subs = {}
    for bidang in baseline["data_komparasi"]:
        if str(bidang.get("nama_bidang", "")).upper() == "PERINDUSTRIAN":
            subs = {s.get("nama_sub_urusan"): s for s in bidang["sub_urusan_list"]}
    per = subs["Perizinan"]["kewenangan_eksisting"]
    assert [b["huruf"] for b in per["pusat"]["butir"]] == ["a", "b", "c", "d"]
    assert [b["huruf"] for b in per["provinsi"]["butir"]] == ["a", "b", "c"]
    assert "Pemungutan" not in json.dumps(per)  # sanity: no cross-section text
    assert "Penetapan rencana induk" in subs["Perencanaan Pembangunan Industri"]["kewenangan_eksisting"]["pusat"]["butir"][0]["teks"]
    assert "sistem informasi industri nasional" in subs["Sistem Informasi Industri Nasional"]["kewenangan_eksisting"]["pusat"]["butir"][0]["teks"].lower()


def test_guard_captures_ee_and_zero_loss():
    lint = _load(LINTER, "lint_task231")
    records = json.loads(MASTER.read_text(encoding="utf-8"))
    assert lint.find_entity_loss(records) == {}
    labels = lint._source_entity_labels(SOURCE.read_text(encoding="utf-8"))
    ee = [label for _, label in labels if "Industri" in label or "Perizinan" in label]
    assert len(labels) >= 50
    assert any("Infrastruktur Industri" in x for x in ee)
