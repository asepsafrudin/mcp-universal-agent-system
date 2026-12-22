"""
Unit tests untuk validator deterministik SAKIP/LKjIP, Manajemen Risiko (SPIP),
dan Fraud Risk (Permendagri 9/2025) pada ``servers/office/tools/sakip_mr_validators.py``.

Seluruh skenario menggunakan fixture sintetis tanpa data/PII/NIP riil.
"""

from __future__ import annotations

import json
import pathlib
from typing import Any, Dict, List

import openpyxl
import pytest

from servers.office.tools import path_guard
from servers.office.tools.sakip_mr_validators import (
    AuditFraudRiskWorkbookTool,
    AuditMrConsistencyTool,
    ValidateLkjipDocumentTool,
    parse_terbilang_id,
)

_SCHEMA_DIR = pathlib.Path(__file__).resolve().parents[2] / "config" / "schemas"


# ---------------------------------------------------------------------------
# Pengujian Skema Referensi JSON
# ---------------------------------------------------------------------------


def test_schemas_exist_and_valid() -> None:
    """Ketiga berkas skema referensi JSON harus ada dan memenuhi struktur minimum."""
    sakip = json.loads((_SCHEMA_DIR / "sakip_lkjip_taxonomy_v1.json").read_text(encoding="utf-8"))
    assert len(sakip["completeness_gates"]) == 6
    gate_ids = {g["id"] for g in sakip["completeness_gates"]}
    assert {"GATE_BUDGET_LINK", "GATE_APIP"}.issubset(gate_ids)

    mr = json.loads((_SCHEMA_DIR / "mr_matrix_5x5_v1.json").read_text(encoding="utf-8"))
    assert len(mr["matrix"]) == 25
    assert len({cell["lr"] for cell in mr["matrix"]}) == 25
    assert len(mr["risk_categories"]) == 8
    assert len(mr["risk_responses"]) == 5

    fraud = json.loads((_SCHEMA_DIR / "fraud_risk_permendagri9_2025_v1.json").read_text(encoding="utf-8"))
    assert len(fraud["required_columns"]) == 21
    assert len(fraud["business_processes"]) == 14
    funcs = {f["function"] for f in fraud["incompatible_excel_functions"]}
    assert {"concat", "xlookup"}.issubset(funcs)


# ---------------------------------------------------------------------------
# Tool 1: validate_lkjip_document
# ---------------------------------------------------------------------------


def test_parse_terbilang_id() -> None:
    assert parse_terbilang_id("dua puluh empat") == 24
    assert parse_terbilang_id("dua puluh delapan") == 28
    assert parse_terbilang_id("seratus lima") == 105
    assert parse_terbilang_id("bukan angka") is None


@pytest.mark.asyncio
async def test_validate_lkjip_document_clean_passes() -> None:
    """Dokumen LKjIP yang patuh dan memenuhi 6 completeness gates harus lulus."""
    tool = ValidateLkjipDocumentTool()
    clean_doc = """
    # Laporan Kinerja (LKjIP) Tahun Anggaran 2025
    ## Ringkasan Eksekutif
    Laporan ini disusun berdasarkan Perpres 29/2014 dan PermenPANRB 53/2014.
    ## Keselarasan Perjanjian Kinerja
    Sasaran strategis dan indikator kinerja utama berjumlah 28 (dua puluh delapan).
    ## Analisis Capaian Kinerja
    Realisasi kinerja meningkat dibandingkan tahun sebelumnya; faktor pendorong dan faktor penghambat telah dianalisis.
    ## Keterkaitan Realisasi Anggaran
    Realisasi anggaran per sasaran mencapai 96,43% dengan efisiensi anggaran yang terukur.
    ## Rencana Tindak Lanjut
    Langkah strategis dan rencana tindak lanjut disusun untuk triwulan berikutnya.
    ## Pernyataan Reviu APIP
    Dokumen ini telah melalui reviu APIP oleh Inspektorat Jenderal.
    """
    res = await tool.execute({"content": clean_doc, "tahun_anggaran": 2025, "check_gates": True})
    assert res.success is True
    assert res.data["valid"] is True
    assert res.data["missing_gates"] == []
    assert res.data["total_findings"] == 0


