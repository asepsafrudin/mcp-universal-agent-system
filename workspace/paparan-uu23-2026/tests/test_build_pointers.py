import json

import build_pointers as bp

PAGE_TEXT = (
    "KEMENTERIAN DALAM NEGERI\n\n"
    "Nomor 100.2.1.1/0583/OTDA\n\n"
    "Pasal 279 dan Pasal 18 pada UU 23/2014\n\n"
    "1.600,0\n\n"
    + ("Keterangan pendukung halaman uji agar teks L0 tidak dianggap halaman citra. " * 6)
)
PAGES = {1: PAGE_TEXT, 2: ""}

GEOMETRY = {
    1: {
        "lines": [
            {"block_id": 5, "bbox": [10.0, 10.0, 100.0, 20.0], "text": "KEMENTERIAN DALAM NEGERI"},
            {"block_id": 6, "bbox": [10.0, 30.0, 100.0, 40.0], "text": "Nomor 100.2.1.1/0583/OTDA"},
            {"block_id": 7, "bbox": [10.0, 50.0, 100.0, 60.0], "text": "1.600,0"},
            {"block_id": 22, "bbox": [10.0, 90.0, 20.0, 95.0], "text": "6"},
        ],
        "gambar": 1,
    },
    2: {"lines": [], "gambar": 3},
}
LAYOUT = {
    1: {"roles": {5: "title", 6: "body", 7: "body", 22: "footer"}, "archetype": "TABLE"},
    2: {"roles": {}, "archetype": "DIAGRAM"},
}


def record(**kwargs):
    defaults = dict(
        slug="uji", page=1, kategori="data", card_path="data[0]",
        teks="KEMENTERIAN DALAM NEGERI", konteks=None, findings=[],
        pages=PAGES, geometry=GEOMETRY, layout=LAYOUT, policy={},
    )
    defaults.update(kwargs)
    return bp.build_record(**defaults)


def test_match_level_berjenjang():
    assert bp.match_level("KEMENTERIAN DALAM NEGERI", PAGE_TEXT) == "EXACT"
    assert bp.match_level("kementerian dalam negeri", PAGE_TEXT) == "EXACT"
    assert bp.match_level("1,600,0", PAGE_TEXT) == "TYPO_PUNCT"
    assert bp.match_level("zzz qqq", PAGE_TEXT) is None


def test_match_level_fraktur_sel_dan_urutan_baca():
    fraktur = "100 . 2 . 1 .1 / 0583 /OTDA"
    assert bp.match_level("100.2.1.1/0583/OTDA", fraktur) == "FRAKTUR_SEL"
    assert bp.match_level("dalam KEMENTERIAN NEGERI", PAGE_TEXT) == "URUTAN_BACA"


def test_is_short_numeric_batas():
    assert bp.is_short_numeric("23")
    assert bp.is_short_numeric("Rp506.560,74")
    assert not bp.is_short_numeric("Rp11.682.353.912.048,00")
    assert not bp.is_short_numeric("DKI Jakarta")


def test_region_dan_level_region():
    rec = record()
    assert rec["status"] == "OK"
    assert rec["sumber"]["level"] == "REGION"
    assert rec["sumber"]["block_id"] == 5
    assert rec["sumber"]["region_id"] == "title"
    assert rec["sumber"]["cara_cocok"] == "EXACT"
    assert rec["sumber"]["kutipan_verbatim"] == "KEMENTERIAN DALAM NEGERI"


def test_angka_pendek_tidak_pernah_diberi_bbox():
    rec = record(teks="23", card_path="data[1]")
    assert rec["status"] == "NO_REGION"
    assert rec["sumber"]["level"] == "PAGE"
    assert rec["sumber"]["bbox"] is None
    assert rec["sumber"]["block_id"] is None
    assert rec["sumber"]["halaman"] == 1


def test_catatan_wajib_untuk_label_sumbu():
    rec = record(teks="1.600,0", card_path="data[2]")
    assert rec["status"] != "NO_QUOTE"
    assert rec["catatan"].startswith("cocok ke token angka berdiri sendiri")


def test_catatan_label_sumbu_tetap_terdeteksi_beda_tanda_baca():
    rec = record(teks="1,600,0", card_path="data[6]")
    assert rec["status"] == "NO_REGION"
    assert rec["catatan"].startswith("cocok ke token angka berdiri sendiri")


def test_catatan_nomor_halaman_footer():
    rec = record(teks="6", card_path="data[5]")
    assert rec["status"] == "NO_REGION"
    assert rec["catatan"] == "cocok ke nomor halaman/kaki, bukan nilai data"


