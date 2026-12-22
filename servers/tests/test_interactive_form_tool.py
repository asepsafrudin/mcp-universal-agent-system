"""Unit tests untuk tool pilot display_interactive_form di mcp-office."""

from __future__ import annotations

import json

import pytest

from servers.office.tools.interactive_form_tools import DisplayInteractiveFormTool


@pytest.mark.asyncio
async def test_display_interactive_form_preset_nota_dinas() -> None:
    tool = DisplayInteractiveFormTool()
    res = await tool.execute({"preset": "nota_dinas"})
    assert res.success is True
    assert isinstance(res.data, dict)
    assert res.data["form_id"] == "nota_dinas_params"
    assert len(res.data["fields"]) == 6


@pytest.mark.asyncio
async def test_display_interactive_form_custom_contract() -> None:
    tool = DisplayInteractiveFormTool()
    contract_json = json.dumps(
        {
            "form_id": "uji_custom",
            "title": "Formulir Uji",
            "fields": [{"id": "nama", "type": "text", "label": "Nama", "required": True}],
        }
    )
    res = await tool.execute({"contract": contract_json})
    assert res.success is True
    assert res.data["form_id"] == "uji_custom"


@pytest.mark.asyncio
async def test_display_interactive_form_rejects_invalid() -> None:
    tool = DisplayInteractiveFormTool()
    res = await tool.execute({"contract": '{"form_id": "x"}'})
    assert res.success is False
    assert res.error is not None
