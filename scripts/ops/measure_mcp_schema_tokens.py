#!/usr/bin/env python3
"""Ukur biaya token skema MCP (`tools/list`) secara read-only (TASK-366 / Proposal 42 Fase A).

Metode:
- Skema tool diambil dari baseline `servers/tests/baselines/<id>.json` (nama, description,
  inputSchema) — representasi yang sama dengan `tools/list` MCP.
- Token dihitung dengan `tiktoken` encoding `cl100k_base` atas JSON kanonik
  (`ensure_ascii=False, sort_keys=True, separators=(",",":")`).
- Skenario:
  1. `all_modular` — 11 server modular (manifest `config/modular-servers.json`).
  2. `active_clients` — entri `context_servers` Zed yang benar-benar dimuat klien
     (settings Linux `~/.config/zed/settings.json` dan WSL Windows bila ada).
  3. `dot_mcp_json` — seluruh entri `.mcp.json` (termasuk bridge yang belum punya baseline).
  4. `cli_projection` — proyeksi hemat jika namespace `cli-anything` menggantikan server
     yang tercakup (angka skema CLI 105 / facade 181 / discovery 222,67 token/tugas
     mengacu pada laporan repo publik commit `d522be9`; bukan angka terukur lokal).

Output: JSON + Markdown di `storage/reports/` (default nama `mcp-schema-token-baseline-<tanggal>`).
Skrip ini tidak mengubah server/konfigurasi apa pun.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

ROOT = next(
    (p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()),
    Path(__file__).resolve().parents[2],
)

# Pemetaan cakupan namespace cli-anything (repo publik) terhadap tool hub.
# "*" = seluruh tool server dianggap tercakup; list = hanya nama tool tertentu.
COVERAGE: Dict[str, Any] = {
    "fs": "*",
    "core": [
        "apply_patch",
        "copy_file",
        "delete_file",
        "grep_files",
        "http_request",
        "list_dir",
        "move_file",
        "read_file",
        "rust_scrape_url",
        "run_shell",
        "validate_command",
        "validate_path",
        "write_file",
    ],
    "memory": "*",
    "knowledge": "*",
    "skills": "*",
    "document": "*",
    "bridge": "*",
    "decision": [],
    "orchestrator": [],
    "office": [],
    "ula": [],
    "legal": [],
}

# Konstanta laporan repo publik (docs/eval_cli_anything_phase4.md, commit d522be9).
CLI_SCHEMA_TOKENS = 105
FACADE_SCHEMA_TOKENS = 181
DISCOVERY_TOKENS_6_TASKS = 1336

ZED_LINUX = Path.home() / ".config" / "zed" / "settings.json"
ZED_WSL = Path("/mnt/c/Users/aseps/AppData/Roaming/Zed/settings.json")


def _canonical(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _token_count(enc: Any, obj: Any) -> int:
    return len(enc.encode(_canonical(obj)))


def _manifest() -> Dict[str, Any]:
    return json.loads((ROOT / "config" / "modular-servers.json").read_text(encoding="utf-8"))


def _load_baselines() -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for path in sorted((ROOT / "servers" / "tests" / "baselines").glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        sid = str(data.get("server_id") or path.stem)
        out[sid] = data
    return out


def _measure_server(enc: Any, baseline: Dict[str, Any]) -> Dict[str, Any]:
    tools = baseline.get("tools", [])
    per_tool = {str(t.get("name")): _token_count(enc, t) for t in tools}
    return {
        "tool_count": len(tools),
        "tokens": _token_count(enc, tools),
        "per_tool_tokens": per_tool,
    }


def _server_id_from_entry(name: str, spec: Dict[str, Any], known_ids: Iterable[str]) -> str:
    """Petakan entri config klien (.mcp.json / Zed) ke id server/manifest."""
    args = [str(a) for a in spec.get("args", [])]
    if "servers.stdio_runner" in args:
        idx = args.index("servers.stdio_runner")
        if idx + 1 < len(args):
            return args[idx + 1]
    known = set(known_ids)
    if name in known:
        return name
    # pola "mcp-<id>-server"
    if name.startswith("mcp-") and name.endswith("-server"):
        cand = name[len("mcp-") : -len("-server")]
        if cand in known:
            return cand
    # pola "mcp-<id>-bridge" -> "<id>-bridge"
    if name.startswith("mcp-"):
        cand = name[len("mcp-") :]
        if cand in known:
            return cand
    return name


def _zed_context_servers(path: Path) -> Optional[Dict[str, Any]]:
    if not path.is_file():
        return None
    raw = path.read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except Exception:
        try:
            import json5  # type: ignore

            data = json5.loads(raw)
        except Exception:
            return None
    cs = data.get("context_servers")
    return cs if isinstance(cs, dict) else {}


def _scenario_for_entries(
    entries: Dict[str, Any], known_ids: Iterable[str], measured: Dict[str, Dict[str, Any]]
) -> Dict[str, Any]:
    servers: List[Dict[str, Any]] = []
    unknown: List[str] = []
    for name, spec in entries.items():
        sid = _server_id_from_entry(name, spec if isinstance(spec, dict) else {}, known_ids)
        row: Dict[str, Any] = {"entry": name, "server_id": sid}
        if sid in measured:
            row.update({"measured": True, **measured[sid]["measure"]})
            row.pop("per_tool_tokens", None)
        else:
            row.update({"measured": False, "reason": "tanpa baseline skema"})
            unknown.append(sid)
        servers.append(row)
    return {
        "server_count": len(entries),
        "measured_tool_count": sum(s["tool_count"] for s in servers if s.get("measured")),
        "measured_tokens": sum(s["tokens"] for s in servers if s.get("measured")),
        "unmeasured": sorted(set(unknown)),
        "servers": servers,
    }


def _coverage_projection(enc: Any, measured: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    covered_tokens = 0
    covered_tools = 0
    uncovered_tokens = 0
    uncovered_tools = 0
    uncovered_detail: Dict[str, int] = {}
    for sid, info in measured.items():
        spec = COVERAGE.get(sid, [])
        per_tool = info["measure"]["per_tool_tokens"]
        if spec == "*":
            covered_tools += len(per_tool)
            covered_tokens += sum(per_tool.values())
        else:
            allowed = set(spec)
            cov = [t for t in per_tool if t in allowed]
            unc = [t for t in per_tool if t not in allowed]
            covered_tools += len(cov)
            covered_tokens += sum(per_tool[t] for t in cov)
            uncovered_tools += len(unc)
            unc_tok = sum(per_tool[t] for t in unc)
            uncovered_tokens += unc_tok
            if unc:
                uncovered_detail[sid] = unc_tok
    full_tokens = sum(info["measure"]["tokens"] for info in measured.values())
    return {
        "full_schema_tokens": full_tokens,
        "covered_tools": covered_tools,
        "covered_tokens": covered_tokens,
        "uncovered_tools": uncovered_tools,
        "uncovered_tokens": uncovered_tokens,
        "uncovered_by_server": uncovered_detail,
        "cli_shell": _savings_row(full_tokens, uncovered_tokens, CLI_SCHEMA_TOKENS),
        "facade": _savings_row(full_tokens, uncovered_tokens, FACADE_SCHEMA_TOKENS),
        "full_coverage_hypothetical": {
            "mode": "semua domain tercakup namespace CLI",
            "session_6_tasks_total": FACADE_SCHEMA_TOKENS + DISCOVERY_TOKENS_6_TASKS,
            "savings_pct_6_tasks": round(
                100
                * (1 - (FACADE_SCHEMA_TOKENS + DISCOVERY_TOKENS_6_TASKS) / max(full_tokens, 1)),
                1,
            ),
            "savings_pct_per_request": round(100 * (1 - FACADE_SCHEMA_TOKENS / max(full_tokens, 1)), 1),
        },
    }


def _savings_row(full_tokens: int, uncovered_tokens: int, cli_schema: int) -> Dict[str, Any]:
    session_total = uncovered_tokens + cli_schema + DISCOVERY_TOKENS_6_TASKS
    return {
        "schema_per_request": uncovered_tokens + cli_schema,
        "session_6_tasks_total": session_total,
        "savings_pct_6_tasks": round(100 * (1 - session_total / max(full_tokens, 1)), 1),
        "savings_pct_per_request": round(
            100 * (1 - (uncovered_tokens + cli_schema) / max(full_tokens, 1)), 1
        ),
    }


def build_report(enc: Any) -> Dict[str, Any]:
    manifest = _manifest()
    baselines = _load_baselines()
    known_ids = {s["id"] for s in manifest["servers"]}

    measured: Dict[str, Dict[str, Any]] = {}
    for sid, baseline in baselines.items():
        measured[sid] = {"measure": _measure_server(enc, baseline)}

    all_modular = {
        "server_count": len(measured),
        "tool_count": sum(v["measure"]["tool_count"] for v in measured.values()),
        "tokens": sum(v["measure"]["tokens"] for v in measured.values()),
        "servers": [
            {
                "server_id": sid,
                "tool_count": v["measure"]["tool_count"],
                "tokens": v["measure"]["tokens"],
            }
            for sid, v in sorted(measured.items())
        ],
    }

    dot_mcp = json.loads((ROOT / ".mcp.json").read_text(encoding="utf-8"))
    mcp_entries = dot_mcp.get("mcpServers", {})
    dot_mcp_scenario = _scenario_for_entries(mcp_entries, known_ids, measured)

    active_clients: Dict[str, Any] = {}
    for label, path in (("zed_linux", ZED_LINUX), ("zed_wsl", ZED_WSL)):
        cs = _zed_context_servers(path)
        if cs is None:
            active_clients[label] = {"path": str(path), "available": False}
            continue
        active_clients[label] = {
            "path": str(path),
            "available": True,
            **_scenario_for_entries(cs, known_ids, measured),
        }

    return {
        "generated_at": date.today().isoformat(),
        "task": "TASK-366",
        "method": {
            "tokenizer": "tiktoken cl100k_base",
            "canonical_json": "ensure_ascii=False, sort_keys=True, separators=(',',':')",
            "source": "servers/tests/baselines/*.json (representasi tools/list)",
            "cli_constants_source": "repo publik commit d522be9: docs/eval_cli_anything_phase4.md (belum diverifikasi lokal)",
        },
        "scenarios": {
            "all_modular": all_modular,
            "active_clients": active_clients,
            "dot_mcp_json": dot_mcp_scenario,
            "cli_projection": _coverage_projection(enc, measured),
        },
        "g1_thresholds": {"stop_below_tokens": 5000, "proceed_above_tokens": 10000},
    }


def to_markdown(report: Dict[str, Any]) -> str:
    sc = report["scenarios"]
    allm = sc["all_modular"]
    cli = sc["cli_projection"]
    lines: List[str] = []
    lines.append(f"# Baseline Token Skema MCP Lokal — {report['generated_at']}")
    lines.append("")
    lines.append(
        "> Laporan read-only TASK-366 (Proposal 42 Fase A / Gerbang G1). "
        "Tokenizer `tiktoken cl100k_base`; skema dari `servers/tests/baselines/*.json`."
    )
    lines.append("")
    lines.append("## 1. Ringkasan")
    lines.append("")
    lines.append("| Skenario | Server | Tool | Token skema |")
    lines.append("|---|---:|---:|---:|")
    lines.append(
        f"| Semua 11 server modular | {allm['server_count']} | {allm['tool_count']} | {allm['tokens']} |"
    )
    for label, info in sc["active_clients"].items():
        if not info.get("available"):
            continue
        lines.append(
            f"| Klien aktif ({label}) | {info['server_count']} | {info['measured_tool_count']} | {info['measured_tokens']} |"
        )
    lines.append(
        f"| `.mcp.json` ({sc['dot_mcp_json']['server_count']} entri, {len(sc['dot_mcp_json']['unmeasured'])} tanpa baseline) "
        f"| {sc['dot_mcp_json']['server_count'] - len(sc['dot_mcp_json']['unmeasured'])} "
        f"| {sc['dot_mcp_json']['measured_tool_count']} | {sc['dot_mcp_json']['measured_tokens']} |"
    )
    lines.append("")
    lines.append("### Per server modular")
    lines.append("")
    lines.append("| Server | Tool | Token skema |")
    lines.append("|---|---:|---:|")
    for row in allm["servers"]:
        lines.append(f"| `{row['server_id']}` | {row['tool_count']} | {row['tokens']} |")
    lines.append(f"| **Total** | **{allm['tool_count']}** | **{allm['tokens']}** |")
    lines.append("")
    lines.append("### Klien aktif (context_servers Zed)")
    lines.append("")
    for label, info in sc["active_clients"].items():
        if not info.get("available"):
            lines.append(f"- `{label}`: tidak tersedia di mesin ini.")
            continue
        entries = ", ".join(f"`{s['server_id']}`" for s in info["servers"])
        lines.append(
            f"- `{label}`: {info['server_count']} server ({entries}) — "
            f"{info['measured_tool_count']} tool, **{info['measured_tokens']} token**."
        )
    unmeasured = sorted(
        {
            u
            for info in sc["active_clients"].values()
            if info.get("available")
            for u in info.get("unmeasured", [])
        }
    )
    if unmeasured:
        lines.append(f"- Belum terukur (tanpa baseline skema): {', '.join(f'`{u}`' for u in unmeasured)}.")
    dot_unmeasured = sc["dot_mcp_json"].get("unmeasured", [])
    if dot_unmeasured:
        lines.append(
            "- `.mcp.json`: entri tanpa baseline skema: "
            + ", ".join(f"`{u}`" for u in dot_unmeasured)
            + "."
        )
    lines.append("")
    lines.append("## 2. Proyeksi `cli-anything` (estimasi)")
    lines.append("")
    lines.append(
        f"Cakupan namespace repo (fs/sys/net/memory/knowledge/skill/doc/bridge): "
        f"**{cli['covered_tools']} tool / {cli['covered_tokens']} token** tercakup; "
        f"**{cli['uncovered_tools']} tool / {cli['uncovered_tokens']} token** di luar cakupan."
    )
    lines.append("")
    lines.append("| Mode (skema penuh = %d token) | Skema/request | Total sesi 6 tugas | Hemat sesi | Hemat/request |" % cli["full_schema_tokens"])
    lines.append("|---|---:|---:|---:|---:|")
    for key, label in (("cli_shell", "CLI shell (105)"), ("facade", "Facade (181)")):
        row = cli[key]
        lines.append(
            f"| {label} | {row['schema_per_request']} | {row['session_6_tasks_total']} "
            f"| {row['savings_pct_6_tasks']}% | {row['savings_pct_per_request']}% |"
        )
    hyp = cli["full_coverage_hypothetical"]
    lines.append(
        f"| Hipotesis semua domain tercakup | {FACADE_SCHEMA_TOKENS} | {hyp['session_6_tasks_total']} "
        f"| {hyp['savings_pct_6_tasks']}% | {hyp['savings_pct_per_request']}% |"
    )
    lines.append("")
    lines.append("## 3. Gerbang G1")
    lines.append("")
    lines.append(
        f"- Ambang Proposal 42: **stop < {report['g1_thresholds']['stop_below_tokens']} token**, "
        f"**lanjut Fase C ≥ {report['g1_thresholds']['proceed_above_tokens']} token** (pada klien aktif)."
    )
    lines.append("- Keputusan G1 dicatat di Proposal 42; laporan ini adalah bukti mentah.")
    lines.append("")
    lines.append("## 4. Keterbatasan")
    lines.append("")
    lines.append("- Angka 105/181/1.336 token adalah konstanta laporan repo publik, belum diukur ulang lokal.")
    lines.append("- Token cakupan per-tool dijumlahkan aditif (aproksimasi; total skema penuh memakai serialisasi list).")
    lines.append("- Bridge `github`/`supabase` dan `mcp-execution-engine` belum punya baseline skema.")
    lines.append("- Klien dapat melakukan prompt caching; hemat aktual bisa lebih kecil.")
    lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Ukur token skema MCP lokal (read-only).")
    parser.add_argument("--out-dir", default=str(ROOT / "storage" / "reports"))
    parser.add_argument("--out-name", default=f"mcp-schema-token-baseline-{date.today().isoformat()}")
    parser.add_argument("--tokenizer", default="cl100k_base")
    args = parser.parse_args(argv)

    try:
        import tiktoken  # type: ignore
    except Exception as exc:  # pragma: no cover
        print(f"tiktoken tidak tersedia: {exc}", file=sys.stderr)
        return 2

    try:
        enc = tiktoken.get_encoding(args.tokenizer)
    except Exception as exc:  # pragma: no cover
        print(f"encoding tidak valid: {exc}", file=sys.stderr)
        return 2

    report = build_report(enc)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / f"{args.out_name}.json"
    md_path = out_dir / f"{args.out_name}.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(to_markdown(report), encoding="utf-8")

    sc = report["scenarios"]
    allm = sc["all_modular"]
    print(f"all_modular: {allm['tool_count']} tool = {allm['tokens']} token")
    for label, info in sc["active_clients"].items():
        if info.get("available"):
            print(
                f"active[{label}]: {info['measured_tool_count']} tool = {info['measured_tokens']} token "
                f"(unmeasured: {', '.join(info['unmeasured']) or '-'})"
            )
    print(f"dot_mcp_json: {sc['dot_mcp_json']['measured_tool_count']} tool terukur = {sc['dot_mcp_json']['measured_tokens']} token")
    cli = sc["cli_projection"]
    print(
        f"cli_projection: covered {cli['covered_tools']} tool/{cli['covered_tokens']} tok; "
        f"uncovered {cli['uncovered_tools']} tool/{cli['uncovered_tokens']} tok; "
        f"savings facade 6-tasks={cli['facade']['savings_pct_6_tasks']}%"
    )
    print(f"laporan: {json_path} ; {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
