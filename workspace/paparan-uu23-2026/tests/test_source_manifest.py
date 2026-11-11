import json
from pathlib import Path

import build_source_manifest as bsm


def test_find_name_pola_umum():
    assert bsm.find_name("Sidik Pramono Managing Director Indonesian Institute")[0] == "Sidik Pramono"
    assert bsm.find_name("Aisyah Lailiyah Direktur Perencanaan Peraturan")[0] == "Aisyah Lailiyah"
    assert bsm.find_name("Oleh: Gurnadi Ridwan Seknas FITRA")[0] == "Gurnadi Ridwan"
    assert bsm.find_name("Eduardo Edwin Ramda Analis Kebijakan")[0] == "Eduardo Edwin Ramda"


def test_find_name_gelar_akademik_tidak_mengambil_kata_sebelumnya():
    text = (
        "Pembagian Kewenangan dan Hubungan Pusat-Daerah Inna Junaenah, S.H., M.H., PhD. "
        "Dosen Hukum Pemerintahan Daerah"
    )
    assert bsm.find_name(text)[0] == "Inna Junaenah, S.H., M.H., PhD."
    assert bsm.find_name("Febriany Triwijayanti, S.H., M.H. Direktorat")[0] == (
        "Febriany Triwijayanti, S.H., M.H."
    )


def test_find_name_ocr_huruf_besar():
    name = bsm.find_name("Oleh : MADE SUWANDI Msoc.sc, Ph.D HP 0823")[0]
    assert name == "Made Suwandi"


def test_find_institution_memilih_yang_dekat_anchor():
    text = (
        "Sidik Pramono Managing Director Indonesian Institute for Public Governance (IIPG) "
        "Rapat Sinkronisasi Kementerian Dalam Negeri"
    )
    anchor = bsm.find_name(text)
    assert bsm.find_institution(text, (anchor[1], anchor[2]))[0] == (
        "Indonesian Institute for Public Governance (IIPG)"
    )


def test_find_institution_menggabungkan_kemendagri_dan_otda():
    text = "KEMENTERIAN DALAM NEGERI DIREKTORAT JENDERAL OTONOMI DAERAH"
    assert bsm.find_institution(text)[0] == (
        "Kementerian Dalam Negeri — Direktorat Jenderal Otonomi Daerah"
    )


def test_page_one_menandai_lampiran_ocr():
    text, source = bsm.page_one_text("revisi-peningkatan-kapasitas-pemda-dalam-revisi-uu-23-tahin-2014")
    assert source == "l0_lampiran_ocr_halaman_1"
    assert "MADE SUWANDI" in text


def test_registry_nyata_konsisten_dengan_manifest():
    manifest = json.loads(bsm.MANIFEST.read_text(encoding="utf-8"))
    registry = bsm.build_registry()

    assert registry["count"] == 17
    ids = [source["source_id"] for source in registry["sources"]]
    assert ids == [f"SRC-{index:03d}" for index in range(1, 18)]
    assert len(set(ids)) == 17

    by_slug = {document["slug"]: document for document in manifest["documents"]}
    for source in registry["sources"]:
        assert source["sha256"] == by_slug[source["slug"]]["sha256"]
        candidate = source["pemilik_kandidat"]
        assert candidate["terverifikasi"] is False
        assert candidate["status"] in {"kandidat", "tidak_teridentifikasi", "halaman_1_tanpa_teks"}
        if candidate["status"] == "kandidat":
            assert candidate["bukti_halaman"] == 1
            assert candidate["kutipan"]

    assert registry["total_bukti"] == 969
    assert registry["total_residual"] == 15
    statuses = [source["pemilik_kandidat"]["status"] for source in registry["sources"]]
    assert statuses.count("kandidat") == 14
    assert statuses.count("tidak_teridentifikasi") == 3


def test_pptx_memakai_total_halaman_bukan_pages_manifest():
    registry = bsm.build_registry()
    pptx = {
        source["source_id"]: source
        for source in registry["sources"]
        if source["format"] == ".pptx"
    }
    assert set(pptx) == {"SRC-004", "SRC-008", "SRC-009", "SRC-010"}
    for source in pptx.values():
        assert source["halaman_manifest"] == 0
        assert source["halaman_atau_slide"] > 0
    assert pptx["SRC-008"]["halaman_atau_slide"] == 51
    assert pptx["SRC-008"]["jumlah_kartu"] == 44
    assert pptx["SRC-008"]["selisih_kartu_halaman"] == 7


def test_registry_deterministik():
    first = json.dumps(bsm.build_registry(), ensure_ascii=False, indent=2)
    second = json.dumps(bsm.build_registry(), ensure_ascii=False, indent=2)
    assert first == second


def test_berkas_registry_sesuai_builder():
    path = Path(bsm.DEFAULT_OUT)
    if not path.exists():
        return
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored == bsm.build_registry()
