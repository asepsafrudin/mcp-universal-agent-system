"""Unit & integration test untuk Anti-AI Slop Quality Gate pada Orchestrator executor."""
from __future__ import annotations

from unittest.mock import patch

from servers.orchestrator import executor


def test_quality_gate_mengecualikan_server_infrastruktur() -> None:
    for infra in ("core", "document", "memory", "knowledge"):
        report = executor.evaluate_step_quality(
            infra,
            "read_file",
            {"content": "Sebagai model bahasa, tentu berikut adalah teks mentah."},
        )
        assert report["checked"] is False
        assert report["passed"] is True
        assert "dikecualikan" in report["skipped_reason"]


def test_execute_step_quality_gate_advisory_tidak_memblokir() -> None:
    with (
        patch.object(executor.client, "is_idempotent", return_value=True),
        patch.object(
            executor.client,
            "call_tool",
            return_value={
                "ok": True,
                "data": {
                    "draft": "Di era digital yang terus berkembang, langkah ini sesuai peraturan yang berlaku."
                },
            },
        ),
    ):
        res = executor.execute_step(
            {
                "id": "step-advisory",
                "server": "office",
                "tool": "preview_nota_dinas_markdown",
                "payload": {},
                "quality_gate": {"enforce": False, "min_score": 80},
            }
        )

    assert res["ok"] is True
    assert res["quality_gate"]["checked"] is True
    assert res["quality_gate"]["passed"] is False
    assert res["quality_gate"]["quality_score"] < 80


def test_execute_step_quality_gate_enforce_gagal_eksplisit() -> None:
    with (
        patch.object(executor.client, "is_idempotent", return_value=True),
        patch.object(
            executor.client,
            "call_tool",
            return_value={
                "ok": True,
                "data": {
                    "text": "Tentu, berikut adalah laporan Anda. Sebagai model bahasa, semoga informasi ini bermanfaat."
                },
            },
        ),
    ):
        res = executor.execute_step(
            {
                "id": "step-enforce",
                "server": "office",
                "tool": "compose_naskah_dinas_skeleton",
                "payload": {},
                "quality_gate": {"enforce": True, "min_score": 70},
            }
        )

    assert res["ok"] is False
    assert res["error_code"] == "QUALITY_GATE_FAILED"
    assert "anti-slop quality gate" in res["error"]
    assert res["quality_gate"]["passed"] is False
    assert "data" in res


def test_execute_step_quality_gate_enforce_lolos_naskah_baku() -> None:
    with (
        patch.object(executor.client, "is_idempotent", return_value=True),
        patch.object(
            executor.client,
            "call_tool",
            return_value={
                "ok": True,
                "data": {
                    "markdown": (
                        "Berdasarkan Pasal 12 Peraturan Pemerintah Nomor 12 Tahun 2017, "
                        "pemantauan posko terpadu dilaksanakan di 38 provinsi."
                    )
                },
            },
        ),
    ):
        res = executor.execute_step(
            {
                "id": "step-pass",
                "server": "office",
                "tool": "preview_nota_dinas_markdown",
                "payload": {},
                "quality_gate": {"enforce": True, "min_score": 70},
            }
        )

    assert res["ok"] is True
    assert res["quality_gate"]["checked"] is True
    assert res["quality_gate"]["passed"] is True
    assert res["quality_gate"]["quality_score"] == 100
