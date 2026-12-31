#!/usr/bin/env python3
"""Harness evaluasi otomatis untuk stack LibreChat & Satria Agents.

Tahapan:
1. Cek kesehatan endpoint stack (:3080, :8107, :8109, :8017, :8018) & uji lookup_struktur_bangda.
2. Audit konfigurasi agen & interaksi terbaru di MongoDB (`librechat_app`):
   - Deteksi error model/tool, tool loop, latensi tinggi (>10s), dan bloat daftar tool (>20).
   - Validasi blok `:::artifact` (penutup `:::`, pagar markdown terlarang, sintaks Mermaid, CDN di HTML).
3. Pindai log error terbaru `satria-librechat-web`.
4. Sintesis saran perbaikan prioritas menggunakan model OpenRouter (default: `google/gemini-2.5-flash`).
5. Simpan laporan JSON & Markdown ke `storage/reports/`.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from dotenv import dotenv_values

REPO_ROOT = Path(__file__).resolve().parents[1]
ENV_AI_PATH = REPO_ROOT / "config" / "env" / ".env.ai"
ENV_LIBRECHAT_PATH = REPO_ROOT / "config" / "env" / ".env.librechat"
REPORTS_DIR = REPO_ROOT / "storage" / "reports"
DEFAULT_OPENROUTER_MODEL = "google/gemini-4-neon"
FALLBACK_OPENROUTER_MODELS = (
    "deepseek/deepseek-v4.1-flash-1017",
    "openrouter/free",
)

ARTIFACT_BLOCK_RE = re.compile(
    r":::artifact\{([^}]*)\}\s*\n(.*?)\n:::",
    re.DOTALL,
)
CDN_PATTERN_RE = re.compile(
    r"(https?://(?:cdn\.jsdelivr\.net|unpkg\.com|cdnjs\.cloudflare\.com|cdn\.tailwindcss\.com))",
    re.IGNORECASE,
)


def _load_env() -> dict[str, str]:
    merged: dict[str, str] = {}
    for path in (ENV_AI_PATH, ENV_LIBRECHAT_PATH):
        if path.is_file():
            for k, v in dotenv_values(path).items():
                if v is not None:
                    merged[k] = v.strip()
    return merged


def check_endpoints(env_vals: dict[str, str]) -> dict[str, Any]:
    """Periksa endpoint HTTP kesehatan seluruh layanan stack LibreChat."""
    results: dict[str, Any] = {}
    checks = [
        ("librechat_web", "http://127.0.0.1:3080", "GET"),
        ("rag_api", "http://127.0.0.1:8109/health", "GET"),
        ("satria_mcp", "http://127.0.0.1:8107/health", "GET"),
        ("mcp_office", "http://127.0.0.1:8017/health", "GET"),
        ("mcp_ula", "http://127.0.0.1:8018/health", "GET"),
    ]
    with httpx.Client(timeout=8.0) as client:
        for name, url, _ in checks:
            try:
                resp = client.get(url)
                body: Any = None
                if "application/json" in resp.headers.get("content-type", ""):
                    body = resp.json()
                results[name] = {
                    "ok": 200 <= resp.status_code < 400,
                    "status_code": resp.status_code,
                    "detail": body,
                }
            except Exception as exc:  # noqa: BLE001
                results[name] = {"ok": False, "error": str(exc)}

        # Uji fungsional lookup_struktur_bangda (pastikan sub_unit_detail tersedia)
        office_tok = env_vals.get("OFFICE_MCP_TOKEN", "")
        headers = {"Authorization": f"Bearer {office_tok}"} if office_tok else {}
        try:
            resp = client.post(
                "http://127.0.0.1:8017/tools/call",
                json={"tool": "lookup_struktur_bangda", "payload": {"query": "Sekretariat"}},
                headers=headers,
            )
            payload = resp.json() if resp.status_code == 200 else {}
            matches = (payload.get("data") or {}).get("matches", [])
            has_detail = bool(matches and matches[0].get("sub_unit_detail"))
            results["office_struktur_detail"] = {
                "ok": resp.status_code == 200 and has_detail,
                "status_code": resp.status_code,
                "has_sub_unit_detail": has_detail,
            }
        except Exception as exc:  # noqa: BLE001
            results["office_struktur_detail"] = {"ok": False, "error": str(exc)}

    return results


def _run_mongosh(js_script: str) -> Any:
    cmd = [
        "docker",
        "exec",
        "satria-librechat-mongo",
        "mongosh",
        "librechat_app",
        "--quiet",
        "--eval",
        js_script,
    ]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"mongosh gagal ({proc.returncode}): {proc.stderr.strip()}")
    for line in reversed(proc.stdout.splitlines()):
        s = line.strip()
        if s.startswith("{") or s.startswith("["):
            return json.loads(s)
    return {}


def _validate_artifact_text(text: str) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    open_count = len(re.findall(r":::artifact\{", text))
    close_count = len(re.findall(r"(?m)^:::\s*$", text))
    if open_count > close_count:
        issues.append(
            {
                "severity": "high",
                "code": "ARTIFACT_UNCLOSED",
                "detail": f"Terdapat {open_count} blok :::artifact tetapi hanya {close_count} penutup :::.",
            }
        )

    for attrs, body in ARTIFACT_BLOCK_RE.findall(text):
        type_match = re.search(r'type="([^"]+)"', attrs)
        art_type = type_match.group(1) if type_match else "unknown"
        stripped = body.lstrip()

        if art_type in ("text/html", "image/svg+xml") and stripped.startswith("```"):
            issues.append(
                {
                    "severity": "high",
                    "code": "ARTIFACT_INNER_CODE_FENCE",
                    "detail": f"Artifact bertipe {art_type} dibungkus pagar markdown ``` di dalam :::artifact.",
                }
            )

        if art_type == "application/vnd.mermaid":
            subgraphs = len(re.findall(r"(?m)^\s*subgraph\b", body))
            ends = len(re.findall(r"(?m)^\s*end\s*$", body))
            if subgraphs != ends:
                issues.append(
                    {
                        "severity": "high",
                        "code": "MERMAID_SUBGRAPH_MISMATCH",
                        "detail": f"Jumlah subgraph ({subgraphs}) tidak sama dengan end ({ends}).",
                    }
                )
            if "<br" in body.lower():
                issues.append(
                    {
                        "severity": "medium",
                        "code": "MERMAID_RAW_BR_TAG",
                        "detail": "Label Mermaid memakai tag <br> mentah.",
                    }
                )

        if art_type == "text/html":
            cdn_hits = CDN_PATTERN_RE.findall(body)
            if cdn_hits:
                issues.append(
                    {
                        "severity": "medium",
                        "code": "HTML_EXTERNAL_CDN",
                        "detail": f"Artifact HTML memuat CDN eksternal: {', '.join(sorted(set(cdn_hits)))}",
                    }
                )

    return issues


def inspect_mongodb_agents_and_convos(limit: int, slow_ms: int) -> dict[str, Any]:
    """Ambil audit agen & percakapan terbaru dari MongoDB LibreChat."""
    js = f"""
