#!/usr/bin/env python3
"""
MCP Unified Self-Healing System - Tier 1 (Non-Sudo Modular Runner Healer)
Memulihkan server MCP modular (`ops_mode == "runner"`) yang berhenti bersih
tanpa menggunakan `sudo` dan tetap menghormati kebijakan `wa_gateway_hold.json`.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

MCP_ROOT = next(
    (p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()),
    Path(__file__).resolve().parents[2],
)
CONFIG_DIR = MCP_ROOT / "config"
MODULAR_MANIFEST = CONFIG_DIR / "modular-servers.json"
LOG_DIR = MCP_ROOT / "logs"
STATE_DIR = MCP_ROOT / "storage" / "state"
HEALTH_STATUS_FILE = LOG_DIR / "health_status.json"
HEAL_LOG = LOG_DIR / "heal_log.log"
HEAL_STATE_FILE = STATE_DIR / "health_self_heal_state.json"
WA_HOLD_FILE = STATE_DIR / "wa_gateway_hold.json"

DEFAULT_COOLDOWN_SEC = int(os.getenv("HEALTH_SELF_HEAL_COOLDOWN_SEC", "300"))
MAX_CONSECUTIVE_FAILURES = int(os.getenv("HEALTH_SELF_HEAL_MAX_FAILURES", "3"))
FAILURE_WINDOW_SEC = 1800  # 30 menit

USER_UNIT_ALLOWLIST = {
    "ghs-keuangan-api": "ghs-keuangan-backend.service",
    "ghs-keuangan-frontend": "ghs-keuangan-frontend.service",
    "ghs-keuangan-tunnel": "ghs-keuangan-tunnel.service",
}


def log_heal(message: str, level: str = "INFO") -> None:
    """Tulis catatan ke logs/heal_log.log dan stdout."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"[{timestamp}] [{level}] {message}"
    print(log_entry)
    with open(HEAL_LOG, "a", encoding="utf-8") as handle:
        handle.write(log_entry + "\n")


def load_json_file(path: Path) -> Dict[str, Any]:
    """Baca berkas JSON secara fail-soft."""
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_heal_state(state: Dict[str, Any]) -> None:
    """Simpan state cooldown & riwayat percobaan self-heal ke storage/state/."""
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    HEAL_STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def is_wa_on_hold() -> bool:
    """Periksa apakah gateway WhatsApp sedang dalam status HOLD oleh pemilik/operator."""
    data = load_json_file(WA_HOLD_FILE)
    return bool(data.get("hold", False))


def load_runner_specs() -> Tuple[str, Dict[str, Dict[str, Any]]]:
    """Muat spesifikasi server modular ops_mode=='runner' dari config/modular-servers.json."""
    manifest = load_json_file(MODULAR_MANIFEST)
    venv_python = manifest.get("venv_python") or sys.executable
    runners: Dict[str, Dict[str, Any]] = {}
    for srv in manifest.get("servers", []):
        if isinstance(srv, dict) and srv.get("ops_mode") == "runner" and srv.get("service"):
            runners[srv["service"]] = srv
    return str(venv_python), runners


def select_healable_runners(
    health_data: Dict[str, Any],
    runners: Dict[str, Dict[str, Any]],
    heal_state: Dict[str, Any],
    now_ts: float,
) -> Tuple[List[str], List[str]]:
    """
    Pilih ID runner modular yang mati dan lolos pemeriksaan cooldown & batas gagal.
    Mengembalikan tuple (eligible_server_ids, skipped_notes).
    """
    eligible: List[str] = []
    skipped: List[str] = []
    per_service_state = heal_state.get("services", {})

    unhealthy: List[Tuple[str, Dict[str, Any]]] = []
    for section in ("critical", "optional"):
        for svc_name, svc_data in health_data.get(section, {}).items():
            if isinstance(svc_data, dict) and svc_data.get("status") != "healthy":
                unhealthy.append((svc_name, svc_data))

    for svc_name, _svc_data in unhealthy:
        if svc_name == "whatsapp-bot-ai" and is_wa_on_hold():
            skipped.append(f"{svc_name}: dilewati (wa_gateway_hold aktif)")
            continue
        if svc_name in USER_UNIT_ALLOWLIST:
            continue
        spec = runners.get(svc_name)
        if not spec:
            skipped.append(
                f"{svc_name}: dilewati (bukan modular runner non-sudo; memerlukan tindakan operator/systemd)"
            )
            continue

        srv_id = str(spec["id"])
        st = per_service_state.get(svc_name, {})
        last_attempt = float(st.get("last_attempt_ts", 0.0))
        fail_count = int(st.get("consecutive_failures", 0))
        first_fail_ts = float(st.get("first_failure_ts", 0.0))

        if fail_count >= MAX_CONSECUTIVE_FAILURES and (now_ts - first_fail_ts) < FAILURE_WINDOW_SEC:
            skipped.append(
                f"{svc_name} ({srv_id}): ditahan circuit-breaker ({fail_count}x gagal beruntun <30m)"
            )
            continue

        if (now_ts - last_attempt) < DEFAULT_COOLDOWN_SEC:
            rem = int(DEFAULT_COOLDOWN_SEC - (now_ts - last_attempt))
            skipped.append(f"{svc_name} ({srv_id}): dalam masa cooldown ({rem}s tersisa)")
            continue

        eligible.append(srv_id)

    return eligible, skipped