@pytest.mark.asyncio
async def test_validate_lkjip_document_catches_all_anomalies() -> None:
    """Deteksi negative terms, placeholder, tahun tertinggal, angka vs terbilang, dan missing gates."""
    tool = ValidateLkjipDocumentTool()
    bad_doc = """
    Draf LAKIP Tahun Anggaran 2021 mengacu Inpres 7/1999 dan SE MenPANRB 29/2010.
    Periode acuan Renstra 2015-2019 masih tercantum di bab pendahuluan.
    Jumlah indikator sebanyak 28 (dua puluh empat) dengan capaian xx% dan rincian a. ... b. ....
    """
    res = await tool.execute({"content": bad_doc, "tahun_anggaran": 2025, "check_gates": True})
    assert res.success is True
    data = res.data
    assert data["valid"] is False

    terms = {item["term"] for item in data["negative_terms_found"]}
    assert {"LAKIP", "Inpres 7/1999", "SE MenPANRB 29/2010"}.issubset(terms)
    assert len(data["placeholders_found"]) >= 2
    assert len(data["stale_periods_found"]) >= 1
    assert len(data["number_word_mismatches"]) == 1
    assert data["number_word_mismatches"][0]["angka"] == 28
    assert data["number_word_mismatches"][0]["terbilang_parsed"] == 24
    assert "GATE_BUDGET_LINK" in data["missing_gates"]
    assert "GATE_APIP" in data["missing_gates"]


# ---------------------------------------------------------------------------
# Tool 2: audit_mr_consistency
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_audit_mr_consistency_clean_passes() -> None:
    """Payload MR yang konsisten terhadap matriks 5x5 dan surat pengantar harus lulus."""
    tool = AuditMrConsistencyTool()
    payload = {
        "risiko_list": [
            {
                "id": "R1",
                "lk_inherent": 3,
                "ld_inherent": 3,
                "lr_inherent": 13,
                "lk_residual": 2,
                "ld_residual": 2,
                "lr_residual": 6,
                "status_pengendalian": "Memadai",
                "keputusan": "Dipantau",
                "in_form3": False,
                "in_form4": True,
                "in_form5": True,
                "in_form6": True,
                "kejadian_count": 0,
            },
            {
                "id": "R2",
                "lk_inherent": 3,
                "ld_inherent": 2,
                "lr_inherent": 8,
                "lk_residual": 1,
                "ld_residual": 2,
                "lr_residual": 3,
                "status_pengendalian": "Belum Memadai",
                "keputusan": "Risiko Dimitigasi",
                "in_form3": True,
                "in_form4": True,
                "in_form5": True,
                "in_form6": True,
                "kejadian_count": 1,
            },
        ],
        "surat_pengantar": {
            "total_risiko": 2,
            "belum_memadai_count": 1,
            "belum_memadai_pct": 50.0,
            "memadai_count": 1,
            "memadai_pct": 50.0,
            "kejadian_risiko_count": 1,
            "klaim_realisasi_pct": 100.0,
        },
        "peraturan_terkait": ["Peraturan Pemerintah Nomor 60 Tahun 2008"],
    }
    res = await tool.execute({"payload": payload})
    assert res.success is True
    assert res.data["consistent"] is True
    assert res.data["total_findings"] == 0


