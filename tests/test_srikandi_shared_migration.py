"""Verifikasi migrasi modul SRIKANDI ke paket modular ``shared.browser.srikandi``."""

from __future__ import annotations

import py_compile
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


def test_shared_browser_srikandi_imports_and_paths() -> None:
    """Pastikan impor modul SRIKANDI dan resolusi path storage mengarah ke root repo."""
    from shared.browser.captcha_solver import solve_text_captcha
    from shared.browser.srikandi import (
        SrikandiAccountProfile,
        SrikandiAuthManager,
        SrikandiDbSync,
        SrikandiDownloader,
        SrikandiScraper,
    )
    from shared.browser.srikandi.auth_manager import (
        ACCOUNTS_CONFIG_FILE,
        SESSIONS_DIR,
        srikandi_auth_manager,
    )
    from shared.browser.srikandi.db_sync import SQLITE_FALLBACK_DB, srikandi_db_sync
    from shared.browser.srikandi.downloader import BASE_STORAGE_DOCS, srikandi_downloader
    from shared.browser.srikandi.scraper import srikandi_scraper

    assert callable(solve_text_captcha)
    assert isinstance(srikandi_auth_manager, SrikandiAuthManager)
    assert isinstance(srikandi_scraper, SrikandiScraper)
    assert isinstance(srikandi_downloader, SrikandiDownloader)
    assert isinstance(srikandi_db_sync, SrikandiDbSync)
    assert SrikandiAccountProfile.__name__ == "SrikandiAccountProfile"

    assert SESSIONS_DIR == REPO_ROOT / "storage" / "admin_data" / "srikandi_sessions"
    assert ACCOUNTS_CONFIG_FILE == REPO_ROOT / "storage" / "admin_data" / "srikandi_accounts.json"
    assert BASE_STORAGE_DOCS == REPO_ROOT / "storage" / "documents" / "srikandi"
    assert SQLITE_FALLBACK_DB == REPO_ROOT / "storage" / "admin_data" / "srikandi_korespondensi.db"


def test_srikandi_scripts_compile_and_no_legacy_core_browser_imports() -> None:
    """Pastikan skrip cron & runner valid secara sintaks dan bebas impor core.browser."""
    scripts = [
        REPO_ROOT / "scripts" / "cron" / "scrape_srikandi.py",
        REPO_ROOT / "scripts" / "run_srikandi_pipeline.py",
        REPO_ROOT / "scripts" / "run_srikandi_live.py",
        REPO_ROOT / "scripts" / "batch_download_srikandi_details.py",
        REPO_ROOT / "scripts" / "debug_srikandi_network.py",
        REPO_ROOT / "scripts" / "login_srikandi_otp_waiter.py",
        REPO_ROOT / "scripts" / "login_srikandi_two_phase.py",
    ]
    for script in scripts:
        assert script.is_file(), f"Skrip tidak ditemukan: {script}"
        py_compile.compile(str(script), doraise=True)
        content = script.read_text(encoding="utf-8")
        assert "core.browser" not in content, f"Masih ada impor legacy core.browser di {script}"


def test_db_sync_wal_mode_and_owner_profile_id(tmp_path: Path) -> None:
    """Pastikan SQLite mengaktifkan WAL mode, kolom owner_profile_id, indeks, dan isolasi profil."""
    import sqlite3
    from shared.browser.srikandi.db_sync import SrikandiDbSync

    db_file = tmp_path / "test_srikandi.db"
    syncer = SrikandiDbSync(sqlite_db=db_file)

    conn = sqlite3.connect(str(db_file))
    journal_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
    cols = {r[1] for r in conn.execute("PRAGMA table_info(srikandi_surat);").fetchall()}
    indexes = {r[1] for r in conn.execute("PRAGMA index_list(srikandi_surat);").fetchall()}
    conn.close()

    assert journal_mode.lower() == "wal"
    assert "owner_profile_id" in cols
    assert "idx_srikandi_owner_nomor" in indexes

    res = syncer.sync_records(
        [
            {"nomor_naskah": "001/TEST/2026", "perihal": "Uji A"},
        ],
        profile_id="client_a",
        module="surat_masuk",
    )
    assert res["sqlite_saved"] == 1
    assert "001/TEST/2026" in syncer.get_existing_nomor_naskah_set(profile_id="client_a")
    assert "001/TEST/2026" not in syncer.get_existing_nomor_naskah_set(profile_id="client_b")


