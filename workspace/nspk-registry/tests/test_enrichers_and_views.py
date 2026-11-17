"""
workspace/nspk-registry/tests/test_enrichers_and_views.py
Integration tests untuk konektor enricher L4 dan konsistensi metrik SQL View L3.
"""

import sys
from pathlib import Path

MODULE_ROOT = Path(__file__).resolve().parents[1]
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

from connectors.evaluasi_uu23_enricher import EvaluasiUu23NspkEnricher  # noqa: E402
from connectors.korespondensi_enricher import fetch_nspk_inventory_from_db  # noqa: E402
from nspk_core.db import get_db  # noqa: E402


def test_audit_nspk_gap_32_urusan():
    gaps = EvaluasiUu23NspkEnricher.audit_nspk_gap()
    assert len(gaps) == 32
    codes = {g["kode"] for g in gaps}
    assert "A" in codes and "C" in codes and "FF" in codes
    for g in gaps:
        assert g["status_gap"] in ("LENGKAP", "PARSIAL", "RAWAN_VACUUM")


def test_get_nspk_for_urusan_c():
    res = EvaluasiUu23NspkEnricher.get_nspk_for_urusan("C")
    assert res["status"] == "success"
    assert res["bidang"]["kode"] == "C"
    assert res["total"] > 0
    assert isinstance(res["data"], list)


def test_korespondensi_enricher_inventory():
    res = fetch_nspk_inventory_from_db(bidang="C", limit=5)
    assert res["status"] == "success"
    assert res["total"] >= len(res["data"])
    assert len(res["data"]) <= 5


def test_l3_views_tri_fold_balance_bidang_c():
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT total_edges_draf, total_edges_tervalidasi,
                       alignment_index_pct, autonomy_erosion_score_pct, unfunded_mandate_ratio_pct
                FROM vw_nspk_indikator_urusan
                WHERE bidang_kode = 'C';
                """
            )
            row = cur.fetchone()
            assert row is not None
            draf, valid, ai, aes, umr = row
            assert valid >= 15
            total_pct = float(ai) + float(aes) + float(umr)
            assert abs(total_pct - 100.0) < 0.05
