import ab_structured as ab


def test_md_plain_membersihkan_markup_dan_sintaks():
    text = '<!-- halaman 1 -->\n| **A** | <span style="color:red">B</span> |\n| --- | --- |\n* butir'
    cleaned = ab.md_plain(text)
    assert "<!--" not in cleaned
    assert "**" not in cleaned
    assert "<span" not in cleaned
    assert "|" not in cleaned
    assert "A B butir" in cleaned


def test_page_texts_memotong_halaman_dan_membuang_lampiran():
    markdown = (
        "---\njudul: Uji\n---\n\n<!-- halaman 1 -->\nalpha\n"
        "<!-- halaman 2 -->\nbeta\n\n## Lampiran OCR\ngamma\n"
    )
    pages = ab.page_texts(markdown)
    assert pages == {1: "alpha", 2: "beta"}


def test_quote_hits_membedakan_bersambung_dan_cakupan_karakter():
    cards = [{"slug": "dok", "page": 1, "query": "alpha",
              "kutipan": ["alpha beta", "alpha | beta"]}]
    corpus = {"dok": {1: "alpha beta gamma"}}
    result = ab.quote_hits(cards, corpus)
    assert result["quotes"] == 2
    assert result["contiguous"] == 1
    assert result["char_found"] == 2


def test_retrieval_tingkat_halaman_menemukan_halaman_benar():
    cards = [{"slug": "dok", "page": 2, "query": "anggaran fiskal daerah", "kutipan": []}]
    corpus = {"dok": {1: "pendahuluan dokumen", 2: "anggaran fiskal daerah provinsi"}}
    result = ab.evaluate_retrieval(cards, ab.build_page_chunks(corpus))
    assert result["queries"] == 1
    assert result["hit3"] == 1.0
    assert result["mrr"] == 1.0


def _report(**overrides):
    report = {
        "integrity": {"gate_fail": 0, "problems": []},
        "verify": {"returncode": 0},
        "quotes": {
            "extracted": {"char_found": 10, "contiguous": 9},
            "structured": {"char_found": 10, "contiguous": 8},
        },
        "numeric": {"totals": {"extracted": {"errors": 0},
                               "structured": {"errors": 0}}},
        "retrieval": {
            "page_level": {"extracted": {"hit3": 0.98}, "structured": {"hit3": 0.97}},
            "extracted": {"hit3": 0.98},
            "structured": {"hit3": 0.97},
        },
        "fair": {
            "changed_cards": 0,
            "bm25_page": {
                "extracted": {"hit3": 0.98, "mrr": 0.90},
                "structured": {"hit3": 0.96, "mrr": 0.88},
            },
            "bm25_window": {
                "extracted": {"hit3": 0.98, "mrr": 0.90},
                "structured": {"hit3": 0.96, "mrr": 0.88},
            },
            "embedding_page": {
                "extracted": {"skipped": "off"},
                "structured": {"skipped": "off"},
            },
        },
    }
    report.update(overrides)
    return report


def test_decide_siap_lapisan_tapi_engine_tinjau():
    decision, reasons, engine, engine_reasons, advisories = ab.decide(_report())
    assert decision == "SIAP_SEBAGAI_LAPISAN"
    assert reasons == []
    assert engine == "TINJAU"
    assert any("retrieval" in reason for reason in engine_reasons)
    assert any("bersambung" in reason for reason in advisories)


def test_decide_menolak_kehilangan_karakter():
    report = _report()
    report["quotes"]["structured"]["char_found"] = 9
    decision, reasons, engine, _, _ = ab.decide(report)
    assert decision == "TINJAU"
    assert any("karakter" in reason for reason in reasons)
    assert engine == "TINJAU"


def test_decide_engine_siap_bila_label_adil_membaik():
    report = _report()
    report["fair"]["embedding_page"] = {
        "extracted": {"hit3": 0.58, "mrr": 0.50, "model": "uji"},
        "structured": {"hit3": 0.62, "mrr": 0.54, "model": "uji"},
    }
    decision, reasons, engine, engine_reasons, _ = ab.decide(report)
    assert decision == "SIAP_SEBAGAI_LAPISAN"
    assert reasons == []
    assert engine == "SIAP"
    assert engine_reasons == []