def test_auth_manager_fernet_encryption_and_ttl_purge(tmp_path: Path) -> None:
    """Pastikan password terenkripsi Fernet di disk dan sesi ephemeral kedaluwarsa terhapus."""
    from datetime import datetime, timedelta, timezone
    from shared.browser.srikandi.auth_manager import SrikandiAccountProfile, SrikandiAuthManager

    mgr = SrikandiAuthManager(
        sessions_dir=tmp_path / "sessions",
        accounts_file=tmp_path / "srikandi_accounts.json",
    )
    prof = SrikandiAccountProfile(
        profile_id="client_demo",
        label="Demo",
        username="asn.demo",
        password="RahasiaSuper123!",
        ttl_hours=2,
    )
    assert mgr.save_profile(prof) is True

    raw_json = (tmp_path / "srikandi_accounts.json").read_text(encoding="utf-8")
    assert "RahasiaSuper123!" not in raw_json
    assert "enc:fernet:" in raw_json

    loaded = mgr.get_profile("client_demo")
    assert loaded is not None
    assert loaded.password == "RahasiaSuper123!"
    assert loaded.expires_at is not None

    masked = mgr.list_profiles(mask_secret=True)
    assert any(p["profile_id"] == "client_demo" and p["password"] == "******" for p in masked)

    # Buat sesi ephemeral yang sudah kedaluwarsa dan uji purge
    expired_prof = SrikandiAccountProfile(
        profile_id="client_exp",
        label="Expired",
        username="asn.exp",
        password="secret",
        expires_at=(datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(),
    )
    assert mgr.save_profile(expired_prof) is True
    exp_sess = mgr.get_session_file("client_exp")
    exp_sess.write_text("{}", encoding="utf-8")

    purge_res = mgr.purge_expired_sessions()
    assert "client_exp" in purge_res["purged_profiles"]
    assert not exp_sess.exists()
    assert mgr.get_profile("client_demo") is not None


def test_scraper_api_list_payload_parser() -> None:
    """Pastikan parser intersepsi API daftar naskah menormalisasi dan menduplikasi baris."""
    from shared.browser.srikandi.scraper import SrikandiScraper

    scraper = SrikandiScraper()
    rows = scraper._parse_api_list_payload(
        [
            {
                "data": [
                    {
                        "nomor_surat": "100.1/01/BANGDA",
                        "perihal": "Undangan Rapat",
                        "asal_surat": "Sekretariat",
                        "tanggal_surat": "2026-12-14",
                    },
                    {
                        "nomor_surat": "100.1/01/BANGDA",
                        "perihal": "Undangan Rapat",
                    },
                ]
            }
        ],
        module="surat_masuk",
        profile_id="client_demo",
    )
    assert len(rows) == 1
    assert rows[0]["nomor_naskah"] == "100.1/01/BANGDA"
    assert rows[0]["owner_profile_id"] == "client_demo"


def test_ula_srikandi_register_profile_validation() -> None:
    """Pastikan tool MCP srikandi_register_profile menolak profile_id tidak valid."""
    import asyncio
    from servers.ula.tools.srikandi_tools import SrikandiRegisterProfileTool

    tool = SrikandiRegisterProfileTool()
    res = asyncio.run(tool.execute(profile_id="../escape", username="u", password="p"))
    assert res.success is False
    assert "profile_id" in (res.error or "")


def test_openrouter_vlm_captcha_fallback(tmp_path: Path, monkeypatch) -> None:
    """Pastikan fallback CAPTCHA menggunakan OpenRouter Gemini 3.0 dan bebas RunPod."""
    import asyncio
    import httpx
    from shared.browser.srikandi.auth_manager import SrikandiAuthManager

    captured: dict = {}

    class _FakeResp:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"choices": [{"message": {"content": "AB12\n"}}]}

    class _FakeAsyncClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args) -> None:
            return None

        async def post(self, url: str, headers=None, json=None):
            captured["url"] = url
            captured["json"] = json
            return _FakeResp()

    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test-dummy")
    monkeypatch.setenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
    monkeypatch.setattr(httpx, "AsyncClient", _FakeAsyncClient)

    mgr = SrikandiAuthManager(
        sessions_dir=tmp_path / "sessions",
        accounts_file=tmp_path / "srikandi_accounts.json",
    )
    solved = asyncio.run(mgr._solve_captcha_openrouter_vlm("ZmFrZV9iNjQ="))
    assert solved == "AB12"
    assert captured["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert captured["json"]["model"] == "google/gemini-3-flash-preview"
