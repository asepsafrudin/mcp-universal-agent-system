#!/usr/bin/env python3
"""Pengujian unit untuk deteksi callout merah dan dashboard UI (TASK-295)."""

import pytest
import detect_callouts
import detect_dashboard_tables
import ocr_gaps


def test_is_red_color():
    # Merah RGB normalisasi 0.0-1.0
    assert detect_callouts.is_red_color([0.9, 0.1, 0.1]) is True
    # Merah RGB skala 0-255
    assert detect_callouts.is_red_color([230, 20, 20]) is True
    # Biru / Hijau / Hitam / Putih
    assert detect_callouts.is_red_color([0.1, 0.8, 0.1]) is False
    assert detect_callouts.is_red_color([0.1, 0.1, 0.9]) is False
    assert detect_callouts.is_red_color([0.0, 0.0, 0.0]) is False
    assert detect_callouts.is_red_color([1.0, 1.0, 1.0]) is False
    assert detect_callouts.is_red_color(None) is False


def test_detect_vector_callouts():
    drawings = [
        # Kotak merah sah
        {
            "rect": [50.0, 100.0, 300.0, 250.0],
            "color": [0.85, 0.05, 0.05],
            "fill": None,
        },
        # Kotak biru (diabaikan)
        {
            "rect": [50.0, 300.0, 300.0, 450.0],
            "color": [0.05, 0.05, 0.85],
            "fill": None,
        },
        # Kotak terlalu kecil (<0.5% area)
        {
            "rect": [10.0, 10.0, 12.0, 12.0],
            "color": [0.95, 0.0, 0.0],
            "fill": None,
        }
    ]
    callouts = detect_callouts.detect_vector_callouts(drawings, page_w=960.0, page_h=540.0)
    assert len(callouts) == 1
    assert callouts[0]["bbox"] == [50.0, 100.0, 300.0, 250.0]
    assert callouts[0]["stroke"] is True
    assert callouts[0]["confidence"] >= 0.75


def test_detect_dashboard_ui():
    # Teks memuat kata kunci SIPD dan tabel anggaran
    text_sipd = "Integrasi SIPD Kemendagri dalam Perencanaan dan Realisasi Anggaran Daerah Tahun 2026"
    images = [{"bbox": [50.0, 100.0, 900.0, 480.0], "area_ratio": 0.45}]
    res = detect_dashboard_tables.detect_dashboard_ui(text_sipd, images, drawings_count=10)
    assert res is not None
    assert res["is_dashboard"] is True
    assert res["ui_kind"] == "GOVERNMENT_APP_UI"
    assert res["confidence"] >= 0.85
    assert res["target_bbox"] == [50.0, 100.0, 900.0, 480.0]

    # Halaman teks umum tanpa kata kunci dashboard
    text_umum = "Rapat Koordinasi Evaluasi Urusan Pemerintahan Konkuren Daerah"
    res_umum = detect_dashboard_tables.detect_dashboard_ui(text_umum, images, drawings_count=5)
    assert res_umum is None


def test_select_regions_rules(monkeypatch, tmp_path):
    # Uji pemilihan region berdasarkan aturan Subtask 295-A
    monkeypatch.setattr(ocr_gaps.common, "ELEMENTS_DIR", tmp_path)
    monkeypatch.setattr(ocr_gaps.common, "REPORT_DIR", tmp_path)

    # Buat elements dummy
    elem_payload = {
        "slug": "dummy-doc",
        "pages": [
            {
                "page": 1,
                "archetype": "CONTENT_DENSE",
                "images": [
                    {"bbox": [10.0, 10.0, 200.0, 300.0], "kind": "embedded_scan", "area_ratio": 0.12}
                ],
                "red_callouts": [
                    {"bbox": [250.0, 10.0, 500.0, 200.0], "source": "vector"}
                ]
            },
            {
                "page": 2,
                "archetype": "DASHBOARD_UI",
                "dashboard": {
                    "ui_kind": "GOVERNMENT_APP_UI",
                    "target_bbox": [50.0, 50.0, 800.0, 500.0]
                }
            }
        ]
    }
    (tmp_path / "dummy-doc.json").write_text(__import__("json").dumps(elem_payload))

    regions = ocr_gaps.select_regions_for_document("dummy-doc")
    assert len(regions) == 3
    reasons = [r["trigger_reason"] for r in regions]
    assert any("embedded_scan" in r for r in reasons)
    assert any("red_callout" in r for r in reasons)
    assert any("dashboard_ui" in r for r in reasons)
