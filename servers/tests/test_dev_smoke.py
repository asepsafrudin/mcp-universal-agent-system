"""Tes skrip smoke developer (Fase 5 / F5.2).

Skrip smoke harus: membaca manifest sebagai sumber tunggal, memilih server yang
diminta, menyusun ringkasan yang jujur (GAGAL menular ke exit code), dan tetap
dapat dipakai tanpa kredensial. Tes di sini menguji perencanaan/ringkasan agar
cepat; eksekusi transport sudah dicakup matriks kontrak F5.1.
"""
from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "scripts" / "ops" / "dev_smoke.py"


def _smoke():
    from scripts.ops import dev_smoke

    return dev_smoke


def test_manifest_dimuat_sebagai_sumber_tunggal():
    smoke = _smoke()

    manifest = smoke.load_manifest(ROOT)

    assert len(manifest["servers"]) == 11
    for spec in manifest["servers"]:
        assert spec["id"] and spec["module"] and int(spec["expected_tools"]) > 0


def test_plan_default_mencakup_semua_server():
    smoke = _smoke()

    plan = smoke.build_plan(smoke.load_manifest(ROOT))

    assert len(plan) == 11
    assert {item["id"] for item in plan} >= {"core", "memory", "office"}


def test_plan_menghormati_pilihan_server():
    smoke = _smoke()

    plan = smoke.build_plan(smoke.load_manifest(ROOT), servers=["memory"])

    assert [item["id"] for item in plan] == ["memory"]


def test_plan_menolak_server_tidak_dikenal():
    smoke = _smoke()

    with pytest.raises(ValueError, match="tidak dikenal"):
        smoke.build_plan(smoke.load_manifest(ROOT), servers=["tidak-ada"])


def test_profil_cepat_hanya_core_dan_memory():
    smoke = _smoke()

    plan = smoke.build_plan(smoke.load_manifest(ROOT), quick=True)

    assert {item["id"] for item in plan} == {"core", "memory"}


def test_ringkasan_menandai_kegagalan():
    smoke = _smoke()
    hasil = [
        {"id": "core", "stdio": {"ok": True}, "http": {"ok": True}},
        {"id": "memory", "stdio": {"ok": False, "reason": "tools 0 != 12"}, "http": {"ok": True}},
    ]

    teks = smoke.render_summary(hasil)

    assert "core" in teks and "memory" in teks
    assert "GAGAL" in teks
    assert smoke.exit_code(hasil) == 1


def test_ringkasan_sukses_semua_lulus():
    smoke = _smoke()
    hasil = [{"id": "core", "stdio": {"ok": True}, "http": {"ok": True}}]

    assert smoke.exit_code(hasil) == 0


def test_json_ringkasan_stabil():
    smoke = _smoke()
    hasil = [{"id": "core", "stdio": {"ok": True}, "http": {"ok": True}}]

    payload = smoke.summary_payload(hasil)

    assert payload["ok"] is True
    assert payload["servers"][0]["id"] == "core"
    assert payload["total"] == 1