def test_residual_l0_gap_halaman_citra():
    rec = record(page=2, teks="999", card_path="data[0]")
    assert rec["status"] == "L0_GAP"
    assert rec["sumber"] is None
    assert "citra" in rec["catatan"]


def test_residual_parafrase_dan_no_quote():
    parafrase = record(kategori="kutipan", card_path="kutipan[0]", teks="negeri kementerian dalam")
    assert parafrase["status"] == "PARAFRASE"
    assert parafrase["sumber"] is None
    data_urutan = record(teks="negeri kementerian dalam", card_path="data[3]")
    assert data_urutan["status"] == "NO_REGION"
    assert data_urutan["sumber"]["level"] == "PAGE"
    assert data_urutan["sumber"]["bbox"] is None
    assert data_urutan["sumber"]["cara_cocok"] == "URUTAN_BACA"
    hilang = record(teks="zzz qqq www", card_path="data[4]")
    assert hilang["status"] == "NO_QUOTE"
    assert hilang["sumber"] is None


def test_kebijakan_residual_menimpa_tanpa_pointer_karangan():
    policy = {("uji", 1, "data[0]"): {"status": "TURUNAN", "catatan": "label B1"}}
    rec = record(policy=policy)
    assert rec["status"] == "TURUNAN"
    assert rec["sumber"] is None
    assert rec["catatan"] == "label B1"


def test_rujukan_hukum_dicabut_dan_berlaku():
    findings = [{
        "code": "PASAL_DICABUT",
        "message": "Pasal 279 pada UU-23-2014 berstatus DICABUT — dicabut oleh UU-1-2022 Pasal 189 ayat (1)",
        "citation": {"raw": "Pasal 279"},
    }]
    refs = bp.legal_refs("Pasal 279 dan Pasal 18 pada UU 23/2014", findings)
    by_text = {ref["teks"]: ref for ref in refs}
    assert by_text["Pasal 279"]["status"] == "DICABUT"
    assert by_text["Pasal 279"]["oleh"] == "UU-1-2022 Pasal 189 ayat (1)"
    assert by_text["Pasal 18"]["status"] == "BERLAKU"


def test_rujukan_hukum_tidak_terdaftar():
    findings = [{
        "code": "HUKUM_TIDAK_TERDAFTAR",
        "message": "UU 1/2026 belum ada di registry",
        "citation": {"raw": "UU 1/2026"},
    }]
    refs = bp.legal_refs("UU 1/2026", findings)
    assert refs[0]["status"] == "TIDAK_TERDAFTAR"


def test_serialize_deterministik():
    first = [record(), record(teks="23", card_path="data[1]")]
    second = [record(), record(teks="23", card_path="data[1]")]
    assert bp.serialize(first) == bp.serialize(second)
    assert bp.serialize(first).count("\n") == 2
    for line in bp.serialize(first).splitlines():
        assert json.loads(line)["schema_version"] == "1.0.0"


def test_validate_records_terhadap_skema_asli():
    schema = bp.DEFAULT_SCHEMA
    records = [record(), record(teks="23", card_path="data[1]"), record(page=2, teks="999")]
    bp.validate_records(records, schema)


def test_parse_pages():
    assert bp.parse_pages(None) is None
    assert bp.parse_pages("4,10,11-13,10") == [4, 10, 11, 12, 13]


def test_laporan_memuat_residual_dan_catatan():
    records = [record(teks="1.600,0", card_path="data[2]"), record(page=2, teks="999")]
    meta = {"slug": "uji", "pages": [1, 2], "kartu": 2, "dilewati_kosong": 0, "policy_entri_terpakai": 0}
    text = bp.report_markdown(records, meta, "abc")
    assert "## Residual" in text
    assert "L0_GAP" in text
    assert "## Catatan audit" in text


def test_reconcile_verdict_cocok_berbeda_di_luar_cakupan():
    records = [
        {"doc": "d", "page": 1, "card_path": "data[0]", "status": "TURUNAN",
         "catatan": "label B1", "kategori": "data", "teks": "1"},
        {"doc": "d", "page": 1, "card_path": "data[1]", "status": "NO_REGION",
         "catatan": "cocok ke token angka berdiri sendiri (label sumbu/baris)", "kategori": "data", "teks": "2"},
        {"doc": "d", "page": 2, "card_path": "data[0]", "status": "NO_REGION",
         "catatan": None, "kategori": "data", "teks": "3"},
    ]
    baseline = {"butir": [
        {"doc": "d", "page": 1, "card_path": "data[0]", "jenis": "TURUNAN"},
        {"doc": "d", "page": 1, "card_paths": ["data[1]"], "jenis": "LABEL_SUMBU"},
        {"doc": "d", "page": 2, "jenis": "L0_GAP"},
        {"jenis": "LEGAL_FP", "di_luar_cakupan": True},
    ]}
    verdicts = [row["verdict"] for row in bp.reconcile(records, baseline)]
    assert verdicts == ["COCOK", "COCOK", "BERBEDA", "DI_LUAR_CAKUPAN"]