def select_healable_user_units(
    health_data: Dict[str, Any],
    heal_state: Dict[str, Any],
    now_ts: float,
) -> Tuple[List[Tuple[str, str]], List[str]]:
    """Pilih unit GHS yang gagal dan lolos cooldown serta circuit-breaker."""
    eligible: List[Tuple[str, str]] = []
    skipped: List[str] = []
    per_service_state = heal_state.get("services", {})

    for section in ("critical", "optional"):
        for service_name, service_data in health_data.get(section, {}).items():
            unit_name = USER_UNIT_ALLOWLIST.get(service_name)
            if not unit_name or not isinstance(service_data, dict):
                continue
            if service_data.get("status") == "healthy":
                continue
            unit_installed = service_data.get("unit_installed")
            if unit_installed is not True:
                reason = "belum terpasang" if unit_installed is False else "belum diverifikasi"
                skipped.append(
                    f"{service_name}: unit {unit_name} {reason}; pemulihan dilewati"
                )
                continue

            state = per_service_state.get(service_name, {})
            last_attempt = float(state.get("last_attempt_ts", 0.0))
            failure_count = int(state.get("consecutive_failures", 0))
            first_failure = float(state.get("first_failure_ts", 0.0))

            if failure_count >= MAX_CONSECUTIVE_FAILURES and (
                now_ts - first_failure
            ) < FAILURE_WINDOW_SEC:
                skipped.append(
                    f"{service_name}: ditahan circuit-breaker "
                    f"({failure_count}x gagal beruntun <30m)"
                )
                continue
            if (now_ts - last_attempt) < DEFAULT_COOLDOWN_SEC:
                remaining = int(DEFAULT_COOLDOWN_SEC - (now_ts - last_attempt))
                skipped.append(f"{service_name}: dalam masa cooldown ({remaining}s tersisa)")
                continue

            eligible.append((service_name, unit_name))

    return eligible, skipped


def _user_systemd_environment() -> Dict[str, str]:
    """Siapkan bus systemd user untuk pemanggilan dari cron tanpa sesi login."""
    env = os.environ.copy()
    runtime_dir = env.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    if Path(runtime_dir).is_dir():
        env["XDG_RUNTIME_DIR"] = runtime_dir
        env.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path={runtime_dir}/bus")
    return env


def run_user_unit_restart(
    unit_name: str,
    *,
    service_name: str,
    timeout: int = 30,
) -> Tuple[bool, str]:
    """Restart satu unit user yang telah dimasukkan ke allowlist."""
    if USER_UNIT_ALLOWLIST.get(service_name) != unit_name:
        raise ValueError(
            f"Unit user {unit_name!r} untuk {service_name!r} tidak diizinkan"
        )

    try:
        result = subprocess.run(
            ["systemctl", "--user", "restart", unit_name],
            cwd=str(MCP_ROOT),
            capture_output=True,
            text=True,
            timeout=timeout,
            env=_user_systemd_environment(),
        )
        output = (result.stdout + "\n" + result.stderr).strip()
        return result.returncode == 0, output
    except subprocess.TimeoutExpired:
        return False, f"Timeout setelah {timeout}s menjalankan restart {unit_name}"
    except OSError as exc:
        return False, str(exc)


def record_heal_attempt(
    heal_state: Dict[str, Any],
    service_name: str,
    now_ts: float,
    ok: bool,
    output: str,
) -> None:
    """Simpan hasil satu percobaan pemulihan untuk cooldown/circuit-breaker."""
    entry = heal_state["services"].setdefault(service_name, {})
    entry["last_attempt_ts"] = now_ts
    entry["last_attempt_iso"] = datetime.now().isoformat()
    if ok:
        entry["consecutive_failures"] = 0
        entry["last_result"] = "healed"
        entry.pop("last_error", None)
        return

    previous_failures = int(entry.get("consecutive_failures", 0))
    first_failure = float(entry.get("first_failure_ts", 0.0))
    if previous_failures == 0 or (now_ts - first_failure) >= FAILURE_WINDOW_SEC:
        entry["first_failure_ts"] = now_ts
        entry["consecutive_failures"] = 1
    else:
        entry["consecutive_failures"] = previous_failures + 1
    entry["last_result"] = "failed"
    entry["last_error"] = output[-400:]


