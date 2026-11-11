import audit_claims as ac

PAGES = {5: "Keputusan DPR RI Nomor 64/DPR RI/I/2024-2025 tentang Prolegnas",
         7: "1. Kemenko\n2. Bappenas\n3. BPOM\n",
         8: "## BATANG TUBUH DAN LAMPIRAN;\n\n**19**\n\n## LAMPIRAN: 12\n"}
STRUCTURED = {7: "1. Kemenko\n2. Bappenas\n3. BPOM\n",
              8: "## BATANG TUBUH DAN LAMPIRAN;\n\n**19**\n\n## LAMPIRAN: 12\n"}


def test_klaim_verbatim_terkonfirmasi_di_halaman():
    hasil = ac.verify_claim({"page": 5, "text": "64/DPR RI/I/2024-2025"}, PAGES)
    assert hasil["status"] == "CONFIRMED"


def test_klaim_di_halaman_lain():
    hasil = ac.verify_claim({"page": 2, "text": "64/DPR RI/I/2024-2025"}, PAGES)
    assert hasil["status"] == "FOUND_OTHER_PAGE"
    assert "5" in hasil["scope"]


def test_klaim_tidak_ada_sama_sekali():
    hasil = ac.verify_claim({"page": 5, "text": "S4/DPR 2006-2025"}, PAGES)
    assert hasil["status"] == "NOT_FOUND"


def test_angka_hasil_hitungan_daftar():
    hasil = ac.verify_claim({"page": 7, "text": "3 instansi"}, PAGES, STRUCTURED)
    assert hasil["status"] == "INFERRED_FROM_LIST"


def test_angka_dari_label_grafik():
    hasil = ac.verify_claim({"page": 8, "text": "19 instansi"}, PAGES, STRUCTURED)
    assert hasil["status"] == "INFERRED_FROM_CHART"


def test_claims_dari_insight_menyaring_istilah_teknis(tmp_path):
    md = tmp_path / "insight.md"
    md.write_text(
        "Pada **Hal. 8** label `BATANG TUBUH DAN LAMPIRAN; 7` salah, "
        "dan fungsi `list_runs()` perlu dipakai.\n",
        encoding="utf-8",
    )
    claims = ac.claims_from_insight(md)
    texts = [c["text"] for c in claims]
    assert "BATANG TUBUH DAN LAMPIRAN; 7" in texts
    assert all("list_runs" not in t for t in texts)
    assert all(c["page"] == 8 for c in claims)