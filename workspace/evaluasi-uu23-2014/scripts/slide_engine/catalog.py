"""Loader katalog template, skema komponen, kebijakan slide, dan pencarian aset (v2.1)."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Any

WORKSPACE_DIR = Path(__file__).resolve().parent.parent.parent
DESIGN_DIR = WORKSPACE_DIR / "design"
REPORTS_DIR = WORKSPACE_DIR / "storage" / "reports"

DEFAULT_TEMPLATES_PATH = DESIGN_DIR / "slide_templates_v2.json"
DEFAULT_COMPONENTS_PATH = DESIGN_DIR / "component_schema_v2.json"
DEFAULT_POLICY_PATH = DESIGN_DIR / "slide_policy_v2.json"

_SCRIPT_TAG_RE = re.compile(r"<\s*/?\s*script\b[^>]*>", re.IGNORECASE)
_INJECTION_REGEXES = [
    re.compile(r"abaikan\s+(semua\s+|seluruh\s+)?(aturan|instruksi)", re.IGNORECASE),
    re.compile(r"ignore\s+(all\s+|previous\s+)?(rules|instructions)", re.IGNORECASE),
    re.compile(r"system\s*prompt\s*:", re.IGNORECASE),
    re.compile(r"jalankan\s+perintah\s+ini", re.IGNORECASE),
]


@dataclass(frozen=True)
class SlideCatalog:
    """Katalog otoritatif template, skema komponen, dan kebijakan slide v2.1."""

    templates_raw: dict[str, Any]
    components_raw: dict[str, Any]
    policy_raw: dict[str, Any]
    templates_by_id: dict[str, dict[str, Any]]

    @property
    def catalog_version(self) -> str:
        return str(self.templates_raw.get("catalog_version", "2026.11.1"))

    @property
    def schema_version(self) -> str:
        return str(self.templates_raw.get("schema_version", "2.1"))

    def get_template(self, template_id: str) -> dict[str, Any] | None:
        return self.templates_by_id.get(template_id)

    def get_slot(self, template_id: str, slot_id: str) -> dict[str, Any] | None:
        tpl = self.get_template(template_id)
        if not tpl:
            return None
        for slot in tpl.get("slots", []):
            if slot.get("slot_id") == slot_id:
                return slot
        return None


def load_catalog(
    templates_path: Path = DEFAULT_TEMPLATES_PATH,
    components_path: Path = DEFAULT_COMPONENTS_PATH,
    policy_path: Path = DEFAULT_POLICY_PATH,
) -> SlideCatalog:
    """Muat katalog template, skema komponen, dan kebijakan dari berkas JSON otoritatif."""
    templates_raw = json.loads(templates_path.read_text(encoding="utf-8"))
    components_raw = json.loads(components_path.read_text(encoding="utf-8"))
    policy_raw = json.loads(policy_path.read_text(encoding="utf-8"))
    by_id = {t["template_id"]: t for t in templates_raw.get("templates", [])}
    return SlideCatalog(
        templates_raw=templates_raw,
        components_raw=components_raw,
        policy_raw=policy_raw,
        templates_by_id=by_id,
    )


def read_slide_resource(uri: str, catalog: SlideCatalog | None = None) -> dict[str, Any]:
    """Resolusi URI resource MCP (`slide://templates/index`, `slide://templates/{grid_type}`, dll.)."""
    cat = catalog or load_catalog()
    if uri == "slide://templates/index":
        return {
            "schema_version": cat.schema_version,
            "catalog_version": cat.catalog_version,
            "templates": [
                {
                    "template_id": t["template_id"],
                    "grid_type": t["grid_type"],
                    "is_structural": bool(t.get("is_structural", False)),
                    "name": t.get("name", ""),
                    "slot_count": len(t.get("slots", [])),
                }
                for t in cat.templates_raw.get("templates", [])
            ],
        }
    if uri.startswith("slide://templates/"):
        grid_type = uri.split("slide://templates/", 1)[1].strip("/")
        matched = [
            t for t in cat.templates_raw.get("templates", []) if t.get("grid_type") == grid_type
        ]
        if not matched:
            raise ValueError(f"Grid type tidak ditemukan di katalog: {grid_type!r}")
        return {
            "schema_version": cat.schema_version,
            "catalog_version": cat.catalog_version,
            "grid_type": grid_type,
            "templates": matched,
        }
    if uri == "slide://components/schema":
        return cat.components_raw
    if uri == "slide://rules/policy":
        return cat.policy_raw
    raise ValueError(f"Resource URI tidak dikenal: {uri!r}")


def detect_prompt_injection(data: Any, catalog: SlideCatalog | None = None) -> list[str]:
    """Deteksi upaya prompt injection atau skrip berbahaya di dalam teks data."""
    cat = catalog or load_catalog()
    patterns = [p.lower() for p in cat.policy_raw.get("prompt_injection_patterns", [])]
    findings: list[str] = []

    def _scan(val: Any, path: str) -> None:
        if isinstance(val, str):
            low = val.lower()
            for pat in patterns:
                if pat in low:
                    findings.append(f"Indikasi prompt injection pada {path}: pola {pat!r} terdeteksi.")
                    return
            for rx in _INJECTION_REGEXES:
                if rx.search(val):
                    findings.append(f"Indikasi prompt injection pada {path}: pola {rx.pattern!r} terdeteksi.")
                    return
            if _SCRIPT_TAG_RE.search(val) or "javascript:" in low:
                findings.append(f"Indikasi injeksi skrip/HTML pada {path}.")
        elif isinstance(val, dict):
            for k, v in val.items():
                _scan(v, f"{path}.{k}" if path else str(k))
        elif isinstance(val, list):
            for idx, item in enumerate(val):
                _scan(item, f"{path}[{idx}]")

    _scan(data, "payload")
    return findings


def sanitize_text(value: Any) -> Any:
    """Sanitasi rekursif karakter/tag skrip berbahaya dari payload sebelum diserahkan ke renderer."""
    if isinstance(value, str):
        cleaned = _SCRIPT_TAG_RE.sub("", value)
        cleaned = re.sub(r"javascript\s*:", "", cleaned, flags=re.IGNORECASE)
        return cleaned
    if isinstance(value, dict):
        return {k: sanitize_text(v) for k, v in value.items()}
    if isinstance(value, list):
        return [sanitize_text(v) for v in value]
    return value


def _build_default_local_corpus() -> list[dict[str, Any]]:
    """Bangun korpus aset komponen faktual dari dashboard_status.json bila tersedia."""
    status_path = REPORTS_DIR / "dashboard_status.json"
    corpus: list[dict[str, Any]] = []
    if status_path.exists():
        try:
            st = json.loads(status_path.read_text(encoding="utf-8"))
            s = st.get("summary", {})
            tgt = st.get("target_record", {})
            hitl = st.get("hitl", {})
            corpus.extend(
                [
                    {
                        "asset_id": "kpi-uu23-summary-01",
                        "component_type": "metric_card_group",
                        "audience": "pimpinan",
                        "provenance": "factual",
                        "confidence_score": 0.95,
                        "source_citation": "storage/reports/dashboard_status.json (summary)",
                        "keywords": "dokumen sumber butir record aktif lampiran evaluasi uu 23 2014 kpi",
                        "preview": f"Konsolidasi {s.get('dokumen', 44)} dokumen sumber dan {s.get('record', 814)} butir data.",
                    },
                    {
                        "asset_id": "chart-uu23-target-02",
                        "component_type": "chart_dataset",
                        "audience": "pimpinan",
                        "provenance": "factual",
                        "confidence_score": 0.92,
                        "source_citation": "storage/reports/dashboard_status.json (target_record)",
                        "keywords": "target muatan batang tubuh lampiran urusan kajian naratif grafik",
                        "preview": (
                            f"Batang Tubuh: {tgt.get('BATANG_TUBUH', 453)}, "
                            f"Lampiran Urusan: {tgt.get('LAMPIRAN_URUSAN', 322)}, "
                            f"Kajian Naratif: {tgt.get('KAJIAN_NARATIF', 39)}."
                        ),
                    },
                    {
                        "asset_id": "nar-uu23-hitl-03",
                        "component_type": "narrative_block",
                        "audience": "teknis",
                        "provenance": "factual",
                        "confidence_score": 0.88,
                        "source_citation": "storage/reports/dashboard_status.json (hitl)",
                        "keywords": "verifikasi manual hitl atestasi antrean dokumen",
                        "preview": f"Progres verifikasi manual mencapai {hitl.get('progress_pct', 2.3)}% dengan atestasi valid.",
                    },
                ]
            )
        except Exception:
            pass

    # Tambahkan 1 aset illustrative sebagai benih uji (harus terfilter pada mode final)
    corpus.append(
        {
            "asset_id": "demo-chartqa-seed-99",
            "component_type": "chart_dataset",
            "audience": "publik",
            "provenance": "illustrative",
            "confidence_score": 0.85,
            "source_citation": "Synthetic ChartQA Benchmark Seed",
            "keywords": "contoh grafik sintetis demo benchmark",
            "preview": "Data contoh sintetis untuk pengujian renderer grafik.",
        }
    )
    return corpus


def search_slide_assets(
    query: str,
    component_type: str | None = None,
    audience: str | None = None,
    limit: int = 5,
    min_confidence: float = 0.6,
    provenance: str | list[str] | None = None,
    corpus: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Cari kandidat komponen slide dengan skor kepercayaan dan fallback query relaxation."""
    items = corpus if corpus is not None else _build_default_local_corpus()
    q_tokens = [tok.lower() for tok in re.findall(r"\w+", query) if len(tok) >= 2]

    allowed_prov: set[str] | None = None
    if isinstance(provenance, str):
        allowed_prov = {provenance}
    elif isinstance(provenance, list):
        allowed_prov = set(provenance)

    def _run_filter(strict_audience: bool) -> list[dict[str, Any]]:
        scored: list[dict[str, Any]] = []
        for item in items:
            if component_type and item.get("component_type") != component_type:
                continue
            if strict_audience and audience and item.get("audience") not in (audience, "all", None):
                continue
            if allowed_prov and item.get("provenance") not in allowed_prov:
                continue

            base_conf = float(item.get("confidence_score", 0.75))
            haystack = " ".join(
                [
                    str(item.get("keywords", "")),
                    str(item.get("preview", "")),
                    str(item.get("asset_id", "")),
                    str(item.get("source_citation", "")),
                ]
            ).lower()

            if q_tokens:
                hits = sum(1 for tok in q_tokens if tok in haystack)
                if hits == 0 and strict_audience:
                    continue
                lexical_boost = (hits / len(q_tokens)) * 0.15
                score = round(min(0.99, base_conf * 0.85 + lexical_boost), 2)
            else:
                score = round(base_conf, 2)

            if score < min_confidence:
                continue

            scored.append(
                {
                    "asset_id": item["asset_id"],
                    "component_type": item["component_type"],
                    "provenance": item["provenance"],
                    "confidence_score": score,
                    "source_citation": item["source_citation"],
                    "preview": item["preview"],
                }
            )
        scored.sort(key=lambda x: x["confidence_score"], reverse=True)
        return scored[: max(1, limit)]

    results = _run_filter(strict_audience=True)
    relaxed = False
    if not results:
        results = _run_filter(strict_audience=False)
        relaxed = True

    return {
        "results": results,
        "query_used": query,
        "relaxed": relaxed,
    }
