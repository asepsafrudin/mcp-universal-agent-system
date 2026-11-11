import json
import re
import sys
from pathlib import Path
import pytest

import build_diff_triage as bdt


def test_collect_triage_items_memuat_semua_taksonomi_primer():
    items = bdt.collect_triage_items()
    # F3: penekanan konflik urutan baca pada arketipe non-linear infografis sah (1012 item)
    assert len(items) == 1012
    codes = {it["code"] for it in items}
    for expected_code in bdt.PRIMARY_TAXONOMY:
        assert expected_code in codes, f"Kode {expected_code} tidak ditemukan di item triage"


def test_triage_totals_consistency():
    items = bdt.collect_triage_items()
    report = bdt.generate_json_report(items)
    totals = report["totals"]

    assert totals["items"] == len(items) == 1012
    assert sum(totals["by_primary_code"].values()) == len(items)
    assert sum(totals["by_scope"].values()) == len(items)
    assert sum(totals["by_doc"].values()) == len(items)
    assert sum(totals["by_unit"].values()) == len(items)
    assert totals["by_unit"]["butir"] == 992
    assert totals["by_unit"]["halaman"] == 20


def test_triage_items_fields_dan_keunikan_id():
    items = bdt.collect_triage_items()
    allowed_scopes = {"none", "upstream", "card", "policy"}
    allowed_units = {"butir", "halaman"}

    item_ids = [it["item_id"] for it in items]
    assert len(item_ids) == len(set(item_ids)), "Terdapat item_id duplikat!"

    for it in items:
        assert "item_id" in it and len(it["item_id"]) > 0
        assert "unit" in it and it["unit"] in allowed_units
        assert "doc" in it
        assert "source_id" in it and it["source_id"].startswith("SRC-")
        assert "page" in it and isinstance(it["page"], int)
        assert "code" in it and it["code"] in bdt.PRIMARY_TAXONOMY
        assert "pointer_status" in it
        assert "catatan" in it
        assert "konteks" in it
        assert "rujukan_hukum" in it and isinstance(it["rujukan_hukum"], list)
        assert "labels" in it and isinstance(it["labels"], list)
        assert "evidence" in it and len(it["evidence"]) > 0
        assert "recommended_action" in it and len(it["recommended_action"]) > 0
        assert it["repair_scope"] in allowed_scopes


def test_no_unique_region_subcode_distribution_dan_integritas():
    items = bdt.collect_triage_items()
    no_reg_items = [it for it in items if it["code"] == "NO_UNIQUE_REGION"]
    assert len(no_reg_items) == 308

    subcode_counts = {}
    for it in no_reg_items:
        sc = it.get("subcode")
        assert sc in bdt.SUBCODES_NO_UNIQUE_REGION, f"Subcode {sc} tidak valid!"
        subcode_counts[sc] = subcode_counts.get(sc, 0) + 1

        if sc == "SHORT_NUMBER":
            cat = (it.get("catatan") or "").lower()
            assert "angka" in cat, f"Item SHORT_NUMBER tanpa catatan angka: {it}"
        elif sc == "DUPLICATE_OCCURRENCE":
            cat = (it.get("catatan") or "").lower()
            assert "ganda" in cat, f"Item DUPLICATE_OCCURRENCE tanpa catatan ganda: {it}"
        elif sc == "PAGE_FOOTER":
            cat = (it.get("catatan") or "").lower()
            assert "halaman" in cat or "kaki" in cat, f"Item PAGE_FOOTER tanpa catatan footer: {it}"
        elif sc == "UNCLASSIFIED":
            assert not it.get("catatan"), f"Item UNCLASSIFIED memiliki catatan: {it.get('catatan')}"

    assert subcode_counts["SHORT_NUMBER"] == 160
    assert subcode_counts["DUPLICATE_OCCURRENCE"] == 50
    assert subcode_counts["PAGE_FOOTER"] == 54
    assert subcode_counts["UNCLASSIFIED"] == 44


def test_pasal_245_policy_label_single_item():
    items = bdt.collect_triage_items()
    p245 = [it for it in items if it["source_id"] == "SRC-007" and it["page"] == 7 and it["card_path"] == "kutipan[0]"]
    assert len(p245) == 1, "Item Pasal 245 harus tunggal (tidak duplikat)!"
    item = p245[0]
    assert item["code"] == "NO_DEFECT"
    assert "POLICY_OR_LEGAL_LABEL" in item["labels"]
    assert item["repair_scope"] == "policy"


def test_generate_markdown_report():
    items = bdt.collect_triage_items()
    report_json = bdt.generate_json_report(items)
    md = bdt.generate_markdown_report(report_json)

    assert "# Laporan Triage Defect L0–L4" in md
    assert "## 1. Ringkasan Eksekutif" in md
    assert "## 2. Ringkasan per Dokumen" in md
    assert "## 3. Worklist Defect & Anomali per Kategori" in md
    assert "## 4. Rekomendasi & Batasan Operasional" in md
    for code in bdt.PRIMARY_TAXONOMY:
        assert f"`{code}`" in md
    for subc in bdt.SUBCODES_NO_UNIQUE_REGION:
        assert f"`{subc}`" in md


def test_dry_run_tidak_menulis_berkas(tmp_path, monkeypatch):
    monkeypatch.setattr(bdt, "REPORT_DIR", tmp_path)
    monkeypatch.setattr(sys, "argv", ["build_diff_triage.py", "--dry-run"])
    code = bdt.main()
    assert code == 0
    assert not (tmp_path / "diff-triage.json").exists()
    assert not (tmp_path / "diff-triage.md").exists()


def test_dry_run_flag_priority(tmp_path, monkeypatch):
    monkeypatch.setattr(bdt, "REPORT_DIR", tmp_path)
    monkeypatch.setattr(sys, "argv", ["build_diff_triage.py", "--dry-run", "--apply"])
    code = bdt.main()
    assert code == 0
    assert not (tmp_path / "diff-triage.json").exists()
    assert not (tmp_path / "diff-triage.md").exists()