@pytest.mark.asyncio
async def test_audit_mr_consistency_catches_all_anomalies() -> None:
    """Deteksi seluruh pola anomali MR Form 1–9 dan surat pengantar."""
    tool = AuditMrConsistencyTool()
    risiko_list: List[Dict[str, Any]] = [
        # R16: LK 3 / LD 2 harusnya LR 8, bukan LR 2
        {
            "id": "R16",
            "lk_inherent": 3,
            "ld_inherent": 2,
            "lr_inherent": 2,
            "status_pengendalian": "Memadai",
            "keputusan": "Dipantau",
            "in_form4": False,
            "in_form5": False,
            "in_form6": True,
            "kejadian_count": 1,
        },
        # R21: residual 14 > inherent 13 tanpa catatan
        {
            "id": "R21",
            "lk_inherent": 3,
            "ld_inherent": 3,
            "lr_inherent": 13,
            "lk_residual": 4,
            "ld_residual": 3,
            "lr_residual": 14,
            "status_pengendalian": "Belum Memadai",
            "keputusan": "Dipantau",
            "in_form4": False,
            "in_form5": False,
            "in_form6": True,
            "kejadian_count": 0,
        },
        # R26: dimitigasi di Form 2 tetapi hilang di Form 3 + sel #N/A*
        {
            "id": "R26",
            "lk_inherent": 2,
            "ld_inherent": 2,
            "lr_inherent": 6,
            "status_pengendalian": "Memadai",
            "keputusan": "Risiko Dimitigasi",
            "in_form3": False,
            "in_form4": False,
            "in_form5": False,
            "in_form6": True,
            "subdit": "#N/A*",
            "kejadian_count": 0,
        },
    ]
    # Tambahkan 25 entri sintetis agar total = 28 (simulasi 1/28 = 3.57% vs 5.2%)
    for idx in range(1, 26):
        risiko_list.append({
            "id": f"RS{idx}",
            "lk_inherent": 1,
            "ld_inherent": 1,
            "lr_inherent": 1,
            "status_pengendalian": "Memadai",
            "keputusan": "Dipantau",
            "in_form4": False,
            "in_form5": False,
            "in_form6": True,
            "kejadian_count": 0,
        })

    payload = {
        "risiko_list": risiko_list,
        "surat_pengantar": {
            "total_risiko": 28,
            "belum_memadai_count": 1,
            "belum_memadai_pct": 5.2,
            "memadai_count": 27,
            "memadai_pct": 94.8,
            "kejadian_risiko_count": 0,
            "klaim_realisasi_pct": 100.0,
        },
        "perbandingan_smt_sebelumnya": [
            {"id": "R24", "lr_inherent": 8, "lr_residual": 6, "in_form6": True},
        ],
        "peraturan_terkait": [
            "Kepmendagri Nomor 050/402/Kep/Bangda Tahun 2020",
            "Kepmendagri  Nomor 050/402/Kep/Bangda Tahun 2020",
        ],
    }

    res = await tool.execute({"payload": json.dumps(payload)})
    assert res.success is True
    data = res.data
    assert data["consistent"] is False
    rules = {f["rule"] for f in data["findings"]}
    assert {
        "MATRIX_5X5_MISMATCH",
        "RESIDUAL_EXCEEDS_INHERENT",
        "MITIGATED_MISSING_IN_FORM3",
        "ERROR_CELL_VALUE",
        "SURAT_PERCENTAGE_MISMATCH",
        "SURAT_VS_FORM6_EVENTS_MISMATCH",
        "EMPTY_FORM4_WITH_FULL_CLAIM",
        "EMPTY_FORM5_WITH_FULL_CLAIM",
        "MISSING_RISK_IN_CURRENT_SEMESTER",
        "DUPLICATE_REGULATION_FORM1",
    }.issubset(rules)


# ---------------------------------------------------------------------------
# Tool 3: audit_fraud_risk_workbook
# ---------------------------------------------------------------------------


def _make_valid_fraud_row() -> Dict[str, Any]:
    fraud = json.loads((_SCHEMA_DIR / "fraud_risk_permendagri9_2025_v1.json").read_text(encoding="utf-8"))
    row = {col["name"]: "Terisi" for col in fraud["required_columns"]}
    row["No"] = 1
    row["Unit Kerja / Subdit"] = "Subdit Sintetis A"
    row["Kode Proses Bisnis"] = "DAGRI-05.01.CFM.01"
    row["Sasaran / IKK"] = "IKK 1"
    row["LK Inherent"] = 3
    row["LD Inherent"] = 2
    row["LR Inherent"] = 8
    row["LK Residual"] = 2
    row["LD Residual"] = 2
    return row


@pytest.mark.asyncio
async def test_audit_fraud_risk_rows_clean_passes() -> None:
    tool = AuditFraudRiskWorkbookTool()
    res = await tool.execute({
        "rows": [_make_valid_fraud_row()],
        "expected_ikk_count": 1,
    })
    assert res.success is True
    assert res.data["valid"] is True
    assert res.data["total_findings"] == 0


@pytest.mark.asyncio
async def test_audit_fraud_risk_rows_catches_anomalies() -> None:
    tool = AuditFraudRiskWorkbookTool()
    bad_row = _make_valid_fraud_row()
    bad_row.pop("Target Waktu")
    bad_row["Kode Proses Bisnis"] = "INVALID-01"
    bad_row["MapRiskLevel"] = '=concat("Sedang", 1)'
    bad_row["Level Risiko Inherent"] = "=xlookup(O2, A1:A5, B1:B5)"
    bad_row["Pemilik Risiko"] = "#NAME?"

    res = await tool.execute({
        "rows": json.dumps([bad_row]),
        "expected_units": ["SUPD_IV"],
        "expected_ikk_count": 5,
    })
    assert res.success is True
    data = res.data
    assert data["valid"] is False
    rules = {f["rule"] for f in data["findings"]}
    assert {
        "MISSING_REQUIRED_COLUMNS",
        "INVALID_BUSINESS_PROCESS_CODE",
        "INCOMPATIBLE_EXCEL_FORMULA",
        "EXCEL_ERROR_VALUE",
        "COVERAGE_GAP_UNIT",
        "COVERAGE_GAP_IKK",
    }.issubset(rules)


