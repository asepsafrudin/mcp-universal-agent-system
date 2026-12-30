#!/usr/bin/env python3
"""
Dual-Audit Runner: Audit Kode & Audit Tampilan Anti-"AI Slop" (TASK-305/306).

Track A (kode)  : typecheck/build TS (tsc, vite ke dir sementara), ruff untuk Python,
                  higiene workspace (sudo, secret hardcode, namespace `default`).
Track B (UI)    : gate deterministik `frontend_detect` (Impeccable, 59 aturan),
                  opsional screenshot desktop+mobile via Playwright (--url).

Semua subprocess dijalankan via ProcessGuard (timeout + kill process group, Protokol 16).
Laporan disimpan ke storage/reports/dual-audit/ (storage isolation).

Penggunaan:
    .venv/bin/python scripts/run_project_dual_audit.py <path> [--url URL] [--json] [--output FILE]
Exit code: 0 = PASSED, 2 = NEEDS_REVISION, 1 = galat operasional.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

WORKSPACE_ROOT = Path("/home/aseps/MCP")
MCP_UNIFIED_PATH = WORKSPACE_ROOT / "core" / "mcp-unified"
for _p in (WORKSPACE_ROOT, MCP_UNIFIED_PATH):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from shared.process_guard import ProcessGuard  # noqa: E402

SKIP_DIRS = {"node_modules", ".git", "dist", "build", ".venv", "venv", "__pycache__", ".next"}
CODE_EXT = {".sh", ".bash", ".ts", ".tsx", ".js", ".jsx", ".py"}

# Pola higiene (dikompilasi sekali)
RE_SUDO = re.compile(r"(^|[\s;&|`(\"'])sudo\s+(?!chown\b)")
RE_SECRET = re.compile(
    r"""(?i)\b(password|passwd|secret|api[_-]?key|token|access[_-]?key)\b\s*[:=]\s*["'][^"'\s]{8,}["']"""
)
RE_SECRET_ALLOW = re.compile(r"(?i)(example|placeholder|changeme|xxx+|your[_-]|<|\$\{|process\.env|os\.environ)")
RE_NAMESPACE_DEFAULT = re.compile(r"""namespace\s*[:=]\s*["']default["']""")

# Bobot penalti: P0 (blocker) menggagalkan gate langsung; skor hanya indikator.
PENALTY = {"error": 20, "warning": 5}


def iter_code_files(root: Path):
    for p in root.rglob("*"):
        if p.is_file() and p.suffix in CODE_EXT and not (set(p.relative_to(root).parts) & SKIP_DIRS):
            yield p


def _is_comment(line: str) -> bool:
    s = line.lstrip()
    return s.startswith(("#", "//", "*", "/*"))


def audit_hygiene(root: Path) -> List[Dict[str, Any]]:
    """Larangan sudo, secret hardcode, dan namespace `default` (AGENTS.md §5, §7)."""
    findings: List[Dict[str, Any]] = []
    for p in iter_code_files(root):
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        rel = str(p.relative_to(root))
        for no, line in enumerate(lines, start=1):
            if _is_comment(line):
                continue
            if p.suffix in {".sh", ".bash", ".py"} and RE_SUDO.search(line):
                findings.append(_f("workspace-no-sudo", "error", rel, no, line,
                                   "Jalankan tanpa sudo sebagai user aseps."))
            m = RE_SECRET.search(line)
            if m and not RE_SECRET_ALLOW.search(line):
                findings.append(_f("hardcoded-secret", "error", rel, no, "<disensor>",
                                   "Muat dari config/env/ atau variabel lingkungan."))
            if RE_NAMESPACE_DEFAULT.search(line):
                findings.append(_f("ltm-namespace-default", "error", rel, no, line,
                                   "Gunakan puu:{domain}:{agent} atau shared_*."))
    return findings


def _f(rule: str, sev: str, file: str, line: int, snippet: str, fix: str) -> Dict[str, Any]:
    return {"rule": rule, "severity": sev, "file": file, "line": line,
            "snippet": snippet.strip()[:120], "fix": fix}


def audit_typescript(root: Path) -> Dict[str, Any]:
    res: Dict[str, Any] = {"applicable": False, "typecheck_passed": None, "build_passed": None, "issues": []}
    if not (root / "tsconfig.json").exists():
        return res
    res["applicable"] = True
    tsc = ProcessGuard.run_sync(["npx", "--no-install", "tsc", "--noEmit"], timeout=120, cwd=str(root))
    res["typecheck_passed"] = tsc.success
    for line in tsc.stdout.splitlines():
        if "error TS" in line:
            res["issues"].append({"severity": "error", "type": "typecheck", "message": line.strip()})
    if tsc.timed_out:
        res["issues"].append({"severity": "error", "type": "typecheck", "message": "tsc timeout (120s)"})

    pkg = root / "package.json"
    if pkg.exists() and "build" in json.loads(pkg.read_text(encoding="utf-8")).get("scripts", {}):
        # Build ke direktori sementara agar audit tidak menimpa dist/ (tanpa efek samping)
        with tempfile.TemporaryDirectory(prefix="dual-audit-build-") as tmp:
            if (root / "vite.config.ts").exists() or (root / "vite.config.js").exists():
                cmd = ["npx", "--no-install", "vite", "build", "--outDir", tmp, "--emptyOutDir"]
            else:
                cmd = ["npm", "run", "build"]
            b = ProcessGuard.run_sync(cmd, timeout=180, cwd=str(root))
        res["build_passed"] = b.success
        if not b.success:
            res["issues"].append({"severity": "error", "type": "build",
                                  "message": (b.stderr or b.stdout).strip()[-300:]})
    return res


def audit_python(root: Path) -> Dict[str, Any]:
    res: Dict[str, Any] = {"applicable": False, "ruff_passed": None, "issues": []}
    py_files = [p for p in iter_code_files(root) if p.suffix == ".py"]
    if not py_files:
        return res
    res["applicable"] = True
    ruff = WORKSPACE_ROOT / ".venv" / "bin" / "ruff"
    cmd = [str(ruff) if ruff.exists() else "ruff", "check", "--output-format", "json",
           "--select", "E9,F,B,S", "--ignore", "S101,S603,S607", str(root)]  # S603/S607: false positive umum utk shell=False
    r = ProcessGuard.run_sync(cmd, timeout=120, cwd=str(root))
    try:
        items = json.loads(r.stdout or "[]")
    except json.JSONDecodeError:
        res["issues"].append({"severity": "warning", "type": "ruff", "message": "Output ruff tidak terbaca"})
        return res
    for it in items:
        code = it.get("code") or ""
        sev = "error" if code.startswith(("E9", "F821", "S")) else "warning"
        loc = it.get("location", {})
        res["issues"].append({"severity": sev, "type": f"ruff:{code}",
                              "message": f"{Path(it.get('filename', '')).name}:{loc.get('row')} {it.get('message')}"})
    res["ruff_passed"] = not any(i["severity"] == "error" for i in res["issues"])
    return res


def audit_ui(root: Path, url: str | None, shot_dir: Path) -> Dict[str, Any]:
    res: Dict[str, Any] = {"applicable": True, "exit_code": None, "findings": [],
                           "has_design_doc": (root / "DESIGN.md").exists(), "screenshots": [], "errors": []}
    try:
        from core.shared.frontend_detect import frontend_detect
        d = asyncio.run(frontend_detect(str(root)))
        res["exit_code"] = d.get("exit_code")
        res["findings"] = d.get("findings", [])
        if d.get("exit_code") == 1:
            res["errors"].append("frontend_detect: target tak terbaca (operasional)")
    except Exception as e:  # galat operasional, bukan temuan desain
        res["errors"].append(f"frontend_detect gagal: {e}")
    if url:
        res["screenshots"] = capture_screenshots(url, shot_dir, res["errors"])
    return res


def capture_screenshots(url: str, out: Path, errors: List[str]) -> List[str]:
    """Screenshot desktop (1440x900) & mobile (375x812) untuk kritik visual manual/VLM."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        errors.append("playwright tidak terpasang; screenshot dilewati")
        return []
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for name, vp in (("desktop", (1440, 900)), ("mobile", (375, 812))):
                page = browser.new_page(viewport={"width": vp[0], "height": vp[1]})
                page.goto(url, wait_until="networkidle", timeout=30000)
                p = out / f"{name}.png"
                page.screenshot(path=str(p), full_page=True)
                paths.append(str(p))
                page.close()
            browser.close()
    except Exception as e:
        errors.append(f"screenshot gagal: {e}")
    return paths


def _collect_semantic_snippets(root: Path, max_files: int = 5, max_chars: int = 10000) -> str:
    """Ambil cuplikan berkas kode utama (prioritas file yang baru diubah) untuk review semantik."""
    files = sorted(iter_code_files(root), key=lambda p: p.stat().st_mtime, reverse=True)[:max_files]
    chunks: List[str] = []
    total = 0
    for f in files:
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        numbered = "\n".join(f"{i}: {line}" for i, line in enumerate(text.splitlines()[:150], start=1))
        header = f"=== FILE: {f.relative_to(root)} ===\n"
        piece = header + numbered + "\n\n"
        if total + len(piece) > max_chars:
            break
        chunks.append(piece)
        total += len(piece)
    return "".join(chunks)


async def _call_semantic_llm(snippets: str) -> Dict[str, Any]:
    """Panggil LLM (Groq -> OpenRouter) secara async non-blocking (httpx.AsyncClient) ala Qodo PR-Agent."""
    import os
    import httpx
    try:
        from scripts.load_env import load_env
        load_env()
    except Exception:
        pass

    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    or_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not groq_key and not or_key:
        return {"ran": False, "skipped_reason": "GROQ_API_KEY / OPENROUTER_API_KEY tidak tersedia", "findings": []}

    prompt = (
        "Anda adalah Senior Code Auditor (standar Qodo PR-Agent). "
        "Analisis cuplikan kode berikut dan laporkan HANYA bug logika nyata, race condition, "
        "kerentanan keamanan, atau edge-case fatal dengan keyakinan >80%. "
        "Jangan laporkan masalah gaya/format. "
        "Balas HANYA dengan JSON object: "
        '{"findings": [{"file": "...", "line": 1, "severity": "error|warning", '
        '"description": "...", "fix": "..."}]}.\n\n' + snippets
    )

    providers = []
    if groq_key:
        providers.append(("groq:llama-3.3-70b-versatile", "https://api.groq.com/openai/v1/chat/completions",
                          groq_key, "llama-3.3-70b-versatile"))
    if or_key:
        providers.append(("openrouter:google/gemini-2.5-flash", "https://openrouter.ai/api/v1/chat/completions",
                          or_key, "google/gemini-2.5-flash"))

    last_err = ""
    async with httpx.AsyncClient(timeout=30.0) as client:
        for label, url, key, model in providers:
            try:
                resp = await client.post(
                    url,
                    headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                    json={
                        "model": model,
                        "temperature": 0.0,
                        "response_format": {"type": "json_object"},
                        "messages": [{"role": "user", "content": prompt}],
                    },
                )
                if resp.status_code != 200:
                    last_err = f"{label} HTTP {resp.status_code}"
                    continue
                content = resp.json()["choices"][0]["message"]["content"]
                parsed = json.loads(content)
                findings = parsed.get("findings", []) if isinstance(parsed, dict) else []
                return {"ran": True, "provider": label, "findings": findings, "skipped_reason": None}
            except Exception as e:
                last_err = f"{label}: {e}"
    return {"ran": False, "skipped_reason": f"Semua provider gagal ({last_err})", "findings": []}


def audit_semantic(root: Path, enabled: bool) -> Dict[str, Any]:
    if not enabled:
        return {"enabled": False, "ran": False, "skipped_reason": "tidak diaktifkan (gunakan --semantic)", "findings": []}
    snippets = _collect_semantic_snippets(root)
    if not snippets.strip():
        return {"enabled": True, "ran": False, "skipped_reason": "tidak ada berkas kode untuk dianalisis", "findings": []}
    res = asyncio.run(_call_semantic_llm(snippets))
    res["enabled"] = True
    return res


def verdict(hyg, ts, py, ui, sem=None) -> Dict[str, Any]:
    sem_issues = [
        {"severity": f.get("severity", "warning"), "type": "semantic", "message": f.get("description", "")}
        for f in (sem or {}).get("findings", [])
    ]
    code_issues = hyg + ts["issues"] + py["issues"] + sem_issues
    code_score = max(0, 100 - sum(PENALTY.get(i["severity"], 5) for i in code_issues))
    ui_score = max(0, 100 - 15 * len(ui["findings"]) - (0 if ui["has_design_doc"] else 10))
    code_blockers = [i for i in code_issues if i["severity"] == "error"]
    code_passed = not code_blockers
    ui_operational_ok = not any("gagal" in e or "tak terbaca" in e for e in ui["errors"] if "screenshot" not in e)
    ui_passed = ui["exit_code"] == 0 and ui_operational_ok
    return {"code_score": code_score, "ui_score": ui_score, "code_passed": code_passed,
            "ui_passed": ui_passed, "code_blockers": len(code_blockers),
            "overall_status": "PASSED" if code_passed and ui_passed else "NEEDS_REVISION"}


def render_md(root: Path, v, hyg, ts, py, ui, sem=None) -> str:
    ok = lambda b: "n/a" if b is None else ("✅ Lolos" if b else "❌ Gagal")  # noqa: E731
    sem = sem or {"enabled": False, "ran": False, "skipped_reason": "tidak diaktifkan", "findings": []}
    sem_status = (
        f"✅ Dijalankan ({sem.get('provider')}, {len(sem.get('findings', []))} temuan)"
        if sem.get("ran") else f"⏭️ Dilewati ({sem.get('skipped_reason')})"
    )
    L = [
        "# Laporan Audit Proyek: Kode & Anti-AI Slop", "",
        f"- **Target:** `{root}`",
        f"- **Waktu:** {datetime.now():%Y-%m-%d %H:%M:%S}",
        f"- **Status:** **{'🟢 PASSED' if v['overall_status'] == 'PASSED' else '🔴 NEEDS REVISION'}**",
        f"- **Kode:** {'Lolos' if v['code_passed'] else 'Gagal'} — skor indikatif `{v['code_score']}/100`, blocker {v['code_blockers']}",
        f"- **UI:** {'Lolos' if v['ui_passed'] else 'Gagal'} — skor indikatif `{v['ui_score']}/100`",
        "", "> Gate ditentukan oleh blocker (severity error) dan exit code detector; skor hanya indikator.",
        "", "## 1. Audit Kode", "",
        f"- TypeScript typecheck: {ok(ts['typecheck_passed'])} · build (dir sementara): {ok(ts['build_passed'])}",
        f"- Python ruff (E9,F,B,S): {ok(py['ruff_passed'])}",
        f"- Higiene workspace (sudo/secret/namespace): {'✅ Patuh' if not hyg else f'❌ {len(hyg)} temuan'}",
        f"- Review semantik LLM: {sem_status}", "",
    ]
    for i in ts["issues"] + py["issues"]:
        L.append(f"- [{i['severity']}] **{i['type']}** `{i['message']}`")
    for h in hyg:
        L.append(f"- [{h['severity']}] **{h['rule']}** `{h['file']}:{h['line']}` — {h['fix']}")
    for sf in sem.get("findings", []):
        L.append(f"- [{sf.get('severity', 'warning')}] **semantic** `{sf.get('file', '?')}:{sf.get('line', '')}` — "
                 f"{sf.get('description', '')} (Fix: {sf.get('fix', '-')})")
    L += ["", "## 2. Audit UI Anti-AI Slop", "",
          f"- `DESIGN.md`: {'✅' if ui['has_design_doc'] else '⚠️ tidak ada'}",
          f"- `frontend_detect` exit code: `{ui['exit_code']}` ({len(ui['findings'])} temuan)", ""]
    for f in ui["findings"]:
        L.append(f"- ⚠️ **{f.get('antipattern')}** `{Path(f.get('file', '?')).name}:{f.get('line', '')}` — "
                 f"{f.get('description', '')} (`{f.get('snippet', '')}`)")
    for s in ui["screenshots"]:
        L.append(f"- 📸 `{s}`")
    for e in ui["errors"]:
        L.append(f"- ⚙️ {e}")
    L += ["", "## 3. Catatan", "",
          "- Temuan detector = bukti teknis, bukan jaminan rasa desain; lakukan kritik visual atas screenshot.",
          "- False positive: gunakan waiver beralasan `impeccable-disable-next-line <rule>: alasan`, jangan hapus fitur."]
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="Dual-Audit Runner: kode & UI anti-AI slop")
    ap.add_argument("target")
    ap.add_argument("--url", help="URL preview untuk screenshot desktop+mobile (opsional)")
    ap.add_argument("--semantic", action="store_true", help="Aktifkan pass review semantik LLM (Groq/OpenRouter)")
    ap.add_argument("--output", help="Path laporan markdown")
    ap.add_argument("--json", action="store_true", help="Cetak JSON ke stdout")
    a = ap.parse_args()

    root = Path(a.target).resolve()
    if not root.is_dir():
        print(f"Error: direktori '{root}' tidak ditemukan.", file=sys.stderr)
        return 1
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_dir = WORKSPACE_ROOT / "storage" / "reports" / "dual-audit"

    hyg = audit_hygiene(root)
    ts = audit_typescript(root)
    py = audit_python(root)
    sem = audit_semantic(root, a.semantic)
    ui = audit_ui(root, a.url, report_dir / f"shots-{root.name}-{stamp}")
    v = verdict(hyg, ts, py, ui, sem)

    if a.json:
        print(json.dumps({"target": str(root), "verdict": v, "hygiene": hyg,
                          "typescript": ts, "python": py, "semantic": sem, "ui": ui}, indent=2, ensure_ascii=False))
    else:
        md = render_md(root, v, hyg, ts, py, ui, sem)
        out = Path(a.output) if a.output else report_dir / f"audit-{root.name}-{stamp}.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(md, encoding="utf-8")
        print(md)
        print(f"[INFO] Laporan: {out}", file=sys.stderr)
    return 0 if v["overall_status"] == "PASSED" else 2


if __name__ == "__main__":
    sys.exit(main())
