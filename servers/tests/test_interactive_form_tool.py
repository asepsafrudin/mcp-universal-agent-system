"""Unit tests untuk tool pilot display_interactive_form di mcp-office."""

from __future__ import annotations

import json

import pytest

from servers.office.tools.interactive_form_tools import DisplayInteractiveFormTool
from servers.ula.tools.interactive_form_tools import ULADisplayInteractiveFormTool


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


@pytest.mark.asyncio
async def test_ula_display_interactive_form_preset_intake_and_prefill() -> None:
    tool = ULADisplayInteractiveFormTool()
    prefill = json.dumps(
        {
            "kanal_asal": "WHATSAPP",
            "kategori_berkas": "INTERNAL",
            "pengirim": "Direktorat SUPD II",
            "perihal": "Nota Dinas Masukan RPP",
            "sifat_surat": "PENTING",
            "unit_tujuan": "DIT_SUPD_II",
            "unit_tujuan_list": ["DIT_SUPD_II", "SETDITJEN"],
            "catatan_loket": "Berkas lengkap 4 halaman",
        }
    )
    res = await tool.execute({"preset": "ula_intake", "prefill": prefill})
    assert res.success is True
    assert isinstance(res.data, dict)
    assert res.data["form_id"] == "ula_intake_form"
    fields_by_id = {f["id"]: f for f in res.data["fields"]}
    assert fields_by_id["kanal_asal"]["defaultValue"] == "WHATSAPP"
    assert fields_by_id["kategori_berkas"]["defaultValue"] == "INTERNAL"
    assert fields_by_id["pengirim"]["defaultValue"] == "Direktorat SUPD II"
    assert fields_by_id["sifat_surat"]["defaultValue"] == "PENTING"
    assert fields_by_id["unit_tujuan"]["defaultValue"] == "DIT_SUPD_II"
    assert fields_by_id["unit_tujuan_list"]["defaultValue"] == ["DIT_SUPD_II", "SETDITJEN"]


@pytest.mark.asyncio
async def test_ula_display_interactive_form_preset_koreksi_and_errors() -> None:
    tool = ULADisplayInteractiveFormTool()
    res = await tool.execute(
        {
            "preset": "ula_koreksi",
            "prefill": {"intake_id": "ULA-INTAKE-20261228-ABC123", "unit_tujuan": "DIT_PEIPD"},
        }
    )
    assert res.success is True
    assert res.data["form_id"] == "ula_koreksi_form"
    fields_by_id = {f["id"]: f for f in res.data["fields"]}
    assert fields_by_id["intake_id"]["defaultValue"] == "ULA-INTAKE-20261228-ABC123"
    assert fields_by_id["unit_tujuan"]["defaultValue"] == "DIT_PEIPD"

    bad_preset = await tool.execute({"preset": "tidak_ada"})
    assert bad_preset.success is False
    assert bad_preset.error_code == "INVALID_PRESET"

    bad_prefill = await tool.execute({"preset": "ula_intake", "prefill": "{not-json"})
    assert bad_prefill.success is False
    assert bad_prefill.error_code == "INVALID_PREFILL"
