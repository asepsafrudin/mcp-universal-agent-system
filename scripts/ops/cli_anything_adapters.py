"""Adapter modular untuk app tambahan pada CLI Harness v2 (`cli_anything.py`)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
SATRIA_MCP_SRC = REPO_ROOT / "services/satria-mcp/src"
if str(SATRIA_MCP_SRC) not in sys.path:
    sys.path.insert(0, str(SATRIA_MCP_SRC))


def _http_get_json(url: str, timeout: float = 4.0) -> tuple[int, Any]:
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                return resp.status, json.loads(raw)
            except json.JSONDecodeError:
                return resp.status, raw[:1000]
    except urllib.error.HTTPError as exc:
        return exc.code, str(exc)
    except Exception as exc:  # noqa: BLE001
        return 0, str(exc)


def _http_post_json(url: str, body: Dict[str, Any], timeout: float = 15.0) -> tuple[int, Any]:
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                return resp.status, json.loads(raw)
            except json.JSONDecodeError:
                return resp.status, raw[:2000]
    except urllib.error.HTTPError as exc:
        return exc.code, str(exc)
    except Exception as exc:  # noqa: BLE001
        return 0, str(exc)


def handle_local_db_ro(app_cfg: Dict[str, Any], action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Jalankan operasi read-only terstruktur (Zero Raw-SQL) pada database SQLite lokal."""
    from structured_query_cli import (
        LocalDbAggregateInput,
        LocalDbQueryInput,
        aggregate_local_db,
        inspect_local_db_schema,
        query_local_db_structured,
    )

    allowed_dbs = app_cfg.get("allowed_dbs") or {}
    blocked_cols = frozenset(str(c).lower() for c in (app_cfg.get("blocked_columns") or []))

    if action == "status":
        items = []
        for alias, rel in allowed_dbs.items():
            p = Path(rel)
            resolved = p if p.is_absolute() else (REPO_ROOT / p)
            items.append({"db_alias": alias, "exists": resolved.is_file(), "size_bytes": resolved.stat().st_size if resolved.is_file() else 0})
        return {"success": True, "app": "local_db_ro", "action": "status", "databases": items}

    if action == "inspect_schema":
        db_alias = str(payload.get("db_alias") or "")
        table = payload.get("table")
        res = inspect_local_db_schema(db_alias, table=table, allowed_dbs=allowed_dbs, blocked_columns=blocked_cols)
        return {"success": True, "app": "local_db_ro", "action": action, **res}

    if action == "query_structured":
        req = LocalDbQueryInput(**payload)
        res = query_local_db_structured(req, allowed_dbs=allowed_dbs, blocked_columns=blocked_cols)
        return {"success": True, "app": "local_db_ro", "action": action, **res}

    if action == "aggregate":
        req = LocalDbAggregateInput(**payload)
        res = aggregate_local_db(req, allowed_dbs=allowed_dbs, blocked_columns=blocked_cols)
        return {"success": True, "app": "local_db_ro", "action": action, **res}

    raise ValueError(f"Aksi local_db_ro tidak dikenal: {action}")


def handle_produk_hukum_pipeline(action: str, payload: Dict[str, Any], *, apply_mode: bool) -> Dict[str, Any]:
    """Jalankan status, refresh metadata_index.json, atau OCR lokal Tier 0/2 (:8090)."""
    from produk_hukum_index import load_produk_hukum_index

    entries, _ = load_produk_hukum_index()
    e2026 = [e for e in entries if e.tahun == "2026"]
    need_ocr = [e for e in e2026 if e.status_kelengkapan == "perlu_ocr_tanggal"]
    doctr_code, doctr_body = _http_get_json("http://127.0.0.1:8090/health", timeout=2.0)

    if action == "status":
        return {
            "success": True,
            "app": "produk_hukum_pipeline",
            "action": "status",
            "total_entries": len(entries),
            "total_2026": len(e2026),
            "by_triwulan_2026": dict(Counter(e.triwulan for e in e2026)),
            "by_status_2026": dict(Counter(e.status_kelengkapan for e in e2026)),
            "doctr_worker_8090": {"reachable": doctr_code == 200, "http_status": doctr_code, "detail": doctr_body},
            "perlu_ocr_tanggal_ids": [
                {"drive_file_id": e.drive_file_id, "nama_berkas": e.nama_berkas}
                for e in need_ocr
            ],
        }

    if not apply_mode:
        return {
            "success": True,
            "mode": "dry_run",
            "executed": False,
            "app": "produk_hukum_pipeline",
            "action": action,
            "target_2026_count": len(e2026),
            "perlu_ocr_tanggal_count": len(need_ocr),
            "doctr_worker_8090_reachable": doctr_code == 200,
        }

    if action == "refresh_metadata":
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts/ops/build_produk_hukum_metadata.py")],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        ok = proc.returncode == 0
        out_json = json.loads(proc.stdout) if ok and proc.stdout.strip().startswith("{") else {"raw": proc.stdout[:1000]}
        return {"success": ok, "mode": "apply", "executed": True, "app": "produk_hukum_pipeline", "action": action, "result": out_json, "stderr": proc.stderr[:500]}

    if action == "ocr_missing_dates":
        gdrive_dir = REPO_ROOT / "storage/admin_data/gdrive_index/files"
        ocr_dir = REPO_ROOT / "storage/datasets/produk_hukum_bangda"
        processed = []
        for e in need_ocr:
            cands = list(gdrive_dir.glob(f"*{e.drive_file_id}*.pdf"))
            if not cands:
                processed.append({"drive_file_id": e.drive_file_id, "status": "no_local_pdf"})
                continue
            pdf_path = cands[0]
            # Tier 0: PyMuPDF
            import fitz

            doc = fitz.open(pdf_path)
            txt = "\n".join(page.get_text() for page in doc).strip()
            method = "pymupdf_tier0"
            if len(txt) < 100 and doctr_code == 200:
                code, resp = _http_post_json("http://127.0.0.1:8090/ocr", {"file_path": str(pdf_path)}, timeout=30.0)
                if code == 200 and isinstance(resp, dict) and resp.get("text"):
                    txt = str(resp["text"]).strip()
                    method = "doctr_tier2"
            if len(txt) >= 50:
                out_md = ocr_dir / f"{e.drive_file_id}.md"
                tmp_md = out_md.with_suffix(".md.tmp")
                tmp_md.write_text(txt + "\n", encoding="utf-8")
                os.replace(tmp_md, out_md)
                processed.append({"drive_file_id": e.drive_file_id, "status": "ocr_saved", "method": method, "chars": len(txt)})
            else:
                processed.append({"drive_file_id": e.drive_file_id, "status": "needs_doctr_8090_offline" if doctr_code != 200 else "empty_ocr"})
        return {"success": True, "mode": "apply", "executed": True, "app": "produk_hukum_pipeline", "action": action, "processed": processed}

    raise ValueError(f"Aksi produk_hukum_pipeline tidak dikenal: {action}")


