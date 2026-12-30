"""Regresi cakupan path MCP Office per peran/unit (TASK-336 WP1).

Menguji kontrak baru tanpa menyentuh layanan atau data nyata:

- unit sendiri lolos, unit lain ditolak saat ``enforce`` aktif,
- ``always_denied`` selalu ditolak walau mode log-only,
- traversal, symlink, path relatif, dan prefix mirip ditolak,
- mode log-only mencatat ``office_path_scope_would_deny`` tanpa PII,
- rollback env dan fail-safe peta unit kosong.
"""
from __future__ import annotations

from pathlib import Path

import json
import logging
import pathlib

import pytest

from servers.office import path_scope
from servers.office.tools import path_guard

# Root repo diturunkan dari lokasi berkas agar tes portabel
# (CI memakai /home/runner/work/...). TASK-347 Fase E.
_REPO = str(Path(__file__).resolve().parents[2])

ROOT = pathlib.Path(__file__).resolve().parents[2]
REPO_CONFIG = ROOT / "config" / "office-path-scope.json"

MINIMUM_DENIED = (
    _REPO + "/config/env",
    _REPO + "/storage/backups",
    _REPO + "/.git",
    "/root",
    "/etc",
)


def _write_config(path: pathlib.Path, payload: dict) -> pathlib.Path:
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _ctx(unit: str = "SUPD_II", role: str = "STAF_UNIT") -> path_scope.CallerContext:
    return path_scope.CallerContext(
        unit_code=unit, functional_role=role, email_hash="hash-uji"
    )


@pytest.fixture(autouse=True)
def _reset_scope_cache():
    path_scope.clear_cache()
    yield
    path_scope.clear_cache()


@pytest.fixture
def peta(tmp_path, monkeypatch):
    """Peta unit sementara di bawah /tmp (masih di dalam prefix global)."""
    base = tmp_path / "units"
    unit_a = base / "supd2"
    unit_b = base / "supd3"
    shared = tmp_path / "shared"
    rahasia = tmp_path / "rahasia"
    for directory in (unit_a, unit_b, shared, rahasia):
        directory.mkdir(parents=True)
    config = {
        "version": 1,
        "enforce": True,
        "shared_prefixes": [str(shared)],
        "always_denied": [str(rahasia)],
        "roles": {
            "STAF_UNIT": "unit:{unit_code}",
            "PIMPINAN_UNIT": "unit:*",
            "LOKET_ULA": "unit:*",
            "SUPERADMIN": "*",
        },
        "units": {"SUPD_II": [str(unit_a)], "SUPD_III": [str(unit_b)]},
    }
    config_path = _write_config(tmp_path / "office-path-scope.json", config)
    monkeypatch.setattr(path_scope, "CONFIG_PATH", config_path)
    monkeypatch.delenv(path_scope.ENFORCE_ENV_VAR, raising=False)
    path_scope.clear_cache()
    yield {
        "unit_a": unit_a,
        "unit_b": unit_b,
        "shared": shared,
        "rahasia": rahasia,
        "config": config,
    }


@pytest.fixture
def log_only(tmp_path, monkeypatch):
    """Kondisi repo hari ini: log-only tanpa peta unit."""
    base = tmp_path / "log-only"
    unit_a = base / "supd2"
    unit_b = base / "supd3"
    unit_a.mkdir(parents=True)
    unit_b.mkdir(parents=True)
    config_path = _write_config(
        tmp_path / "log-only.json",
        {
            "version": 1,
            "enforce": False,
            "shared_prefixes": [],
            "always_denied": [],
            "roles": {},
            "units": {},
        },
    )
    monkeypatch.setattr(path_scope, "CONFIG_PATH", config_path)
    monkeypatch.delenv(path_scope.ENFORCE_ENV_VAR, raising=False)
    path_scope.clear_cache()
    yield {"unit_a": unit_a, "unit_b": unit_b}


# --- T336-2: unit sendiri tetap berfungsi -----------------------------------
def test_unit_sendiri_lolos(peta) -> None:
    allowed, reason = path_scope.check(str(peta["unit_a"] / "surat.docx"), _ctx())
    assert (allowed, reason) == (True, "in_scope")


