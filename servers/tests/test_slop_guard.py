"""Unit test untuk modul deterministik anti-AI slop (servers/office/tools/slop_guard.py)."""
from __future__ import annotations

from servers.office.tools.slop_guard import analyze_text_quality


def test_naskah_dinas_baku_lolos_tanpa_false_positive() -> None:
    naskah = (
        "Sehubungan dengan Surat Edaran Menteri Dalam Negeri Nomor 100.2.1/1234/SJ Tahun 2026 "
        "tentang Kesiapsiagaan Penyelenggaraan Pemerintahan Daerah menghadapi Libur Nasional, "
        "bersama ini disampaikan laporan pemantauan pelaksanaan posko terpadu di 38 provinsi.\n\n"
        "Berdasarkan Pasal 12 Peraturan Pemerintah Nomor 12 Tahun 2017 tentang Pembinaan dan "
        "Pengawasan Penyelenggaraan Pemerintahan Daerah, tim telah melakukan verifikasi lapangan "
        "pada tanggal 15 Desember 2026. Demikian disampaikan, atas perhatian dan kerja samanya "
        "diucapkan terima kasih."
    )
    report = analyze_text_quality(naskah)
    assert report.passed is True
    assert report.quality_score == 100
    assert report.findings == []


def test_deteksi_kebocoran_meta_ai_langsung_gagal() -> None:
    teks = (
        "Tentu, berikut adalah draf laporan rapat yang Anda minta. "
        "Sebagai model bahasa, saya menyarankan agar rapat berikutnya lebih terstruktur. "
        "Semoga informasi ini bermanfaat."
    )
    report = analyze_text_quality(teks)
    assert report.passed is False
    categories = {f.category for f in report.findings}
    assert "meta_ai_leak" in categories
    assert report.summary["meta_ai_leak"] >= 2


def test_deteksi_klise_dan_klaim_regulasi_tanpa_rujukan() -> None:
    teks = (
        "Di era digital yang terus berkembang, tidak dapat dipungkiri bahwa koordinasi lintas sektor "
        "sangat penting. Penting untuk dicatat bahwa langkah ini harus dilakukan sesuai peraturan "
        "yang berlaku."
    )
    report = analyze_text_quality(teks)
    assert report.passed is False
    assert report.summary.get("cliche_filler", 0) >= 3
    assert report.summary.get("ungrounded_claim", 0) == 1


def test_strict_grounding_false_mengabaikan_klaim_generik() -> None:
    teks = "Langkah ini dilaksanakan sesuai peraturan yang berlaku."
    report_strict = analyze_text_quality(teks, strict_grounding=True)
    report_relaxed = analyze_text_quality(teks, strict_grounding=False)
    assert report_strict.summary.get("ungrounded_claim", 0) == 1
    assert report_relaxed.summary.get("ungrounded_claim", 0) == 0
    assert report_relaxed.passed is True


def test_deteksi_kepadatan_transisi_berlebih() -> None:
    teks = (
        "Selain itu, tim melakukan rapat. Lebih lanjut, hasil rapat dicatat. "
        "Oleh karena itu, draf disusun. Dengan demikian, laporan selesai."
    )
    report = analyze_text_quality(teks)
    assert report.summary.get("repetition_filler", 0) == 1


def test_teks_kosong_ditolak() -> None:
    report = analyze_text_quality("   \n  ")
    assert report.passed is False
    assert report.quality_score == 0
    assert report.summary == {"empty_input": 1}


def test_to_dict_serializable() -> None:
    report = analyze_text_quality("Laporan singkat pelaksanaan kegiatan.")
    payload = report.to_dict()
    assert isinstance(payload, dict)
    assert set(payload.keys()) == {"quality_score", "passed", "word_count", "findings", "summary"}


def test_integrasi_advisory_validate_naskah_dinas_text() -> None:
    import asyncio
    from servers.office.tools.naskah_dinas_tools import ValidateNaskahDinasTextTool

    tool = ValidateNaskahDinasTextTool()
    res = asyncio.run(
        tool.execute(
            {
                "hal": "Laporan Pemantauan",
                "opening": "Menindaklanjuti disposisi pimpinan, disampaikan hal berikut.",
                "points": [
                    "Di era digital yang terus berkembang, koordinasi dilakukan sesuai peraturan yang berlaku."
                ],
                "closing_request": "Mohon arahan lebih lanjut.",
                "closing": "Demikian disampaikan, atas perhatiannya diucapkan terima kasih.",
            }
        )
    )
    assert res.success is True
    assert res.data["valid"] is True
    assert res.data["violations"] == []
    assert res.data["quality_score"] < 100
    assert len(res.data["slop_warnings"]) >= 2
    assert res.data["slop_summary"].get("cliche_filler", 0) >= 1
    assert res.data["slop_summary"].get("ungrounded_claim", 0) == 1


def test_analyze_html_artifact_quality_menangkap_visual_ai_slop() -> None:
    from servers.office.tools.slop_guard import analyze_html_artifact_quality

    slop_html = (
        ':::artifact{identifier="satria-riset-canvas" type="text/html" title="Laporan"}\n'
        "````html\n"
        "<style>header { background: linear-gradient(135deg, #1e3a8a 0%, #1e293b 100%); } "
        ".stats-grid { display: grid; } .stat-card { padding: 16px; }</style>"
        "<body><h1>Laporan</h1><p>Ringkasan kronologis resmi.</p></body>\n"
        "````\n:::"
    )
    rep = analyze_html_artifact_quality(slop_html)
    assert rep.passed is False
    assert rep.summary.get("html_visual_slop", 0) == 3
    assert rep.quality_score < 75


def test_analyze_html_artifact_quality_lolos_untuk_html_editorial_bersih() -> None:
    from servers.office.tools.slop_guard import analyze_html_artifact_quality

    clean_html = (
        "<!DOCTYPE html><html><head><style>body{font-family:sans-serif;color:#111;background:#fff;}</style></head>"
        "<body><h1>Matriks Rencana Aksi PJPK 2026</h1><p>Disusun berdasarkan Surat 400.8/1677/Ren/03.</p></body></html>"
    )
    rep = analyze_html_artifact_quality(clean_html)
    assert rep.passed is True
    assert rep.quality_score == 100
