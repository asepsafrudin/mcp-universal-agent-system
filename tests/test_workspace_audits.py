"""Tes audit operasional health check: higiene workspace, port registry, cron registry.

Konteks (2026-12-08, P2 pasca-merge PR #2): `mcp_health_check.sh` menandai 3 kegagalan
yang semuanya **false positive**, bukan pelanggaran nyata:

1. `CLAIMED_BY_AGENT.md` sudah `RELEASED` tetapi tetap dinilai *stale* karena audit
   hanya melihat mtime.
2. Port 50238 milik `vscode-server` dianggap port tak terdaftar, padahal port sesi
   editor bersifat ephemeral (tidak bisa dialokasikan di `config/port-registry.json`).
3. Dua cron `workspace/ghs-keuangan` sudah terdaftar, tetapi `command` di registry
   memakai path absolut sementara crontab memakai `cd … && python scripts/ops/…`,
   sehingga pencocokan string gagal.

Tes ini mengunci perilaku yang benar agar regresi berikutnya langsung tertangkap.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import cron_registry_audit  # noqa: E402
import port_registry_audit  # noqa: E402
import workspace_hygiene_audit as hygiene  # noqa: E402

STALE_SECONDS = 86400 * 10  # jauh melewati grace period 3 hari


def _write_claim(tmp_path: Path, content: str) -> Path:
    claim = tmp_path / "CLAIMED_BY_AGENT.md"
    claim.write_text(content, encoding="utf-8")
    old = time.time() - STALE_SECONDS
    os.utime(claim, (old, old))
    return claim


# ── 1. Higiene: klaim RELEASED bukan stale ──────────────────────────────
def test_claim_released_marker_detected():
    assert hygiene.claim_is_released("**Status**: ✅ RELEASED (ditutup)")
    assert hygiene.claim_is_released("Catatan penutupan: klaim DITUTUP")
    assert not hygiene.claim_is_released("**Status**: ACTIVE")


def test_released_claim_with_old_mtime_is_not_flagged(tmp_path, monkeypatch):
    monkeypatch.setattr(hygiene, "ROOT", tmp_path)
    _write_claim(tmp_path, "**Status**: ✅ RELEASED (ditutup) 2026-11-25\n")
    assert hygiene.audit_task_claim() == []


def test_active_claim_with_old_mtime_is_flagged(tmp_path, monkeypatch):
    monkeypatch.setattr(hygiene, "ROOT", tmp_path)
    _write_claim(tmp_path, "**Status**: ACTIVE sejak lama\n")
    issues = hygiene.audit_task_claim()
    assert len(issues) == 1
    assert "stale" in issues[0]


def test_missing_claim_is_flagged(tmp_path, monkeypatch):
    monkeypatch.setattr(hygiene, "ROOT", tmp_path)
    issues = hygiene.audit_task_claim()
    assert len(issues) == 1
    assert "TIDAK DITEMUKAN" in issues[0]


def test_repository_claim_passes_audit():
    """Berkas klaim nyata di repo (status RELEASED) tidak boleh memicu temuan."""
    assert hygiene.audit_task_claim() == []


# ── 2. Port: sesi editor/IDE ephemeral diabaikan ────────────────────────
def test_ephemeral_editor_port_by_comm():
    assert port_registry_audit.is_ephemeral_editor_port(
        {"comm": "vscode-server", "cmd": "/home/aseps/.vscode-server/bin/x --port 50238"}
    )


def test_ephemeral_editor_port_by_cmd_marker():
    # comm bisa generik ("MainThread" pada proses extension host)
    assert port_registry_audit.is_ephemeral_editor_port(
        {"comm": "MainThread", "cmd": "/home/aseps/.vscode-server/node ..."}
    )


def test_mcp_and_bot_ports_are_not_ephemeral():
    assert not port_registry_audit.is_ephemeral_editor_port(
        {"comm": "python", "cmd": "/home/aseps/MCP/servers/memory/main.py"}
    )
    assert not port_registry_audit.is_ephemeral_editor_port(
        {"comm": "node", "cmd": "node /home/aseps/MCP/services/whatsapp-bot-ai/index.js"}
    )
    assert not port_registry_audit.is_ephemeral_editor_port({"comm": "-", "cmd": "-"})


def test_registry_has_no_vscode_port_allocation():
    """Port sesi editor tidak boleh 'didaftarkan' di registry (nilainya berganti)."""
    data = json.loads((REPO_ROOT / "config" / "port-registry.json").read_text(encoding="utf-8"))
    ports = {item["port"] for item in data["allocations"]}
    assert 50238 not in ports


# ── 3. Cron: registry harus mencocokkan baris crontab nyata ─────────────
CRONTAB_ACK = (
    "*/15 * * * * cd /home/aseps/MCP/workspace/ghs-keuangan && "
    "/home/aseps/MCP/.venv/bin/python scripts/ops/wa_ack_reconcile.py --apply "
    ">> /home/aseps/MCP/logs/wa_ack_reconcile.log 2>&1"
)
CRONTAB_CAMPAIGN = (
    "*/5 * * * * cd /home/aseps/MCP/workspace/ghs-keuangan && "
    "/home/aseps/MCP/.venv/bin/python scripts/ops/wa_campaign_worker.py --apply "
    ">> /home/aseps/MCP/logs/wa_campaign_worker.log 2>&1"
)


def _registry_jobs():
    data = json.loads((REPO_ROOT / "config" / "cron-registry.json").read_text(encoding="utf-8"))
    return data["cron_jobs"]


def test_registry_entries_match_real_crontab_lines():
    registry = _registry_jobs()
    assert len(registry) >= 2, "registry cron tidak boleh kosong"
    ack = next(j for j in registry if "wa_ack_reconcile.py" in j["command"])
    campaign = next(j for j in registry if "wa_campaign_worker.py" in j["command"])
    assert cron_registry_audit.match_job(CRONTAB_ACK, ack)
    assert cron_registry_audit.match_job(CRONTAB_CAMPAIGN, campaign)


def test_registry_entry_with_wrong_schedule_does_not_match():
    ack = next(j for j in _registry_jobs() if "wa_ack_reconcile.py" in j["command"])
    assert not cron_registry_audit.match_job(CRONTAB_CAMPAIGN, ack)


def test_registry_entries_have_required_keys():
    required = {"schedule", "command", "cwd", "log_path", "description"}
    for job in _registry_jobs():
        assert required <= set(job), f"entri cron tidak lengkap: {job.get('command')}"
        assert job["schedule"].count(" ") == 4, f"jadwal bukan 5-field: {job['schedule']}"
