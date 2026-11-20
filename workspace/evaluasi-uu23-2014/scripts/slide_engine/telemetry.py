"""Telemetri otomatis, audit jejak pemanggilan katalog (Trajectory Check), dan evaluator akurasi agen (v2.1)."""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
import json
from pathlib import Path
from typing import Any

from .catalog import REPORTS_DIR, SlideCatalog, load_catalog

DEFAULT_TRACE_PATH = REPORTS_DIR / "paparan" / "agent_session_trace.jsonl"


class AgentSessionTracker:
    """Pencatat otomatis urutan pemanggilan tool katalog, retry per slide, dan skor akurasi agen."""

    def __init__(self, trace_path: Path | None = DEFAULT_TRACE_PATH) -> None:
        self.trace_path = trace_path
        self.reset()

    def reset(self) -> None:
        self.resources_read: list[str] = []
        self.searches_made: int = 0
        self.numbers_verified: int = 0
        # key: template_id_or_slide_tag -> list[bool] (riwayat valid/invalid)
        self.density_history: dict[str, list[bool]] = {}
        self.compile_history: list[dict[str, Any]] = []
        self.events: list[dict[str, Any]] = []

    def _log_event(self, tool_name: str, summary: dict[str, Any]) -> None:
        tz_wib = timezone(timedelta(hours=7))
        evt = {
            "timestamp": datetime.now(tz_wib).isoformat(timespec="seconds"),
            "tool": tool_name,
            **summary,
        }
        self.events.append(evt)
        if self.trace_path:
            try:
                self.trace_path.parent.mkdir(parents=True, exist_ok=True)
                with self.trace_path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(evt, ensure_ascii=False) + "\n")
            except Exception:
                pass

    def record_resource_read(self, uri: str) -> None:
        self.resources_read.append(uri)
        self._log_event("read_slide_catalog_resource", {"uri": uri})

    def record_search(self, query: str, result_count: int, relaxed: bool) -> None:
        self.searches_made += 1
        self._log_event(
            "search_slide_assets",
            {"query": query, "result_count": result_count, "relaxed": relaxed},
        )

    def record_verify_numbers(self, total_claims: int, verified_count: int) -> None:
        self.numbers_verified += verified_count
        self._log_event(
            "verify_slide_numbers",
            {"total_claims": total_claims, "verified_count": verified_count},
        )

    def record_density_check(
        self,
        template_id: str,
        valid: bool,
        violation_rules: list[str],
        slide_key: str | None = None,
    ) -> None:
        key = slide_key or f"{template_id}#{len(self.density_history) + 1}"
        self.density_history.setdefault(key, []).append(valid)
        self._log_event(
            "validate_slide_density",
            {
                "slide_key": key,
                "template_id": template_id,
                "valid": valid,
                "violation_rules": violation_rules,
                "attempt_number": len(self.density_history[key]),
            },
        )

    def record_compile_attempt(
        self,
        ok: bool,
        error_codes: list[str],
        total_slides: int,
        semantic_fit_score: float,
    ) -> dict[str, Any]:
        attempt_num = len(self.compile_history) + 1
        rec = {
            "attempt": attempt_num,
            "ok": ok,
            "error_codes": error_codes,
            "total_slides": total_slides,
            "semantic_fit_score": semantic_fit_score,
        }
        self.compile_history.append(rec)
        report = self.build_accuracy_report(semantic_fit_score=semantic_fit_score)
        self._log_event("compile_deck_outline", {**rec, "telemetry": report})
        return report

    def build_accuracy_report(self, semantic_fit_score: float = 1.0) -> dict[str, Any]:
        """Hitung indikator kepatuhan SOP & SLA v2.1 untuk sesi aktif."""
        catalog_inspected = any(
            uri.startswith(("slide://templates/", "slide://rules/policy"))
            for uri in self.resources_read
        )

        total_tracked_slides = len(self.density_history)
        if total_tracked_slides > 0:
            first_pass_ok = sum(1 for hist in self.density_history.values() if hist and hist[0] is True)
            first_pass_rate = round((first_pass_ok / total_tracked_slides) * 100.0, 1)
            total_retries = sum(max(0, len(hist) - 1) for hist in self.density_history.values())
            avg_retries = round(total_retries / total_tracked_slides, 2)
        else:
            first_pass_rate = 100.0
            avg_retries = 0.0

        compile_attempts = len(self.compile_history)
        first_compile_ok = bool(self.compile_history and self.compile_history[0]["ok"] is True)
        deck_retries = max(0, compile_attempts - 1)

        sla_passed = (
            first_pass_rate >= 80.0
            and avg_retries <= 1.0
            and deck_retries <= 3
            and semantic_fit_score >= 0.85
        )

        return {
            "catalog_inspected_before_compile": catalog_inspected,
            "resources_read_count": len(self.resources_read),
            "unique_resources_read": sorted(set(self.resources_read)),
            "first_pass_density_pass_rate_pct": first_pass_rate,
            "avg_retries_per_slide": avg_retries,
            "first_pass_compile_ok": first_compile_ok,
            "deck_compile_retries": deck_retries,
            "verified_numbers_count": self.numbers_verified,
            "semantic_catalog_fit_score": round(semantic_fit_score, 3),
            "sla_v2_target_met": sla_passed,
        }