def test_shared_prefix_lolos_untuk_semua_unit(peta) -> None:
    target = peta["shared"] / "template.docx"
    allowed, reason = path_scope.check(str(target), _ctx(unit="SUPD_III"))
    assert (allowed, reason) == (True, "in_scope")


# --- T336-1: lintas unit ditolak -------------------------------------------
def test_lintas_unit_ditolak_saat_enforce(peta) -> None:
    allowed, reason = path_scope.check(str(peta["unit_b"] / "dokumen.docx"), _ctx())
    assert allowed is False
    assert reason == "outside_unit_scope"


def test_pimpinan_unit_boleh_lintas_unit(peta) -> None:
    target = peta["unit_b"] / "dokumen.docx"
    allowed, _ = path_scope.check(str(target), _ctx(role="PIMPINAN_UNIT"))
    assert allowed is True


def test_superadmin_global_tetap_tunduk_always_denied(peta) -> None:
    assert path_scope.check(
        _REPO + "/workspace/setditjen/x.docx", _ctx(role="SUPERADMIN")
    )[0] is True
    allowed, reason = path_scope.check(
        _REPO + "/config/env/.env.core", _ctx(role="SUPERADMIN")
    )
    assert (allowed, reason) == (False, "always_denied")


# --- T336-3: rahasia selalu 403 -------------------------------------------
@pytest.mark.parametrize(
    "rahasia",
    [
        _REPO + "/config/env/.env.core",
        _REPO + "/storage/backups/db.dump",
        _REPO + "/.git/config",
        "/root/.bashrc",
        "/etc/passwd",
    ],
)
def test_rahasia_selalu_ditolak_walau_log_only(log_only, rahasia) -> None:
    caller = _ctx(unit="EXTERNAL", role="PUBLIC_RETAIL")
    allowed, reason = path_scope.check(rahasia, caller)
    assert allowed is False
    assert reason == "always_denied"


def test_always_denied_tidak_bisa_dilonggarkan_konfigurasi(peta) -> None:
    target = peta["rahasia"] / "dump.sql"
    allowed, reason = path_scope.check(str(target), _ctx())
    assert (allowed, reason) == (False, "always_denied")


# --- T336-4: traversal & symlink ------------------------------------------
def test_traversal_titik_titik_ditolak(peta) -> None:
    jebakan = peta["unit_a"] / ".." / "supd3" / "dokumen.docx"
    allowed, reason = path_scope.check(str(jebakan), _ctx())
    assert (allowed, reason) == (False, "outside_unit_scope")


def test_symlink_keluar_prefix_ditolak(peta) -> None:
    target = peta["unit_b"] / "rahasia-b.docx"
    target.write_text("x", encoding="utf-8")
    tautan = peta["unit_a"] / "tautan.docx"
    tautan.symlink_to(target)
    allowed, reason = path_scope.check(str(tautan), _ctx())
    assert (allowed, reason) == (False, "outside_unit_scope")


def test_path_relatif_ditolak(peta) -> None:
    allowed, reason = path_scope.check("unit_a/dokumen.docx", _ctx())
    assert (allowed, reason) == (False, "relative_path")


def test_prefix_mirip_unit_tidak_lolos(peta) -> None:
    mirip = peta["unit_a"].parent / "supd2-evil"
    mirip.mkdir()
    allowed, reason = path_scope.check(str(mirip / "dokumen.docx"), _ctx())
    assert (allowed, reason) == (False, "outside_unit_scope")


def test_prefix_repo_mirip_ditolak() -> None:
    allowed, reason = path_scope.check(_REPO + "-evil/dokumen.docx", _ctx())
    assert (allowed, reason) == (False, "outside_allowed_prefixes")


# --- mode log-only & rollback ---------------------------------------------
def test_log_only_mengizinkan_dan_mencatat_tanpa_path_penuh(log_only, caplog) -> None:
    target = log_only["unit_b"] / "dokumen.docx"
    with caplog.at_level(logging.WARNING, logger=path_scope.__name__):
        allowed, reason = path_scope.check(str(target), _ctx())
    assert (allowed, reason) == (True, "would_deny")
    assert "office_path_scope_would_deny" in caplog.text
    assert "path=dokumen.docx" in caplog.text
    assert str(log_only["unit_b"]) not in caplog.text


