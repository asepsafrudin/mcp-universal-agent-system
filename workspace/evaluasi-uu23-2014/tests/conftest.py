import importlib.util
from pathlib import Path

import pytest

BASE = Path("/home/aseps/MCP")
GEN_PATH = BASE / "workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py"
BASELINE_SNAPSHOT = BASE / "storage/reports/task-223_resolver_baseline.json"
REGRESSION_SNAPSHOT = BASE / "storage/reports/task-223_resolver_regression.json"
MASTER = BASE / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"


@pytest.fixture(scope="session")
def gen():
    spec = importlib.util.spec_from_file_location("gen_resolver_test", GEN_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="session")
def ctx(gen):
    records = gen.load_atomik()
    bidang_map, canon_norm, sub2kode = gen.load_lampiran_baseline()
    pasal_map, _ = gen.load_naskah_asli()
    meta_map = gen.load_metadata()
    lamp = [r for r in records if (r.get("target_uu23") or "").upper() == "LAMPIRAN_URUSAN"]
    return {
        "records": records,
        "bidang_map": bidang_map,
        "canon_norm": canon_norm,
        "sub2kode": sub2kode,
        "pasal_map": pasal_map,
        "meta_map": meta_map,
        "lamp": lamp,
    }


@pytest.fixture(scope="session")
def rendered(gen, ctx):
    doc, stats = gen.render_strict(
        ctx["records"], ctx["pasal_map"], ctx["bidang_map"],
        ctx["canon_norm"], ctx["sub2kode"], ctx["meta_map"],
        gen.load_strict_map(),
    )
    return doc, stats


@pytest.fixture(scope="session")
def snapshots():
    import json

    with open(BASELINE_SNAPSHOT, "r", encoding="utf-8") as f:
        base = json.load(f)
    with open(REGRESSION_SNAPSHOT, "r", encoding="utf-8") as f:
        reg = json.load(f)
    return {
        "base": {r["id_usulan"]: r for r in base["record"]},
        "reg": {r["id_usulan"]: r for r in reg["record"]},
        "meta": reg["klasifikasi"],
    }


@pytest.fixture(scope="session")
def master_count():
    import json

    with open(MASTER, "r", encoding="utf-8") as f:
        return len(json.load(f))
