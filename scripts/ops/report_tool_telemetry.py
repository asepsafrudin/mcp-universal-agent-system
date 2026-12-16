#!/usr/bin/env python3
"""Laporan agregasi telemetri pemanggilan tool MCP & aktivitas SSE untuk Fase 3.

Read-only: membaca ``config/modular-servers.json``, ``logs/mcp-tool-calls.jsonl``,
serta log HTTP/SSE server di ``logs/mcp-*-server.log`` untuk menyusun bukti
konsolidasi server berbasis observasi >=14 hari (PRD v3.1 Fase 3).
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
import re
import sys
from typing import Any

MCP_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = MCP_ROOT / "config" / "modular-servers.json"
DEFAULT_LOG = MCP_ROOT / "logs" / "mcp-tool-calls.jsonl"
DEFAULT_LOG_DIR = MCP_ROOT / "logs"

_SSE_TARGETS = ("office", "ula", "legal", "decision", "orchestrator")
_HTTP_HIT_RE = re.compile(r'"(?:GET|POST|OPTIONS|DELETE)\s+(/(?:sse|messages|api/[^\s"]*))')

# Daftar 17 tool `bridge` kanonik untuk audit per-tool Fase 3.
_BRIDGE_HINTS = (
    "bridge_status",
    "gemini_generate",
    "telegram_send_message",
    "telegram_get_updates",
    "telegram_get_me",
    "gmail_list_messages",
    "gmail_get_message",
    "gmail_send_message",
    "vision_ocr",
    "mikrotik_get_identity",
    "mikrotik_get_system_resource",
    "mikrotik_get_interfaces",
    "mikrotik_get_ip_addresses",
    "mikrotik_ping",
    "mikrotik_run_rest",
    "mikrotik_ssh_command",
    "mikrotik_export_config",
)


@dataclass(frozen=True)
class TelemetryReport:
    """Ringkasan terstruktur telemetri Fase 3."""

    total_records: int
    malformed_lines: int
    min_ts: str | None
    max_ts: str | None
    span_days: float
    servers: list[dict[str, Any]]
    top_tools: list[dict[str, Any]]
    errors: list[dict[str, Any]]
    phase3_focus: dict[str, Any]
    sse_log_summary: dict[str, dict[str, int]]


def _parse_ts(raw: str | None) -> datetime | None:
    if not raw or not isinstance(raw, str):
        return None
    val = raw.strip()
    if val.endswith("Z"):
        val = val[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(val)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def load_manifest_servers(manifest_path: Path) -> list[dict[str, Any]]:
    """Muat daftar server resmi dari ``config/modular-servers.json``."""
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    servers = data.get("servers", [])
    return [s for s in servers if isinstance(s, dict) and s.get("id")]


def scan_sse_logs(log_dir: Path, targets: tuple[str, ...] = _SSE_TARGETS) -> dict[str, dict[str, int]]:
    """Hitung kemunculan request ``/sse``, ``/messages``, dan ``/api/`` pada log server."""
    summary: dict[str, dict[str, int]] = {}
    for srv in targets:
        counts: Counter[str] = Counter()
        candidates = sorted(log_dir.glob(f"mcp-{srv}-server.log*"))
        for path in candidates:
            if path.suffix == ".gz":
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for line in text.splitlines():
                m = _HTTP_HIT_RE.search(line)
                if not m:
                    continue
                endpoint = m.group(1)
                if endpoint.startswith("/sse"):
                    counts["/sse"] += 1
                elif endpoint.startswith("/messages"):
                    counts["/messages"] += 1
                elif endpoint.startswith("/api/"):
                    counts["/api/*"] += 1
        summary[srv] = dict(sorted(counts.items()))
    return summary


def build_report(
    manifest_path: Path = DEFAULT_MANIFEST,
    log_path: Path = DEFAULT_LOG,
    log_dir: Path = DEFAULT_LOG_DIR,
    days: int | None = None,
    include_sse_logs: bool = True,
    now: datetime | None = None,
) -> TelemetryReport:
    """Bangun laporan telemetri Fase 3 tanpa memodifikasi state sistem."""
    manifest_servers = load_manifest_servers(manifest_path)
    server_ids = [str(s["id"]) for s in manifest_servers]
    cutoff = (now or datetime.now(UTC)) - timedelta(days=days) if days and days > 0 else None

    by_server: Counter[str] = Counter()
    by_transport: dict[str, Counter[str]] = defaultdict(Counter)
    by_caller: dict[str, Counter[str]] = defaultdict(Counter)
    by_tool: Counter[tuple[str, str, str]] = Counter()
    errors: Counter[tuple[str, str, str]] = Counter()
    parsed_dts: list[datetime] = []
    malformed = 0

    if log_path.exists():
        for raw_line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw_line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                malformed += 1
                continue
            if not isinstance(row, dict):
                malformed += 1
                continue
            dt = _parse_ts(row.get("ts"))
            if cutoff and (dt is None or dt < cutoff):
                continue
            if dt is not None:
                parsed_dts.append(dt)
            srv = str(row.get("server") or "?")
            tool = str(row.get("tool") or "?")
            tr = str(row.get("transport") or "?")
            caller = str(row.get("caller") or "-")
            by_server[srv] += 1
            by_transport[srv][tr] += 1
            by_caller[srv][f"{tr}:{caller}"] += 1
            by_tool[(srv, tool, tr)] += 1
            if not row.get("success", True):
                errors[(srv, tool, str(row.get("error_code") or "unknown"))] += 1

    min_dt = min(parsed_dts) if parsed_dts else None
    max_dt = max(parsed_dts) if parsed_dts else None
    span_days = round((max_dt - min_dt).total_seconds() / 86400.0, 2) if min_dt and max_dt else 0.0

    extra_servers = sorted(set(by_server.keys()) - set(server_ids))
    all_ids = server_ids + extra_servers
    meta_map = {str(s["id"]): s for s in manifest_servers}

    server_rows = []
    for srv in all_ids:
        meta = meta_map.get(srv, {})
        server_rows.append(
            {
                "id": srv,
                "port": meta.get("port"),
                "expected_tools": meta.get("expected_tools"),
                "calls": by_server[srv],
                "transports": dict(sorted(by_transport[srv].items())),
                "top_callers": dict(by_caller[srv].most_common(5)),
            }
        )

    bridge_counts = Counter()
    for (srv, tool, _tr), cnt in by_tool.items():
        if srv == "bridge":
            bridge_counts[tool] += cnt
    known_bridge = sorted(set(_BRIDGE_HINTS) | set(bridge_counts.keys()))
    bridge_zero = [t for t in known_bridge if bridge_counts[t] == 0]

    phase3_focus = {
        "document_vs_office": {
            "document_calls": by_server["document"],
            "document_callers": dict(by_caller["document"]),
            "office_calls": by_server["office"],
            "office_callers": dict(by_caller["office"]),
        },
        "decision_and_orchestrator": {
            "decision_calls": by_server["decision"],
            "orchestrator_calls": by_server["orchestrator"],
            "archive_telemetry_eligible": by_server["decision"] == 0 and by_server["orchestrator"] == 0,
        },
        "bridge_audit": {
            "total_calls": by_server["bridge"],
            "active_tools": dict(sorted((t, c) for t, c in bridge_counts.items() if c > 0)),
            "zero_call_tools": bridge_zero,
        },
        "legal_calls": by_server["legal"],
        "legal_callers": dict(by_caller["legal"]),
    }

    sse_summary = scan_sse_logs(log_dir) if include_sse_logs and log_dir.exists() else {}

    top_tools = [
        {"server": srv, "tool": tool, "transport": tr, "calls": cnt}
        for (srv, tool, tr), cnt in by_tool.most_common(50)
    ]
    error_rows = [
        {"server": srv, "tool": tool, "error_code": code, "count": cnt}
        for (srv, tool, code), cnt in errors.most_common()
    ]

    return TelemetryReport(
        total_records=sum(by_server.values()),
        malformed_lines=malformed,
        min_ts=min_dt.isoformat() if min_dt else None,
        max_ts=max_dt.isoformat() if max_dt else None,
        span_days=span_days,
        servers=server_rows,
        top_tools=top_tools,
        errors=error_rows,
        phase3_focus=phase3_focus,
        sse_log_summary=sse_summary,
    )


def format_markdown(report: TelemetryReport, min_days: int = 14) -> str:
    """Render laporan ke format Markdown yang mudah dibaca manusia."""
    ready = report.span_days >= min_days
    lines = [
        "# Rekap Telemetri Fase 3 — Konsolidasi Server MCP",
        "",
        f"- **Rentang log:** `{report.min_ts or '-'}` .. `{report.max_ts or '-'}`",
        f"- **Durasi observasi terukur:** `{report.span_days}` hari "
        f"(ambang minimal Fase 3: `{min_days}` hari — **{'CUKUP' if ready else 'BELUM CUKUP'}**)",
        f"- **Total pemanggilan tercatat:** `{report.total_records}` (baris rusak: `{report.malformed_lines}`)",
        "",
        "## Ringkasan 11 Server Manifest",
        "",
        "| Server | Port | Tool | Total Call | Transport | Caller Utama |",
        "|---|---:|---:|---:|---|---|",
    ]
    for s in report.servers:
        tr_str = ", ".join(f"{k}:{v}" for k, v in s["transports"].items()) or "-"
        caller_str = ", ".join(f"{k}({v})" for k, v in s["top_callers"].items()) or "-"
        port = s["port"] if s["port"] is not None else "-"
        exp = s["expected_tools"] if s["expected_tools"] is not None else "-"
        lines.append(f"| `{s['id']}` | `{port}` | {exp} | {s['calls']} | {tr_str} | {caller_str} |")

    doc_off = report.phase3_focus["document_vs_office"]
    dec_orc = report.phase3_focus["decision_and_orchestrator"]
    br = report.phase3_focus["bridge_audit"]
    lines.extend(
        [
            "",
            "## Sorotan 5 Keputusan Fase 3 (PRD v3.1)",
            "",
            f"- **`document` vs `office`:** `document={doc_off['document_calls']}` "
            f"(caller: `{doc_off['document_callers'] or '-'}`), `office={doc_off['office_calls']}` "
            f"(caller: `{doc_off['office_callers'] or '-'}`).",
            f"- **`decision` & `orchestrator`:** `decision={dec_orc['decision_calls']}`, "
            f"`orchestrator={dec_orc['orchestrator_calls']}` "
            f"(lolos syarat 0-call log: `{dec_orc['archive_telemetry_eligible']}`; tetap verifikasi "
            "konfigurasi `satria-mcp`).",
            f"- **`bridge` per tool (`{br['total_calls']}` calls):** tool aktif `{br['active_tools'] or {}}`; "
            f"`zero_call_tools` ({len(br['zero_call_tools'])}): `{', '.join(br['zero_call_tools']) or '-'}`.",
            f"- **`legal`:** `{report.phase3_focus['legal_calls']}` calls "
            f"(caller: `{report.phase3_focus['legal_callers'] or '-'}`).",
            "- **Aktivitas HTTP/SSE pada `logs/mcp-*-server.log`:**",
        ]
    )
    for srv, hits in sorted(report.sse_log_summary.items()):
        lines.append(f"  - `{srv}`: `{hits or {}}`")

    if report.top_tools:
        lines.extend(["", "## Tool Terpakai (Top 50)", "", "| Server | Transport | Tool | Calls |", "|---|---|---|---:|"])
        for t in report.top_tools:
            lines.append(f"| `{t['server']}` | `{t['transport']}` | `{t['tool']}` | {t['calls']} |")

    if report.errors:
        lines.extend(["", "## Error Tercatat", "", "| Server | Tool | Error Code | Jumlah |", "|---|---|---|---:|"])
        for e in report.errors:
            lines.append(f"| `{e['server']}` | `{e['tool']}` | `{e['error_code']}` | {e['count']} |")

    return "\n".join(lines) + "\n"


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit telemetri MCP untuk Fase 3 PRD v3.1 (read-only).")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST, help="Path modular-servers.json")
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG, help="Path mcp-tool-calls.jsonl")
    parser.add_argument("--log-dir", type=Path, default=DEFAULT_LOG_DIR, help="Direktori logs server HTTP/SSE")
    parser.add_argument("--days", type=int, default=None, help="Filter N hari terakhir")
    parser.add_argument("--min-days", type=int, default=14, help="Ambang hari minimum Fase 3 (default: 14)")
    parser.add_argument("--no-sse-logs", action="store_true", help="Lewati pemindaian log HTTP/SSE server")
    parser.add_argument("--json", action="store_true", help="Keluarkan output JSON")
    parser.add_argument("--check-window", action="store_true", help="Exit 2 jika span_days < --min-days")
    parser.add_argument("--out", type=Path, default=None, help="Simpan salinan laporan (disarankan ke storage/reports/)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    report = build_report(
        manifest_path=args.manifest,
        log_path=args.log,
        log_dir=args.log_dir,
        days=args.days,
        include_sse_logs=not args.no_sse_logs,
    )
    if args.json:
        output = json.dumps(
            {
                "total_records": report.total_records,
                "malformed_lines": report.malformed_lines,
                "min_ts": report.min_ts,
                "max_ts": report.max_ts,
                "span_days": report.span_days,
                "servers": report.servers,
                "top_tools": report.top_tools,
                "errors": report.errors,
                "phase3_focus": report.phase3_focus,
                "sse_log_summary": report.sse_log_summary,
            },
            ensure_ascii=False,
            indent=2,
        )
    else:
        output = format_markdown(report, min_days=args.min_days)

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(output, encoding="utf-8")

    print(output, end="" if output.endswith("\n") else "\n")
    if args.check_window and report.span_days < args.min_days:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
