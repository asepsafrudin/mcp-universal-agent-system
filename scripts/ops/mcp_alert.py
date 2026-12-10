#!/usr/bin/env python3
"""
MCP Alert Notification System (Patuh Kebijakan Anti-Blokir Baileys K1-K7)
Mengirim notifikasi digest kesehatan melalui kanal resmi `scripts.satria_notifier`
(`POST http://127.0.0.1:3001/api/send`) atau Telegram (opsional), bebas dari
dependensi legacy `core/mcp-unified`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

PROJECT_ROOT = next(
    (p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()),
    Path(__file__).resolve().parents[2],
)
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    from scripts.load_env import load_env
    load_env(verbose=False)
except Exception:
    pass

STATE_DIR = PROJECT_ROOT / "storage" / "state"
WA_HOLD_FILE = STATE_DIR / "wa_gateway_hold.json"
WA_BLOCKED_FILE = STATE_DIR / "wa_gateway_blocked.json"
PENDING_ALERT_FILE = STATE_DIR / "health-alert-wa-pending.json"
DIGEST_STATE_FILE = STATE_DIR / "health_alert_digest_state.json"

MAX_WA_CHARS = 3900


def now_wib() -> datetime:
    """Waktu saat ini dalam zona Asia/Jakarta (UTC+7)."""
    return datetime.now(timezone(timedelta(hours=7)))


def normalize_indonesian_jid(phone: str) -> str:
    """Normalisasi & validasi nomor seluler Indonesia ke JID WhatsApp."""
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    if digits.startswith("0"):
        digits = "62" + digits[1:]
    elif digits and not digits.startswith("62"):
        digits = "62" + digits
    if digits.endswith("1234567890"):
        raise ValueError(f"Nomor placeholder '{phone}' ditolak oleh guard keamanan.")
    if not digits.startswith("628") or not (11 <= len(digits) <= 13):
        raise ValueError(
            f"Nomor '{phone}' tidak valid (wajib 628xx dengan panjang 11-13 digit; dapat '{digits}')."
        )
    return f"{digits}@s.whatsapp.net"


def within_send_window(dt_wib: Optional[datetime] = None, window_str: Optional[str] = None) -> bool:
    """Periksa apakah waktu WIB berada di dalam jendela kirim (default 07:00-21:00)."""
    current = dt_wib or now_wib()
    raw = (window_str or os.getenv("WA_SEND_WINDOW", "07:00-21:00")).strip().split()[0]
    try:
        start_s, end_s = raw.split("-", 1)
        sh, sm = (int(x) for x in start_s.split(":", 1))
        eh, em = (int(x) for x in end_s.split(":", 1))
        cur_min = current.hour * 60 + current.minute
        start_min = sh * 60 + sm
        end_min = eh * 60 + em
        return start_min <= cur_min <= end_min
    except Exception:
        # Fail-closed bila format window rusak: batasi 07:00-21:00
        cur_min = current.hour * 60 + current.minute
        return (7 * 60) <= cur_min <= (21 * 60)


def check_wa_policy_gates(
    dt_wib: Optional[datetime] = None,
    hold_file: Path = WA_HOLD_FILE,
    blocked_file: Path = WA_BLOCKED_FILE,
) -> Tuple[bool, str]:
    """
    Evaluasi gerbang kebijakan Baileys K1-K7 sebelum mengirim pesan.
    Mengembalikan (allowed, reason_code).
    """
    if os.getenv("HEALTH_WA_ALERT_ENABLED", "1").strip() == "0":
        return False, "DISABLED_BY_ENV"
    if blocked_file.is_file():
        return False, "SKIPPED_BLOCKED"
    if hold_file.is_file():
        try:
            hold_data = json.loads(hold_file.read_text(encoding="utf-8"))
            if isinstance(hold_data, dict) and hold_data.get("hold") is True:
                return False, "SKIPPED_HOLD"
        except Exception:
            return False, "SKIPPED_HOLD_CORRUPT"
    if not within_send_window(dt_wib=dt_wib):
        return False, "DEFERRED_WINDOW"
    return True, "ALLOWED"


def compute_fingerprint(service: str, status: str, details: Optional[Dict[str, Any]] = None) -> str:
    """Hitung sidik jari deterministik untuk deduplikasi/cooldown digest."""
    stable_payload = {
        "service": service,
        "status": status.lower(),
        "findings": (details or {}).get("findings_key") or (details or {}).get("status") or "",
    }
    raw = json.dumps(stable_payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def should_suppress_duplicate(
    fingerprint: str,
    cooldown_sec: Optional[int] = None,
    state_file: Path = DIGEST_STATE_FILE,
    now_ts: Optional[float] = None,
) -> bool:
    """Cek apakah digest dengan sidik jari yang sama sudah dikirim dalam jendela cooldown."""
    eff_cooldown = (
        cooldown_sec
        if cooldown_sec is not None
        else int(os.getenv("HEALTH_ALERT_COOLDOWN_SEC", "21600"))
    )
    current_ts = now_ts if now_ts is not None else time.time()
    if not state_file.is_file():
        return False
    try:
        state = json.loads(state_file.read_text(encoding="utf-8"))
        last_fp = state.get("last_fingerprint")
        last_ts = float(state.get("last_sent_ts", 0.0))
        if last_fp == fingerprint and (current_ts - last_ts) < eff_cooldown:
            return True
    except Exception:
        return False
    return False


def record_sent_digest(
    fingerprint: str,
    service: str,
    status: str,
    state_file: Path = DIGEST_STATE_FILE,
    now_ts: Optional[float] = None,
) -> None:
    """Catat sidik jari digest terakhir yang berhasil dikirim."""
    state_file.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "last_fingerprint": fingerprint,
        "last_service": service,
        "last_status": status,
        "last_sent_ts": now_ts if now_ts is not None else time.time(),
        "last_sent_wib": now_wib().isoformat(),
    }
    state_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def save_pending_digest(message: str, service: str, status: str, fingerprint: str) -> None:
    """Simpan maksimal 1 digest terbaru saat berada di luar jam kirim WA_SEND_WINDOW."""
    PENDING_ALERT_FILE.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "queued_at_wib": now_wib().isoformat(),
        "service": service,
        "status": status,
        "fingerprint": fingerprint,
        "message": message,
    }
    PENDING_ALERT_FILE.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def format_alert_message(
    service: str,
    status: str,
    message: str,
    details: Optional[Dict[str, Any]] = None,
) -> str:
    """Format pesan notifikasi ringkas dan siap tindak lanjut."""
    timestamp = now_wib().strftime("%Y-%m-%d %H:%M:%S WIB")
    status_emoji = {
        "down": "🔴",
        "critical": "🔴",
        "warning": "🟡",
        "recovered": "🟢",
        "healthy": "✅",
        "healed": "✅",
    }
    emoji = status_emoji.get(status.lower(), "⚠️")
    lines = [
        f"{emoji} *MCP HEALTH AGENT — {status.upper()}*",
        "━━━━━━━━━━━━━━━━━━━━",
        f"⏰ *Waktu:* {timestamp}",
        f"🔧 *Cakupan:* {service}",
        f"💬 *Ringkasan:* {message}",
    ]

    if details:
        findings = details.get("findings")
        if isinstance(findings, list) and findings:
            lines.append("")
            lines.append("📋 *Temuan & Tindak Lanjut:*")
            for item in findings[:6]:
                if isinstance(item, dict):
                    svc = item.get("service", "-")
                    lvl = item.get("level", "-")
                    cause = item.get("root_cause", "-")
                    act = item.get("recommended_action", "-")
                    lines.append(f"• *{svc}* ({lvl}): {cause}")
                    lines.append(f"  ↳ `{act}`")
            if len(findings) > 6:
                lines.append(f"• … +{len(findings) - 6} temuan lain di laporan.")

        triage_note = details.get("ai_triage_summary")
        if triage_note:
            lines.extend(["", "🧠 *Triase AI (MAF OpenRouter):*", str(triage_note)[:600]])

        report_path = details.get("report_path")
        if report_path:
            lines.extend(["", f"📄 *Laporan:* `{report_path}`"])

    lines.extend(["━━━━━━━━━━━━━━━━━━━━", "🤖 *MCP Unified Hybrid Health Agent*"])
    out = "\n".join(lines)
    if len(out) > MAX_WA_CHARS:
        out = out[: MAX_WA_CHARS - 20] + "\n…(dipotong)"
    return out


def send_whatsapp_via_satria(message: str, recipient_phone: str) -> bool:
    """Kirim pesan WhatsApp lewat kanal resmi `scripts.satria_notifier`."""
    jid = normalize_indonesian_jid(recipient_phone)
    try:
        from scripts.satria_notifier import send_satria_message
        ok = send_satria_message(message, recipient_jid=jid)
        if ok:
            print(f"✅ WhatsApp digest terkirim ke {jid}")
            return True
    except Exception as exc:
        print(f"⚠️ satria_notifier gagal ({exc}), mencoba fallback /api/send langsung...")

    # Fallback langsung ke endpoint resmi Baileys loopback :3001/api/send
    secret = (
        os.getenv("WHATSAPP_WEBHOOK_SECRET")
        or os.getenv("WEBHOOK_SECRET")
        or os.getenv("MCP_WEBHOOK_SECRET")
        or ""
    ).strip()
    if not secret:
        print("❌ WEBHOOK_SECRET tidak tersedia untuk /api/send")
        return False

    body = json.dumps(
        {"to": jid, "message": message, "message_type": "notification"}
    ).encode("utf-8")
    req = urllib.request.Request(
        "http://127.0.0.1:3001/api/send",
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-Webhook-Secret": secret,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            resp_data = json.loads(resp.read().decode("utf-8"))
            if resp.status == 200 and resp_data.get("success"):
                print(f"✅ WhatsApp digest terkirim via /api/send ke {jid} (id={resp_data.get('message_id')})")
                return True
    except Exception as exc:
        print(f"❌ Gagal mengirim ke /api/send: {exc}")
    return False


def _resolve_target_phone(recipient: Optional[str] = None) -> str:
    """Ambil nomor penerima dari argumen, env MCP_ALERT_PHONE, atau default satria_notifier."""
    candidate = (recipient or os.getenv("MCP_ALERT_PHONE") or "").strip()
    digits = "".join(ch for ch in candidate if ch.isdigit())
    if candidate and not digits.endswith("1234567890"):
        return candidate
    try:
        from scripts.satria_notifier import ADMIN_PHONE
        return str(ADMIN_PHONE)
    except Exception:
        return ""


def send_telegram_alert(message: str) -> bool:
    """Kirim alert sekunder via Telegram bila dikonfigurasi."""
    chat_id = os.getenv("MCP_ALERT_TELEGRAM_CHAT", "").strip()
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not chat_id or not bot_token:
        return False
    body = json.dumps({"chat_id": chat_id, "text": message, "parse_mode": "Markdown"}).encode("utf-8")
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{bot_token}/sendMessage",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status == 200
    except Exception as exc:
        print(f"❌ Gagal mengirim Telegram alert: {exc}")
        return False


def dispatch_alert(
    service: str,
    status: str,
    message: str,
    details: Optional[Dict[str, Any]] = None,
    recipient: Optional[str] = None,
    force: bool = False,
    dry_run: bool = False,
) -> bool:
    """Evaluasi policy K1-K7, dedup, dan kirim digest alert."""
    formatted_msg = (
        details.get("custom_whatsapp_text")
        if (details and details.get("custom_whatsapp_text"))
        else format_alert_message(service, status, message, details)
    )
    fingerprint = compute_fingerprint(service, status, details)

    if dry_run:
        print(f"[DRY-RUN] Fingerprint={fingerprint}\n{formatted_msg}")
        return True

    if not force and should_suppress_duplicate(fingerprint):
        print(f"⏭️  SKIPPED_DEDUP: digest {service}/{status} ({fingerprint}) masih dalam masa cooldown.")
        return True

    allowed, reason = check_wa_policy_gates()
    target_phone = _resolve_target_phone(recipient)

    if not allowed:
        if reason == "DEFERRED_WINDOW":
            save_pending_digest(str(formatted_msg), service, status, fingerprint)
            print(f"🌙 DEFERRED_WINDOW: di luar jam kirim WA, disimpan ke {PENDING_ALERT_FILE.name}")
            return True
        print(f"⏭️  {reason}: pengiriman WhatsApp dilewati sesuai kebijakan gateway.")
        return True

    wa_ok = send_whatsapp_via_satria(str(formatted_msg), target_phone)
    tg_ok = send_telegram_alert(str(formatted_msg))
    if wa_ok:
        record_sent_digest(fingerprint, service, status)
        if PENDING_ALERT_FILE.is_file():
            try:
                PENDING_ALERT_FILE.unlink()
            except Exception:
                pass
    return wa_ok or tg_ok


def flush_pending(recipient: Optional[str] = None) -> bool:
    """Kirim 1 digest tertunda apabila saat ini sudah masuk jendela WA_SEND_WINDOW."""
    if not PENDING_ALERT_FILE.is_file():
        return True
    allowed, reason = check_wa_policy_gates()
    if not allowed:
        print(f"⏭️  Pending digest belum dikirim ({reason}).")
        return True
    try:
        data = json.loads(PENDING_ALERT_FILE.read_text(encoding="utf-8"))
        msg = data.get("message", "")
        svc = data.get("service", "mcp-fleet")
        st = data.get("status", "warning")
        fp = data.get("fingerprint", "pending")
    except Exception:
        return False
    target_phone = _resolve_target_phone(recipient)
    if send_whatsapp_via_satria(msg, target_phone):
        record_sent_digest(fp, svc, st)
        PENDING_ALERT_FILE.unlink(missing_ok=True)
        return True
    return False


def main() -> None:
    parser = argparse.ArgumentParser(description="MCP Alert Notification System (K1-K7 Compliant)")
    parser.add_argument("--service", default="mcp-fleet", help="Service atau cakupan digest")
    parser.add_argument(
        "--status",
        default="healthy",
        choices=["down", "critical", "warning", "recovered", "healthy", "healed"],
        help="Status kesehatan",
    )
    parser.add_argument("--message", default="Laporan kesehatan MCP", help="Pesan ringkasan")
    parser.add_argument("--details", help="Detail tambahan dalam JSON string")
    parser.add_argument("--recipient", help="Override nomor tujuan WhatsApp")
    parser.add_argument("--force", action="store_true", help="Abaikan cooldown dedup (tetap patuh HOLD/Window)")
    parser.add_argument("--flush-pending", action="store_true", help="Kirim digest tertunda bila di dalam jam kirim")
    parser.add_argument("--dry-run", action="store_true", help="Tampilkan format pesan tanpa mengirim")
    args = parser.parse_args()

    if args.flush_pending:
        sys.exit(0 if flush_pending(args.recipient) else 1)

    details: Optional[Dict[str, Any]] = None
    if args.details:
        try:
            details = json.loads(args.details)
        except Exception:
            details = None

    ok = dispatch_alert(
        service=args.service,
        status=args.status,
        message=args.message,
        details=details,
        recipient=args.recipient,
        force=args.force,
        dry_run=args.dry_run,
    )
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
