"""Unit test untuk CLI remote pencarian medsos (`scripts/ops/medsos_search_cli.py`)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.ops.medsos_search_cli import (
    CDPClient,
    ChromeTab,
    MedsosItem,
    _save_results,
    _select_tab,
    build_search_url,
    deduplicate_items,
    derive_ig_query,
    detect_platform,
    load_catalog_targets,
    score_ig_candidate,
)


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://x.com/home", "x"),
        ("https://mobile.twitter.com/explore", "x"),
        ("https://www.tiktok.com/explore?lang=id-ID", "tiktok"),
        ("https://www.instagram.com/", "instagram"),
        ("https://cakra.kemendagri.go.id/cascading", None),
        ("", None),
    ],
)
def test_detect_platform(url: str, expected: str | None) -> None:
    assert detect_platform(url) == expected


def test_build_search_url() -> None:
    assert build_search_url("x", "pemda otonomi") == "https://x.com/search?q=pemda+otonomi&src=typed_query"
    assert (
        build_search_url("x", "pemda", sort="latest")
        == "https://x.com/search?q=pemda&src=typed_query&f=live"
    )
    assert build_search_url("tiktok", "kemendagri") == "https://www.tiktok.com/search?q=kemendagri"
    assert (
        build_search_url("instagram", "desa")
        == "https://www.instagram.com/explore/search/keyword/?q=desa"
    )
    with pytest.raises(ValueError, match="tidak didukung"):
        build_search_url("threads", "uji")


def test_deduplicate_items_and_limit() -> None:
    items = [
        MedsosItem("x", "A", "@a", "Post 1", "https://x.com/a/1", "", {}),
        MedsosItem("x", "A", "@a", "Post 1 dup", "https://x.com/a/1", "", {}),
        MedsosItem("x", "B", "@b", "Post 2", "https://x.com/b/2", "", {}),
        MedsosItem("x", "C", "@c", "Post 3", "https://x.com/c/3", "", {}),
    ]
    result = deduplicate_items(items, limit=2)
    assert len(result) == 2
    assert [r.url for r in result] == ["https://x.com/a/1", "https://x.com/b/2"]


def test_select_tab() -> None:
    tabs = [
        ChromeTab("1111aaaa", "TikTok", "https://www.tiktok.com/", "ws://1", "page", "tiktok"),
        ChromeTab("2222bbbb", "X", "https://x.com/home", "ws://2", "page", "x"),
    ]
    assert _select_tab(tabs, platform="x") == tabs[1]
    assert _select_tab(tabs, tab_id="1111") == tabs[0]
    assert _select_tab(tabs, tab_id="9999") is None
    assert _select_tab(tabs) == tabs[0]


def test_save_results(tmp_path: Path) -> None:
    out_file = tmp_path / "hasil.json"
    items = [MedsosItem("x", "User", "@u", "Halo", "https://x.com/u/1", "2026-12-31", {"like": "5"})]
    saved = _save_results(items, "x_halo", str(out_file))
    assert saved == out_file
    data = json.loads(out_file.read_text(encoding="utf-8"))
    assert data["total"] == 1
    assert data["items"][0]["handle"] == "@u"


@pytest.mark.asyncio
async def test_cdp_client_list_tabs(monkeypatch: pytest.MonkeyPatch) -> None:
    sample_payload = [
        {
            "id": "abc",
            "title": "Beranda / X",
            "url": "https://x.com/home",
            "webSocketDebuggerUrl": "ws://127.0.0.1:9333/devtools/page/abc",
            "type": "page",
        },
        {
            "id": "sw",
            "title": "Service Worker",
            "url": "https://x.com/sw.js",
            "type": "service_worker",
        },
    ]

    class FakeResp:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> list[dict[str, str]]:
            return sample_payload

    class FakeAsyncClient:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        async def __aenter__(self) -> FakeAsyncClient:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def get(self, url: str) -> FakeResp:
            assert url == "http://127.0.0.1:9333/json/list"
            return FakeResp()

    monkeypatch.setattr("scripts.ops.medsos_search_cli.httpx.AsyncClient", FakeAsyncClient)
    client = CDPClient("http://127.0.0.1:9333/")
    tabs = await client.list_tabs()
    assert len(tabs) == 1
    assert tabs[0].platform == "x"
    assert tabs[0].tab_id == "abc"


def test_derive_ig_query() -> None:
    assert derive_ig_query({"domain": "kemendagri.go.id"}) == "kemendagri"
    assert derive_ig_query({"domain": "bi.go.id"}) == "bank indonesia"
    assert derive_ig_query({"domain": "bps.go.id"}) == "badan pusat statistik"
    assert derive_ig_query({"domain": "dephub.go.id"}) == "kementerian perhubungan"
    assert derive_ig_query({"domain": "pertamina.com", "query": "pertamina"}) == "pertamina"


def test_score_ig_candidate() -> None:
    official = {
        "username": "bank_indonesia",
        "display_name": "Bank Indonesia",
        "subtitle": "Bank Indonesia • 1.2M followers",
        "verified": True,
    }
    unrelated = {
        "username": "bi_bambangirawan",
        "display_name": "Bambang Irawan",
        "subtitle": "Bambang Irawan",
        "verified": True,
    }
    assert score_ig_candidate(official, query="bank indonesia", domain="bi.go.id") > score_ig_candidate(
        unrelated, query="bank indonesia", domain="bi.go.id"
    )


def test_load_catalog_targets(tmp_path: Path) -> None:
    cat = tmp_path / "cat.json"
    probe = tmp_path / "probe.json"
    extra = tmp_path / "extra.json"
    cat.write_text(
        json.dumps(
            {
                "sites": [
                    {"domain": "kemendagri.go.id", "tier": "kl", "jenis": "Kemendagri"},
                    {"domain": "down.go.id", "tier": "kl", "jenis": "Down"},
                    {"domain": "bandung.go.id", "tier": "pemda", "jenis": "Bandung"},
                ]
            }
        ),
        encoding="utf-8",
    )
    probe.write_text(
        json.dumps(
            {
                "results": [
                    {"domain": "kemendagri.go.id", "browser_ua": {"ok": True}},
                    {"domain": "down.go.id", "browser_ua": {"ok": False}},
                    {"domain": "bandung.go.id", "browser_ua": {"ok": True}},
                ]
            }
        ),
        encoding="utf-8",
    )
    extra.write_text(json.dumps([{"name": "Pertamina", "query": "pertamina", "tier": "bumn"}]), encoding="utf-8")

    kl_only = load_catalog_targets(cat, probe, tier="kl", only_ok=True, extra_file=extra)
    assert [t["key"] for t in kl_only] == ["kemendagri.go.id"]

    all_targets = load_catalog_targets(cat, probe, tier="all", only_ok=True, extra_file=extra)
    assert [t["key"] for t in all_targets] == ["kemendagri.go.id", "bandung.go.id", "Pertamina"]
    assert all_targets[2]["tier"] == "bumn"
