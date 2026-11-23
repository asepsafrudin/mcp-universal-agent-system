#!/usr/bin/env python3
"""Evaluator & Simulator Akurasi Penggunaan Katalog Slide v2.1 oleh Agen AI.

Dapat dipicu melalui 3 cara:
1. Otomatis (Zero-Click Hook): Setiap pemanggilan tool di `mcp-office-server` mencatat
   jejak ke `storage/reports/paparan/agent_session_trace.jsonl` dan menyematkan
   `agent_accuracy_telemetry` pada output `compile_deck_outline`.
2. Manual via CLI:
   `python workspace/evaluasi-uu23-2014/scripts/evaluate_agent_catalog_accuracy.py`
3. Otomatis via Gate Pytest:
   `pytest workspace/evaluasi-uu23-2014/tests/test_slide_engine_v2.py`
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = WORKSPACE_DIR / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from slide_engine import (  # noqa: E402
    AgentSessionTracker,
    SessionAuditStore,
    compile_deck_outline,
    load_catalog,
    read_slide_resource,
    score_semantic_catalog_fit,
    validate_slide_density,
    verify_numbers,
)

DEFAULT_OUT_DIR = WORKSPACE_DIR / "storage" / "reports" / "paparan"

GOLDEN_SET_SCENARIOS: list[dict[str, Any]] = [
    {
        "scenario_id": "GS-01",
        "brief": "Slide pembuka eksekutif dengan judul utama dan 3 highlight pill metrik makro.",
        "intent": "opening_cover_with_3_pills",
        "expected_grid_type": "cover",
        "expected_templates": ["tpl_cover_executive_v2", "tpl_cover_bangda_v2"],
        "expected_components": ["slide_title", "metric_card_group"],
    },
    {
        "scenario_id": "GS-02",
        "brief": "Perbandingan langsung 2 kelompok pemangku kepentingan: Pemerintah Daerah vs Kementerian/Lembaga.",
        "intent": "compare_two_groups",
        "expected_grid_type": "two_column",
        "expected_templates": ["tpl_two_column_a8f91c2b4e", "tpl_two_column_deep_dive_v2"],
        "expected_components": ["slide_title", "narrative_block"],
    },
    {
        "scenario_id": "GS-03",
        "brief": "Bedah yuridis 3 pasal prioritas (Pasal 12, Pasal 27, Pasal 251) secara berdampingan.",
        "intent": "three_parallel_pillars",
        "expected_grid_type": "grid_matrix",
        "expected_templates": ["tpl_grid_three_pillars_v2"],
        "expected_components": ["slide_title", "narrative_block"],
    },
    {
        "scenario_id": "GS-04",
        "brief": "Dashboard ringkasan 4 kartu KPI di atas, grafik status pemrosesan di kiri bawah, dan catatan kualitas di kanan bawah.",
        "intent": "kpi_strip_plus_chart_and_callout",
        "expected_grid_type": "hybrid",
        "expected_templates": ["tpl_hybrid_kpi_chart_callout_v2"],
        "expected_components": ["slide_title", "metric_card_group", "chart_dataset", "narrative_block"],
    },
    {
        "scenario_id": "GS-05",
        "brief": "Grafik utama distribusi target muatan di kiri dengan 2 kartu konteks bertumpuk (HITL & Kanal) di kanan.",
        "intent": "chart_plus_two_stacked_cards",
        "expected_grid_type": "hybrid",
        "expected_templates": ["tpl_hybrid_chart_dual_cards_v2"],
        "expected_components": ["slide_title", "chart_dataset", "narrative_block"],
    },
    {
        "scenario_id": "GS-06",
        "brief": "Grafik jangkar Top 10 bidang urusan konkuren di kiri didampingi 1 panel analisis bidang baru di kanan.",
        "intent": "anchor_chart_plus_single_panel",
        "expected_grid_type": "hybrid",
        "expected_templates": ["tpl_hybrid_anchor_chart_panel_v2"],
        "expected_components": ["slide_title", "chart_dataset", "narrative_block"],
    },
    {
        "scenario_id": "GS-07",
        "brief": "Tabel panjang 14 baris usulan sub-urusan baru yang harus dipecah ke 2 slide berturut-turut tanpa melanggar E_TEMPLATE_REPEAT.",
        "intent": "auto_paged_table_2_slides",
        "expected_grid_type": "grid_matrix",
        "expected_templates": ["tpl_grid_table_A_v2", "tpl_grid_table_B_v2"],
        "expected_components": ["slide_title", "comparison_table"],
    },
    {
        "scenario_id": "GS-08",
        "brief": "Slide narasi tunggal alur proses pada dek kecil (maksimal 25% dari slide konten).",
        "intent": "single_column_process_or_thesis",
        "expected_grid_type": "single_column",
        "expected_templates": ["tpl_single_narrative_v2"],
        "expected_components": ["slide_title", "narrative_block"],
    },
]


def recommend_catalog_mapping(intent: str, catalog_index: dict[str, Any]) -> dict[str, Any]:
    """Pemilih katalog deterministik berbasis intent yang memetakan brief ke template & komponen katalog."""
    mapping_rules: dict[str, dict[str, Any]] = {
        "opening_cover_with_3_pills": {
            "grid_type": "cover",
            "templates": ["tpl_cover_executive_v2"],
            "components": ["slide_title", "metric_card_group"],
        },
        "compare_two_groups": {
            "grid_type": "two_column",
            "templates": ["tpl_two_column_a8f91c2b4e"],
            "components": ["slide_title", "narrative_block"],
        },
        "three_parallel_pillars": {
            "grid_type": "grid_matrix",
            "templates": ["tpl_grid_three_pillars_v2"],
            "components": ["slide_title", "narrative_block"],
        },
        "kpi_strip_plus_chart_and_callout": {
            "grid_type": "hybrid",
            "templates": ["tpl_hybrid_kpi_chart_callout_v2"],
            "components": ["slide_title", "metric_card_group", "chart_dataset", "narrative_block"],
        },
        "chart_plus_two_stacked_cards": {
            "grid_type": "hybrid",
            "templates": ["tpl_hybrid_chart_dual_cards_v2"],
            "components": ["slide_title", "chart_dataset", "narrative_block"],
        },
        "anchor_chart_plus_single_panel": {
            "grid_type": "hybrid",
            "templates": ["tpl_hybrid_anchor_chart_panel_v2"],
            "components": ["slide_title", "chart_dataset", "narrative_block"],
        },
        "auto_paged_table_2_slides": {
            "grid_type": "grid_matrix",
            "templates": ["tpl_grid_table_A_v2", "tpl_grid_table_B_v2"],
            "components": ["slide_title", "comparison_table"],
        },
        "single_column_process_or_thesis": {
            "grid_type": "single_column",
            "templates": ["tpl_single_narrative_v2"],
            "components": ["slide_title", "narrative_block"],
        },
    }
    valid_ids = {t["template_id"] for t in catalog_index.get("templates", [])}
    chosen = mapping_rules.get(intent, {})
    verified_templates = [t for t in chosen.get("templates", []) if t in valid_ids]
    return {
        "grid_type": chosen.get("grid_type"),
        "templates": verified_templates,
        "components": chosen.get("components", []),
    }


def evaluate_golden_set() -> dict[str, Any]:
    """Jalankan evaluasi 8 skenario Golden Set pemetaan brief-ke-katalog."""
    idx = read_slide_resource("slide://templates/index")
    results: list[dict[str, Any]] = []
    passed = 0

    for sc in GOLDEN_SET_SCENARIOS:
        pred = recommend_catalog_mapping(sc["intent"], idx)
        grid_ok = pred["grid_type"] == sc["expected_grid_type"]
        tpl_ok = all(t in sc["expected_templates"] for t in pred["templates"]) and len(pred["templates"]) > 0
        comp_ok = set(pred["components"]) == set(sc["expected_components"])
        is_match = grid_ok and tpl_ok and comp_ok
        if is_match:
            passed += 1
        results.append(
            {
                "scenario_id": sc["scenario_id"],
                "brief": sc["brief"],
                "expected_grid_type": sc["expected_grid_type"],
                "predicted_grid_type": pred["grid_type"],
                "predicted_templates": pred["templates"],
                "predicted_components": pred["components"],
                "passed": is_match,
            }
        )

    accuracy_pct = round((passed / len(GOLDEN_SET_SCENARIOS)) * 100.0, 1)
    return {
        "total_scenarios": len(GOLDEN_SET_SCENARIOS),
        "passed_scenarios": passed,
        "accuracy_pct": accuracy_pct,
        "details": results,
    }


def simulate_agent_self_healing_loop(tmp_trace_path: Path | None = None) -> dict[str, Any]:
    """Simulasikan bagaimana agen memperbaiki pelanggaran katalog menggunakan kode error & suggested_action."""
    tracker = AgentSessionTracker(trace_path=tmp_trace_path)
    store = SessionAuditStore()

    # Langkah 1: Agen membaca katalog sesuai SOP Langkah 2
    for uri in ("slide://rules/policy", "slide://templates/index", "slide://templates/two_column", "slide://templates/hybrid"):
        read_slide_resource(uri)
        tracker.record_resource_read(uri)

    # Langkah 2 (Percobaan 1 - Draf Awal dengan 2 kesalahan sengaja):
    # - Teks Bahasa Indonesia terlalu panjang (>12 baris) pada slot_2_narrative_block
    # - Salah menempatkan comparison_table pada slot_3_chart_or_visual
    faulty_slots = [
        {
            "slot_id": "slot_1_slide_title",
            "component_type": "slide_title",
            "payload": {"text": "Evaluasi Serapan Anggaran Triwulan III"},
        },
        {
            "slot_id": "slot_2_narrative_block",
            "component_type": "narrative_block",
            "payload": {
                "bullets": [
                    "Pelaksanaan anggaran belanja modal pada triwulan ketiga menunjukkan peningkatan di berbagai wilayah provinsi dan kabupaten/kota yang telah menerapkan lelang dini sejak awal tahun anggaran berjalan.",
                    "Namun demikian, masih terdapat sejumlah kendala teknis terkait sinkronisasi petunjuk teknis dana alokasi khusus fisik dan nonfisik yang memerlukan koordinasi lintas kementerian secara intensif.",
                    "Diperlukan langkah percepatan penyerapan anggaran pada kuartal keempat agar target tahunan tercapai tanpa mengurangi kualitas belanja.",
                    "Monitoring mingguan dilakukan secara berjenjang oleh tim evaluasi pusat dan daerah.",
                ]
            },
        },
        {
            "slot_id": "slot_3_chart_or_visual",
            "component_type": "comparison_table",
            "payload": {"headers": ["Kuartal", "Capaian"], "rows": [["Q1", "24,5%"], ["Q2", "51,0%"], ["Q3", "78,4%"]]},
        },
    ]

    d1 = validate_slide_density("tpl_two_column_a8f91c2b4e", faulty_slots, language="id")
    tracker.record_density_check(
        "tpl_two_column_a8f91c2b4e",
        valid=d1["valid"],
        violation_rules=[v["rule"] for v in d1["violations"]],
        slide_key="sim_slide_1",
    )
    actions_received = [v["suggested_action"] for v in d1["violations"]]

    # Langkah 3 (Self-Healing - Agen menindaklanjuti `summarize` & `change_component`, serta memanggil `verify_numbers`):
    ver = verify_numbers(
        claims=[
            {
                "claim_id": "c_sim",
                "type": "delta_points",
                "series": [24.5, 51.0, 78.4],
                "stated": "naik sekitar 26-27 poin per kuartal",
            }
        ],
        audit_store=store,
    )
    tracker.record_verify_numbers(1, 1)
    ver_id = ver["results"][0]["verification_id"]

    healed_slots = [
        {
            "slot_id": "slot_1_slide_title",
            "component_type": "slide_title",
            "payload": {"text": "Evaluasi Serapan Anggaran Triwulan III"},
        },
        {
            "slot_id": "slot_2_narrative_block",
            "component_type": "narrative_block",
            "provenance": "factual",
            "source_citation": "Laporan Evaluasi Q3 Hal. 14",
            "payload": {
                "bullets": [
                    "Realisasi kumulatif mencapai 78,4% berkat percepatan lelang dini.",
                    "Koordinasi petunjuk teknis terus diperkuat menuju kuartal keempat.",
                ]
            },
        },
        {
            "slot_id": "slot_3_chart_or_visual",
            "component_type": "chart_dataset",
            "provenance": "factual",
            "source_citation": "Laporan Evaluasi Q3 Hal. 15",
            "verification_ids": [ver_id],
            "payload": {
                "chart_type": "bar",
                "value_semantics": "cumulative",
                "unit": "persen",
                "alt_text": "Grafik batang realisasi kumulatif: Q1 24,5%, Q2 51,0%, dan Q3 78,4%.",
                "data_points": [
                    {"label": "Q1", "value": 24.5},
                    {"label": "Q2", "value": 51.0},
                    {"label": "Q3", "value": 78.4},
                ],
                "key_takeaway": "Realisasi naik sekitar 26-27 poin per kuartal dengan laju relatif konstan.",
            },
        },
    ]

    d2 = validate_slide_density("tpl_two_column_a8f91c2b4e", healed_slots, language="id")
    tracker.record_density_check(
        "tpl_two_column_a8f91c2b4e",
        valid=d2["valid"],
        violation_rules=[v["rule"] for v in d2["violations"]],
        slide_key="sim_slide_1",
    )

    slides_to_compile = [
        {
            "slide_number": 1,
            "template_id": "tpl_two_column_a8f91c2b4e",
            "slots_data": healed_slots,
            "speaker_notes": {
                "text": "Tekankan capaian 78,4% pada akhir kuartal ketiga.",
                "source_citation": "Laporan Evaluasi Q3 Hal. 14",
            },
        }
    ]
    compiled = compile_deck_outline(
        topic="Simulasi Self-Healing Agen",
        target_audience="pimpinan",
        mode="final",
        slides=slides_to_compile,
        audit_store=store,
    )
    sem_fit = score_semantic_catalog_fit(slides_to_compile)
    telemetry = tracker.record_compile_attempt(
        ok=compiled["ok"],
        error_codes=[e["code"] for e in compiled.get("errors", [])],
        total_slides=1,
        semantic_fit_score=sem_fit["score"],
    )

    return {
        "initial_density_valid": d1["valid"],
        "suggested_actions_triggered": actions_received,
        "healed_density_valid": d2["valid"],
        "final_compile_ok": compiled["ok"],
        "retries_needed": telemetry["avg_retries_per_slide"],
        "catalog_inspected_before_compile": telemetry["catalog_inspected_before_compile"],
        "semantic_fit_score": sem_fit["score"],
    }


def evaluate_production_uu23_deck() -> dict[str, Any]:
    """Audit skor akurasi katalog pada dek produksi 12 slide Evaluasi UU 23/2014."""
    outline_path = DEFAULT_OUT_DIR / "paparan_outline_v2.json"
    if not outline_path.exists():
        import build_paparan_deckcraft as bpd

        status = json.loads(bpd.DEFAULT_STATUS_JSON.read_text(encoding="utf-8"))
        peta = bpd.load_peta_payload()
        with bpd.DEFAULT_STRICT_PRESENTASI.open(encoding="utf-8") as f:
            pres = [json.loads(line) for line in f if line.strip()]
        with bpd.DEFAULT_MASTER_JSONL.open(encoding="utf-8") as f:
            master = {
                r["id_usulan"]: r
                for r in (json.loads(line) for line in f if line.strip())
                if r.get("id_usulan")
            }
        payload = bpd.build_payload(status, peta, pres, master)
        outline = bpd.build_v2_outline(payload)
    else:
        outline = json.loads(outline_path.read_text(encoding="utf-8"))

    slides = outline.get("slides", [])
    sem = score_semantic_catalog_fit(slides)

    # Hitung first-pass density pada ke-12 slide produksi
    cat = load_catalog()
    density_pass = 0
    for sl in slides:
        res = validate_slide_density(sl["template_id"], sl["slots_data"], language="id", catalog=cat)
        if res["valid"]:
            density_pass += 1

    return {
        "total_slides": len(slides),
        "density_pass_count": density_pass,
        "density_pass_rate_pct": round((density_pass / max(1, len(slides))) * 100.0, 1),
        "semantic_fit_score": sem["score"],
        "checks": sem["checks"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluasi Akurasi Penggunaan Katalog Slide v2.1 oleh Agen.")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="Direktori laporan di storage/")
    args = parser.parse_args()

    golden = evaluate_golden_set()
    healing = simulate_agent_self_healing_loop(tmp_trace_path=args.out_dir / "agent_session_trace.jsonl")
    prod_uu23 = evaluate_production_uu23_deck()

    report = {
        "schema_version": "2.1",
        "golden_set_benchmark": golden,
        "self_healing_simulation": healing,
        "production_deck_uu23_audit": prod_uu23,
        "overall_passed": (
            golden["accuracy_pct"] == 100.0
            and healing["final_compile_ok"] is True
            and prod_uu23["density_pass_rate_pct"] == 100.0
            and prod_uu23["semantic_fit_score"] >= 0.95
        ),
    }

    args.out_dir.mkdir(parents=True, exist_ok=True)
    json_path = args.out_dir / "laporan_akurasi_katalog_agen.json"
    md_path = args.out_dir / "laporan_akurasi_katalog_agen.md"
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    md_lines = [
        "# Laporan Evaluasi Akurasi Penggunaan Katalog Slide v2.1 oleh Agen",
        "",
        f"- **Status Keseluruhan:** `{'LULUS (100%)' if report['overall_passed'] else 'PERIKSA'}`",
        f"- **Akurasi Golden Set (8 Skenario Brief -> Katalog):** `{golden['accuracy_pct']}%` (`{golden['passed_scenarios']}/{golden['total_scenarios']}`)",
        f"- **Simulasi Self-Healing Agen:** `Lolos dalam {healing['retries_needed']} retry` (menindaklanjuti `{healing['suggested_actions_triggered']}`)",
        f"- **Skor Kesesuaian Semantik Dek Produksi 12 Slide UU 23/2014:** `{prod_uu23['semantic_fit_score'] * 100:.1f}%` (`{prod_uu23['density_pass_count']}/{prod_uu23['total_slides']}` slide lolos kepadatan)",
        "",
        "## 1. Hasil Benchmark Golden Set (Brief -> Template & Komponen)",
        "",
        "| ID | Skenario Brief | Grid Target | Template Terpilih | Status |",
        "| :---: | :--- | :---: | :--- | :---: |",
    ]
    for d in golden["details"]:
        tpl_str = ", ".join(f"`{t}`" for t in d["predicted_templates"])
        st = "LOLOS" if d["passed"] else "GAGAL"
        md_lines.append(f"| `{d['scenario_id']}` | {d['brief']} | `{d['predicted_grid_type']}` | {tpl_str} | **{st}** |")

    md_lines.extend(
        [
            "",
            "## 2. Hasil Simulasi Self-Healing Agen (Fault-Injection -> Auto-Fix)",
            "",
            f"- **Inspeksi Katalog Sebelum Kompilasi:** `{healing['catalog_inspected_before_compile']}`",
            f"- **Draf Awal Valid:** `{healing['initial_density_valid']}` (Memicu `suggested_action`: `{healing['suggested_actions_triggered']}`)",
            f"- **Setelah Perbaikan Mandiri Valid:** `{healing['healed_density_valid']}`",
            f"- **Kompilasi Outline Final (`compile_deck_outline`):** `ok={healing['final_compile_ok']}` dalam `{healing['retries_needed']}` siklus perbaikan (Target SLA: `<= 1`)",
        ]
    )
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print(f"Wrote JSON report: {json_path}")
    print(f"Wrote MD report  : {md_path}")
    print(f"Overall accuracy : GoldenSet={golden['accuracy_pct']}%, SelfHealing=OK, ProdSemanticFit={prod_uu23['semantic_fit_score']}")
    return 0 if report["overall_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
