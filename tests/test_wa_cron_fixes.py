"""Uji regresi perbaikan cron WhatsApp: policy notification, maintenance log, dan audit."""

from __future__ import annotations

import logging
import sys
import types
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]


def test_satria_notifier_default_message_type_notification(monkeypatch):
    from scripts import satria_notifier

    captured: list[dict] = []

    class _DummyClient:
        async def send_message(self, user_id: str, message: str, message_type: str = "service"):
            captured.append(
                {
                    "user_id": user_id,
                    "message": message,
                    "message_type": message_type,
                }
            )
            return {"success": True}

        async def close(self):
            return None

    fake_mod = types.ModuleType("whatsapp_client")
    fake_mod.SatriaWhatsAppClient = _DummyClient
    monkeypatch.setitem(sys.modules, "whatsapp_client", fake_mod)

    ok = satria_notifier.send_satria_message("Uji notifikasi cron", recipient_jid="628111@s.whatsapp.net")
    assert ok is True
    assert captured == [
        {
            "user_id": "628111@s.whatsapp.net",
            "message": "Uji notifikasi cron",
            "message_type": "notification",
        }
    ]


def test_verify_wa_notification_policy_audit_aux_wa_cron(tmp_path, monkeypatch):
    from scripts.ops import verify_wa_notification_policy as policy

    monkeypatch.setattr(policy, "LOG_DIR", tmp_path)
    (tmp_path / "cron_polling_mingguan.log").write_text(
        "[2027-01-01 07:30:01] [WARNING] NO_POLL_ACTIVE pada polling mingguan\n"
        "[2027-01-01 07:30:02] [INFO] selesai cek\n",
        encoding="utf-8",
    )
    (tmp_path / "cron_ucapan_ulang_tahun.log").write_text(
        "2027-01-01 06:00:01 INFO Ucapan ulang tahun berhasil terkirim ke 2 warga\n",
        encoding="utf-8",
    )

    warn_res = policy.audit_aux_wa_cron("cron_polling_mingguan", "2027-01-01")
    assert warn_res["status"] == "WARN"
    assert warn_res["matched_lines"] == 2
    assert warn_res["issue_markers"] == 1

    ok_res = policy.audit_aux_wa_cron("cron_ucapan_ulang_tahun", "2027-01-01")
    assert ok_res["status"] == "OK"
    assert ok_res["sent_markers"] == 1
    assert ok_res["issue_markers"] == 0

    none_res = policy.audit_aux_wa_cron("storage_maintenance", "2027-01-01")
    assert none_res["status"] == "NO_ACTIVITY"


def test_storage_maintenance_logs_false_wa_send(tmp_path, monkeypatch, caplog):
    from scripts import satria_notifier
    from scripts.ops import storage_maintenance_bimonthly as smb

    monkeypatch.setattr(smb, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(smb, "REPORTS", tmp_path / "storage" / "reports")
    monkeypatch.setattr(smb, "prune_backups", lambda *a, **kw: (0, "ok", ""))
    monkeypatch.setattr(smb, "clean_installers", lambda *a, **kw: ([], 0))
    monkeypatch.setattr(satria_notifier, "send_satria_message", lambda *a, **kw: False)
    monkeypatch.setattr(sys, "argv", ["storage_maintenance_bimonthly.py"])

    with caplog.at_level(logging.WARNING):
        rc = smb.main()

    assert rc == 0
    assert any("send_satria_message=False" in rec.getMessage() for rec in caplog.records)


def _install_fake_wa_client(monkeypatch, success: bool) -> None:
    class _Client:
        async def send_message(self, user_id: str, message: str, message_type: str = "service"):
            return {"success": success}

        async def close(self):
            return None

    fake_mod = types.ModuleType("whatsapp_client")
    fake_mod.SatriaWhatsAppClient = _Client
    monkeypatch.setitem(sys.modules, "whatsapp_client", fake_mod)


def test_send_satria_message_in_running_loop_reports_real_failure(monkeypatch):
    """Regresi audit #2: di dalam event loop aktif, kegagalan kirim tidak boleh dilaporkan True."""
    import asyncio

    from scripts import satria_notifier

    _install_fake_wa_client(monkeypatch, success=False)

    async def _caller() -> bool:
        return satria_notifier.send_satria_message("uji", recipient_jid="jid-uji")

    assert asyncio.run(_caller()) is False


def test_send_satria_message_in_running_loop_reports_success(monkeypatch):
    import asyncio

    from scripts import satria_notifier

    _install_fake_wa_client(monkeypatch, success=True)

    async def _caller() -> bool:
        return satria_notifier.send_satria_message("uji", recipient_jid="jid-uji")

    assert asyncio.run(_caller()) is True