def test_rollback_env_mengembalikan_log_only(peta, monkeypatch) -> None:
    monkeypatch.setenv(path_scope.ENFORCE_ENV_VAR, "0")
    target = peta["unit_b"] / "dokumen.docx"
    allowed, reason = path_scope.check(str(target), _ctx())
    assert (allowed, reason) == (True, "would_deny")


def test_enforce_diabaikan_bila_peta_unit_kosong(log_only, caplog) -> None:
    config_path = pathlib.Path(path_scope.CONFIG_PATH)
    payload = json.loads(config_path.read_text(encoding="utf-8"))
    payload["enforce"] = True
    _write_config(config_path, payload)
    path_scope.clear_cache()
    with caplog.at_level(logging.WARNING, logger=path_scope.__name__):
        allowed, reason = path_scope.check(str(log_only["unit_b"] / "x.docx"), _ctx())
    assert (allowed, reason) == (True, "would_deny")
    assert "office_path_scope_enforce_ignored" in caplog.text


def test_tanpa_konteks_perilaku_legacy(peta) -> None:
    assert path_scope.check(str(peta["unit_b"] / "dokumen.docx"))[0] is True
    assert path_scope.check("/etc/passwd") == (False, "always_denied")


# --- integrasi path_guard --------------------------------------------------
def test_path_guard_memakai_konteks_dan_mereset(peta) -> None:
    with path_scope.caller_context(_ctx()):
        assert path_guard.is_safe_path(str(peta["unit_a"] / "surat.docx")) is True
        assert path_guard.is_safe_path(str(peta["unit_b"] / "surat.docx")) is False
    assert path_scope.current_caller() is None


def test_path_guard_menolak_rahasia_tanpa_konteks() -> None:
    assert path_guard.is_safe_path(_REPO + "/config/env/.env.core") is False
    assert path_guard.is_safe_path("relative.docx") is False


def test_from_profile_menyimpan_hash_bukan_email() -> None:
    class _Profil:
        unit_code = "SUPD_II"
        functional_role = type("R", (), {"value": "STAF_UNIT"})()
        email = "Staf@Example.com"

    ctx = path_scope.CallerContext.from_profile(_Profil())
    assert (ctx.unit_code, ctx.functional_role) == ("SUPD_II", "STAF_UNIT")
    assert ctx.email_hash == path_scope.hash_email("staf@example.com")
    assert "example.com" not in ctx.email_hash


# --- konfigurasi repo & fallback -----------------------------------------
def test_berkas_konfigurasi_repo_masih_log_only() -> None:
    raw = json.loads(REPO_CONFIG.read_text(encoding="utf-8"))
    assert raw["enforce"] is False
    assert set(raw["shared_prefixes"]) >= {"docs", "storage/naskah_dinas_output", "storage/templates"}
    assert {"PUU", "SETDITJEN", "SUPD_II", "SUPD_III"} <= set(raw["units"])
    # TASK-349 Fase C: entri relatif pada config di-resolve terhadap root repo,
    # sehingga berkas ini portabel (tidak menyimpan /home/aseps/MCP).
    resolved = {
        str(prefix) if pathlib.Path(prefix).is_absolute() else str(ROOT / prefix)
        for prefix in raw["always_denied"]
    }
    for prefix in MINIMUM_DENIED:
        assert prefix in resolved, f"{prefix} tidak ada di always_denied (resolved)"


def test_konfigurasi_rusak_jatuh_ke_fallback_aman(tmp_path, monkeypatch) -> None:
    rusak = tmp_path / "rusak.json"
    rusak.write_text("{bukan json", encoding="utf-8")
    monkeypatch.setattr(path_scope, "CONFIG_PATH", rusak)
    path_scope.clear_cache()
    config = path_scope.load_config()
    assert config["enforce"] is False
    assert _REPO + "/config/env" in config["always_denied"]


def test_konfigurasi_hilang_jatuh_ke_fallback(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(path_scope, "CONFIG_PATH", tmp_path / "tidak-ada.json")
    path_scope.clear_cache()
    config = path_scope.load_config()
    assert config["source"] == "fallback"
    assert config["enforce"] is False
    assert path_scope.check(_REPO + "/config/env/.env.core")[0] is False

