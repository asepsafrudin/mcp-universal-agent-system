import numeric_gate as ng


def test_list_runs_menghitung_deret_berurutan():
    text = "1. satu\n2. dua\n3. tiga\nteks lain\n1. empat\n"
    assert ng.list_runs(text) == [3, 1]


def test_list_runs_menolak_urutan_terputus():
    assert ng.list_runs("1. satu\n3. tiga\n") == [1]


def test_persentase_di_atas_seratus_ditandai_error():
    findings = ng.analyze_page(3, "belanja pegawai 130% dari APBD")
    assert any(f["gate"] == "metric" and f["severity"] == "ERROR" for f in findings)


def test_pasal_uud_di_luar_rentang_ditandai():
    findings = ng.analyze_page(16, "sesuai Pasal 184 UUD 1945 dan Pasal 18B")
    messages = " ".join(f["message"] for f in findings)
    assert "Pasal 184" in messages
    assert "Pasal 18B" not in messages


def test_label_grafik_dipasangkan_dengan_angka_terdekat():
    text = "## BATANG TUBUH DAN LAMPIRAN;\n\n**19**\n\n## BATANG TUBUH DAN LAMPIRAN;\n\n**7**\n"
    labels = ng.chart_labels(text)
    assert {item["number"] for item in labels} == {19, 7}


def test_label_grafik_ganda_ditandai():
    text = "## BATANG TUBUH DAN LAMPIRAN;\n\n**19**\n\n## BATANG TUBUH DAN LAMPIRAN;\n\n**7**\n"
    findings = ng.analyze_page(8, text)
    assert any(f["gate"] == "chart_label" and f["severity"] == "WARNING" for f in findings)


def test_rekonsiliasi_daftar_dan_grafik_menandai_selisih():
    text = "## LAMPIRAN: 5\n\n1. a\n2. b\n3. c\n"
    findings = ng.analyze_page(2, text)
    assert any(f["gate"] == "list_chart_reconcile" for f in findings)


def test_total_lintas_halaman_menandai_ketidakcocokan():
    body = "<!-- halaman 1 -->\n1. a\n2. b\n3. c\n<!-- halaman 2 -->\n## LAMPIRAN: 5\n"
    result = ng.analyze_document("uji", body)
    assert result["cross_page"]
    assert "3" in result["cross_page"][0]["message"] and "5" in result["cross_page"][0]["message"]


def test_chart_labels_memiliki_layer_chart_annotation_dan_source_line():
    text = "Header Dokumen\n## LAMPIRAN: 12\n1. Butir Satu\n2. Butir Dua"
    labels = ng.chart_labels(text)
    assert len(labels) == 1
    assert labels[0]["layer"] == "chart_annotation"
    assert labels[0]["number"] == 12
    assert labels[0]["source_line"] == 2