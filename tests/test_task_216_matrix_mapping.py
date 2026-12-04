"""TASK-216 Fase 3: guard resolusi baseline matriks redline."""
import copy
import importlib.util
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
GEN = ROOT / "workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py"


def _load_gen():
    spec = importlib.util.spec_from_file_location("gen_matriks_v4", GEN)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def g():
    return _load_gen()


@pytest.fixture(scope="module")
def ctx(g):
    bidang_map, canon_norm, _ = g.load_lampiran_baseline()
    records = {r["id_usulan"]: r for r in g.load_atomik(include_merged=True)}
    return bidang_map, canon_norm, records


def test_generic_kesehatan_is_rejected(g, ctx):
    bidang_map, _, _ = ctx
    assert g._best_sub(bidang_map["B"]["subs"], g.norm_sub("Kesehatan")) is None


def test_descriptive_rs_label_is_rejected(g, ctx):
    bidang_map, _, _ = ctx
    label = "Klasifikasi Rumah Sakit berdasarkan kelas A, B, C, D dan jenis RS Umum/RS Khusus"
    assert g._best_sub(bidang_map["B"]["subs"], g.norm_sub(label)) is None


def test_exact_sub_still_matches(g, ctx):
    bidang_map, _, _ = ctx
    hit = g._best_sub(bidang_map["B"]["subs"], g.norm_sub("Upaya Kesehatan"))
    assert hit is not None and hit["nama"] == "Upaya Kesehatan"


def test_02_088_uses_explicit_ref(g, ctx):
    bidang_map, canon_norm, records = ctx
    rec = records["SARM-DAERAH-02-088"]
    kode, method = g.resolve_bidang(rec, canon_norm, bidang_map)
    assert (kode, method) == ("B", "naskah_asli_ref")
    assert g.lookup_sub(rec, kode, bidang_map)["nama"] == "Upaya Kesehatan"


def test_02_088_baseline_has_both_rs_clauses(g, ctx):
    bidang_map, canon_norm, records = ctx
    rec = records["SARM-DAERAH-02-088"]
    kode, _ = g.resolve_bidang(rec, canon_norm, bidang_map)
    text = " ".join(g.lookup_sub(rec, kode, bidang_map)["teks_levels"].values())
    assert "izin rumah sakit kelas B" in text
    assert "izin rumah sakit kelas C dan D" in text


def test_global_override_false_positive_is_rejected(g, ctx):
    bidang_map, _, _ = ctx
    for label in ("Pengelolaan DAS", "Pengelolaan Kelautan"):
        sv = g.norm_sub(label)
        assert g._best_sub(bidang_map["X"]["subs"], sv) is None
        assert g._global_sub_match(sv, bidang_map, exact_only=True) == (None, None)


def test_fuzzy_llaj_still_matches(g, ctx):
    bidang_map, _, _ = ctx
    hit = g._best_sub(bidang_map["O"]["subs"], g.norm_sub("Lalu Lintas Angkutan Jalan"))
    assert hit is not None and hit["nama"] == "Lalu Lintas dan Angkutan Jalan (LLAJ)"


def test_generic_pendidikan_without_ref_is_rejected(g, ctx):
    bidang_map, canon_norm, records = ctx
    rec = copy.deepcopy(records["SARM-DAERAH-10-014"])
    rec.pop("sub_urusan_baseline", None)
    rec.pop("naskah_asli_ref", None)
    kode, _ = g.resolve_bidang(rec, canon_norm, bidang_map)
    assert g.lookup_sub(rec, kode, bidang_map) is None


@pytest.mark.parametrize("rid,kode,sub", [
    ("SARM-DAERAH-06-123", "BB", "Pengelolaan Daerah Aliran Sungai (DAS)"),
    ("SARM-KL-05-005", "Y", "Kelautan, Pesisir, dan Pulau-Pulau Kecil"),
    ("SARM-KL-05-006", "Y", "Kelautan, Pesisir, dan Pulau-Pulau Kecil"),
    ("SARM-KL-24-007", "Y", "Kelautan, Pesisir, dan Pulau-Pulau Kecil"),
    ("SARM-DAERAH-08-177", "BB", "Pengelolaan Hutan"),
    ("SARM-DAERAH-10-014", "A", "Manajemen Pendidikan"),
    ("SARM-DAERAH-10-017", "K", "Pembinaan dan pengawasan terhadap izin lingkungan dan izin perlindungan dan pengelolaan lingkungan hidup (PPLH)"),
])
def test_explicit_refs_scope_b(g, ctx, rid, kode, sub):
    bidang_map, canon_norm, records = ctx
    rec = records[rid]
    got_kode, method = g.resolve_bidang(rec, canon_norm, bidang_map)
    assert (got_kode, method) == (kode, "naskah_asli_ref")
    assert g.lookup_sub(rec, got_kode, bidang_map)["nama"] == sub