def test_residual_rows_menandai_tercakup_dan_baru():
    records = [
        {"doc": "d", "page": 1, "card_path": "data[0]", "status": "L0_GAP",
         "teks": "1", "kategori": "data", "catatan": None},
        {"doc": "d", "page": 3, "card_path": "data[0]", "status": "PARAFRASE",
         "teks": "2", "kategori": "data", "catatan": None},
        {"doc": "d", "page": 1, "card_path": "data[1]", "status": "OK",
         "teks": "3", "kategori": "data", "catatan": None},
    ]
    baseline = {"butir": [{"doc": "d", "page": 1, "jenis": "L0_GAP"}]}
    rows = bp.residual_rows(records, baseline)
    assert len(rows) == 2
    assert [row["tercakup_baseline"] for row in rows] == [True, False]


def test_residual_f0_menutup_butir_di_luar_b1():
    records = [
        {"doc": "d", "page": 7, "card_path": "data[2]", "status": "L0_GAP",
         "teks": "1", "kategori": "data", "catatan": None},
    ]
    baseline = {"butir": [], "residual_f0": [{"doc": "d", "page": 7, "card_path": "data[2]"}]}
    rows = bp.residual_rows(records, baseline)
    assert rows[0]["tercakup_baseline"] is True


def test_register_markdown_memuat_rekonsiliasi_dan_ringkasan():
    records = [record(teks="6", card_path="data[5]")]
    metas = [{"slug": "uji", "kartu": 1, "pages": [1], "dilewati_kosong": 0, "policy_entri_terpakai": 0}]
    text = bp.register_markdown(records, metas, {"butir": []})
    assert text.startswith("# Register Residual Pointer L4")
    assert "Rekonsiliasi baseline B1" in text
    assert "pointer valid dengan catatan" in text


def test_coverage_markdown_memuat_manifest_dan_status():
    rows = [{
        "slug": "uji", "kartu": 1, "pointer": 1, "status": {"NO_REGION": 1},
        "digest": "a" * 64, "dilewati_kosong": 0,
    }]
    records = [record(teks="23", card_path="data[1]")]
    text = bp.coverage_markdown(rows, records)
    assert text.startswith("# Cakupan Pointer L4")
    assert "## Manifest berkas" in text
    assert "`storage/pointers/uji.jsonl`" in text
    assert "NO_REGION" in text


def test_resolve_span_menghasilkan_span_estimated():
    # Needle 2014 di dalam kalimat
    geometry = {
        1: {
            "lines": [
                {"block_id": 10, "bbox": [100.0, 50.0, 300.0, 70.0], "text": "UU Nomor 23 Tahun 2014"}
            ]
        }
    }
    layout = {
        1: {"roles": {10: "body"}}
    }
    span = bp.resolve_span(1, "2014", geometry, layout)
    assert span is not None
    assert span["region_level"] == "SPAN_ESTIMATED"
    assert span["block_id"] == 10
    assert span["region_id"] == "body"
    bbox = span["bbox"]
    assert len(bbox) == 4
    # span x0 harus lebih besar dari 100.0 dan x1 <= 300.0
    assert bbox[0] > 100.0
    assert bbox[2] <= 300.0
    assert bbox[1] == 50.0
    assert bbox[3] == 70.0


def test_build_record_estimated_short_numeric():
    # Angka pendek "2014" di dalam baris kalimat harus mendapat status ESTIMATED dan level SPAN_ESTIMATED
    geom = {
        1: {
            "lines": [
                {"block_id": 8, "bbox": [10.0, 50.0, 300.0, 65.0], "text": "Pasal 279 dan Pasal 18 pada UU 23/2014"}
            ]
        }
    }
    rec = record(teks="2014", card_path="data[9]", geometry=geom)
    assert rec["status"] == "ESTIMATED"
    sumber = rec.get("sumber") or {}
    assert sumber.get("level") == "SPAN_ESTIMATED"
    assert sumber.get("bbox") is not None