const agents = db.agents.find({{}}, {{
  id: 1, name: 1, model: 1, provider: 1, artifacts: 1, tools: 1, instructions: 1
}}).toArray().map(a => ({{
  id: a.id,
  name: a.name,
  model: a.model,
  provider: a.provider,
  artifacts: a.artifacts || null,
  tool_count: Array.isArray(a.tools) ? a.tools.length : 0,
  instructions_len: (a.instructions || "").length
}}));

const convos = db.conversations.find({{agent_id: {{$exists: true, $ne: null}}}}).sort({{updatedAt: -1}}).limit({limit}).toArray();
const convoAudit = convos.map(c => {{
  const msgs = db.messages.find({{conversationId: c.conversationId}}).sort({{createdAt: 1}}).toArray();
  const mappedMsgs = msgs.map(m => {{
    const toolCalls = [];
    const textParts = [];
    if (m.text) textParts.push(m.text);
    if (Array.isArray(m.content)) {{
      for (const part of m.content) {{
        if (part.type === "tool_call" && part.tool_call) {{
          toolCalls.push({{
            name: part.tool_call.name,
            args: String(part.tool_call.args || "").slice(0, 200),
            duration_ms: part.tool_call.toolExecutionDurationMs || 0
          }});
        }} else if (part.type === "text" && part.text) {{
          textParts.push(part.text);
        }}
      }}
    }}
    return {{
      is_user: !!m.isCreatedByUser,
      sender: m.sender,
      error: !!m.error,
      token_count: m.tokenCount || 0,
      tool_calls: toolCalls,
      text: textParts.join("\\n")
    }};
  }});
  return {{
    conversationId: c.conversationId,
    agent_id: c.agent_id,
    title: c.title || "-",
    updatedAt: c.updatedAt,
    messages: mappedMsgs
  }};
}});

