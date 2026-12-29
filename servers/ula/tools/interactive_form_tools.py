"""Tool MCP untuk menampilkan Custom Interactive Form Loket ULA di LibreChat."""

from __future__ import annotations

import json
from typing import Any

from pydantic import ValidationError

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from shared.interactive_form import (
    InteractiveFormContract,
    build_ula_intake_form,
    build_ula_koreksi_form,
)

_ULA_PRESETS = ("ula_intake", "ula_koreksi")


def _parse_prefill(raw_prefill: Any) -> dict[str, Any] | None:
    if raw_prefill is None or raw_prefill == "":
        return None
    if isinstance(raw_prefill, dict):
        return raw_prefill
    if isinstance(raw_prefill, str):
        parsed = json.loads(raw_prefill)
        if not isinstance(parsed, dict):
            raise ValueError("Parameter 'prefill' harus berupa objek JSON.")
        return parsed
    raise ValueError("Parameter 'prefill' harus berupa objek JSON atau string JSON.")


@register_tool
class ULADisplayInteractiveFormTool(BaseTool):
    """Menampilkan formulir interaktif tervalidasi untuk input/koreksi surat ULA di LibreChat."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="display_interactive_form",
            description=(
                "Menampilkan formulir interaktif terstruktur (Form Contract v1.0) kepada "
                "operator Loket ULA di LibreChat. Gunakan preset='ula_intake' untuk input surat "
                "baru / verifikasi pratinjau OCR, atau preset='ula_koreksi' untuk koreksi "
                "metadata surat terdaftar. Sertakan prefill (objek/string JSON) untuk mengisi "
                "otomatis nilai awal dari hasil OCR atau database."
            ),
            returns="Objek JSON FormContract v1.0 tervalidasi untuk dirender oleh LibreChat UI.",
            parameters=[
                ToolParameter(
                    name="preset",
                    type="string",
                    description="Nama preset formulir ULA: 'ula_intake' atau 'ula_koreksi'.",
                    required=False,
                ),
                ToolParameter(
                    name="prefill",
                    type="string",
                    description=(
                        "JSON string objek nilai awal field (contoh: hasil OCR pengirim, perihal, "
                        "sifat_surat, unit_tujuan, kategori_berkas, kanal_asal, atau intake_id)."
                    ),
                    required=False,
                ),
                ToolParameter(
                    name="contract",
                    type="string",
                    description="JSON string FormContract v1.0 kustom bila tidak memakai preset.",
                    required=False,
                ),
            ],
        )

    async def execute(self, payload: dict[str, Any]) -> ToolResult:
        preset = str(payload.get("preset") or "").strip()
        raw_prefill = payload.get("prefill")
        raw_contract = payload.get("contract")

        if preset and not raw_contract:
            if preset not in _ULA_PRESETS:
                return ToolResult.failure(
                    f"Preset '{preset}' tidak dikenal. Pilihan valid: {', '.join(_ULA_PRESETS)}.",
                    "INVALID_PRESET",
                )
            try:
                prefill_dict = _parse_prefill(raw_prefill)
            except (json.JSONDecodeError, ValueError) as exc:
                return ToolResult.failure(f"Prefill tidak valid: {exc}", "INVALID_PREFILL")

            if preset == "ula_intake":
                contract = build_ula_intake_form(prefill=prefill_dict)
            else:
                contract = build_ula_koreksi_form(prefill=prefill_dict)
            return ToolResult.success(contract.model_dump(exclude_none=True))

        if not raw_contract:
            return ToolResult.failure(
                "Harus menyertakan 'preset' ('ula_intake' atau 'ula_koreksi') atau 'contract' JSON.",
                "MISSING_PARAMETER",
            )

        try:
            parsed: Any = (
                json.loads(raw_contract) if isinstance(raw_contract, str) else raw_contract
            )
            contract = InteractiveFormContract.model_validate(parsed)
        except (json.JSONDecodeError, ValidationError, TypeError) as exc:
            return ToolResult.failure(f"Kontrak form tidak valid: {exc}", "INVALID_CONTRACT")

        return ToolResult.success(contract.model_dump(exclude_none=True))