@pytest.mark.asyncio
async def test_audit_fraud_risk_workbook_xlsx_file(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Menguji pembacaan file .xlsx nyata di tmp_path (dengan path_guard diizinkan untuk test)."""
    monkeypatch.setattr(path_guard, "is_safe_path", lambda _p: True)
    # Monkeypatch referensi di modul validator juga karena diimpor langsung
    import servers.office.tools.sakip_mr_validators as mod
    monkeypatch.setattr(mod, "is_safe_path", lambda _p: True)

    fraud = json.loads((_SCHEMA_DIR / "fraud_risk_permendagri9_2025_v1.json").read_text(encoding="utf-8"))
    headers = [col["name"] for col in fraud["required_columns"]]

    xlsx_file = tmp_path / "fraud_risk_sintetis.xlsx"
    wb = openpyxl.Workbook()
    ws_supd4 = wb.active
    ws_supd4.title = "SUPD IV"
    ws_supd4.append(headers)
    valid_row = _make_valid_fraud_row()
    valid_row["MapRiskLevel"] = '=concat(M2, N2)'
    ws_supd4.append([valid_row[h] for h in headers])

    # Sheet kosong (hanya header)
    ws_supd1 = wb.create_sheet("SUPD I")
    ws_supd1.append(headers)

    wb.save(xlsx_file)

    tool = AuditFraudRiskWorkbookTool()
    res = await tool.execute({
        "xlsx_path": str(xlsx_file),
        "expected_units": ["SUPD I", "SUPD II", "SUPD IV"],
    })
    assert res.success is True
    data = res.data
    assert data["valid"] is False
    rules = {f["rule"] for f in data["findings"]}
    assert "INCOMPATIBLE_EXCEL_FORMULA" in rules
    assert "EMPTY_UNIT_OR_SHEET" in rules
    assert "COVERAGE_GAP_UNIT" in rules


@pytest.mark.asyncio
async def test_validate_lkjip_ignores_toc_dots() -> None:
    """Titik-titik pada Daftar Isi (.... 12) tidak boleh dianggap placeholder elipsis."""
    tool = ValidateLkjipDocumentTool()
    content = (
        "DAFTAR ISI\n"
        "Kata Pengantar .................................................... iv\n"
        "BAB I PENDAHULUAN .................................................. 1\n"
        "Ringkasan Eksekutif dan Perjanjian Kinerja IKP serta IKK telah diukur.\n"
        "Analisis penyebab capaian kinerja dan perbandingan realisasi anggaran berjalan baik.\n"
        "Rencana tindak lanjut perbaikan telah ditetapkan bersama reviu APIP / Inspektorat.\n"
    )
    res = await tool.execute({"content": content, "tahun_anggaran": 2025})
    assert res.success is True
    assert res.data["valid"] is True
    assert res.data["placeholders_found"] == []


@pytest.mark.asyncio
async def test_audit_fraud_risk_multirow_header_and_template_dedup(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Header bertingkat Permendagri 9/2025 + baris template kosong (=ROW()-6 / #NAME?) diringkas bersih."""
    import servers.office.tools.sakip_mr_validators as mod
    monkeypatch.setattr(mod, "is_safe_path", lambda _p: True)

    xlsx_file = tmp_path / "fraud_multirow.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "SUPD IV"
    ws.append(["No.", "Pemilik Risiko", "Pengelola Risiko", "UKE II", None, None, "Risiko Kecurangan (Pernyataan Risiko)", "Skenario", "Penyebab", "Pengendalian Existing", None, "Skala Kecurangan", None, None, None, None, "Uraian Dampak", "Rencana Mitigasi", None, None, None])
    ws.append([None, None, None, "Sasaran Kegiatan (SK)", "Indikator Kinerja Kegiatan (IKK)", "Kode dan Uraian Proses Bisnis", None, "Kecurangan", None, "Uraian Pengendalian", "Bukti Dukung", "Level Kemungkinan", "Bukti Dukung", "Level Dampak", "Bukti Dukung", "Skor Risiko", None, None, None, None, None])
    ws.append([None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, "Uraian", "Sumber Daya yang dibutuhkan", "Jadwal Implementasi", "Penanggung jawab"])
    ws.append(list(range(1, 22)))
    ws.append([None] * 21)
    ws.append([f"<diisi kolom {i}>" for i in range(1, 22)])
    # 1 baris data valid
    ws.append(["=ROW()-6", "Direktorat SUPD IV", "Subdit PPKB", "SK 1", "IKK 1", "DAGRI-03.01.CFM.01 Pembinaan Umum", "Manipulasi laporan", "Skenario 1", "Kurang verifikasi", "Verifikasi berjenjang", None, 3, None, 3, None, "=xlookup(L7&N7, A1:A2, B1:B2)", "Dampak 1", "Mitigasi 1", "SDM", 2026, "Subdit PPKB"])
    # 5 baris template kosong yang hanya berisi =ROW()-6 dan #NAME?
    for _ in range(5):
        ws.append(["=ROW()-6", None, None, None, None, None, None, None, None, None, None, None, None, None, None, "#NAME?", None, None, None, None, None])
    wb.save(xlsx_file)

    tool = AuditFraudRiskWorkbookTool()
    res = await tool.execute({"xlsx_path": str(xlsx_file), "expected_units": ["SUPD IV"]})
    assert res.success is True
    rules = [f["rule"] for f in res.data["findings"]]
    assert "MISSING_REQUIRED_COLUMNS" not in rules
    assert "INVALID_BUSINESS_PROCESS_CODE" not in rules
    assert "INCOMPATIBLE_EXCEL_FORMULA" in rules
    assert rules.count("TEMPLATE_FORMULA_ERROR_SUMMARY") == 1
    assert "EXCEL_ERROR_VALUE" not in rules


@pytest.mark.asyncio
async def test_audit_mr_consistency_from_docx_file(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Menguji ekstraksi otomatis tabel Form 1–3 dari file .docx melalui docx_path."""
    import docx as py_docx
    import servers.office.tools.sakip_mr_validators as mod

    monkeypatch.setattr(mod, "is_safe_path", lambda _p: True)

    docx_file = tmp_path / "mr_sintetis.docx"
    doc = py_docx.Document()

    # Tabel Form 1: Peraturan Terkait (duplikat)
    t_reg = doc.add_table(rows=3, cols=3)
    t_reg.rows[0].cells[0].text = "No."
    t_reg.rows[0].cells[1].text = "Peraturan Terkait"
    t_reg.rows[1].cells[1].text = "Kepmendagri 050/402/Kep/Bangda 2020"
    t_reg.rows[2].cells[1].text = "Kepmendagri 050/402/Kep/Bangda 2020"

    # Tabel Form 2: Analisis & Evaluasi Risiko (14 kolom)
    t_f2 = doc.add_table(rows=3, cols=14)
    t_f2.rows[0].cells[0].text = "No."
    t_f2.rows[0].cells[1].text = "Risiko Inheren"
    t_f2.rows[0].cells[8].text = "Risiko Residual"
    t_f2.rows[2].cells[0].text = "R16."
    t_f2.rows[2].cells[1].text = "Risiko keterlambatan laporan SPM"
    t_f2.rows[2].cells[2].text = "3"
    t_f2.rows[2].cells[3].text = "2"
    t_f2.rows[2].cells[4].text = "2/rendah"  # seharusnya 8
    t_f2.rows[2].cells[6].text = "Memadai"
    t_f2.rows[2].cells[8].text = "3"
    t_f2.rows[2].cells[9].text = "2"
    t_f2.rows[2].cells[10].text = "8/rendah"
    t_f2.rows[2].cells[13].text = "Risiko Dimitigasi"

    doc.save(docx_file)

    tool = AuditMrConsistencyTool()
    res = await tool.execute({"docx_path": str(docx_file)})
    assert res.success is True
    assert res.data["total_risiko_checked"] == 1
    rules = {f["rule"] for f in res.data["findings"]}
    assert {"MATRIX_5X5_MISMATCH", "MITIGATED_MISSING_IN_FORM3", "DUPLICATE_REGULATION_FORM1"}.issubset(rules)