def handle_jdih(app_cfg: Dict[str, Any], action: str, payload: Dict[str, Any], *, apply_mode: bool) -> Dict[str, Any]:
    """Jalankan pengecekan atau scraping regulasi via rust-crawler (:8110)."""
    health_code, health_body = _http_get_json("http://127.0.0.1:8110/health", timeout=3.0)
    if action == "status":
        return {"success": health_code == 200, "app": "jdih", "action": "status", "rust_crawler_8110": {"http_status": health_code, "detail": health_body}}

    if action in {"search_regulasi", "inspect_doc"}:
        target_url = str(payload.get("url") or "").strip()
        if not target_url:
            raise ValueError("Parameter 'url' wajib diisi pada payload.")
        code, body = _http_post_json("http://127.0.0.1:8110/scrape", {"url": target_url}, timeout=20.0)
        return {"success": code == 200, "app": "jdih", "action": action, "http_status": code, "result": body}

    if action == "queue_browser_ingest":
        if not apply_mode:
            return {"success": True, "mode": "dry_run", "executed": False, "app": "jdih", "action": action, "planned_payload": payload}
        return {"success": False, "mode": "apply", "app": "jdih", "action": action, "error": "Gunakan endpoint /v1/browser-bridge dengan token operator."}

    raise ValueError(f"Aksi jdih tidak dikenal: {action}")


def handle_satria_librechat(action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Audit UI Satria LibreChat (:3080) secara headless via ui-verifier Rust."""
    ui_bin = REPO_ROOT / "target/release/ui-verifier"
    http_code, _ = _http_get_json("http://127.0.0.1:3080/", timeout=3.0)

    if action == "status":
        return {
            "success": http_code == 200 and ui_bin.is_file(),
            "app": "satria_librechat",
            "action": "status",
            "librechat_3080_http": http_code,
            "ui_verifier_bin_exists": ui_bin.is_file(),
        }

    if action in {"inspect_ui", "verify_scenario"}:
        if not ui_bin.is_file():
            return {"success": False, "app": "satria_librechat", "error": "ui-verifier binary belum tersedia."}
        target_url = str(payload.get("url") or "http://127.0.0.1:3080/")
        screenshot = str(payload.get("screenshot") or "storage/reports/ui-verifier/librechat-audit.png")
        cmd: List[str] = [
            str(ui_bin),
            "--url",
            target_url,
            "--allow-local",
            "--read-only",
            "--screenshot",
            screenshot,
        ]
        if payload.get("cdp_url"):
            cmd.extend(["--cdp-url", str(payload["cdp_url"])])
        if payload.get("chrome_path"):
            cmd.extend(["--chrome-path", str(payload["chrome_path"])])
        if payload.get("scenario"):
            cmd.extend(["--scenario", str(payload["scenario"])])

        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=35, check=False)
        try:
            parsed = json.loads(proc.stdout)
        except json.JSONDecodeError:
            parsed = {"raw_stdout": proc.stdout[:1500], "raw_stderr": proc.stderr[:1000]}
        return {"success": proc.returncode == 0, "app": "satria_librechat", "action": action, "report": parsed}

    raise ValueError(f"Aksi satria_librechat tidak dikenal: {action}")
