"""
workspace/nspk-registry/tests/test_write_gate.py
Unit & integration tests untuk RBAC State Machine dan Anti-Halusinasi pada NspkWriteGate.
"""

import sys
from pathlib import Path
import pytest

MODULE_ROOT = Path(__file__).resolve().parents[1]
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

from nspk_core.db import get_db  # noqa: E402
from nspk_core.gatekeeper.write_gate import (  # noqa: E402
    NspkWriteGate,
    StatusValidasi,
    UserRole,
)


def _get_sample_klausul():
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, teks_klausul FROM nspk_klausul_pasal WHERE length(teks_klausul) > 40 LIMIT 1;"
            )
            row = cur.fetchone()
            assert row is not None, "Harus ada minimal 1 klausul di nspk_klausul_pasal"
            return row[0], row[1]


def test_verify_exact_citation_matches_and_rejects_hallucination():
    klausul_id, teks = _get_sample_klausul()
    valid_quote = teks[:50]
    assert NspkWriteGate.verify_exact_citation(klausul_id, valid_quote) is True
    assert (
        NspkWriteGate.verify_exact_citation(
            klausul_id, "Kutipan fiktif hasil halusinasi yang tidak pernah ada di pasal"
        )
        is False
    )
    assert NspkWriteGate.verify_exact_citation(klausul_id, "abc") is False


def test_agent_cannot_bypass_exact_citation():
    klausul_id, _ = _get_sample_klausul()
    res = NspkWriteGate.create_or_update_edge(
        klausul_id=klausul_id,
        kode_lampiran_kanonik="TEST.01.KAB",
        bidang_kode="C",
        tipe_relasi="SEJALAN",
        user_id="test_agent",
        user_role=UserRole.AGENT,
        target_status=StatusValidasi.DRAF_MESIN,
        alasan_telaah="Uji tanpa kutipan",
        exact_citation=None,
        nomor_rilis="TEST-SUITE-ONLY",
    )
    assert res["success"] is False
    assert "Halusinasi" in res["error"] or "wajib" in res["error"]


def test_rbac_blocks_unauthorized_role_transitions():
    klausul_id, teks = _get_sample_klausul()
    with pytest.raises(PermissionError, match="RBAC Violation"):
        NspkWriteGate.create_or_update_edge(
            klausul_id=klausul_id,
            kode_lampiran_kanonik="TEST.02.KAB",
            bidang_kode="C",
            tipe_relasi="SEJALAN",
            user_id="test_agent",
            user_role=UserRole.AGENT,
            target_status=StatusValidasi.DIVALIDASI_G2,
            alasan_telaah="Agen mencoba langsung validasi G2",
            exact_citation=teks[:40],
            nomor_rilis="TEST-SUITE-ONLY",
        )

    with pytest.raises(PermissionError, match="RBAC Violation"):
        NspkWriteGate.create_or_update_edge(
            klausul_id=klausul_id,
            kode_lampiran_kanonik="TEST.02.KAB",
            bidang_kode="C",
            tipe_relasi="SEJALAN",
            user_id="analis_daerah_01",
            user_role=UserRole.ANALIS_DAERAH,
            target_status=StatusValidasi.DITETAPKAN,
            alasan_telaah="Daerah mencoba menetapkan langsung",
            nomor_rilis="TEST-SUITE-ONLY",
        )


def test_full_rbac_lifecycle_and_cleanup():
    klausul_id, teks = _get_sample_klausul()
    release_tag = "TEST-RBAC-LIFECYCLE"
    edge_id = None
    try:
        # 1. AGENT membuat DRAF_MESIN
        res_g1 = NspkWriteGate.create_or_update_edge(
            klausul_id=klausul_id,
            kode_lampiran_kanonik="C.99.TEST",
            bidang_kode="C",
            tipe_relasi="SEJALAN",
            user_id="agent_g1",
            user_role=UserRole.AGENT,
            target_status=StatusValidasi.DRAF_MESIN,
            alasan_telaah="Uji siklus hidup RBAC",
            exact_citation=teks[:40],
            nomor_rilis=release_tag,
        )
        assert res_g1["success"] is True
        edge_id = res_g1["edge_id"]

        # 2. ANALIS_KEMENDAGRI menaikkan ke DIVALIDASI_G2
        res_g2 = NspkWriteGate.create_or_update_edge(
            klausul_id=klausul_id,
            kode_lampiran_kanonik="C.99.TEST",
            bidang_kode="C",
            tipe_relasi="SEJALAN",
            user_id="analis_kemendagri",
            user_role=UserRole.ANALIS_KEMENDAGRI,
            target_status=StatusValidasi.DIVALIDASI_G2,
            alasan_telaah="Disetujui analis G2",
            nomor_rilis=release_tag,
            existing_edge_id=edge_id,
        )
        assert res_g2["success"] is True
        assert res_g2["status_validasi"] == "DIVALIDASI_G2"

        # 3. AGENT tidak menurunkan kembali edge yang sudah DIVALIDASI_G2
        res_rerun = NspkWriteGate.create_or_update_edge(
            klausul_id=klausul_id,
            kode_lampiran_kanonik="C.99.TEST",
            bidang_kode="C",
            tipe_relasi="SEJALAN",
            user_id="agent_g1",
            user_role=UserRole.AGENT,
            target_status=StatusValidasi.DRAF_MESIN,
            alasan_telaah="Rerun idempoten",
            exact_citation=teks[:40],
            nomor_rilis=release_tag,
        )
        assert res_rerun["success"] is True
        assert res_rerun["status_validasi"] == "DIVALIDASI_G2"
        assert res_rerun.get("preserved_validated") is True

        # 4. APPROVER_PIMPINAN menetapkan rilis
        res_final = NspkWriteGate.create_or_update_edge(
            klausul_id=klausul_id,
            kode_lampiran_kanonik="C.99.TEST",
            bidang_kode="C",
            tipe_relasi="SEJALAN",
            user_id="direktur_bangda",
            user_role=UserRole.APPROVER_PIMPINAN,
            target_status=StatusValidasi.DITETAPKAN,
            alasan_telaah="Ditetapkan pimpinan",
            nomor_rilis=release_tag,
            existing_edge_id=edge_id,
        )
        assert res_final["success"] is True
        assert res_final["status_validasi"] == "DITETAPKAN"
    finally:
        if edge_id is not None:
            with get_db() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "DELETE FROM nspk_edge_relasi WHERE id = %s AND nomor_rilis_dataset = %s;",
                        (edge_id, release_tag),
                    )
                conn.commit()
