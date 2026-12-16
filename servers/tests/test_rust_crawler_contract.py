"""Contract test bersama (K7) & registrasi tool IDE Agent `rust_scrape_url` pada `servers/core`."""

from __future__ import annotations

import pytest

from servers.base import discover_tools, tool_registry


@pytest.mark.asyncio
async def test_rust_scrape_url_tool_registered_and_validates_missing_url() -> None:
    await discover_tools(["servers.core.tools.web"])
    tool = tool_registry.get_tool("rust_scrape_url")
    assert tool is not None

    res = await tool.execute({})
    assert res.success is False
    assert res.error_code == "MISSING_PARAMETERS"


@pytest.mark.asyncio
async def test_rust_scrape_url_contract_fixture_with_mock_aiohttp(monkeypatch: pytest.MonkeyPatch) -> None:
    await discover_tools(["servers.core.tools.web"])
    tool = tool_registry.get_tool("rust_scrape_url")
    assert tool is not None

    fixture = {
        "schema_version": "1.0",
        "trust": "untrusted_external",
        "request_id": "ide-contract-1",
        "url": "https://example.com/peraturan",
        "final_url": "https://example.com/peraturan",
        "status_code": 200,
        "content_type": "text/html",
        "title": "Contoh Regulasi",
        "markdown": "# Pasal 1\n\nKetentuan umum.",
        "truncated": False,
        "original_length": 27,
    }

    class _FakeResp:
        status = 200

        async def __aenter__(self) -> "_FakeResp":
            return self

        async def __aexit__(self, *_args: object) -> None:
            return None

        async def json(self, **_kwargs: object) -> dict:
            return fixture

    class _FakeSession:
        def __init__(self, **_kwargs: object) -> None:
            pass

        async def __aenter__(self) -> "_FakeSession":
            return self

        async def __aexit__(self, *_args: object) -> None:
            return None

        def post(self, *_args: object, **_kwargs: object) -> _FakeResp:
            return _FakeResp()

    monkeypatch.setattr("servers.core.tools.web.aiohttp.ClientSession", _FakeSession)

    res = await tool.execute({"url": "https://example.com/peraturan"})
    assert res.success is True
    assert res.data["schema_version"] == "1.0"
    assert res.data["trust"] == "untrusted_external"
    assert res.data["title"] == "Contoh Regulasi"
    assert "Pasal 1" in res.data["markdown"]
