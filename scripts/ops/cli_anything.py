#!/usr/bin/env python3
"""CLI Harness v2 (`cli-anything`) untuk operasi webapps & native apps di luar jalur MCP.

Mengimplementasikan Proposal 44:
- Whitelist fail-closed berbasis `config/cli_anything_apps.json`.
- Output JSON deterministik (`--json`) dan introspections (`list`, `describe`).
- Mode `--dry-run` default untuk seluruh aksi mutasi + gerbang HITL (`--apply --confirm-hitl`).
- Pertahanan prompt injection: konten UI eksternal dibungkus sebagai data pasif.
- Audit log JSONL ke `logs/cli_anything_audit.jsonl` dengan redaksi field sensitif.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parents[2]
CORE_DIR = REPO_ROOT / "core"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(CORE_DIR) not in sys.path:
    sys.path.insert(0, str(CORE_DIR))

DEFAULT_CONFIG_PATH = REPO_ROOT / "config" / "cli_anything_apps.json"


class HarnessPolicyError(Exception):
    """Kesalahan pelanggaran kebijakan whitelist, origin, atau HITL."""

    def __init__(self, code: str, message: str, exit_code: int = 2) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.exit_code = exit_code


def load_policy_config(config_path: Path = DEFAULT_CONFIG_PATH) -> Dict[str, Any]:
    """Muat konfigurasi whitelist secara fail-closed."""
    if not config_path.exists():
        raise HarnessPolicyError(
            "config_missing",
            f"Konfigurasi whitelist tidak ditemukan: {config_path}",
            exit_code=3,
        )
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise HarnessPolicyError(
            "config_invalid",
            f"Konfigurasi whitelist tidak valid JSON: {exc}",
            exit_code=3,
        ) from exc
    if not isinstance(data, dict) or "apps" not in data or "policy" not in data:
        raise HarnessPolicyError(
            "config_invalid_schema",
            "Konfigurasi wajib memiliki kunci 'policy' dan 'apps'.",
            exit_code=3,
        )
    return data


def redact_sensitive(obj: Any, redact_keys: List[str]) -> Any:
    """Redaksi nilai sensitif secara rekursif sebelum ditulis ke audit log atau output."""
    lowered = {k.lower() for k in redact_keys}
    if isinstance(obj, dict):
        cleaned: Dict[str, Any] = {}
        for k, v in obj.items():
            if str(k).lower() in lowered:
                cleaned[k] = "[REDACTED]"
            else:
                cleaned[k] = redact_sensitive(v, redact_keys)
        return cleaned
    if isinstance(obj, list):
        return [redact_sensitive(item, redact_keys) for item in obj]
    return obj


def wrap_passive_ui_data(data: Any, source: str) -> Dict[str, Any]:
    """Bungkus teks/konten UI eksternal sebagai data pasif anti-prompt-injection."""
    return {
        "trust_level": "untrusted_passive_data",
        "source": source,
        "instruction_execution": "forbidden",
        "data": data,
    }


def validate_origin(url: str, allowed_origins: List[str]) -> str:
    """Validasi URL target terhadap daftar origin yang diizinkan (fail-closed)."""
    parsed = urlparse((url or "").strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise HarnessPolicyError(
            "invalid_url",
            f"URL tidak valid atau skema tidak diizinkan: {url!r}",
        )
    origin = f"{parsed.scheme}://{parsed.netloc}".lower()
    allowed_norm = {o.rstrip("/").lower() for o in allowed_origins}
    if origin not in allowed_norm:
        raise HarnessPolicyError(
            "origin_not_allowed",
            f"Origin '{origin}' ditolak oleh whitelist: {sorted(allowed_norm)}",
        )
    return url.strip()


def append_audit_log(
    config: Dict[str, Any],
    *,
    app: str,
    action: str,
    mode: str,
    status: str,
    exit_code: int,
    details: Optional[Dict[str, Any]] = None,
) -> None:
    """Catat eksekusi harness ke file audit JSONL dengan redaksi field sensitif."""
    policy = config.get("policy", {})
    rel_path = policy.get("audit_log_path", "logs/cli_anything_audit.jsonl")
    log_path = Path(rel_path)
    if not log_path.is_absolute():
        log_path = REPO_ROOT / log_path
    log_path.parent.mkdir(parents=True, exist_ok=True)

    redact_keys = list(policy.get("redact_keys", []))
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "app": app,
        "action": action,
        "mode": mode,
        "status": status,
        "exit_code": exit_code,
        "details": redact_sensitive(details or {}, redact_keys),
    }
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def get_whitelisted_app(config: Dict[str, Any], app_name: str) -> Dict[str, Any]:
    """Ambil definisi aplikasi dari whitelist atau gagal tertutup."""
    apps = config.get("apps", {})
    app_cfg = apps.get(app_name)
    if not isinstance(app_cfg, dict) or not app_cfg.get("enabled", False):
        raise HarnessPolicyError(
            "app_not_allowed",
            f"Aplikasi '{app_name}' tidak terdaftar atau tidak aktif di whitelist.",
        )
    return app_cfg


def get_whitelisted_action(app_cfg: Dict[str, Any], action_name: str) -> Dict[str, Any]:
    """Ambil definisi aksi aplikasi dari whitelist atau gagal tertutup."""
    actions = app_cfg.get("actions", {})
    act_cfg = actions.get(action_name)
    if not isinstance(act_cfg, dict):
        raise HarnessPolicyError(
            "action_not_allowed",
            f"Aksi '{action_name}' tidak terdaftar di whitelist aplikasi.",
        )
    return act_cfg


def handle_list(config: Dict[str, Any]) -> Dict[str, Any]:
    """Kembalikan daftar aplikasi yang diizinkan."""
    items = []
    for name, cfg in sorted(config.get("apps", {}).items()):
        if not isinstance(cfg, dict):
            continue
        items.append(
            {
                "app": name,
                "enabled": bool(cfg.get("enabled", False)),
                "track": cfg.get("track"),
                "description": cfg.get("description", ""),
                "allowed_origins": cfg.get("allowed_origins", []),
            }
        )
    return {"success": True, "apps": items}


def handle_describe(config: Dict[str, Any], app_name: str) -> Dict[str, Any]:
    """Kembalikan skema aksi dan kontrak keamanan untuk aplikasi tertentu."""
    app_cfg = get_whitelisted_app(config, app_name)
    return {
        "success": True,
        "app": app_name,
        "track": app_cfg.get("track"),
        "description": app_cfg.get("description", ""),
        "allowed_origins": app_cfg.get("allowed_origins", []),
        "actions": app_cfg.get("actions", {}),
    }


def _load_srikandi_auth_manager():
    from shared.browser.srikandi.auth_manager import srikandi_auth_manager

    return srikandi_auth_manager


def _load_srikandi_scraper():
    from shared.browser.srikandi.scraper import SrikandiScraper

    return SrikandiScraper()


async def _srikandi_status(profile_id: str, check_live: bool = False) -> Dict[str, Any]:
    auth_mgr = _load_srikandi_auth_manager()
    profile = auth_mgr.get_profile(profile_id)
    session_file = auth_mgr.get_session_file(profile_id)
    result: Dict[str, Any] = {
        "profile_id": profile_id,
        "profile_registered": profile is not None,
        "session_file_exists": session_file.exists(),
        "session_file": str(session_file),
    }
    if profile is not None:
        result["profile"] = profile.to_dict(mask_secret=True)
        result["is_expired"] = profile.is_expired()
    if check_live and session_file.exists():
        result["live_check"] = await auth_mgr.check_session_validity(profile_id=profile_id)
    return {"success": True, "data": wrap_passive_ui_data(result, "srikandi.status")}


async def _srikandi_inspect_inbox(
    profile_id: str,
    module: str,
    max_pages: int,
) -> Dict[str, Any]:
    auth_mgr = _load_srikandi_auth_manager()
    session_file = auth_mgr.get_session_file(profile_id)
    if not session_file.exists():
        return {
            "success": False,
            "error": "session_not_found",
            "message": (
                f"Sesi SRIKANDI untuk profil '{profile_id}' belum tersedia. "
                "Login manual oleh pengguna di UI diperlukan (tanpa auto-bypass)."
            ),
        }
    scraper = _load_srikandi_scraper()
    raw = await scraper.fetch_documents(
        module=module,
        profile_id=profile_id,
        max_pages=max_pages,
        fetch_details=False,
    )
    return {
        "success": bool(raw.get("success", True)),
        "module": module,
        "profile_id": profile_id,
        "data": wrap_passive_ui_data(raw, f"srikandi.inspect_inbox:{module}"),
    }


def _srikandi_inspect_detail(
    app_cfg: Dict[str, Any],
    url: str,
    profile_id: str,
) -> Dict[str, Any]:
    validated_url = validate_origin(url, app_cfg.get("allowed_origins", []))
    auth_mgr = _load_srikandi_auth_manager()
    session_file = auth_mgr.get_session_file(profile_id)
    if not session_file.exists():
        return {
            "success": False,
            "error": "session_not_found",
            "target_url": validated_url,
            "message": (
                f"Sesi SRIKANDI untuk profil '{profile_id}' belum tersedia. "
                "Login manual oleh pengguna di UI diperlukan."
            ),
        }
    return {
        "success": True,
        "profile_id": profile_id,
        "target_url": validated_url,
        "data": wrap_passive_ui_data(
            {
                "status": "ready_for_passive_fetch",
                "target_url": validated_url,
                "session_file": str(session_file),
            },
            "srikandi.inspect_detail",
        ),
    }


def _handle_mutating_action(
    config: Dict[str, Any],
    app_name: str,
    action_name: str,
    payload: Dict[str, Any],
    apply_mode: bool,
    confirm_hitl: bool,
) -> Dict[str, Any]:
    policy = config.get("policy", {})
    redact_keys = list(policy.get("redact_keys", []))
    safe_payload = redact_sensitive(payload, redact_keys)

    if not apply_mode:
        return {
            "success": True,
            "mode": "dry_run",
            "executed": False,
            "app": app_name,
            "action": action_name,
            "planned_payload": safe_payload,
            "message": (
                "Dry-run selesai. Tidak ada perubahan pada aplikasi eksternal. "
                "Gunakan --apply --confirm-hitl hanya setelah persetujuan manusia."
            ),
        }

    if policy.get("require_hitl_for_mutating", True) and not confirm_hitl:
        raise HarnessPolicyError(
            "hitl_required",
            (
                f"Aksi mutasi '{app_name}.{action_name}' ditolak: "
                "--apply memerlukan konfirmasi eksplisit --confirm-hitl."
            ),
            exit_code=4,
        )

    raise HarnessPolicyError(
        "mutating_apply_not_enabled_in_phase1",
        (
            f"Eksekusi --apply untuk '{app_name}.{action_name}' belum diaktifkan pada Fase 1 PoC. "
            "Gunakan --dry-run untuk verifikasi rencana payload."
        ),
        exit_code=5,
    )


def build_parser() -> argparse.ArgumentParser:
    """Bangun parser argumen CLI harness."""
    parser = argparse.ArgumentParser(
        prog="cli-anything",
        description="CLI Harness v2 (non-MCP) untuk operasi webapps & native apps.",
    )
    parser.add_argument(
        "--config",
        default=str(DEFAULT_CONFIG_PATH),
        help="Path ke konfigurasi whitelist JSON.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    list_p = sub.add_parser("list", help="Daftar aplikasi yang diizinkan.")
    list_p.add_argument("--json", action="store_true", help="Output dalam format JSON.")

    srikandi_p = sub.add_parser("srikandi", help="Operasi harness untuk webapp SRIKANDI.")
    srikandi_sub = srikandi_p.add_subparsers(dest="action", required=True)

    desc_p = srikandi_sub.add_parser("describe", help="Tampilkan skema aksi SRIKANDI.")
    desc_p.add_argument("--json", action="store_true")

    stat_p = srikandi_sub.add_parser("status", help="Cek status profil & sesi SRIKANDI.")
    stat_p.add_argument("--profile", default="default")
    stat_p.add_argument("--live", action="store_true", help="Cek live ke dashboard SRIKANDI.")
    stat_p.add_argument("--json", action="store_true")

    inbox_p = srikandi_sub.add_parser("inspect_inbox", help="Baca daftar surat SRIKANDI (read-only).")
    inbox_p.add_argument("--profile", default="default")
    inbox_p.add_argument("--module", default="verifikasi_naskah")
    inbox_p.add_argument("--max-pages", type=int, default=1)
    inbox_p.add_argument("--json", action="store_true")

    detail_p = srikandi_sub.add_parser("inspect_detail", help="Validasi & inspeksi URL detail surat.")
    detail_p.add_argument("--profile", default="default")
    detail_p.add_argument("--url", required=True)
    detail_p.add_argument("--json", action="store_true")

    for mut_name in ("draft_form", "submit_action"):
        mut_p = srikandi_sub.add_parser(mut_name, help=f"Aksi mutasi '{mut_name}' (default --dry-run).")
        mut_p.add_argument("--profile", default="default")
        mut_p.add_argument("--payload-json", default="{}")
        mut_p.add_argument("--dry-run", action="store_true", help="Simulasi tanpa mutasi (default).")
        mut_p.add_argument("--apply", action="store_true", help="Eksekusi mutasi (butuh --confirm-hitl).")
        mut_p.add_argument("--confirm-hitl", action="store_true", help="Konfirmasi eksplisit manusia.")
        mut_p.add_argument("--json", action="store_true")

    app_actions = {
        "local_db_ro": ("describe", "status", "inspect_schema", "query_structured", "aggregate"),
        "produk_hukum_pipeline": ("describe", "status", "refresh_metadata", "ocr_missing_dates"),
        "jdih": ("describe", "status", "search_regulasi", "inspect_doc", "queue_browser_ingest"),
        "satria_librechat": ("describe", "status", "inspect_ui", "verify_scenario"),
    }
    for extra_app, actions in app_actions.items():
        ep = sub.add_parser(extra_app, help=f"Operasi harness untuk {extra_app}.")
        esub = ep.add_subparsers(dest="action", required=True)
        for act in actions:
            ap = esub.add_parser(act, help=f"Aksi '{act}' pada {extra_app}.")
            ap.add_argument("--payload-json", default="{}")
            ap.add_argument("--url", default="")
            ap.add_argument("--dry-run", action="store_true")
            ap.add_argument("--apply", action="store_true")
            ap.add_argument("--confirm-hitl", action="store_true")
            ap.add_argument("--json", action="store_true")

    cakra_p = sub.add_parser("cakra", help="Operasi harness untuk webapp CAKRA Kemendagri.")
    cakra_sub = cakra_p.add_subparsers(dest="action", required=True)

    cakra_desc = cakra_sub.add_parser("describe", help="Tampilkan skema aksi CAKRA.")
    cakra_desc.add_argument("--json", action="store_true")

    cakra_stat = cakra_sub.add_parser("status", help="Cek sesi storageState / CDP & status live CAKRA.")
    cakra_stat.add_argument("--profile", default="default")
    cakra_stat.add_argument("--cdp-url", default="")
    cakra_stat.add_argument("--live", action="store_true")
    cakra_stat.add_argument("--json", action="store_true")

    cakra_seed = cakra_sub.add_parser("seed_session", help="Simpan sesi login CAKRA ke storageState.")
    cakra_seed.add_argument("--profile", default="default")
    cakra_seed.add_argument("--cdp-url", default="")
    cakra_seed.add_argument("--timeout-seconds", type=int, default=180)
    cakra_seed.add_argument("--json", action="store_true")

    cakra_dash = cakra_sub.add_parser("inspect_dashboard", help="Baca ringkasan Dashboard CAKRA (read-only).")
    cakra_dash.add_argument("--profile", default="default")
    cakra_dash.add_argument("--cdp-url", default="")
    cakra_dash.add_argument("--unit-kerja", default="")
    cakra_dash.add_argument("--tahun", default="")
    cakra_dash.add_argument("--json", action="store_true")

    cakra_casc = cakra_sub.add_parser("inspect_cascading", help="Baca tabel Cascading Kinerja CAKRA (read-only).")
    cakra_casc.add_argument("--profile", default="default")
    cakra_casc.add_argument("--cdp-url", default="")
    cakra_casc.add_argument("--submenu", required=True)
    cakra_casc.add_argument("--unit-kerja", default="")
    cakra_casc.add_argument("--uke2", default="")
    cakra_casc.add_argument("--tahun", default="")
    cakra_casc.add_argument("--limit", type=int, default=50)
    cakra_casc.add_argument("--json", action="store_true")

    cakra_peng = cakra_sub.add_parser("inspect_pengukuran", help="Baca tabel Pengukuran Kinerja Organisasi CAKRA (read-only).")
    cakra_peng.add_argument("--profile", default="default")
    cakra_peng.add_argument("--cdp-url", default="")
    cakra_peng.add_argument("--unit-kerja", default="")
    cakra_peng.add_argument("--uke2", default="")
    cakra_peng.add_argument("--tahun", default="")
    cakra_peng.add_argument("--triwulan", default="")
    cakra_peng.add_argument("--limit", type=int, default=50)
    cakra_peng.add_argument("--json", action="store_true")

    for mut_name in ("upload_spt_tim", "draft_manual_indikator", "draft_pengukuran_kinerja"):
        cmut = cakra_sub.add_parser(mut_name, help=f"Aksi mutasi '{mut_name}' pada CAKRA (default --dry-run).")
        cmut.add_argument("--profile", default="default")
        cmut.add_argument("--cdp-url", default="")
        cmut.add_argument("--payload-json", default="{}")
        cmut.add_argument("--dry-run", action="store_true")
        cmut.add_argument("--apply", action="store_true")
        cmut.add_argument("--confirm-hitl", action="store_true")
        cmut.add_argument("--json", action="store_true")

    return parser


def run_cli(argv: Optional[List[str]] = None) -> int:
    """Jalankan CLI harness dan kembalikan exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    config_path = Path(args.config)

    try:
        config = load_policy_config(config_path)
    except HarnessPolicyError as exc:
        print(json.dumps({"success": False, "error": exc.code, "message": exc.message}, ensure_ascii=False))
        return exc.exit_code

    if args.command == "list":
        res = handle_list(config)
        append_audit_log(config, app="_system", action="list", mode="read_only", status="ok", exit_code=0)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    app_name = args.command
    action_name = args.action

    if action_name == "describe":
        try:
            res = handle_describe(config, app_name)
            append_audit_log(config, app=app_name, action="describe", mode="read_only", status="ok", exit_code=0)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0
        except HarnessPolicyError as exc:
            append_audit_log(config, app=app_name, action="describe", mode="read_only", status="denied", exit_code=exc.exit_code, details={"error": exc.code})
            print(json.dumps({"success": False, "error": exc.code, "message": exc.message}, ensure_ascii=False))
            return exc.exit_code

    mode_label = "read_only"
    try:
        app_cfg = get_whitelisted_app(config, app_name)
        act_cfg = get_whitelisted_action(app_cfg, action_name)
        is_mutating = act_cfg.get("mode") == "mutating"

        if is_mutating:
            apply_mode = bool(getattr(args, "apply", False)) and not bool(getattr(args, "dry_run", False))
            mode_label = "apply" if apply_mode else "dry_run"
            try:
                payload = json.loads(getattr(args, "payload_json", "{}") or "{}")
            except json.JSONDecodeError as exc:
                raise HarnessPolicyError("invalid_payload_json", f"Payload JSON tidak valid: {exc}") from exc
            if not isinstance(payload, dict):
                raise HarnessPolicyError("invalid_payload_json", "Payload JSON harus berupa objek.")

            if app_name == "produk_hukum_pipeline":
                from scripts.ops.cli_anything_adapters import handle_produk_hukum_pipeline

                if apply_mode and config.get("policy", {}).get("require_hitl_for_mutating", True) and not bool(getattr(args, "confirm_hitl", False)):
                    raise HarnessPolicyError("hitl_required", f"Aksi '{app_name}.{action_name}' memerlukan --confirm-hitl.", exit_code=4)
                res = handle_produk_hukum_pipeline(action_name, payload, apply_mode=apply_mode)
            elif app_name == "jdih":
                from scripts.ops.cli_anything_adapters import handle_jdih

                if apply_mode and config.get("policy", {}).get("require_hitl_for_mutating", True) and not bool(getattr(args, "confirm_hitl", False)):
                    raise HarnessPolicyError("hitl_required", f"Aksi '{app_name}.{action_name}' memerlukan --confirm-hitl.", exit_code=4)
                res = handle_jdih(app_cfg, action_name, payload, apply_mode=apply_mode)
            elif app_name == "cakra":
                from scripts.ops.cli_anything_cakra import cakra_mutate

                if apply_mode and config.get("policy", {}).get("require_hitl_for_mutating", True) and not bool(getattr(args, "confirm_hitl", False)):
                    raise HarnessPolicyError("hitl_required", f"Aksi '{app_name}.{action_name}' memerlukan --confirm-hitl.", exit_code=4)
                try:
                    res = asyncio.run(
                        cakra_mutate(
                            app_cfg,
                            action_name,
                            payload,
                            profile_id=getattr(args, "profile", "default"),
                            cdp_url=getattr(args, "cdp_url", ""),
                            apply_mode=apply_mode,
                        )
                    )
                except (ValueError, FileNotFoundError, RuntimeError) as exc:
                    raise HarnessPolicyError("cakra_rejected", str(exc)) from exc
                redact_keys = list(config.get("policy", {}).get("redact_keys", []))
                res = redact_sensitive(res, redact_keys)
            else:
                payload_with_profile = {"profile_id": getattr(args, "profile", "default"), **payload}
                res = _handle_mutating_action(
                    config,
                    app_name,
                    action_name,
                    payload_with_profile,
                    apply_mode=apply_mode,
                    confirm_hitl=bool(getattr(args, "confirm_hitl", False)),
                )
            append_audit_log(config, app=app_name, action=action_name, mode=mode_label, status="ok", exit_code=0, details=payload)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0

        try:
            payload = json.loads(getattr(args, "payload_json", "{}") or "{}")
        except json.JSONDecodeError as exc:
            raise HarnessPolicyError("invalid_payload_json", f"Payload JSON tidak valid: {exc}") from exc
        if not isinstance(payload, dict):
            raise HarnessPolicyError("invalid_payload_json", "Payload JSON harus berupa objek.")

        if app_name == "local_db_ro":
            from scripts.ops.cli_anything_adapters import handle_local_db_ro

            try:
                res = handle_local_db_ro(app_cfg, action_name, payload)
            except (ValueError, FileNotFoundError) as exc:
                raise HarnessPolicyError("local_db_ro_rejected", str(exc)) from exc
        elif app_name == "produk_hukum_pipeline":
            from scripts.ops.cli_anything_adapters import handle_produk_hukum_pipeline

            res = handle_produk_hukum_pipeline(action_name, payload, apply_mode=False)
        elif app_name == "jdih":
            from scripts.ops.cli_anything_adapters import handle_jdih

            target_url = str(getattr(args, "url", "") or payload.get("url") or "")
            if target_url:
                validate_origin(target_url, app_cfg.get("allowed_origins", []))
                payload["url"] = target_url
            res = wrap_passive_ui_data(handle_jdih(app_cfg, action_name, payload, apply_mode=False), source="jdih_rust_crawler")
            res["success"] = bool(res["data"].get("success"))
        elif app_name == "satria_librechat":
            from scripts.ops.cli_anything_adapters import handle_satria_librechat

            target_url = str(getattr(args, "url", "") or payload.get("url") or "")
            if target_url:
                validate_origin(target_url, app_cfg.get("allowed_origins", []))
                payload["url"] = target_url
            res = handle_satria_librechat(action_name, payload)
        elif app_name == "cakra":
            from scripts.ops.cli_anything_cakra import cakra_inspect, cakra_seed_session, cakra_status

            try:
                if action_name == "status":
                    res = asyncio.run(
                        cakra_status(
                            app_cfg,
                            profile_id=getattr(args, "profile", "default"),
                            cdp_url=getattr(args, "cdp_url", ""),
                            check_live=bool(getattr(args, "live", False)),
                        )
                    )
                elif action_name == "seed_session":
                    res = asyncio.run(
                        cakra_seed_session(
                            app_cfg,
                            profile_id=getattr(args, "profile", "default"),
                            cdp_url=getattr(args, "cdp_url", ""),
                            timeout_seconds=int(getattr(args, "timeout_seconds", 180)),
                        )
                    )
                else:
                    res = asyncio.run(
                        cakra_inspect(
                            app_cfg,
                            action_name,
                            profile_id=getattr(args, "profile", "default"),
                            cdp_url=getattr(args, "cdp_url", ""),
                            submenu=getattr(args, "submenu", ""),
                            unit_kerja=getattr(args, "unit_kerja", ""),
                            uke2=getattr(args, "uke2", ""),
                            tahun=getattr(args, "tahun", ""),
                            triwulan=getattr(args, "triwulan", ""),
                            limit=int(getattr(args, "limit", 50)),
                        )
                    )
            except (ValueError, FileNotFoundError, RuntimeError) as exc:
                raise HarnessPolicyError("cakra_rejected", str(exc)) from exc
        elif action_name == "status":
            res = asyncio.run(_srikandi_status(profile_id=args.profile, check_live=bool(args.live)))
        elif action_name == "inspect_inbox":
            res = asyncio.run(
                _srikandi_inspect_inbox(
                    profile_id=args.profile,
                    module=args.module,
                    max_pages=max(1, int(args.max_pages)),
                )
            )
        elif action_name == "inspect_detail":
            res = _srikandi_inspect_detail(app_cfg=app_cfg, url=args.url, profile_id=args.profile)
        else:
            raise HarnessPolicyError("unsupported_action", f"Aksi '{action_name}' belum didukung.")

        exit_code = 0 if res.get("success") else 1
        append_audit_log(
            config,
            app=app_name,
            action=action_name,
            mode=mode_label,
            status="ok" if exit_code == 0 else "error",
            exit_code=exit_code,
            details={"profile_id": getattr(args, "profile", "default")},
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return exit_code

    except HarnessPolicyError as exc:
        append_audit_log(
            config,
            app=app_name,
            action=action_name,
            mode=mode_label,
            status="denied",
            exit_code=exc.exit_code,
            details={"error": exc.code, "message": exc.message},
        )
        print(json.dumps({"success": False, "error": exc.code, "message": exc.message}, ensure_ascii=False))
        return exc.exit_code


if __name__ == "__main__":
    raise SystemExit(run_cli())
