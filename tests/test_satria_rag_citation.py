"""test_satria_rag_citation.py — TASK-158.

Unit test ekspansi namespace RAG + validator citation enforcement.
Tidak menyentuh DB produksi (namespace dicek sebagai konstanta kode;
validator murni fungsi string).
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CORE_ROOT = REPO_ROOT / "core" / "mcp-unified"
for _p in (str(REPO_ROOT), str(CORE_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from integrations.whatsapp.legal_madya_handler import (  # noqa: E402
    CITATION_MARKERS,
    _rrf_fuse_rag_rows,
    enforce_rag_citation_on_reply,
    validate_rag_citation,
)

EXPECTED_NAMESPACES = {
    'evaluasi_regulasi', 'legal_regulations', 'shared_legal',
    'arsip_knowledge', 'setditjen_bangda', 'docs_rag', 'supd_iv',
    'archive_2025', 'organisasi_bangda', 'arsip_regulasi',
    'puu:regulasi:pencari', 'puu:regulasi:operasional',
    'puu:regulasi:sarmak_daerah', 'puu:regulasi:sarmak_kl',
    'purbalingga_legal',
}


def test_active_namespaces_expanded():
    import inspect
    import integrations.whatsapp.legal_madya_handler as handler
    src = inspect.getsource(handler._retrieve_rag_legal_knowledge)
    for ns in EXPECTED_NAMESPACES:
        assert f"'{ns}'" in src, f"namespace {ns} hilang dari active_namespaces"


def test_citation_markers_defined():
    assert "📜" in CITATION_MARKERS


def test_cited_regulation_fact_ok():
    reply = (
        "Berdasarkan UU No. 23 Tahun 2014 Pasal 12, urusan konkuren dibagi.\n"
        "📜 *UU No. 23 Tahun 2014 tentang Pemerintahan Daerah*"
    )
    res = validate_rag_citation(reply)
    assert res["has_regulation_fact"] is True
    assert res["has_citation"] is True
    assert res["citation_ok"] is True


def test_uncited_regulation_fact_flagged():
    reply = "Berdasarkan UU No. 23 Tahun 2014 Pasal 12, urusan konkuren dibagi tiga."
    res = validate_rag_citation(reply)
    assert res["has_regulation_fact"] is True
    assert res["has_citation"] is False
    assert res["citation_ok"] is False


def test_honest_abstain_ok():
    reply = (
        "Maaf, saya tidak menemukan sumber terverifikasi untuk peraturan tersebut "
        "pada database internal."
    )
    res = validate_rag_citation(reply)
    assert res["honest_abstain"] is True
    assert res["citation_ok"] is True


def test_non_factual_reply_ok():
    reply = "Halo! Silakan ajukan pertanyaan regulasi atau persuratan."
    res = validate_rag_citation(reply)
    assert res["has_regulation_fact"] is False
    assert res["citation_ok"] is True


def test_nip_and_surat_number_require_citation():
    assert validate_rag_citation("NIP 197809112025211014").get("has_regulation_fact") is True
    assert validate_rag_citation("Nomor 600.1/00/SK/2025 perlu ditindaklanjuti")["has_regulation_fact"] is True
    cited = "Nomor 600.1/00/SK/2025 perlu ditindaklanjuti.\nSumber: arsip surat 2025."
    assert validate_rag_citation(cited)["citation_ok"] is True


def test_rrf_fuse_rag_rows_and_namespace_diversification():
    vec_rows = [
        ("doc1", "UU 23 Tahun 2014 Pasal 12", "Isi pasal 12", "legal_regulations", 0.15),
        ("doc2", "UU 23 Tahun 2014 Pasal 13", "Isi pasal 13", "legal_regulations", 0.18),
        ("doc3", "UU 23 Tahun 2014 Pasal 14", "Isi pasal 14", "legal_regulations", 0.20),
        ("doc4", "Permendagri 10 Tahun 2021 SPM", "Standar Pelayanan Minimal", "puu:regulasi:operasional", 0.22),
    ]
    lex_rows = [
        ("doc4", "Permendagri 10 Tahun 2021 SPM", "Standar Pelayanan Minimal", "puu:regulasi:operasional", None),
        ("doc5", "Butir Sarmak Daerah Kab Bandung", "Usulan revisi UU 23", "puu:regulasi:sarmak_daerah", None),
    ]
    fused = _rrf_fuse_rag_rows(
        vector_rows=vec_rows,
        lexical_rows=lex_rows,
        top_k=3,
        max_per_namespace=2,
        priority_namespaces=("legal_regulations", "puu:regulasi:operasional"),
    )
    assert len(fused) == 3
    # doc4 muncul di vector & lexical -> harus mendapat boost RRF tertinggi
    titles = [r[0] for r in fused]
    assert "Permendagri 10 Tahun 2021 SPM" in titles
    # Maksimal 2 dokumen dari namespace yang sama ('legal_regulations')
    ns_counts = {}
    for r in fused:
        ns_counts[r[3]] = ns_counts.get(r[3], 0) + 1
    assert all(c <= 2 for c in ns_counts.values())


def test_enforce_rag_citation_auto_appends_when_missing():
    uncited = "Berdasarkan UU No. 23 Tahun 2014 Pasal 12, urusan pemerintahan wajib dibagi menjadi pelayanan dasar dan non-pelayanan dasar."
    rag_ctx = "NASKAH PERATURAN:\n📜 *UU No. 23 Tahun 2014 tentang Pemerintahan Daerah* `[ns: legal_regulations]`\nPasal 12..."
    enforced, meta = enforce_rag_citation_on_reply(uncited, rag_context=rag_ctx)
    assert meta["citation_ok"] is True
    assert "📜 *Sumber Rujukan Terverifikasi:*" in enforced
    assert "UU No. 23 Tahun 2014 tentang Pemerintahan Daerah" in enforced