print(JSON.stringify({{agents, conversations: convoAudit}}));
"""
    raw_data = _run_mongosh(js)
    agent_issues: list[dict[str, Any]] = []
    for ag in raw_data.get("agents", []):
        if ag["tool_count"] > 20:
            agent_issues.append(
                {
                    "agent": ag["name"],
                    "severity": "medium",
                    "code": "TOOL_SCHEMA_BLOAT",
                    "detail": f"Memiliki {ag['tool_count']} tools (>20) yang memperbesar payload request.tools.",
                }
            )

    convo_summaries: list[dict[str, Any]] = []
    for convo in raw_data.get("conversations", []):
        c_issues: list[dict[str, str]] = []
        total_tools = 0
        slow_tools = 0
        total_tokens = 0
        for idx, msg in enumerate(convo.get("messages", [])):
            tok_cnt = int(msg.get("token_count") or 0)
            total_tokens += tok_cnt
            if not msg["is_user"] and tok_cnt >= 12000:
                c_issues.append(
                    {
                        "severity": "medium",
                        "code": "HIGH_TOKEN_TURN",
                        "detail": f"Pesan ke-{idx} ({msg['sender']}) memakai {tok_cnt} token (>= 12000).",
                    }
                )
            if msg["error"]:
                c_issues.append(
                    {
                        "severity": "high",
                        "code": "MESSAGE_ERROR",
                        "detail": f"Pesan ke-{idx} ({msg['sender']}) berakhir error.",
                    }
                )
            seen_calls: dict[str, int] = {}
            for tc in msg.get("tool_calls", []):
                total_tools += 1
                sig = f"{tc['name']}:{tc['args']}"
                seen_calls[sig] = seen_calls.get(sig, 0) + 1
                if tc["duration_ms"] >= slow_ms:
                    slow_tools += 1
                    c_issues.append(
                        {
                            "severity": "medium",
                            "code": "SLOW_TOOL_CALL",
                            "detail": f"{tc['name']} memakan waktu {tc['duration_ms']}ms (>= {slow_ms}ms).",
                        }
                    )
            for sig, cnt in seen_calls.items():
                if cnt > 1:
                    c_issues.append(
                        {
                            "severity": "medium",
                            "code": "DUPLICATE_TOOL_CALL",
                            "detail": f"Tool dipanggil berulang ({cnt}x) dalam satu giliran: {sig[:80]}",
                        }
                    )
            if not msg["is_user"] and msg["text"]:
                c_issues.extend(_validate_artifact_text(msg["text"]))

        if total_tokens >= 50000:
            c_issues.append(
                {
                    "severity": "medium",
                    "code": "HIGH_TOKEN_CONVERSATION",
                    "detail": f"Akumulasi percakapan {total_tokens} token (>= 50000); sarankan mulai chat baru.",
                }
            )
        convo_summaries.append(
            {
                "conversationId": convo["conversationId"],
                "agent_id": convo["agent_id"],
                "title": convo["title"],
                "updatedAt": convo["updatedAt"],
                "message_count": len(convo.get("messages", [])),
                "total_tokens": total_tokens,
                "tool_calls_count": total_tools,
                "slow_tool_calls": slow_tools,
                "issues": c_issues,
            }
        )

    return {
        "agents": raw_data.get("agents", []),
        "agent_issues": agent_issues,
        "conversations": convo_summaries,
    }


def scan_container_errors(since: str = "1h") -> list[str]:
    """Ambil baris error terbaru dari container `satria-librechat-web`."""
    proc = subprocess.run(
        ["docker", "logs", "--since", since, "satria-librechat-web"],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
    errors: list[str] = []
    for line in combined.splitlines():
        if "MONGOOSE" in line:
            continue
        if re.search(r"\b(error|failed|exception)\b", line, re.IGNORECASE):
            # Redaksi ringan bila ada pola email
            redacted = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[EMAIL]", line)
            errors.append(redacted[:300])
    return errors[-20:]


def generate_openrouter_recommendations(
    report_data: dict[str, Any],
    env_vals: dict[str, str],
    model: str,
) -> dict[str, Any]:
    """Minta model OpenRouter menyusun diagnosis & saran perbaikan konkret."""
    api_key = os.getenv("OPENROUTER_API_KEY") or env_vals.get("OPENROUTER_API_KEY", "")
    base_url = (
        os.getenv("OPENROUTER_BASE_URL")
        or env_vals.get("OPENROUTER_BASE_URL")
        or "https://openrouter.ai/api/v1"
    ).rstrip("/")
    if not api_key:
        return {"skipped": True, "reason": "OPENROUTER_API_KEY tidak tersedia."}

    compact_payload = {
        "endpoints": report_data["endpoints"],
        "agents": report_data["mongodb"]["agents"],
        "agent_issues": report_data["mongodb"]["agent_issues"],
        "conversations": report_data["mongodb"]["conversations"],
        "container_errors_tail": report_data["container_errors"][-10:],
    }

    system_prompt = (
        "Anda adalah Senior AI Systems & Reliability Engineer yang mengaudit stack "
        "LibreChat + MCP (Satria AI). Berdasarkan JSON hasil harness deterministik, "
        "susun analisis ringkas dalam Bahasa Indonesia:\n"
        "1. Ringkasan Kesehatan Stack (1 paragraf singkat)\n"
        "2. Temuan Kritis & Menengah (maks 5 poin, rujuk kode temuan/komponen yang akurat)\n"
        "3. Rekomendasi Perbaikan Konkret (maks 5 langkah berurutan, praktis untuk diterapkan)."
    )

    candidates: list[str] = [model]
    for fb in FALLBACK_OPENROUTER_MODELS:
        if fb not in candidates:
            candidates.append(fb)

    last_error = ""
    with httpx.Client(timeout=45.0) as client:
        for candidate in candidates:
            try:
                resp = client.post(
                    f"{base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": candidate,
                        "temperature": 0.2,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {
                                "role": "user",
                                "content": json.dumps(compact_payload, ensure_ascii=False),
                            },
                        ],
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                content = data["choices"][0]["message"]["content"]
                return {
                    "skipped": False,
                    "model_used": data.get("model", candidate),
                    "usage": data.get("usage", {}),
                    "recommendations_md": content.strip(),
                }
            except Exception as exc:  # noqa: BLE001
                last_error = f"{candidate}: {exc}"
    return {"skipped": False, "error": last_error, "model_requested": model}


def write_reports(report: dict[str, Any]) -> tuple[Path, Path]:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    json_path = REPORTS_DIR / "librechat_harness_latest.json"
    md_path = REPORTS_DIR / "librechat_harness_latest.md"

    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [
        "# Laporan Harness Otomatis LibreChat & Satria Agents",
        f"- **Waktu Eksekusi (UTC)**: `{report['generated_at']}`",
        "",
        "## 1. Status Endpoint",
    ]
    for name, info in report["endpoints"].items():
        status = "OK" if info.get("ok") else "GAGAL"
        lines.append(f"- `{name}`: **{status}** (HTTP `{info.get('status_code', '-')}`)")

    lines.extend(["", "## 2. Ringkasan Agen MongoDB"])
    for ag in report["mongodb"]["agents"]:
        lines.append(
            f"- **{ag['name']}** (`{ag['id']}`): model=`{ag['model']}`, "
            f"tools=`{ag['tool_count']}`, artifacts=`{ag['artifacts']}`"
        )

    lines.extend(["", "## 3. Temuan Interaksi Terbaru"])
    for c in report["mongodb"]["conversations"]:
        lines.append(
            f"- `{c['conversationId']}` ({c['title']}): "
            f"{c['message_count']} pesan, {c['tool_calls_count']} tool call, "
            f"{len(c['issues'])} temuan"
        )
        for iss in c["issues"]:
            lines.append(f"  - [{iss['severity'].upper()}] `{iss['code']}`: {iss['detail']}")

    llm_block = report.get("openrouter_analysis", {})
    lines.extend(["", "## 4. Analisis & Saran Perbaikan (OpenRouter)"])
    if llm_block.get("recommendations_md"):
        lines.append(f"*Model: `{llm_block.get('model_used')}`*\n")
        lines.append(llm_block["recommendations_md"])
    else:
        lines.append(f"- Tidak dijalankan / gagal: `{llm_block}`")

    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return json_path, md_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Harness evaluasi otomatis LibreChat + Satria MCP.")
    parser.add_argument("--limit", type=int, default=5, help="Jumlah percakapan terbaru yang diaudit.")
    parser.add_argument("--slow-ms", type=int, default=10000, help="Ambang latensi tool lambat (ms).")
    parser.add_argument("--since", default="1h", help="Rentang waktu log container LibreChat.")
    parser.add_argument(
        "--model",
        default=DEFAULT_OPENROUTER_MODEL,
        help=f"Model OpenRouter untuk sintesis saran (default: {DEFAULT_OPENROUTER_MODEL}).",
    )
    parser.add_argument("--no-llm", action="store_true", help="Lewati panggilan model OpenRouter.")
    parser.add_argument("--strict", action="store_true", help="Exit 1 bila ada endpoint tidak sehat.")
    args = parser.parse_args()

    env_vals = _load_env()
    endpoints = check_endpoints(env_vals)
    mongodb = inspect_mongodb_agents_and_convos(limit=args.limit, slow_ms=args.slow_ms)
    container_errors = scan_container_errors(since=args.since)

    report: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "endpoints": endpoints,
        "mongodb": mongodb,
        "container_errors": container_errors,
    }

    if args.no_llm:
        report["openrouter_analysis"] = {"skipped": True, "reason": "--no-llm"}
    else:
        report["openrouter_analysis"] = generate_openrouter_recommendations(
            report, env_vals, model=args.model
        )

    json_path, md_path = write_reports(report)

    total_issues = len(mongodb["agent_issues"]) + sum(
        len(c["issues"]) for c in mongodb["conversations"]
    )
    unhealthy = [k for k, v in endpoints.items() if not v.get("ok")]
    print(f"Endpoints tidak sehat: {unhealthy or 'tidak ada'}")
    print(f"Agen diaudit: {len(mongodb['agents'])} | Percakapan diaudit: {len(mongodb['conversations'])}")
    print(f"Total temuan deterministik: {total_issues} | Error log container: {len(container_errors)}")
    print(f"Laporan JSON: {json_path}")
    print(f"Laporan MD  : {md_path}")

    if args.strict and unhealthy:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