def run_batch_runner_start(venv_python: str, server_ids: List[str], timeout: int = 160) -> Tuple[bool, str]:
    """Jalankan `mcp_servers.py start <ids>` tanpa sudo."""
    if not server_ids:
        return True, "no-op"
    manager_script = MCP_ROOT / "scripts" / "ops" / "mcp_servers.py"
    cmd = [venv_python, str(manager_script), "start", *server_ids]
    try:
        res = subprocess.run(
            cmd,
            cwd=str(MCP_ROOT),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        output = (res.stdout + "\n" + res.stderr).strip()
        return res.returncode == 0, output
    except subprocess.TimeoutExpired:
        return False, f"Timeout setelah {timeout}s menjalankan {' '.join(server_ids)}"
    except Exception as exc:
        return False, str(exc)


def main() -> None:
    """Titik masuk utama self-healing Tier 1 non-sudo."""
    log_heal("=" * 60)
    log_heal("MCP Self-Healing System - Tier 1 (Non-Sudo Runner Mode)")
    log_heal("=" * 60)

    if not HEALTH_STATUS_FILE.is_file():
        log_heal("Berkas logs/health_status.json tidak ditemukan", "ERROR")
        sys.exit(1)

    health_data = load_json_file(HEALTH_STATUS_FILE)
    if not health_data:
        log_heal("Gagal membaca logs/health_status.json", "ERROR")
        sys.exit(1)

    venv_python, runners = load_runner_specs()
    heal_state = load_json_file(HEAL_STATE_FILE)
    heal_state.setdefault("services", {})
    now_ts = time.time()

    eligible_ids, skipped_notes = select_healable_runners(health_data, runners, heal_state, now_ts)
    eligible_user_units, user_skipped_notes = select_healable_user_units(
        health_data, heal_state, now_ts
    )
    for note in skipped_notes:
        log_heal(f"⏭️  {note}", "INFO")
    for note in user_skipped_notes:
        log_heal(f"⏭️  {note}", "INFO")

    if not eligible_ids and not eligible_user_units:
        log_heal("Tidak ada runner modular yang memenuhi syarat self-heal pada siklus ini.", "INFO")
        sys.exit(0)

    runner_ok = True
    runner_output = ""
    if eligible_ids:
        log_heal(f"🔧 Memulihkan runner modular: {', '.join(eligible_ids)}", "WARN")
        runner_ok, runner_output = run_batch_runner_start(venv_python, eligible_ids)
        id_to_service = {str(spec["id"]): svc for svc, spec in runners.items()}
        for srv_id in eligible_ids:
            service_name = id_to_service.get(srv_id, srv_id)
            record_heal_attempt(
                heal_state, service_name, now_ts, runner_ok, runner_output
            )

    user_unit_results: List[Tuple[str, str, bool, str]] = []
    for service_name, unit_name in eligible_user_units:
        log_heal(f"🔧 Memulihkan unit user GHS: {unit_name}", "WARN")
        ok, output = run_user_unit_restart(unit_name, service_name=service_name)
        record_heal_attempt(heal_state, service_name, now_ts, ok, output)
        user_unit_results.append((service_name, unit_name, ok, output))

    heal_state["updated_at"] = datetime.now().isoformat()
    save_heal_state(heal_state)

    all_healed = runner_ok and all(result[2] for result in user_unit_results)
    if all_healed:
        if eligible_ids:
            log_heal(f"✅ Pemulihan runner berhasil: {', '.join(eligible_ids)}", "INFO")
        if runner_output:
            for line in runner_output.splitlines()[-12:]:
                log_heal(f"   {line}", "INFO")
        for _service_name, unit_name, _ok, output in user_unit_results:
            log_heal(f"✅ Unit user aktif kembali: {unit_name}", "INFO")
            if output:
                for line in output.splitlines()[-12:]:
                    log_heal(f"   {line}", "INFO")
        sys.exit(0)

    if not runner_ok:
        log_heal(
            f"❌ Pemulihan runner gagal untuk {', '.join(eligible_ids)}: {runner_output}",
            "ERROR",
        )
    for _service_name, unit_name, ok, output in user_unit_results:
        if not ok:
            log_heal(f"❌ Pemulihan unit user gagal untuk {unit_name}: {output}", "ERROR")
    sys.exit(1)


if __name__ == "__main__":
    main()
