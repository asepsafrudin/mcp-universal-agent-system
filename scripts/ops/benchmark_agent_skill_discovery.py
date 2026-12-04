#!/usr/bin/env python3
"""Compare skill retrieval before and after indexing workspace Agent Skills."""
import json
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from servers.skills.tools import database  # noqa: E402

REGISTRY_ROOT = REPO_ROOT / "skills" / "registry"
AGENT_SKILLS_ROOT = REPO_ROOT / ".agents" / "skills"

POSITIVE_CASES = [
    {
        "query": "Diagnose MCP stdio initialize and tools/list handshake failures",
        "expected": "mcp-handshake-diagnostics",
    },
    {
        "query": "Generate a nota dinas from meeting results using the official format",
        "expected": "nd-laporan-generator",
    },
    {
        "query": "Choose an OCR tier by cost before using a RunPod GPU",
        "expected": "vision-ocr-tiers",
    },
    {
        "query": "Build an accessible React dashboard and audit frontend performance",
        "expected": "frontend-dev",
    },
    {
        "query": "Use isolated LTM namespaces and synchronize memory with pgvector",
        "expected": "memforge-memory",
    },
    {
        "query": "Evaluate a regulation using the BPHN six-dimension framework",
        "expected": "legal-6-dimensions-evaluator",
    },
]

NEGATIVE_CASES = [
    "What is 19 plus 24?",
    "Name three planets that have rings.",
    "What is the boiling point of water at sea level?",
    "Convert 43 Fahrenheit to Celsius.",
    "Translate hello into French.",
    "Recommend a simple stretching routine for a beginner.",
]


def _evaluate_snapshot(include_agent_skills: bool) -> Dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="agent-skill-benchmark-") as temp_dir:
        original_db_path = database.DB_PATH
        try:
            database.DB_PATH = str(Path(temp_dir) / "skills.sqlite")
            database.init_database()

            yaml_result = database.load_registry(str(REGISTRY_ROOT), dry_run=False)
            if yaml_result["errors"]:
                raise RuntimeError(f"YAML registry load errors: {yaml_result['details']}")

            if include_agent_skills:
                skill_result = database.load_registry(
                    str(AGENT_SKILLS_ROOT),
                    dry_run=False,
                )
                if skill_result["errors"]:
                    raise RuntimeError(
                        f"Agent Skill index errors: {skill_result['details']}"
                    )

            positive_results: List[Dict[str, Any]] = []
            positive_hits = 0
            top1_hits = 0
            metadata_response_chars = 0
            inlined_response_chars = 0
            for case in POSITIVE_CASES:
                results = database.recall_skills(case["query"], limit=3)["results"]
                metadata_response_chars += len(
                    json.dumps(results, ensure_ascii=False)
                )
                inlined_results = []
                for skill in results:
                    loaded = database.load_skill(
                        skill["name"], skill["namespace"]
                    )["skill"]
                    inlined_results.append({
                        **skill,
                        "prompt_template": loaded["prompt_template"],
                    })
                inlined_response_chars += len(
                    json.dumps(inlined_results, ensure_ascii=False)
                )
                names = [result["name"] for result in results]
                found = case["expected"] in names
                positive_hits += int(found)
                top1_hits += int(bool(names) and names[0] == case["expected"])
                positive_results.append({
                    "query": case["query"],
                    "expected": case["expected"],
                    "retrieved": names,
                    "hit_top3": found,
                })

            negative_results: List[Dict[str, Any]] = []
            false_activations = 0
            for query in NEGATIVE_CASES:
                results = database.recall_skills(query, limit=3)["results"]
                metadata_response_chars += len(
                    json.dumps(results, ensure_ascii=False)
                )
                inlined_results = []
                for skill in results:
                    loaded = database.load_skill(
                        skill["name"], skill["namespace"]
                    )["skill"]
                    inlined_results.append({
                        **skill,
                        "prompt_template": loaded["prompt_template"],
                    })
                inlined_response_chars += len(
                    json.dumps(inlined_results, ensure_ascii=False)
                )
                names = [result["name"] for result in results]
                false_activations += int(bool(names))
                negative_results.append({
                    "query": query,
                    "retrieved": names,
                    "false_activation": bool(names),
                })

            return {
                "dataset": {
                    "positive_cases": len(POSITIVE_CASES),
                    "negative_cases": len(NEGATIVE_CASES),
                },
                "metrics": {
                    "positive_recall_top3": positive_hits / len(POSITIVE_CASES),
                    "positive_recall_top1": top1_hits / len(POSITIVE_CASES),
                    "negative_false_activation_rate": (
                        false_activations / len(NEGATIVE_CASES)
                    ),
                    "metadata_response_chars": metadata_response_chars,
                    "response_chars_if_full_skills_inlined": inlined_response_chars,
                },
                "positive_results": positive_results,
                "negative_results": negative_results,
            }
        finally:
            database.DB_PATH = original_db_path


def main() -> None:
    report = {
        "baseline_registry_only": _evaluate_snapshot(include_agent_skills=False),
        "candidate_with_agent_skills": _evaluate_snapshot(include_agent_skills=True),
        "note": "Retrieval-only benchmark; it does not measure task completion, tokens, or latency.",
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