_GLOBAL_TRACKER = AgentSessionTracker()


def get_default_session_tracker() -> AgentSessionTracker:
    return _GLOBAL_TRACKER


def score_semantic_catalog_fit(
    slides: list[dict[str, Any]],
    catalog: SlideCatalog | None = None,
) -> dict[str, Any]:
    """Evaluasi ketepatan semantik pemilihan template_id & component_type terhadap struktur data."""
    cat = catalog or load_catalog()
    if not slides:
        return {"score": 0.0, "checks": []}

    checks: list[dict[str, Any]] = []
    passed_points = 0.0
    total_points = 0.0

    for idx, sl in enumerate(slides):
        s_num = int(sl.get("slide_number", idx + 1))
        tpl_id = str(sl.get("template_id", ""))
        tpl = cat.get_template(tpl_id) or {}
        grid_type = str(tpl.get("grid_type", ""))
        slots = sl.get("slots_data", [])

        total_points += 1.0
        comp_types = [str(s.get("component_type", "")) for s in slots if s.get("component_type") != "slide_title"]

        # Aturan Semantik 1: Slide pertama dek (>= 3 slide) idealnya berupa cover
        if idx == 0 and len(slides) >= 3:
            if grid_type == "cover":
                passed_points += 1.0
                checks.append({"slide": s_num, "check": "opening_cover", "fit": True})
            else:
                checks.append(
                    {
                        "slide": s_num,
                        "check": "opening_cover",
                        "fit": False,
                        "reason": "Dek >= 3 slide sebaiknya diawali template cover.",
                    }
                )
            continue

        # Aturan Semantik 2: Jika memuat chart_dataset, idealnya memakai hybrid atau two_column (ada ruang narasi/takeaway)
        if "chart_dataset" in comp_types:
            has_context = any(c in ("narrative_block", "bullet_list", "metric_card_group") for c in comp_types)
            if grid_type in ("hybrid", "two_column") and has_context:
                passed_points += 1.0
                checks.append({"slide": s_num, "check": "chart_with_context_panel", "fit": True})
            else:
                passed_points += 0.5
                checks.append(
                    {
                        "slide": s_num,
                        "check": "chart_with_context_panel",
                        "fit": False,
                        "reason": "Grafik sebaiknya didampingi panel konteks pada template hybrid/two_column.",
                    }
                )
            continue

        # Aturan Semantik 3: Jika memuat comparison_table, wajib di grid_matrix dengan baris <= 7
        if "comparison_table" in comp_types:
            tbl_slot = next(s for s in slots if s.get("component_type") == "comparison_table")
            rows = (tbl_slot.get("payload") or {}).get("rows", [])
            if grid_type == "grid_matrix" and len(rows) <= 7:
                passed_points += 1.0
                checks.append({"slide": s_num, "check": "table_grid_and_pagination", "fit": True})
            else:
                checks.append(
                    {
                        "slide": s_num,
                        "check": "table_grid_and_pagination",
                        "fit": False,
                        "reason": "Tabel harus menggunakan grid_matrix dan maksimal 7 baris per slide.",
                    }
                )
            continue

        # Aturan Semantik 4: Jika seluruh slot yang diharapkan template terisi (atau needs_data eksplisit), nilai penuh
        expected_slots = len(tpl.get("slots", []))
        if len(slots) == expected_slots and expected_slots > 0:
            passed_points += 1.0
            checks.append({"slide": s_num, "check": "full_slot_utilization", "fit": True})
        else:
            passed_points += 0.7
            checks.append(
                {
                    "slide": s_num,
                    "check": "full_slot_utilization",
                    "fit": False,
                    "reason": f"Terisi {len(slots)} dari {expected_slots} slot template {tpl_id}.",
                }
            )

    score = round(passed_points / max(1.0, total_points), 3)
    return {"score": score, "checks": checks}
